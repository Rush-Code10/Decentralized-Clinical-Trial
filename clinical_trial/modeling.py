from __future__ import annotations

import copy
from dataclasses import dataclass

import torch
from torch import nn

from clinical_trial.config import SimulationConfig


class ClinicalRiskModel(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, 1),
        )

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        return self.net(inputs)


@dataclass(slots=True)
class LocalTrainingResult:
    weights: dict[str, torch.Tensor]
    gradients: dict[str, torch.Tensor]
    loss: float
    sample_count: int


def clone_state_dict(model: nn.Module) -> dict[str, torch.Tensor]:
    return {name: param.detach().clone() for name, param in model.state_dict().items()}


def state_to_cpu_lists(weights: dict[str, torch.Tensor]) -> dict[str, list[float]]:
    return {name: tensor.detach().cpu().flatten().tolist() for name, tensor in weights.items()}


def cpu_lists_to_state(reference: nn.Module, payload: dict[str, list[float]]) -> dict[str, torch.Tensor]:
    current = reference.state_dict()
    rebuilt: dict[str, torch.Tensor] = {}
    for name, tensor in current.items():
        flat = torch.tensor(payload[name], dtype=tensor.dtype)
        rebuilt[name] = flat.reshape(tensor.shape)
    return rebuilt


def apply_state(model: nn.Module, weights: dict[str, torch.Tensor]) -> None:
    model.load_state_dict(copy.deepcopy(weights))


def train_local_model(
    model: nn.Module,
    dataloader,
    config: SimulationConfig,
    generator: torch.Generator,
) -> LocalTrainingResult:
    criterion = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.SGD(model.parameters(), lr=config.learning_rate)
    initial_state = clone_state_dict(model)
    total_loss = 0.0
    seen = 0
    for _ in range(config.local_epochs):
        for batch_x, batch_y in dataloader:
            optimizer.zero_grad(set_to_none=True)
            logits = model(batch_x)
            loss = criterion(logits, batch_y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.dp_clip_norm)
            for param in model.parameters():
                if param.grad is None:
                    continue
                noise = torch.normal(
                    mean=0.0,
                    std=config.dp_noise_multiplier / max(config.epsilon, 1e-3),
                    size=param.grad.shape,
                    generator=generator,
                )
                param.grad.add_(noise)
            optimizer.step()
            total_loss += float(loss.item()) * len(batch_x)
            seen += len(batch_x)
    final_state = clone_state_dict(model)
    gradients = {name: initial_state[name] - final_state[name] for name in final_state}
    average_loss = total_loss / max(seen, 1)
    return LocalTrainingResult(
        weights=final_state,
        gradients=gradients,
        loss=average_loss,
        sample_count=seen,
    )


def flatten_weights(weights: dict[str, torch.Tensor]) -> torch.Tensor:
    return torch.cat([tensor.flatten() for tensor in weights.values()])


def l2_distance(left: torch.Tensor, right: torch.Tensor) -> float:
    return float(torch.norm(left - right, p=2).item())


def average_states(states: list[dict[str, torch.Tensor]]) -> dict[str, torch.Tensor]:
    count = len(states)
    names = states[0].keys()
    averaged = {}
    for name in names:
        averaged[name] = sum(state[name] for state in states) / count
    return averaged
