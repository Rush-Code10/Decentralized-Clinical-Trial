from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from clinical_trial.log_parser import parse_simulation_log

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
DEFAULT_LOG = LOGS_DIR / "simulation_clean.log"
UI_LOG = LOGS_DIR / "simulation_ui.log"


@dataclass
class RunState:
    process: subprocess.Popen[str] | None = None
    log_path: Path = DEFAULT_LOG

    def start(self) -> str:
        if self.process is not None and self.process.poll() is None:
            return f"Simulation already running. Streaming to {self.log_path.name}."
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self.log_path = UI_LOG
        handle = self.log_path.open("w", encoding="utf-8")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "clinical_trial.simulation"],
            cwd=PROJECT_ROOT,
            stdout=handle,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return f"Started a new simulation. Live log: {self.log_path.name}"

    def status(self) -> str:
        if self.process is None:
            return "No simulation started from the UI in this session."
        if self.process.poll() is None:
            return f"Simulation running. Writing to {self.log_path.name}."
        return f"Latest UI-launched simulation finished. Reading {self.log_path.name}."


@st.cache_resource

def get_run_state() -> RunState:
    return RunState()


def status_bucket(node: dict, byzantine_nodes: set[str], dropout_nodes: set[str]) -> tuple[str, str, int]:
    if not node.get("consent", True):
        return "Revoked", "#b53d35", 28
    if node.get("failed", False):
        return "Failed", "#b66a1e", 26
    if node["node"] in byzantine_nodes:
        return "Byzantine", "#8f3ea8", 24
    if node["node"] in dropout_nodes:
        return "Dropout", "#d49c1f", 23
    return "Active", "#1f6f78", 22


def build_network_figure(data: dict) -> go.Figure:
    graph = nx.DiGraph()
    byzantine_nodes = set(data.get("byzantine_nodes", []))
    dropout_nodes = set(data.get("dropout_nodes", []))
    nodes = data.get("node_summaries", [])
    edges = data.get("gossip_edges", [])

    for node in nodes:
        status, color, size = status_bucket(node, byzantine_nodes, dropout_nodes)
        degree = sum(1 for edge in edges if edge["target"] == node["node"] or edge["source"].endswith(node["node"]))
        graph.add_node(
            node["node"],
            status=status,
            color=color,
            size=size + min(degree, 12),
            loss=node.get("loss"),
            failed_peers=node.get("failed_peers", []),
            revoked=node.get("revoked", []),
            checkpoint=node.get("checkpoint", "-"),
        )

    for edge in edges:
        source = edge["source"].replace("node.", "")
        target = edge["target"]
        if source in graph.nodes and target in graph.nodes:
            graph.add_edge(source, target, weight=edge["count"])

    if not graph.nodes:
        fig = go.Figure()
        fig.add_annotation(text="No node summary data available yet.", x=0.5, y=0.5, showarrow=False)
        fig.update_layout(height=620)
        return fig

    positions = nx.spring_layout(graph, seed=21, k=1.15)
    edge_x = []
    edge_y = []
    edge_widths = []
    for source, target, attrs in graph.edges(data=True):
        x0, y0 = positions[source]
        x1, y1 = positions[target]
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]
        edge_widths.append(attrs.get("weight", 1))

    edge_trace = go.Scatter(
        x=edge_x,
        y=edge_y,
        mode="lines",
        line=dict(width=1.2, color="rgba(24,32,40,0.18)"),
        hoverinfo="none",
    )

    node_x = []
    node_y = []
    node_text = []
    node_color = []
    node_size = []
    for node_id, attrs in graph.nodes(data=True):
        x, y = positions[node_id]
        node_x.append(x)
        node_y.append(y)
        node_color.append(attrs["color"])
        node_size.append(attrs["size"])
        node_text.append(
            "<br>".join(
                [
                    f"<b>{node_id}</b>",
                    f"Status: {attrs['status']}",
                    f"Latest loss: {attrs['loss']}",
                    f"Checkpoint: {attrs['checkpoint']}",
                    f"Failed peers: {', '.join(attrs['failed_peers']) or '-'}",
                    f"Revoked peers: {', '.join(attrs['revoked']) or '-'}",
                ]
            )
        )

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        text=list(graph.nodes),
        textposition="top center",
        hoverinfo="text",
        hovertext=node_text,
        marker=dict(
            color=node_color,
            size=node_size,
            line=dict(color="white", width=2),
            opacity=0.94,
        ),
    )

    fig = go.Figure(data=[edge_trace, node_trace])
    fig.update_layout(
        height=620,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
    )
    return fig


def build_event_bar(data: dict) -> go.Figure:
    counts = data.get("event_counts", {})
    labels = ["Gossip", "Krum", "Reject", "Replication", "Failure", "Consent"]
    values = [
        counts.get("gossip", 0),
        counts.get("krum", 0),
        counts.get("validator_reject", 0),
        counts.get("replication", 0),
        counts.get("peer_timeout", 0),
        counts.get("consent_enforced", 0),
    ]
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            marker=dict(color=["#c45b35", "#1f6f78", "#b53d35", "#dfb44a", "#59616b", "#2f7d4b"]),
            text=values,
            textposition="outside",
        )
    )
    fig.update_layout(height=330, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def build_loss_line(data: dict) -> go.Figure:
    series = data.get("loss_series", [])
    if not series:
        fig = go.Figure()
        fig.add_annotation(text="No researcher-view loss samples available yet.", x=0.5, y=0.5, showarrow=False)
        fig.update_layout(height=330)
        return fig
    frame = pd.DataFrame(series)
    fig = go.Figure(
        go.Scatter(
            x=frame["timestamp"],
            y=frame["avg_loss"],
            mode="lines+markers",
            line=dict(color="#1f6f78", width=3),
            marker=dict(size=8, color="#c45b35"),
            fill="tozeroy",
            fillcolor="rgba(31,111,120,0.09)",
        )
    )
    fig.update_layout(height=330, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", xaxis_title="Timestamp", yaxis_title="Avg Loss")
    return fig


def metric_card(label: str, value: str, accent: str) -> str:
    return f"""
    <div style='padding:18px 18px 16px; border-radius:22px; background:linear-gradient(180deg, rgba(255,255,255,.95), rgba(255,249,241,.96)); border:1px solid rgba(24,32,40,.08); box-shadow:0 18px 44px rgba(24,32,40,.08);'>
      <div style='font-size:.82rem; color:#586270; margin-bottom:8px;'>{label}</div>
      <div style='font-size:2rem; font-weight:800; color:{accent}; line-height:1;'>{value}</div>
    </div>
    """


def render_header(data: dict, selected_log: Path, runner: RunState) -> None:
    st.markdown(
        """
        <style>
        .stApp { background: radial-gradient(circle at top left, rgba(196,91,53,.12), transparent 22%), radial-gradient(circle at top right, rgba(31,111,120,.12), transparent 18%), linear-gradient(180deg, #fbf6ee 0%, #f4ecdf 100%); }
        .hero-box { padding: 1.7rem 1.8rem; border-radius: 28px; background: rgba(255,250,242,.9); border: 1px solid rgba(24,32,40,.08); box-shadow: 0 24px 58px rgba(24,32,40,.09); }
        .hero-title { font-family: Georgia, 'Times New Roman', serif; font-size: 3rem; line-height: 1.02; margin: 0 0 .5rem; color: #182028; }
        .hero-copy { color: #586270; font-size: 1rem; line-height: 1.7; margin: 0; }
        .pill { display:inline-block; margin-bottom: .9rem; padding: .35rem .8rem; border-radius: 999px; background: rgba(196,91,53,.12); color: #c45b35; font-size: .82rem; font-weight: 700; }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class='hero-box'>
          <div class='pill'>Interactive Node Graph + Distributed Log Explorer</div>
          <div class='hero-title'>Decentralized Clinical Trial Control Room</div>
          <p class='hero-copy'>Explore patient nodes, gossip edges, validator pressure, consent enforcement, checkpoint replication, and convergence from a single interactive web UI. The graph below is built directly from the simulation logs, so it reflects the actual decentralized behavior of the prototype rather than a hand-drawn diagram.</p>
          <p class='hero-copy' style='margin-top:.75rem;'><b>Current log:</b> {selected_log.name} &nbsp;|&nbsp; <b>Status:</b> {runner.status()} &nbsp;|&nbsp; <b>Nodes observed:</b> {data.get('metrics', {}).get('total_nodes', 0)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="Clinical Trial UI", page_icon="network", layout="wide")
    runner = get_run_state()

    available_logs = sorted(LOGS_DIR.glob("*.log"))
    default_index = 0
    if DEFAULT_LOG in available_logs:
        default_index = available_logs.index(DEFAULT_LOG)

    st.sidebar.title("Control Panel")
    st.sidebar.caption("Run simulations and explore how the decentralized workflow behaves over time.")
    if st.sidebar.button("Run Fresh Simulation", use_container_width=True):
        st.sidebar.success(runner.start())
    st.sidebar.info(runner.status())
    auto_refresh = st.sidebar.toggle("Auto refresh", value=True)
    selected_log = st.sidebar.selectbox(
        "Choose log file",
        options=available_logs if available_logs else [DEFAULT_LOG],
        index=default_index if available_logs else 0,
        format_func=lambda path: path.name,
    )
    st.sidebar.caption("Tip: use the UI-run log to watch a new execution, or compare with the baseline simulation log.")

    data = parse_simulation_log(selected_log)
    render_header(data, selected_log, runner)

    metrics = data.get("metrics", {})
    summary = data.get("global_summary", {})
    metric_cols = st.columns(5)
    cards = [
        ("Active Nodes", str(metrics.get("active_nodes", 0)), "#1f6f78"),
        ("Failed Nodes", str(metrics.get("failed_nodes", 0)), "#b66a1e"),
        ("Revoked Nodes", str(metrics.get("revoked_nodes", 0)), "#b53d35"),
        ("Avg Final Loss", str(metrics.get("avg_final_loss", "n/a")), "#c45b35"),
        ("Ledger Entries", str(summary.get("ledger_entries", 0)), "#2f7d4b"),
    ]
    for col, card in zip(metric_cols, cards):
        with col:
            st.markdown(metric_card(*card), unsafe_allow_html=True)

    graph_col, side_col = st.columns([1.55, 1.0], gap="large")
    with graph_col:
        st.subheader("Interactive Node Topology")
        st.caption("Hover over any node to inspect its loss, checkpoint, failed peers, revoked peers, and current role in the simulation.")
        st.plotly_chart(build_network_figure(data), use_container_width=True)

    with side_col:
        st.subheader("Role Map")
        st.markdown(
            f"""
            - Active nodes: `{metrics.get('active_nodes', 0)}`
            - Byzantine nodes: `{', '.join(data.get('byzantine_nodes', [])) or '-'}`
            - Dropout nodes: `{', '.join(data.get('dropout_nodes', [])) or '-'}`
            - Revoked nodes: `{', '.join(node['node'] for node in data.get('node_summaries', []) if not node.get('consent', True)) or '-'}`
            """
        )
        st.subheader("Why this graph matters")
        st.markdown(
            """
            - Node color shows whether a participant stayed active, failed, became revoked, or acted Byzantine.
            - Edge density reflects the strongest gossip pathways observed in the log.
            - Node hover data exposes how consent and failures changed each participant's local world view.
            - This makes the decentralized behavior visible instead of buried inside raw log text.
            """
        )

    chart_col1, chart_col2 = st.columns(2, gap="large")
    with chart_col1:
        st.subheader("Researcher-Visible Convergence")
        st.caption("Average loss seen from the privacy-preserving researcher view.")
        st.plotly_chart(build_loss_line(data), use_container_width=True)
    with chart_col2:
        st.subheader("Distributed Event Volume")
        st.caption("How often the major distributed behaviors occurred during the run.")
        st.plotly_chart(build_event_bar(data), use_container_width=True)

    detail_col1, detail_col2 = st.columns([1.2, 1.0], gap="large")
    with detail_col1:
        st.subheader("Node Health Table")
        node_frame = pd.DataFrame(data.get("node_summaries", []))
        if not node_frame.empty:
            node_frame["status"] = node_frame.apply(
                lambda row: "Revoked" if not row["consent"] else ("Failed" if row["failed"] else "Active"), axis=1
            )
            node_frame["failed_peers"] = node_frame["failed_peers"].apply(lambda items: ", ".join(items) if items else "-")
            node_frame["revoked"] = node_frame["revoked"].apply(lambda items: ", ".join(items) if items else "-")
            st.dataframe(
                node_frame[["node", "status", "loss", "checkpoint", "failed_peers", "revoked"]],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No node summary records found in the selected log yet.")

        st.subheader("Recent Distributed Events")
        events = pd.DataFrame(data.get("recent_events", [])[-40:])
        if not events.empty:
            st.dataframe(events.iloc[::-1], use_container_width=True, hide_index=True)
        else:
            st.info("No events captured yet.")

    with detail_col2:
        st.subheader("Top Gossip Links")
        edge_frame = pd.DataFrame(data.get("gossip_edges", []))
        if not edge_frame.empty:
            edge_frame["source"] = edge_frame["source"].str.replace("node.", "", regex=False)
            edge_frame["edge"] = edge_frame["source"] + " -> " + edge_frame["target"]
            st.dataframe(edge_frame[["edge", "count"]].head(12), use_container_width=True, hide_index=True)
        else:
            st.info("No gossip edges available yet.")

        st.subheader("Validator Pressure")
        vote_frame = pd.DataFrame(
            [
                {"vote_type": "Approved", "count": data.get("validator_votes", {}).get("approved", 0)},
                {"vote_type": "Rejected", "count": data.get("validator_votes", {}).get("rejected", 0)},
            ]
        )
        st.dataframe(vote_frame, use_container_width=True, hide_index=True)

        st.subheader("Frequent Krum Winners")
        winners = pd.DataFrame(data.get("krum_winners", []))
        if not winners.empty:
            st.dataframe(winners, use_container_width=True, hide_index=True)
        else:
            st.info("No Krum winner records yet.")

    st.markdown("---")
    st.caption(
        "Launch this interface with `streamlit run clinical_trial/ui.py`. Use the sidebar to run a new simulation or inspect any saved log in the project."
    )

    if auto_refresh:
        st.caption("Auto refresh is enabled. The page will rerun every 4 seconds while you inspect live logs.")
        import time
        time.sleep(4)
        st.rerun()


if __name__ == "__main__":
    main()
