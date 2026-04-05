from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(slots=True)
class ChainEvent:
    event_type: str
    patient_id: str
    payload: dict


@dataclass
class MockConsentBlockchain:
    consent_state: dict[str, bool] = field(default_factory=dict)
    ledger: list[dict] = field(default_factory=list)
    subscribers: dict[str, list[asyncio.Queue]] = field(default_factory=lambda: defaultdict(list))

    async def register_patient(self, patient_id: str) -> None:
        self.consent_state.setdefault(patient_id, False)
        self.ledger.append({"action": "register", "patient_id": patient_id})
        await self._emit("PatientRegistered", patient_id, {})

    async def grant_consent(self, patient_id: str) -> None:
        self.consent_state[patient_id] = True
        self.ledger.append({"action": "grant", "patient_id": patient_id})
        await self._emit("ConsentGranted", patient_id, {})

    async def revoke_consent(self, patient_id: str) -> None:
        self.consent_state[patient_id] = False
        self.ledger.append({"action": "revoke", "patient_id": patient_id})
        await self._emit("ConsentRevoked", patient_id, {})

    def has_consent(self, patient_id: str) -> bool:
        return self.consent_state.get(patient_id, False)

    def subscribe(self, event_type: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self.subscribers[event_type].append(queue)
        return queue

    async def record_model_reference(self, participant_ids: list[str], checkpoint_hash: str, round_hint: int) -> None:
        entry = {
            "action": "model_reference",
            "participants": list(participant_ids),
            "checkpoint_hash": checkpoint_hash,
            "round_hint": round_hint,
        }
        self.ledger.append(entry)
        await self._emit(
            "ModelReferenceStored",
            participant_ids[0] if participant_ids else "none",
            {"participants": participant_ids, "checkpoint_hash": checkpoint_hash, "round_hint": round_hint},
        )

    async def _emit(self, event_type: str, patient_id: str, payload: dict) -> None:
        event = ChainEvent(event_type=event_type, patient_id=patient_id, payload=payload)
        for queue in self.subscribers[event_type]:
            await queue.put(event)
