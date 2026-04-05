from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass

import torch

from clinical_trial.aggregation import CandidateUpdate, multi_krum_aggregate
from clinical_trial.blockchain import ChainEvent, MockConsentBlockchain
from clinical_trial.config import SimulationConfig
from clinical_trial.crypto import AESEncryptionSimulator
from clinical_trial.data import generate_fhir_records, records_to_dataloader
from clinical_trial.messages import deserialize_model_update, serialize_model_update
from clinical_trial.modeling import (
    ClinicalRiskModel,
    apply_state,
    clone_state_dict,
    cpu_lists_to_state,
    state_to_cpu_lists,
    train_local_model,
)
from clinical_trial.network import NetworkEnvelope, PeerNetwork
from clinical_trial.storage import SimulatedDHT, SimulatedIPFS, stable_hash
from clinical_trial.validators import TendermintLiteConsensus
from clinical_trial.vector_clock import VectorClock


@dataclass(slots=True)
class UpdateEnvelope:
    sender_id: str
    weights: dict[str, torch.Tensor]
    checkpoint_hash: str
    vector_clock: dict[str, int]
    local_epoch: int
    loss: float
    sample_count: int


class ResearcherView:
    def __init__(self, nodes: list["PatientNode"]) -> None:
        self.nodes = nodes
        self.logger = logging.getLogger("researcher")

    async def monitor(self, interval: float, runtime: float) -> None:
        start = time.monotonic()
        while time.monotonic() - start < runtime:
            await asyncio.sleep(interval)
            active = [node for node in self.nodes if node.consent_granted and not node.is_failed]
            losses = [node.latest_loss for node in active if node.latest_loss is not None]
            if losses:
                self.logger.info(
                    "global-model-view active_nodes=%s avg_loss=%.4f visible_data=global-model-only",
                    len(active),
                    sum(losses) / len(losses),
                )


class PatientNode:
    def __init__(
        self,
        node_id: str,
        config: SimulationConfig,
        network: PeerNetwork,
        blockchain: MockConsentBlockchain,
        ipfs: SimulatedIPFS,
        dht: SimulatedDHT,
        consensus: TendermintLiteConsensus,
        all_patient_ids: list[str],
        seed: int,
        is_byzantine: bool = False,
        should_fail: bool = False,
    ) -> None:
        self.node_id = node_id
        self.config = config
        self.network = network
        self.blockchain = blockchain
        self.ipfs = ipfs
        self.dht = dht
        self.consensus = consensus
        self.all_patient_ids = all_patient_ids
        self.is_byzantine = is_byzantine
        self.should_fail = should_fail
        self.logger = logging.getLogger(f"node.{node_id}")
        self.mailbox = network.register(node_id)
        self.revocation_queue = blockchain.subscribe("ConsentRevoked")
        self.model = ClinicalRiskModel(config.input_dim, config.hidden_dim)
        self.vector_clock = VectorClock({node_id: 0})
        self.local_epoch = 0
        self.latest_loss: float | None = None
        self.latest_checkpoint_hash = ""
        self.last_heartbeat_seen: dict[str, float] = {}
        self.failed_peers: set[str] = set()
        self.revoked_peers: set[str] = set()
        self.known_updates: dict[str, UpdateEnvelope] = {}
        self.checkpoint_cache: dict[str, dict] = {}
        self.is_failed = False
        self.consent_granted = True
        self._rng = random.Random(seed)
        self._torch_generator = torch.Generator().manual_seed(seed)
        self._storage = AESEncryptionSimulator(f"{config.storage_encryption_key}-{node_id}")
        self._records = generate_fhir_records(node_id, config, seed)
        self._encrypted_dataset = self._storage.encrypt_json({"patient_id": node_id, "observations": self._records})
        decrypted = self._storage.decrypt_json(self._encrypted_dataset)
        self._dataloader = records_to_dataloader(decrypted["observations"], config.batch_size)
        self._tasks: list[asyncio.Task] = []

    async def bootstrap(self) -> None:
        await self.blockchain.register_patient(self.node_id)
        await self.blockchain.grant_consent(self.node_id)

    async def run(self, runtime: float) -> None:
        self._tasks = [
            asyncio.create_task(self._consume_network(runtime)),
            asyncio.create_task(self._heartbeat_loop(runtime)),
            asyncio.create_task(self._failure_detector_loop(runtime)),
            asyncio.create_task(self._consent_listener(runtime)),
            asyncio.create_task(self._training_loop(runtime)),
        ]
        await asyncio.gather(*self._tasks)

    async def _training_loop(self, runtime: float) -> None:
        start = time.monotonic()
        failure_after = self._rng.uniform(runtime * 0.25, runtime * 0.7) if self.should_fail else None
        while time.monotonic() - start < runtime:
            if failure_after and time.monotonic() - start >= failure_after and not self.is_failed:
                self.is_failed = True
                self.logger.warning("node-failure simulated; node going offline")
            if self.is_failed or not self.consent_granted:
                await asyncio.sleep(0.25)
                continue
            result = train_local_model(self.model, self._dataloader, self.config, self._torch_generator)
            weights = result.weights
            if self.is_byzantine:
                weights = {name: tensor + torch.randn_like(tensor) * self.config.byzantine_scale for name, tensor in result.weights.items()}
                self.logger.warning("byzantine-gradient-injection activated")
            self.local_epoch += 1
            self.vector_clock.tick(self.node_id)
            self.latest_loss = result.loss
            checkpoint_payload = {
                "node_id": self.node_id,
                "epoch": self.local_epoch,
                "weights": state_to_cpu_lists(weights),
                "vector_clock": self.vector_clock.snapshot(),
            }
            checkpoint_hash = self.ipfs.add(checkpoint_payload)
            self.latest_checkpoint_hash = checkpoint_hash
            self.dht.store_reference(checkpoint_hash, self.node_id)
            self.checkpoint_cache[checkpoint_hash] = checkpoint_payload
            await self.blockchain.record_model_reference([self.node_id], checkpoint_hash, self.local_epoch)
            update_bytes = serialize_model_update(
                sender_id=self.node_id,
                local_epoch=self.local_epoch,
                consent_granted=self.consent_granted,
                loss=result.loss,
                sample_count=result.sample_count,
                checkpoint_hash=checkpoint_hash,
                params=state_to_cpu_lists(weights),
                vector_clock=self.vector_clock.snapshot(),
            )
            for peer_id in self.network.peer_sample(self.node_id, self._eligible_peers(), self.config.gossip_peer_count):
                await self.network.send(self.node_id, peer_id, "model_update", update_bytes)
                self.logger.info("gossip-update sent peer=%s epoch=%s checkpoint=%s loss=%.4f", peer_id, self.local_epoch, checkpoint_hash[:10], result.loss)
            await asyncio.sleep(self._rng.uniform(*self.config.gossip_interval))

    async def _consume_network(self, runtime: float) -> None:
        start = time.monotonic()
        while time.monotonic() - start < runtime:
            timeout = runtime - (time.monotonic() - start)
            if timeout <= 0:
                return
            try:
                envelope: NetworkEnvelope = await asyncio.wait_for(self.mailbox.get(), timeout=timeout)
            except TimeoutError:
                return
            if self.is_failed:
                continue
            payload = self.network.decrypt(envelope)
            if envelope.kind == "heartbeat":
                self.last_heartbeat_seen[envelope.source_id] = time.monotonic()
                continue
            if envelope.kind == "model_update":
                await self._handle_model_update(envelope.source_id, payload)

    async def _handle_model_update(self, source_id: str, payload: bytes) -> None:
        if source_id in self.failed_peers or source_id in self.revoked_peers:
            return
        message = deserialize_model_update(payload)
        if not message["consent_granted"] or not self.blockchain.has_consent(message["sender_id"]):
            self.revoked_peers.add(message["sender_id"])
            return
        if message["sender_id"] == self.node_id:
            return
        incoming_weights = cpu_lists_to_state(self.model, message["params"])
        self.vector_clock.merge(message["vector_clock"])
        update_id = stable_hash({"sender_id": message["sender_id"], "checkpoint_hash": message["checkpoint_hash"], "epoch": message["local_epoch"]})
        accepted, votes = await self.consensus.validate_update(update_id, incoming_weights, clone_state_dict(self.model))
        if not accepted:
            self.logger.warning("validator-reject sender=%s votes=%s", message["sender_id"], [(vote.validator_id, vote.approved) for vote in votes])
            return
        self.known_updates[message["sender_id"]] = UpdateEnvelope(
            sender_id=message["sender_id"],
            weights=incoming_weights,
            checkpoint_hash=message["checkpoint_hash"],
            vector_clock=message["vector_clock"],
            local_epoch=message["local_epoch"],
            loss=message["loss"],
            sample_count=message["sample_count"],
        )
        self.dht.store_reference(message["checkpoint_hash"], message["sender_id"])
        await self._replicate_checkpoint(message["checkpoint_hash"])
        await self._aggregate_known_updates()

    async def _replicate_checkpoint(self, checkpoint_hash: str) -> None:
        providers = self.dht.lookup(checkpoint_hash)
        for provider in providers[: self.config.dht_replication_factor]:
            if provider == self.node_id:
                continue
            if checkpoint_hash in self.checkpoint_cache:
                return
            payload = self.ipfs.get(checkpoint_hash)
            if payload:
                self.checkpoint_cache[checkpoint_hash] = payload
                self.logger.info("replicated-checkpoint hash=%s providers=%s", checkpoint_hash[:10], providers)
                return

    async def _aggregate_known_updates(self) -> None:
        candidates = [CandidateUpdate(sender_id=self.node_id, weights=clone_state_dict(self.model))]
        for update in self.known_updates.values():
            if update.sender_id in self.failed_peers or update.sender_id in self.revoked_peers:
                continue
            candidates.append(CandidateUpdate(sender_id=update.sender_id, weights=update.weights))
        if len(candidates) < 2:
            return
        byzantine_tolerance = max(1, int(len(candidates) * self.config.byzantine_ratio))
        aggregated, winner, survivors = multi_krum_aggregate(candidates, byzantine_tolerance)
        apply_state(self.model, aggregated)
        self.logger.info("krum-aggregate winner=%s survivors=%s local_epoch=%s", winner.sender_id, survivors, self.local_epoch)
        self.vector_clock.tick(self.node_id)
        checkpoint_hash = self.ipfs.add(
            {
                "node_id": self.node_id,
                "epoch": self.local_epoch,
                "aggregated_from": survivors,
                "weights": state_to_cpu_lists(aggregated),
                "vector_clock": self.vector_clock.snapshot(),
            }
        )
        self.latest_checkpoint_hash = checkpoint_hash
        self.dht.store_reference(checkpoint_hash, self.node_id)
        await self.blockchain.record_model_reference(survivors, checkpoint_hash, self.local_epoch)

    async def _heartbeat_loop(self, runtime: float) -> None:
        start = time.monotonic()
        while time.monotonic() - start < runtime:
            await asyncio.sleep(self.config.heartbeat_interval)
            if self.is_failed:
                continue
            for peer_id in self._eligible_peers():
                await self.network.send(self.node_id, peer_id, "heartbeat", f"hb:{self.node_id}".encode("utf-8"))

    async def _failure_detector_loop(self, runtime: float) -> None:
        start = time.monotonic()
        while time.monotonic() - start < runtime:
            await asyncio.sleep(self.config.heartbeat_interval)
            now = time.monotonic()
            for peer_id in self._eligible_peers():
                last_seen = self.last_heartbeat_seen.get(peer_id, now)
                if now - last_seen > self.config.heartbeat_timeout and peer_id not in self.failed_peers:
                    self.failed_peers.add(peer_id)
                    self.logger.warning("peer-timeout excluded peer=%s", peer_id)

    async def _consent_listener(self, runtime: float) -> None:
        start = time.monotonic()
        while time.monotonic() - start < runtime:
            timeout = runtime - (time.monotonic() - start)
            if timeout <= 0:
                return
            try:
                event: ChainEvent = await asyncio.wait_for(self.revocation_queue.get(), timeout=timeout)
            except TimeoutError:
                return
            self.revoked_peers.add(event.patient_id)
            if event.patient_id == self.node_id:
                self.consent_granted = False
                self.logger.warning("local-consent-revoked stopping training immediately")
            else:
                self.logger.warning("consent-revoked peer=%s excluded from training", event.patient_id)

    def _eligible_peers(self) -> list[str]:
        return [
            peer_id
            for peer_id in self.all_patient_ids
            if peer_id != self.node_id and peer_id not in self.failed_peers and peer_id not in self.revoked_peers
        ]
