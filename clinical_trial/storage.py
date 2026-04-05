from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field


def stable_hash(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass
class SimulatedIPFS:
    objects: dict[str, dict] = field(default_factory=dict)

    def add(self, payload: dict) -> str:
        digest = stable_hash(payload)
        self.objects[digest] = payload
        return digest

    def get(self, digest: str) -> dict | None:
        return self.objects.get(digest)


@dataclass
class SimulatedDHT:
    routing_table: dict[str, set[str]] = field(default_factory=dict)

    def store_reference(self, digest: str, node_id: str) -> None:
        self.routing_table.setdefault(digest, set()).add(node_id)

    def lookup(self, digest: str) -> list[str]:
        return sorted(self.routing_table.get(digest, set()))
