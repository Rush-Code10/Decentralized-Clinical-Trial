from __future__ import annotations

import ast
import re
from collections import Counter, defaultdict
from pathlib import Path

LINE_RE = re.compile(r"^(?P<ts>\d{2}:\d{2}:\d{2}) \| (?P<level>\w+) \| (?P<component>[^|]+) \| (?P<message>.*)$")
LOSS_RE = re.compile(r"avg_loss=(?P<loss>\d+\.\d+)")
GOSSIP_RE = re.compile(r"peer=(?P<peer>[^ ]+) epoch=(?P<epoch>\d+) checkpoint=(?P<checkpoint>[a-f0-9]+) loss=(?P<loss>\d+\.\d+)")
VOTE_RE = re.compile(r"update=(?P<update>[a-f0-9]+) approved=(?P<approved>True|False) reason=(?P<reason>.*)$")
NODE_SUMMARY_RE = re.compile(
    r"node-summary node=(?P<node>[^ ]+) consent=(?P<consent>True|False) failed=(?P<failed>True|False) "
    r"loss=(?P<loss>[^ ]+) checkpoint=(?P<checkpoint>[^ ]*) failed_peers=(?P<failed_peers>\[[^\]]*\]) revoked=(?P<revoked>\[[^\]]*\])"
)
GLOBAL_SUMMARY_RE = re.compile(r"ledger_entries=(?P<ledger>\d+) ipfs_objects=(?P<ipfs>\d+) dht_keys=(?P<dht>\d+)")
LIST_RE = re.compile(r"=(\[[^\]]*\])")


def _safe_list(raw: str) -> list[str]:
    try:
        value = ast.literal_eval(raw)
        return list(value) if isinstance(value, list) else []
    except Exception:
        return []


def parse_simulation_log(log_path: Path) -> dict:
    state = {
        "available": log_path.exists(),
        "log_path": str(log_path),
        "last_updated": None,
        "event_counts": Counter(),
        "loss_series": [],
        "recent_events": [],
        "gossip_edges": Counter(),
        "node_summaries": {},
        "validator_votes": Counter(),
        "krum_winners": Counter(),
        "byzantine_nodes": [],
        "dropout_nodes": [],
        "global_summary": {"ledger_entries": 0, "ipfs_objects": 0, "dht_keys": 0},
    }
    if not log_path.exists():
        return state

    state["last_updated"] = log_path.stat().st_mtime
    with log_path.open("r", encoding="utf-8", errors="replace") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            match = LINE_RE.match(line)
            if not match:
                continue
            item = match.groupdict()
            component = item["component"].strip()
            message = item["message"]
            state["recent_events"].append(
                {
                    "timestamp": item["ts"],
                    "level": item["level"],
                    "component": component,
                    "message": message,
                }
            )
            if len(state["recent_events"]) > 120:
                state["recent_events"] = state["recent_events"][-120:]

            if component == "simulation" and message.startswith("byzantine_nodes="):
                lists = LIST_RE.findall(message)
                if lists:
                    state["byzantine_nodes"] = _safe_list(lists[0])
            elif component == "simulation" and message.startswith("dropout_nodes="):
                lists = LIST_RE.findall(message)
                if lists:
                    state["dropout_nodes"] = _safe_list(lists[0])
            elif component == "simulation":
                summary_match = GLOBAL_SUMMARY_RE.search(message)
                if summary_match:
                    state["global_summary"] = {
                        "ledger_entries": int(summary_match.group("ledger")),
                        "ipfs_objects": int(summary_match.group("ipfs")),
                        "dht_keys": int(summary_match.group("dht")),
                    }
                    state["event_counts"]["global_summary"] += 1
                node_match = NODE_SUMMARY_RE.search(message)
                if node_match:
                    groups = node_match.groupdict()
                    state["node_summaries"][groups["node"]] = {
                        "node": groups["node"],
                        "consent": groups["consent"] == "True",
                        "failed": groups["failed"] == "True",
                        "loss": None if groups["loss"] == "None" else float(groups["loss"]),
                        "checkpoint": groups["checkpoint"],
                        "failed_peers": _safe_list(groups["failed_peers"]),
                        "revoked": _safe_list(groups["revoked"]),
                    }
                    state["event_counts"]["node_summary"] += 1

            if "gossip-update sent" in message:
                state["event_counts"]["gossip"] += 1
                gossip_match = GOSSIP_RE.search(message)
                if gossip_match:
                    peer = gossip_match.group("peer")
                    state["gossip_edges"][(component, peer)] += 1
            elif "byzantine-gradient-injection" in message:
                state["event_counts"]["byzantine_attack"] += 1
            elif "validator-reject" in message:
                state["event_counts"]["validator_reject"] += 1
            elif "replicated-checkpoint" in message:
                state["event_counts"]["replication"] += 1
            elif "krum-aggregate" in message:
                state["event_counts"]["krum"] += 1
                winner_text = message.split("winner=", 1)[1].split(" ", 1)[0]
                state["krum_winners"][winner_text] += 1
            elif "node-failure simulated" in message:
                state["event_counts"]["node_failure"] += 1
            elif "peer-timeout excluded" in message:
                state["event_counts"]["peer_timeout"] += 1
            elif "consent-revocation-issued" in message:
                state["event_counts"]["consent_revocation"] += 1
            elif "consent-revoked peer=" in message or "local-consent-revoked" in message:
                state["event_counts"]["consent_enforced"] += 1
            elif component == "researcher" and "avg_loss=" in message:
                state["event_counts"]["researcher_view"] += 1
                loss_match = LOSS_RE.search(message)
                if loss_match:
                    state["loss_series"].append(
                        {
                            "timestamp": item["ts"],
                            "avg_loss": float(loss_match.group("loss")),
                        }
                    )
            elif component.startswith("validator.") and "vote update=" in message:
                vote_match = VOTE_RE.search(message)
                if vote_match:
                    bucket = "approved" if vote_match.group("approved") == "True" else "rejected"
                    state["validator_votes"][bucket] += 1

    event_counts = dict(state["event_counts"])
    validator_votes = dict(state["validator_votes"])
    krum_winners = [
        {"node": node, "count": count}
        for node, count in state["krum_winners"].most_common(8)
    ]
    gossip_edges = [
        {"source": source, "target": target, "count": count}
        for (source, target), count in state["gossip_edges"].most_common(24)
    ]
    node_summaries = sorted(state["node_summaries"].values(), key=lambda item: item["node"])

    metrics = {
        "total_nodes": len(node_summaries),
        "active_nodes": sum(1 for node in node_summaries if node["consent"] and not node["failed"]),
        "failed_nodes": sum(1 for node in node_summaries if node["failed"]),
        "revoked_nodes": sum(1 for node in node_summaries if not node["consent"]),
        "avg_final_loss": round(
            sum(node["loss"] for node in node_summaries if node["loss"] is not None) /
            max(1, sum(1 for node in node_summaries if node["loss"] is not None)),
            4,
        ) if node_summaries else None,
    }

    return {
        "available": True,
        "log_path": str(log_path),
        "last_updated": state["last_updated"],
        "event_counts": event_counts,
        "loss_series": state["loss_series"],
        "recent_events": state["recent_events"],
        "gossip_edges": gossip_edges,
        "node_summaries": node_summaries,
        "validator_votes": validator_votes,
        "krum_winners": krum_winners,
        "byzantine_nodes": state["byzantine_nodes"],
        "dropout_nodes": state["dropout_nodes"],
        "global_summary": state["global_summary"],
        "metrics": metrics,
    }
