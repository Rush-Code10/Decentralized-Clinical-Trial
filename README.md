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

## Web Dashboard

A browser-based dashboard is included to make the decentralized workflow easier to understand visually.

Run it with:

```powershell
python -m clinical_trial.dashboard
```

Then open:

```text
http://127.0.0.1:8080
```

The dashboard provides:

- a system snapshot with active, failed, and revoked node counts
- a convergence chart based on researcher-visible average loss
- an event-volume chart for gossip, Krum, validation, replication, failures, and consent enforcement
- a node health table with final loss, checkpoint hash, failed peers, and revoked peers
- top gossip edges and Krum winner frequency
- a recent event feed from the simulation log
- a `Run Fresh Simulation` button that launches a new local simulation and streams the resulting log into the dashboard

## Interactive Graph UI

For a richer interactive web experience with plotted patient nodes and gossip topology, run the Streamlit app:

```powershell
streamlit run clinical_trial/ui.py
```

The Streamlit UI includes:

- an interactive node topology graph built from the real simulation log
- hoverable patient nodes with status, loss, checkpoint, failed peers, and revoked peers
- visual distinction between active, failed, revoked, Byzantine, and dropout nodes
- convergence and event-volume graphs using Plotly
- node health, gossip-edge, validator, and Krum winner tables
- a sidebar control panel for choosing logs and starting a fresh simulation

## Flask Interactive UI

If you want a browser app without Streamlit, use the Flask control-room interface:

```powershell
python webapp.py
```

Then open:

```text
http://127.0.0.1:5000
```

This Flask UI includes:

- an interactive node topology using `vis-network`
- plotted convergence and event charts using Plotly
- live log-backed tables for node health, validator pressure, and Krum winners
- a simulation run button that starts a fresh background run
- log selection so you can inspect baseline or newly generated runs
