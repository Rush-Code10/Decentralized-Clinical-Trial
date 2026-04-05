from __future__ import annotations

import random

import torch
from torch.utils.data import DataLoader, TensorDataset

from clinical_trial.config import SimulationConfig


def generate_fhir_records(patient_id: str, config: SimulationConfig, seed: int) -> list[dict]:
    rng = random.Random(seed)
    count = rng.randint(*config.synthetic_points_range)
    records: list[dict] = []
    baseline_hr = rng.randint(58, 92)
    baseline_activity = rng.uniform(0.25, 0.85)
    for obs_idx in range(count):
        heart_rate = max(42.0, min(160.0, rng.gauss(baseline_hr, 8.5)))
        activity = max(0.0, min(1.0, rng.gauss(baseline_activity, 0.18)))
        sleep_quality = max(0.0, min(1.0, rng.gauss(0.68 - activity * 0.18, 0.15)))
        stress_index = max(0.0, min(1.0, rng.gauss((heart_rate - 55.0) / 100.0, 0.12)))
        risk_score = 0.018 * heart_rate - 0.95 * activity + 0.8 * stress_index - 0.45 * sleep_quality
        label = 1 if risk_score + rng.gauss(0.0, 0.18) > 0.65 else 0
        records.append(
            {
                "resourceType": "Observation",
                "id": f"{patient_id}-obs-{obs_idx}",
                "subject": {"reference": f"Patient/{patient_id}"},
                "code": {"coding": [{"system": "trial.vitals", "code": "physio"}]},
                "valueQuantity": {
                    "heart_rate": round(heart_rate, 3),
                    "activity": round(activity, 3),
                    "sleep_quality": round(sleep_quality, 3),
                    "stress_index": round(stress_index, 3),
                },
                "trialLabel": label,
            }
        )
    return records


def records_to_dataloader(records: list[dict], batch_size: int) -> DataLoader:
    features = []
    labels = []
    for record in records:
        quantity = record["valueQuantity"]
        features.append(
            [
                quantity["heart_rate"] / 180.0,
                quantity["activity"],
                quantity["sleep_quality"],
                quantity["stress_index"],
            ]
        )
        labels.append([float(record["trialLabel"])])
    tensor_x = torch.tensor(features, dtype=torch.float32)
    tensor_y = torch.tensor(labels, dtype=torch.float32)
    dataset = TensorDataset(tensor_x, tensor_y)
    return DataLoader(dataset, batch_size=batch_size, shuffle=True)
