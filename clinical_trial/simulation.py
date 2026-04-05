from __future__ import annotations

import asyncio
import logging
import random

from clinical_trial.blockchain import MockConsentBlockchain
from clinical_trial.config import SimulationConfig
from clinical_trial.logging_utils import configure_logging
from clinical_trial.network import PeerNetwork
from clinical_trial.node import PatientNode, ResearcherView
from clinical_trial.storage import SimulatedDHT, SimulatedIPFS
from clinical_trial.validators import TendermintLiteConsensus, ValidatorNode


async def orchestrate_simulation(config: SimulationConfig) -> None:
    logger = logging.getLogger("simulation")
    rng = random.Random(config.failure_seed)
    patient_ids = [f"patient-{index:02d}" for index in range(config.patient_count)]
    validator_ids = [f"validator-{index:02d}" for index in range(config.validator_count)]

    network = PeerNetwork(seed=config.failure_seed)
    for source in patient_ids:
        for target in patient_ids:
            if source != target:
                network.connect(source, target)

    blockchain = MockConsentBlockchain()
    ipfs = SimulatedIPFS()
    dht = SimulatedDHT()
    validators = [ValidatorNode(validator_id) for validator_id in validator_ids]
    consensus = TendermintLiteConsensus(validators, config.validator_quorum_fraction)

    shuffled_ids = patient_ids[:]
    rng.shuffle(shuffled_ids)
    byzantine_count = max(1, int(config.patient_count * config.byzantine_ratio))
    dropout_count = max(1, int(config.patient_count * config.dropout_ratio))
    byzantine_nodes = set(shuffled_ids[:byzantine_count])
    dropout_nodes = set(shuffled_ids[byzantine_count : byzantine_count + dropout_count])

    logger.info("byzantine_nodes=%s", sorted(byzantine_nodes))
    logger.info("dropout_nodes=%s", sorted(dropout_nodes))

    patients = [
        PatientNode(
            node_id=patient_id,
            config=config,
            network=network,
            blockchain=blockchain,
            ipfs=ipfs,
            dht=dht,
            consensus=consensus,
            all_patient_ids=patient_ids,
            seed=config.training_seed + index,
            is_byzantine=patient_id in byzantine_nodes,
            should_fail=patient_id in dropout_nodes,
        )
        for index, patient_id in enumerate(patient_ids)
    ]
    for node in patients:
        await node.bootstrap()

    researcher = ResearcherView(patients)
    revoked_target = patient_ids[-1]

    async def revoke_later() -> None:
        await asyncio.sleep(config.revocation_delay)
        await blockchain.revoke_consent(revoked_target)
        logger.warning("consent-revocation-issued target=%s", revoked_target)

    await asyncio.gather(
        *(node.run(config.async_runtime_seconds) for node in patients),
        researcher.monitor(config.researcher_poll_interval, config.async_runtime_seconds),
        revoke_later(),
    )

    logger.info("ledger_entries=%s ipfs_objects=%s dht_keys=%s", len(blockchain.ledger), len(ipfs.objects), len(dht.routing_table))
    for node in patients:
        logger.info(
            "node-summary node=%s consent=%s failed=%s loss=%s checkpoint=%s failed_peers=%s revoked=%s",
            node.node_id,
            node.consent_granted,
            node.is_failed,
            None if node.latest_loss is None else round(node.latest_loss, config.log_precision),
            node.latest_checkpoint_hash[:10],
            sorted(node.failed_peers),
            sorted(node.revoked_peers),
        )


def main() -> None:
    configure_logging()
    asyncio.run(orchestrate_simulation(SimulationConfig()))


if __name__ == "__main__":
    main()
