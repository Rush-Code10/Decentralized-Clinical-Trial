from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class VectorClock:
    values: dict[str, int] = field(default_factory=dict)

    def tick(self, node_id: str) -> None:
        self.values[node_id] = self.values.get(node_id, 0) + 1

    def merge(self, other: dict[str, int]) -> None:
        for node_id, counter in other.items():
            self.values[node_id] = max(self.values.get(node_id, 0), counter)

    def snapshot(self) -> dict[str, int]:
        return dict(self.values)
