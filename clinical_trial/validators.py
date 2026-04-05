from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import torch

from clinical_trial.modeling import flatten_weights


@dataclass(slots=True)
class ValidationVote:
    validator_id: str
    approved: bool
    reason: str


class ValidatorNode:
    def __init__(self, validator_id: str, anomaly_threshold: float = 12.0) -> None:
        self.validator_id = validator_id
        self.anomaly_threshold = anomaly_threshold
        self.logger = logging.getLogger(f"validator.{validator_id}")

    async def validate(self, update_id: str, weights: dict[str, torch.Tensor], prior_weights: dict[str, torch.Tensor]) -> ValidationVote:
        await asyncio.sleep(0)
        magnitude = float(torch.norm(flatten_weights(weights) - flatten_weights(prior_weights), p=2).item())
        approved = magnitude < self.anomaly_threshold
        reason = "accepted" if approved else f"rejected-large-delta:{magnitude:.3f}"
        self.logger.info("vote update=%s approved=%s reason=%s", update_id[:10], approved, reason)
        return ValidationVote(validator_id=self.validator_id, approved=approved, reason=reason)


class TendermintLiteConsensus:
    def __init__(self, validators: list[ValidatorNode], quorum_fraction: float) -> None:
        self.validators = validators
        self.quorum_fraction = quorum_fraction

    async def validate_update(self, update_id: str, weights: dict[str, torch.Tensor], prior_weights: dict[str, torch.Tensor]) -> tuple[bool, list[ValidationVote]]:
        votes = await asyncio.gather(
            *(validator.validate(update_id, weights, prior_weights) for validator in self.validators)
        )
        approvals = sum(1 for vote in votes if vote.approved)
        threshold = max(1, int(len(self.validators) * self.quorum_fraction + 0.999))
        return approvals >= threshold, votes
