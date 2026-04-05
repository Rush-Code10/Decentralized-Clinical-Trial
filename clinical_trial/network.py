from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass

from clinical_trial.crypto import NoiseChannel


@dataclass(slots=True)
class NetworkEnvelope:
    source_id: str
    target_id: str
    kind: str
    payload: bytes
    timestamp: float


class PeerNetwork:
    def __init__(self, seed: int) -> None:
        self._rng = random.Random(seed)
        self._mailboxes: dict[str, asyncio.Queue] = {}
        self._channels: dict[tuple[str, str], NoiseChannel] = {}

    def register(self, node_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._mailboxes[node_id] = queue
        return queue

    def connect(self, node_a: str, node_b: str) -> None:
        secret = "|".join(sorted((node_a, node_b)))
        self._channels[(node_a, node_b)] = NoiseChannel(secret)
        self._channels[(node_b, node_a)] = NoiseChannel(secret)

    async def send(self, source_id: str, target_id: str, kind: str, payload: bytes) -> None:
        if target_id not in self._mailboxes:
            return
        channel = self._channels[(source_id, target_id)]
        encrypted = channel.seal(payload)
        envelope = NetworkEnvelope(
            source_id=source_id,
            target_id=target_id,
            kind=kind,
            payload=encrypted,
            timestamp=time.monotonic(),
        )
        await self._mailboxes[target_id].put(envelope)

    def decrypt(self, envelope: NetworkEnvelope) -> bytes:
        channel = self._channels[(envelope.source_id, envelope.target_id)]
        return channel.open(envelope.payload)

    def peer_sample(self, node_id: str, candidates: list[str], k: int) -> list[str]:
        peers = [candidate for candidate in candidates if candidate != node_id]
        if len(peers) <= k:
            return peers
        return self._rng.sample(peers, k)
