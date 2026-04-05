from __future__ import annotations

from dataclasses import dataclass

from clinical_trial.modeling import average_states, flatten_weights, l2_distance


@dataclass(slots=True)
class CandidateUpdate:
    sender_id: str
    weights: dict
    score: float = 0.0


def krum_select(candidates: list[CandidateUpdate], byzantine_tolerance: int) -> tuple[CandidateUpdate, list[CandidateUpdate]]:
    if len(candidates) == 1:
        return candidates[0], candidates
    flattened = [flatten_weights(candidate.weights) for candidate in candidates]
    neighbor_count = max(1, len(candidates) - byzantine_tolerance - 2)
    for index, candidate in enumerate(candidates):
        distances = []
        for peer_index, peer_vector in enumerate(flattened):
            if index == peer_index:
                continue
            distances.append(l2_distance(flattened[index], peer_vector))
        distances.sort()
        candidate.score = sum(distances[:neighbor_count])
    ordered = sorted(candidates, key=lambda item: item.score)
    winner = ordered[0]
    survivors = ordered[: min(len(ordered), max(2, neighbor_count + 1))]
    return winner, survivors


def multi_krum_aggregate(candidates: list[CandidateUpdate], byzantine_tolerance: int) -> tuple[dict, CandidateUpdate, list[str]]:
    winner, survivors = krum_select(candidates, byzantine_tolerance)
    aggregated = average_states([candidate.weights for candidate in survivors])
    return aggregated, winner, [candidate.sender_id for candidate in survivors]
