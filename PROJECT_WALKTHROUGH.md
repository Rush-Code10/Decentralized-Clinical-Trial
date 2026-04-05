# Decentralized Clinical Trial Project Walkthrough

This document explains the project step by step, from startup to steady-state operation, and maps each behavior to the files that implement it.

## 1. What This Project Is Doing

The system simulates a privacy-preserving clinical trial analysis platform where:

- patient devices keep their own local data
- each device trains its own model locally
- devices share model updates with random peers using gossip
- there is no central parameter server
- model updates are protected with differential privacy
- consent is managed through a blockchain-like layer
- malicious or failed nodes are tolerated
- checkpoints are stored through IPFS/DHT-style content addressing
- researchers only observe aggregate model behavior

The whole runtime is asynchronous. Nodes do not wait for a global round barrier.

## 2. High-Level Architecture

The project is organized into these layers:

- [clinical_trial/data.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\data.py)
  Generates synthetic physiological observations in a FHIR-like JSON shape.
- [clinical_trial/crypto.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\crypto.py)
  Simulates encrypted local storage and encrypted peer channels.
- [clinical_trial/modeling.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\modeling.py)
  Defines the PyTorch model and local differentially private training.
- [clinical_trial/messages.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\messages.py)
  Serializes model updates using Protocol Buffers.
- [clinical_trial/network.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\network.py)
  Simulates a libp2p-like peer network using asyncio mailboxes and encrypted transport.
- [clinical_trial/vector_clock.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\vector_clock.py)
  Tracks causal update history for asynchronous federated learning.
- [clinical_trial/aggregation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\aggregation.py)
  Implements Krum and Multi-Krum style aggregation for Byzantine robustness.
- [clinical_trial/blockchain.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\blockchain.py)
  Simulates smart-contract-like consent registration, granting, revocation, and model hash logging.
- [clinical_trial/storage.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\storage.py)
  Simulates IPFS object storage and DHT-style provider lookup.
- [clinical_trial/validators.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\validators.py)
  Simulates Tendermint-style validator voting on model updates.
- [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py)
  Contains patient node behavior, heartbeats, failure detection, gossip handling, replication, and aggregation.
- [clinical_trial/simulation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\simulation.py)
  Starts the entire end-to-end decentralized simulation.

## 3. Startup Sequence

When you run:

```powershell
python -m clinical_trial.simulation
```

the following happens in [clinical_trial/simulation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\simulation.py):

1. Logging is configured.
2. A `SimulationConfig` object is created from [clinical_trial/config.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\config.py).
3. A list of patient IDs is generated.
4. A list of validator IDs is generated.
5. A fully connected peer transport is created between patient nodes.
6. A mock blockchain is created.
7. Simulated IPFS storage is created.
8. Simulated DHT routing storage is created.
9. Validator nodes are created and wrapped in a Tendermint-like quorum mechanism.
10. Some patients are randomly marked Byzantine.
11. Some patients are randomly marked as future dropouts.
12. Every patient node is instantiated with its own local model, storage, consent subscription, and peer mailbox.
13. Every patient is registered on the blockchain and granted consent.
14. A researcher monitor task is started.
15. A delayed consent revocation task is scheduled for one patient.
16. All patient nodes run concurrently.

## 4. Patient Node Initialization

Each patient node is created inside [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py).

During initialization, each node sets up:

- its own node identity
- its own PyTorch model
- its own vector clock
- its own encrypted local dataset
- its own asyncio mailbox for incoming peer messages
- its own blockchain event subscription for consent revocations
- its own known peer failure set
- its own revoked peer set
- its own checkpoint cache

This is important because it keeps all patient state local to the node. There is no global shared dataset and there is no central model owner.

## 5. Local Data Generation

Synthetic clinical-style data is created in [clinical_trial/data.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\data.py).

For each patient:

1. A local random generator chooses how many observations the patient has.
2. The code creates physiological-like values:
   - heart rate
   - activity
   - sleep quality
   - stress index
3. A simple synthetic risk formula generates a binary label.
4. Each observation is stored as a FHIR-like JSON `Observation`.

Example structure:

```json
{
  "resourceType": "Observation",
  "id": "patient-00-obs-3",
  "subject": { "reference": "Patient/patient-00" },
  "code": { "coding": [{ "system": "trial.vitals", "code": "physio" }] },
  "valueQuantity": {
    "heart_rate": 82.3,
    "activity": 0.41,
    "sleep_quality": 0.62,
    "stress_index": 0.55
  },
  "trialLabel": 1
}
```

These records never leave the node.

## 6. Encrypted Local Storage

The system simulates AES-style encrypted storage in [clinical_trial/crypto.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\crypto.py).

What happens:

1. Each node derives a symmetric key from a node-specific key string.
2. The generated local JSON dataset is serialized.
3. The serialized bytes are encrypted with a simple XOR-based symmetric wrapper.
4. The encrypted blob is stored inside the node object.
5. The node decrypts it only when building its local DataLoader.

This is a simulation rather than a production cryptographic implementation, but it enforces the architectural idea that data at rest is protected locally.

## 7. Local Model Definition

The model is defined in [clinical_trial/modeling.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\modeling.py).

The model is a small feedforward neural network:

1. input layer with 4 features
2. hidden layer with ReLU activation
3. single output logit for binary prediction

This is intentionally lightweight so many nodes can train quickly during the simulation.

## 8. Local Training With Differential Privacy

Training also happens in [clinical_trial/modeling.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\modeling.py).

Each training pass works like this:

1. The node loads only its own local mini-batches.
2. The model computes predictions.
3. Binary cross-entropy loss is calculated.
4. Gradients are backpropagated.
5. Gradients are clipped to a configured norm.
6. Gaussian noise is added to gradients.
7. The optimizer updates local weights.

The differential privacy mechanism comes from:

- `dp_clip_norm`
- `dp_noise_multiplier`
- `epsilon`

This means the update that leaves a node is noisy and privacy-preserving relative to the local data distribution.

## 9. What Leaves the Node

The raw patient data never leaves the node.

Only the following leave the node:

- model weights after local training
- metadata such as local epoch and loss
- vector clock state
- consent status
- checkpoint hash reference

This is the core privacy boundary of the system.

## 10. Vector Clocks and Asynchronous Federated Learning

Vector clocks are implemented in [clinical_trial/vector_clock.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\vector_clock.py).

Each node:

1. keeps a dictionary of counters
2. increments its own counter whenever it creates a new local state
3. merges remote vector clocks when it receives peer updates

Why this matters:

- there is no global round number controlling the whole system
- nodes move at different speeds
- updates are causally tracked
- the system behaves like an eventually consistent asynchronous distributed protocol

Each node still has a local soft epoch counter, but it is only local bookkeeping.

## 11. Gossip-Based Communication

Peer communication is handled in [clinical_trial/network.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\network.py).

The network simulates libp2p-like behavior using:

- asyncio queues as mailboxes
- per-peer encrypted channels
- random peer sampling

For each local update:

1. the node picks `k` random peers
2. the update is encrypted through a Noise-like wrapper
3. the update is sent to peer mailboxes asynchronously

This is gossip, not broadcast and not centralized aggregation.

## 12. Protobuf Serialization

Model updates are serialized in [clinical_trial/messages.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\messages.py).

The protobuf payload contains:

- `sender_id`
- `local_epoch`
- `consent_granted`
- `loss`
- `sample_count`
- `checkpoint_hash`
- model parameters
- vector clock entries

The project uses runtime-created protobuf descriptors because `protoc` was not installed in the workspace. The resulting wire format is still Protocol Buffers.

## 13. Noise-Like Encrypted Transport

Also in [clinical_trial/crypto.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\crypto.py), the `NoiseChannel` simulates session-based encrypted transport.

Flow:

1. a shared secret is derived from the two peer IDs
2. outgoing protobuf bytes are encrypted
3. the receiving peer decrypts the payload before processing

This models the requirement that node-to-node communication is not sent in plaintext.

## 14. Blockchain-Based Consent Management

The blockchain layer is in [clinical_trial/blockchain.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\blockchain.py).

This class simulates smart-contract logic with three core patient actions:

1. register patient
2. grant consent
3. revoke consent

It also records:

- checkpoint hashes
- participant IDs associated with a model reference
- round hints

And it publishes events:

- `PatientRegistered`
- `ConsentGranted`
- `ConsentRevoked`
- `ModelReferenceStored`

## 15. Consent Subscription and Dynamic Exclusion

Every node subscribes to `ConsentRevoked` during initialization.

When a revocation event appears:

1. peers add that patient to their revoked set
2. they stop accepting updates from that patient
3. they exclude that patient from future training interactions
4. if the revoked patient is the local node, it stops training immediately

This is what makes the consent system active rather than decorative.

## 16. Simulated IPFS Storage

The content-addressed storage layer is in [clinical_trial/storage.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\storage.py).

When a node produces a new local or aggregated model:

1. it builds a checkpoint payload
2. the payload is hashed deterministically
3. the hash becomes the checkpoint ID
4. the checkpoint is stored in the simulated IPFS object store

This matches the idea of storing model artifacts off-chain and keeping only references in the blockchain.

## 17. Simulated DHT Lookup

The same file, [clinical_trial/storage.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\storage.py), also contains a DHT-like lookup structure.

For each checkpoint hash:

1. the producing node stores itself as a provider
2. receiving peers also register provider references
3. later peers can look up who supposedly has a checkpoint

This simulates Kademlia-style discovery at a simplified level.

## 18. Passive Replication

Passive replication happens in [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py).

When a node receives a remote update:

1. it records the checkpoint hash in the DHT
2. it looks up providers for that hash
3. it fetches the checkpoint from the IPFS store
4. it caches the checkpoint locally

This creates distributed model replica availability without introducing a central checkpoint repository.

## 19. Validator Nodes and BFT-Style Consensus

Validators are implemented in [clinical_trial/validators.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\validators.py).

Each validator:

1. receives a candidate update
2. compares it to the local node’s current model
3. measures update magnitude
4. approves or rejects it based on an anomaly threshold

The Tendermint-like wrapper:

1. collects all validator votes
2. counts approvals
3. requires a quorum fraction
4. declares the update accepted or rejected

This is a simplified BFT validation stage.

It does not expose patient raw data to validators.

## 20. Byzantine Node Behavior

Some nodes are intentionally marked Byzantine in [clinical_trial/simulation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\simulation.py).

Their malicious behavior is applied in [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py).

Instead of sending their clean trained weights, they:

1. add large random perturbations to model weights
2. gossip those corrupted updates to peers

Peers defend themselves in two ways:

1. validators often reject the obviously malicious deltas
2. Krum aggregation reduces influence from outlier updates

This is what gives the simulation Byzantine resilience.

## 21. Krum and Multi-Krum Aggregation

Aggregation is implemented in [clinical_trial/aggregation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\aggregation.py).

When a node has enough candidate updates:

1. it collects its own model and accepted peer models
2. it flattens each model into a single vector
3. it computes pairwise distances
4. it scores each candidate by how close it is to its nearest neighbors
5. it selects the best-scoring candidates
6. it averages only the selected survivors

Why this is not plain FedAvg:

- all received updates are not blindly averaged
- outliers are down-ranked through distance scoring
- malicious updates are less likely to survive the selection

This is consistent with the requirement to avoid direct FedAvg.

## 22. Failure Simulation

Some nodes are designated to fail later in the run.

In [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py), each dropout node:

1. picks a failure time window
2. continues normal participation until that time
3. then switches to failed mode
4. stops training and effectively stops contributing

This simulates real-world edge-device dropouts.

## 23. Heartbeats and Failure Detection

Failure tolerance is also implemented in [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py).

There are two background loops:

1. heartbeat sender loop
2. failure detector loop

Heartbeat flow:

1. each live node periodically sends heartbeat messages to eligible peers
2. peers update their `last_heartbeat_seen` timestamps

Failure detection flow:

1. if a peer’s heartbeat has not arrived within the timeout
2. the peer is marked failed
3. future training and gossip interactions exclude that peer

This keeps the decentralized system operating despite node churn.

## 24. Patient Node Main Runtime Loops

Each patient node runs five main asynchronous loops:

1. network consumer
2. heartbeat sender
3. failure detector
4. consent event listener
5. training and gossip loop

They all run concurrently inside the same node using `asyncio.create_task`.

This is what makes the simulation feel like a distributed system instead of a single sequential script.

## 25. Step-by-Step End-to-End Pipeline

Here is the complete flow of one typical update cycle:

1. A patient node wakes up for another local training iteration.
2. It checks whether it has failed or lost consent.
3. It trains on its own encrypted-decrypted local dataset only.
4. It clips gradients and adds Gaussian DP noise.
5. It updates its local model.
6. It increments its local epoch.
7. It ticks its vector clock.
8. It stores a checkpoint in the simulated IPFS layer.
9. It stores itself as a provider in the DHT.
10. It records the checkpoint hash on the blockchain with participant metadata.
11. It serializes the update through protobuf.
12. It selects `k` random peers.
13. It encrypts and gossips the update to those peers.
14. A receiving peer decrypts the message.
15. The receiving peer checks blockchain consent state.
16. The receiving peer merges vector clock metadata.
17. The receiving peer asks validator nodes to vote.
18. If the validator quorum rejects the update, it is discarded.
19. If accepted, the receiving peer stores the sender’s checkpoint reference in the DHT.
20. The receiving peer passively replicates the checkpoint from IPFS into its cache.
21. The receiving peer adds the update to its candidate set.
22. The receiving peer runs Multi-Krum over its local model and accepted peer models.
23. The aggregated model becomes the node’s new local state.
24. The aggregated checkpoint is stored again in IPFS.
25. The blockchain records the new aggregated reference with the participant list.
26. The process continues asynchronously with no global barrier.

## 26. Researcher Access Model

The researcher view is implemented in [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py) as `ResearcherView`.

The researcher can see:

- how many active consented nodes exist
- the average model loss across active nodes
- that the visible object is the global model view

The researcher cannot see:

- raw local records
- patient-level feature values
- decrypted datasets
- private per-observation data

This preserves the requirement that researchers access only global information.

## 27. What the Logs Mean

The log file [logs/simulation_clean.log](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\logs\simulation_clean.log) contains the runtime evidence.

Important log patterns:

- `gossip-update sent ...`
  A node trained locally and sent its protobuf update to random peers.
- `replicated-checkpoint ...`
  A node found the checkpoint through the DHT/IPFS-style system and cached it.
- `krum-aggregate ...`
  A node aggregated accepted models using Multi-Krum.
- `validator-reject ...`
  The BFT-style validator quorum rejected a suspicious update.
- `byzantine-gradient-injection activated`
  A malicious node intentionally injected bad model weights.
- `node-failure simulated ...`
  A dropout node went offline.
- `peer-timeout excluded ...`
  A node detected another peer as failed through heartbeat timeout.
- `consent-revocation-issued ...`
  The blockchain revoked a patient’s consent.
- `consent-revoked peer=... excluded from training`
  Nodes dynamically removed the revoked participant.
- `global-model-view ... avg_loss=...`
  Researcher-facing convergence metrics were emitted without exposing raw data.

## 28. Why This Counts as Fully Decentralized

The design avoids a central FL coordinator because:

- no central server collects all updates
- each node talks only to peers
- aggregation happens locally on receiving nodes
- updates spread through gossip
- failure detection is peer-driven
- storage is content-addressed and distributed
- consent is maintained independently of the training nodes

There are validator nodes, but they are not a central parameter server. They only vote on candidate updates.

## 29. Important Simplifications That Still Respect the Required Architecture

This is still a prototype, so some components are simulated rather than backed by external infrastructure:

- AES is simulated with a symmetric wrapper instead of a real cryptography library
- Noise is simulated with a lightweight shared-secret transport wrapper
- blockchain is a mock chain class instead of Hardhat or Ganache
- IPFS and DHT are in-memory simulations
- validator consensus is simplified Tendermint-style voting

Even with those simplifications, the required architectural behaviors are preserved:

- decentralized gossip communication
- local-only datasets
- differential privacy
- consent event enforcement
- vector clocks and asynchronous FL
- Byzantine-resilient aggregation
- distributed checkpoint addressing and lookup

## 30. File-by-File Responsibility Summary

- [clinical_trial/config.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\config.py)
  Central place for simulation parameters.
- [clinical_trial/logging_utils.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\logging_utils.py)
  Logging setup.
- [clinical_trial/data.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\data.py)
  Synthetic local FHIR-like data generation and tensor loading.
- [clinical_trial/crypto.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\crypto.py)
  Local storage encryption and transport encryption simulation.
- [clinical_trial/modeling.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\modeling.py)
  Neural model, state conversion helpers, and DP local training.
- [clinical_trial/messages.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\messages.py)
  Protocol Buffers schema creation and binary serialization.
- [clinical_trial/vector_clock.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\vector_clock.py)
  Vector clock logic for causal consistency metadata.
- [clinical_trial/network.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\network.py)
  Async peer transport and random gossip sampling.
- [clinical_trial/aggregation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\aggregation.py)
  Krum and Multi-Krum aggregation.
- [clinical_trial/blockchain.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\blockchain.py)
  Consent state machine, events, and ledger recording.
- [clinical_trial/storage.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\storage.py)
  IPFS-like object storage and DHT-like provider lookup.
- [clinical_trial/validators.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\validators.py)
  Validator voting and quorum decisions.
- [clinical_trial/node.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\node.py)
  The main distributed systems behavior for each patient node.
- [clinical_trial/simulation.py](C:\Users\Rushabh\Downloads\Semester 10\DC\DC Code\clinical_trial\simulation.py)
  The orchestration entrypoint that launches the whole simulation.

## 31. Final Mental Model

The easiest way to think about the project is:

- every patient is a small autonomous training system
- every patient owns its own data and model state
- patients learn locally and share only noisy model information
- peers exchange information through gossip
- validators help reject suspicious updates
- Krum helps aggregate robustly without trusting everyone
- blockchain events control who is still legally allowed to participate
- IPFS/DHT-style logic keeps checkpoints distributed
- researchers watch the population-level model, not patient data

That combination is what makes the system decentralized, privacy-aware, fault-tolerant, and aligned with the architecture you requested.
