from dataclasses import dataclass, field


@dataclass(slots=True)
class SimulationConfig:
    patient_count: int = 14
    validator_count: int = 4
    input_dim: int = 4
    hidden_dim: int = 12
    local_epochs: int = 2
    batch_size: int = 16
    learning_rate: float = 0.03
    dp_clip_norm: float = 1.0
    dp_noise_multiplier: float = 0.35
    epsilon: float = 1.2
    gossip_peer_count: int = 3
    async_runtime_seconds: float = 18.0
    gossip_interval: tuple[float, float] = (0.45, 0.95)
    heartbeat_interval: float = 0.6
    heartbeat_timeout: float = 2.1
    checkpoint_interval: int = 2
    byzantine_ratio: float = 0.2
    dropout_ratio: float = 0.15
    byzantine_scale: float = 6.0
    storage_encryption_key: str = "trial-edge-key"
    dht_replication_factor: int = 3
    failure_seed: int = 7
    training_seed: int = 11
    validator_quorum_fraction: float = 0.67
    revocation_delay: float = 6.0
    researcher_poll_interval: float = 2.0
    synthetic_points_range: tuple[int, int] = (120, 200)
    krum_selection_count: int = 5
    log_precision: int = 4
    event_trace_buffer: int = 250
    feature_names: tuple[str, ...] = field(
        default=("heart_rate", "activity", "sleep_quality", "stress_index")
    )
