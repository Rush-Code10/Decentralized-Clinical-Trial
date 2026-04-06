# Output Explanation

This file explains the runtime output produced by the decentralized clinical trial simulation.

The main output comes from running:

```powershell
python -m clinical_trial.simulation
```

or by reading the saved log:

- [logs/simulation_clean.log](C:\Users\Rushabh\Downloads\Semester 10\DC\Decentralized Clinical Trial\logs\simulation_clean.log)

## 1. Log Format

A typical line looks like this:

```text
17:59:48 | INFO | node.patient-06 | gossip-update sent peer=patient-04 epoch=24 checkpoint=94893b5bdd loss=0.6012
```

The parts mean:

- `17:59:48`: timestamp
- `INFO`: log level
- `node.patient-06`: component name
- `gossip-update sent ...`: event details

## 2. Components That Produce Output

- `simulation`
  Overall setup and final summary.
- `node.patient-XX`
  Patient node actions.
- `validator.validator-XX`
  Validator votes on candidate model updates.
- `researcher`
  Global-model-only monitoring output.

## 3. Startup Output

At startup, you see lines such as:

```text
simulation | byzantine_nodes=['patient-03', 'patient-11']
simulation | dropout_nodes=['patient-07', 'patient-13']
```

These lines tell you:

- which nodes will behave maliciously
- which nodes will fail later

Everything else in the output is influenced by these assignments.

## 4. Gossip Update Lines

Example:

```text
node.patient-06 | gossip-update sent peer=patient-04 epoch=24 checkpoint=94893b5bdd loss=0.6012
```

This means:

1. `patient-06` trained locally on its private dataset
2. it produced a new model at local epoch `24`
3. it stored that model checkpoint with hash prefix `94893b5bdd`
4. the local training loss for that step was `0.6012`
5. it gossiped the update to `patient-04`

These lines prove the system is doing decentralized peer-to-peer update propagation.

## 5. Byzantine Attack Lines

Example:

```text
node.patient-03 | byzantine-gradient-injection activated
```

This means:

1. the node was designated malicious
2. after local training, it intentionally corrupted its model update

This line shows the attack attempt, not whether it succeeded.

## 6. Validator Vote Lines

Accepted example:

```text
validator.validator-00 | vote update=262ce4b1dc approved=True reason=accepted
```

Rejected example:

```text
validator.validator-00 | vote update=28588c8196 approved=False reason=rejected-large-delta:47.098
```

These lines mean:

- validators inspect incoming updates
- normal updates are approved
- suspiciously large updates are rejected

When many validators reject the same update, that is a strong signal of Byzantine defense working.

## 7. Validator Reject Lines

Example:

```text
node.patient-05 | validator-reject sender=patient-03 votes=[('validator-00', False), ...]
```

This means:

1. `patient-05` received an update from `patient-03`
2. it asked the validator set to inspect it
3. the validators rejected it
4. the node discarded the update instead of using it

## 8. Replication Lines

Example:

```text
node.patient-04 | replicated-checkpoint hash=94893b5bdd providers=['patient-06']
```

This means:

1. the node learned about a checkpoint hash from gossip
2. it found providers through the DHT
3. it fetched the checkpoint from the simulated IPFS layer
4. it stored the checkpoint in its local cache

These lines show passive distributed replication is happening.

## 9. Krum Aggregation Lines

Example:

```text
node.patient-04 | krum-aggregate winner=patient-10 survivors=['patient-10', 'patient-12', 'patient-02', 'patient-09', 'patient-08', 'patient-01', 'patient-04'] local_epoch=24
```

This means:

1. the node collected candidate models
2. it computed Krum-style distance scores
3. `winner=patient-10` was the best-scoring candidate
4. `survivors=[...]` are the accepted candidates used in the final average
5. the aggregation happened at local epoch `24`

This is one of the most important outputs because it shows robust decentralized aggregation instead of simple FedAvg.

## 10. Researcher Lines

Example:

```text
researcher | global-model-view active_nodes=14 avg_loss=0.6814 visible_data=global-model-only
```

This means:

1. the researcher sees how many nodes are actively participating
2. the researcher sees the current average loss
3. the researcher does not see any raw patient data

This line demonstrates the privacy boundary on the observer side.

## 11. Failure Lines

Example:

```text
node.patient-07 | node-failure simulated; node going offline
```

This means the node reached its scheduled dropout time and stopped normal participation.

## 12. Failure Detector Lines

Example:

```text
node.patient-01 | peer-timeout excluded peer=patient-07
```

This means:

1. `patient-01` stopped receiving heartbeats from `patient-07`
2. the timeout window expired
3. `patient-07` was marked failed and excluded

These lines show decentralized failure detection is active.

## 13. Consent Revocation Lines

Issue example:

```text
simulation | consent-revocation-issued target=patient-13
```

Reaction example:

```text
node.patient-05 | consent-revoked peer=patient-13 excluded from training
```

This means:

1. the blockchain layer revoked a patient’s participation rights
2. peers received the revocation event
3. peers stopped using that participant’s updates

This proves consent is enforced dynamically during training.

## 14. Final Global Summary

Example:

```text
simulation | ledger_entries=1104 ipfs_objects=1075 dht_keys=1075
```

This line summarizes total distributed activity:

- `ledger_entries`
  Number of blockchain records written
- `ipfs_objects`
  Number of stored checkpoints
- `dht_keys`
  Number of tracked content references

## 15. Per-Node Summary

Example:

```text
simulation | node-summary node=patient-10 consent=True failed=False loss=0.5929 checkpoint=db0e1dd1a2 failed_peers=['patient-07'] revoked=['patient-13']
```

This means:

- `node=patient-10`
  Which node is being described
- `consent=True`
  The node still has permission to participate
- `failed=False`
  The node itself did not fail
- `loss=0.5929`
  Its most recent training loss
- `checkpoint=db0e1dd1a2`
  Its latest model checkpoint hash prefix
- `failed_peers=['patient-07']`
  Which peers it marked offline
- `revoked=['patient-13']`
  Which peers it excluded because of consent revocation

## 16. How To Judge the Output

The output is behaving correctly if you see:

- many `gossip-update sent` lines
- repeated `krum-aggregate` lines
- some `validator-reject` lines for malicious nodes
- `replicated-checkpoint` lines
- `peer-timeout excluded` lines
- `consent-revoked` lines
- final `node-summary` lines

That combination means:

1. local training happened
2. gossip propagation happened
3. robust aggregation happened
4. Byzantine defense worked
5. failures were tolerated
6. consent enforcement worked
7. the system still converged without central coordination

## 17. Reading the Current Saved Log

From [logs/simulation_clean.log](C:\Users\Rushabh\Downloads\Semester 10\DC\Decentralized Clinical Trial\logs\simulation_clean.log), the output shows:

1. patient nodes repeatedly trained and gossiped updates
2. malicious nodes attempted bad updates
3. validators rejected multiple anomalous updates
4. nodes replicated checkpoints from the distributed storage layer
5. Multi-Krum aggregation continued across many nodes
6. dropout nodes were detected through timeouts
7. a consent revocation removed a participant from future training
8. healthy nodes continued operating after failures and revocation

## 18. Short Mental Model

The output tells a simple story:

1. nodes learn privately
2. nodes gossip model knowledge
3. validators filter suspicious updates
4. Krum keeps robust updates
5. checkpoints spread through distributed storage
6. failed or revoked nodes get excluded
7. the remaining nodes keep learning

That is exactly what the runtime output is showing.
