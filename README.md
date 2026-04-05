# Decentralized Clinical Trial Prototype

This project implements a production-style Python prototype for a fully decentralized, privacy-preserving clinical trial analytics system. The design intentionally avoids a central coordinator and combines edge learning, gossip-based federated learning, validator consensus, consent-aware participation, and content-addressed checkpoint storage.

## Project Structure

```text
clinical_trial/
  aggregation.py    # Krum / Multi-Krum Byzantine-robust aggregation
  blockchain.py     # Mock consent chain, event subscriptions, model hash ledger
  config.py         # Simulation parameters
  crypto.py         # AES-like local encryption and Noise-like channel wrapper
  data.py           # Synthetic FHIR-like physiological data generation
  messages.py       # Protocol Buffers model update serialization
  modeling.py       # PyTorch model and DP local training
  network.py        # Async gossip transport and peer sampling
  node.py           # Patient nodes, heartbeats, failure detection, replication
  simulation.py     # End-to-end runtime entrypoint
  storage.py        # IPFS/DHT-style checkpoint storage
  validators.py     # Tendermint-style validator votes
  vector_clock.py   # Vector clock state for async FL
requirements.txt
README.md
logs/
```

## Architecture Coverage

- Edge layer: 14 patient nodes generate synthetic heart-rate and activity observations locally in FHIR-like JSON.
- Privacy layer: each node trains a PyTorch neural network locally, clips gradients, adds Gaussian DP noise, and keeps the dataset encrypted at rest.
- Federated learning: nodes gossip protobuf-serialized model updates to random peers over an encrypted Noise-like transport.
- Async coordination: every node maintains its own vector clock and local epoch without a global synchronization barrier.
- Byzantine resilience: malicious nodes inject adversarial model deltas; validators reject anomalous updates and peers aggregate with Multi-Krum.
- Fault tolerance: heartbeat exchanges, timeout-based failure detection, and peer exclusion are active throughout the run.
- Consent chain: nodes register, grant consent, react to `ConsentRevoked` events, and record checkpoint hashes plus participant IDs on-chain.
- Storage: model checkpoints are placed in simulated IPFS storage, indexed through a DHT-style lookup table, and passively replicated after gossip receipt.
- Research access: the researcher view observes only global-model convergence metadata, never raw patient data.

## Setup

The workspace already had compatible versions of Python, PyTorch, and protobuf installed in testing.

```powershell
python --version
python -m pip install -r requirements.txt
```

## Run

```powershell
python -m clinical_trial.simulation
```

To save a full execution trace:

```powershell
python -m clinical_trial.simulation *> logs\simulation.log
```

## What To Expect In The Logs

- `gossip-update sent ...` shows peer-to-peer propagation of protobuf model updates.
- `krum-aggregate ...` shows decentralized Byzantine-robust aggregation decisions.
- `validator-reject ...` shows Tendermint-style validator quorum rejecting malicious updates.
- `node-failure simulated ...` and `peer-timeout excluded ...` show dropout handling and failure detection.
- `consent-revocation-issued ...` and `consent-revoked peer=... excluded from training` show dynamic blockchain-driven consent enforcement.
- `replicated-checkpoint ...` shows passive DHT/IPFS checkpoint replication.
- `global-model-view ... avg_loss=...` shows convergence from the researcher-facing view.

## Notes

- `clinical_trial/messages.py` builds protobuf message classes dynamically at runtime so the system still uses Protocol Buffers even when `protoc` is unavailable locally.
- The blockchain layer is a mock chain rather than a Hardhat/Ganache dependency so the prototype remains self-contained while still enforcing smart-contract-like state transitions and event subscriptions.
