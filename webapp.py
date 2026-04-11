from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path

import networkx as nx
from flask import Flask, jsonify, render_template_string, request

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from clinical_trial.log_parser import parse_simulation_log  # noqa: E402

LOGS_DIR = PROJECT_ROOT / "logs"
DEFAULT_LOG = LOGS_DIR / "simulation_clean.log"
UI_LOG = LOGS_DIR / "simulation_ui.log"

HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Decentralized Clinical Trial Control Room</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <script src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
  <style>
    :root {
      --bg: #f5efe5;
      --surface: rgba(255, 250, 242, 0.9);
      --surface-solid: #fffaf2;
      --ink: #182028;
      --muted: #5d6670;
      --line: rgba(24, 32, 40, 0.1);
      --accent: #c45b35;
      --accent2: #1f6f78;
      --accent3: #dfb44a;
      --good: #2f7d4b;
      --warn: #b66a1e;
      --bad: #b53d35;
      --byz: #8c4bcb;
      --shadow: 0 20px 60px rgba(24, 32, 40, 0.08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(196,91,53,.18), transparent 22%),
        radial-gradient(circle at top right, rgba(31,111,120,.16), transparent 18%),
        linear-gradient(180deg, #fbf7ef 0%, var(--bg) 100%);
    }
    .page {
      max-width: 1440px;
      margin: 0 auto;
      padding: 24px;
    }
    .hero {
      display: grid;
      grid-template-columns: 1.4fr 1fr;
      gap: 18px;
      margin-bottom: 20px;
    }
    .panel {
      background: var(--surface);
      backdrop-filter: blur(10px);
      border: 1px solid rgba(24,32,40,.08);
      box-shadow: var(--shadow);
      border-radius: 28px;
      padding: 22px;
    }
    .hero h1 {
      margin: 0 0 10px;
      font-family: Georgia, "Times New Roman", serif;
      font-size: clamp(2.2rem, 3vw, 3.6rem);
      line-height: 1.02;
    }
    .hero p, .sub {
      color: var(--muted);
      line-height: 1.65;
      margin: 0;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      border-radius: 999px;
      background: rgba(196,91,53,.12);
      color: var(--accent);
      padding: 8px 14px;
      font-size: .82rem;
      font-weight: 700;
      margin-bottom: 12px;
    }
    .controls {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 18px;
    }
    button, select {
      border-radius: 999px;
      border: 1px solid var(--line);
      padding: 11px 16px;
      font-size: .95rem;
      font-weight: 700;
      background: white;
      color: var(--ink);
    }
    button.primary {
      background: var(--accent);
      color: white;
      border-color: transparent;
      cursor: pointer;
    }
    button.secondary { cursor: pointer; }
    button:disabled { opacity: .6; cursor: not-allowed; }
    .status-line {
      margin-top: 14px;
      color: var(--muted);
      font-size: .95rem;
    }
    .flow {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 10px;
      margin-top: 12px;
    }
    .flow-card {
      background: white;
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px;
      min-height: 106px;
    }
    .flow-card strong { display: block; margin-bottom: 6px; }
    .metrics {
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 12px;
      margin: 18px 0;
    }
    .metric {
      background: white;
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 18px;
      box-shadow: 0 10px 28px rgba(24,32,40,.05);
    }
    .metric-label { color: var(--muted); font-size: .82rem; margin-bottom: 6px; }
    .metric-value { font-size: 2rem; font-weight: 800; }
    .grid {
      display: grid;
      grid-template-columns: 1.35fr .95fr;
      gap: 18px;
    }
    .stack { display: grid; gap: 18px; }
    .panel h2 { margin: 0 0 6px; font-size: 1.12rem; }
    #network {
      width: 100%;
      height: 640px;
      border-radius: 20px;
      border: 1px solid var(--line);
      background: linear-gradient(180deg, rgba(255,255,255,.75), rgba(255,255,255,.96));
    }
    .chart {
      width: 100%;
      height: 330px;
    }
    .table-wrap {
      overflow: auto;
      border: 1px solid var(--line);
      border-radius: 18px;
      background: white;
    }
    table {
      width: 100%;
      border-collapse: collapse;
    }
    th, td {
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      font-size: .92rem;
      vertical-align: top;
    }
    th { color: var(--muted); font-size: .82rem; }
    .feed {
      display: grid;
      gap: 10px;
      max-height: 460px;
      overflow: auto;
    }
    .feed-item {
      background: white;
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 12px 14px;
    }
    .feed-meta {
      color: var(--muted);
      font-size: .8rem;
      margin-bottom: 6px;
    }
    .legend {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 14px;
    }
    .legend-item {
      background: white;
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 7px 12px;
      font-size: .82rem;
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }
    .swatch {
      width: 10px;
      height: 10px;
      border-radius: 999px;
      display: inline-block;
    }
    .interpretation { margin-top: 16px; display: grid; gap: 12px; }
    .interpretation-card { background: white; border: 1px solid var(--line); border-radius: 18px; padding: 16px; }
    .interpretation-card h3 { margin: 0 0 8px; font-size: .98rem; }
    .interpretation-card ul { margin: 0; padding-left: 18px; color: var(--muted); line-height: 1.65; }
    .muted { color: var(--muted); }
    @media (max-width: 1180px) {
      .hero, .grid, .metrics, .flow { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="page">
    <section class="hero">
      <div class="panel">
        <div class="pill">Interactive Network + Live Distributed Telemetry</div>
        <h1>Decentralized Clinical Trial Control Room</h1>
        <p>
          Explore the project as a living distributed system instead of static logs. Patient nodes, gossip edges, validator decisions,
          consent enforcement, checkpoint replication, and convergence are all plotted here from the real simulation output.
        </p>
        <div class="controls">
          <button class="primary" id="runBtn">Run Fresh Simulation</button>
          <button class="secondary" id="refreshBtn">Refresh</button>
          <select id="logPicker"></select>
        </div>
        <div class="status-line" id="statusLine">Loading dashboard state...</div>
      </div>
      <div class="panel">
        <h2>Architecture Flow</h2>
        <p class="sub">What the system is doing from edge devices to robust decentralized convergence.</p>
        <div class="flow">
          <div class="flow-card"><strong>1. Edge Data</strong><span class="muted">Local FHIR-like physiological records stay on each patient device.</span></div>
          <div class="flow-card"><strong>2. DP Training</strong><span class="muted">Each node trains locally and adds Gaussian noise for privacy.</span></div>
          <div class="flow-card"><strong>3. Gossip FL</strong><span class="muted">Updates move peer-to-peer over encrypted channels.</span></div>
          <div class="flow-card"><strong>4. Validation</strong><span class="muted">Validators reject malicious or extreme model changes.</span></div>
          <div class="flow-card"><strong>5. Krum + Storage</strong><span class="muted">Nodes aggregate robustly and replicate checkpoints through DHT/IPFS logic.</span></div>
        </div>
      </div>
    </section>

    <section class="metrics" id="metrics"></section>

    <section class="grid">
      <div class="stack">
        <div class="panel">
          <h2>Interactive Node Topology</h2>
          <p class="sub">Drag the graph, zoom in, and click nodes to inspect their local state. Edge thickness reflects stronger gossip activity.</p>
          <div id="network"></div>
          <div class="legend">
            <div class="legend-item"><span class="swatch" style="background:#1f6f78"></span>Active</div>
            <div class="legend-item"><span class="swatch" style="background:#b66a1e"></span>Failed</div>
            <div class="legend-item"><span class="swatch" style="background:#b53d35"></span>Revoked</div>
            <div class="legend-item"><span class="swatch" style="background:#8c4bcb"></span>Byzantine</div>
            <div class="legend-item"><span class="swatch" style="background:#dfb44a"></span>Dropout Candidate</div>
          </div>
          <div class="interpretation">
            <div class="interpretation-card">
              <h3>Graph Legend</h3>
              <ul>
                <li>Each circle is a patient node in the decentralized learning network.</li>
                <li>Each arrow shows gossip traffic from one node to another.</li>
                <li>Thicker arrows mean that gossip link was used more often.</li>
                <li>Hover a node to inspect its latest loss, checkpoint hash, failed peers, and revoked peers.</li>
              </ul>
            </div>
            <div class="interpretation-card">
              <h3>How To Read It</h3>
              <ul>
                <li>Teal nodes are healthy active participants still contributing to the global model.</li>
                <li>Orange nodes are failed or dropped-out participants that stopped contributing.</li>
                <li>Red nodes lost consent and were excluded from future training.</li>
                <li>Purple nodes are Byzantine participants that tried to inject malicious updates.</li>
                <li>A healthy run keeps most active nodes connected even after failures, attacks, and consent changes.</li>
              </ul>
            </div>
          </div>
        </div>
        <div class="panel">
          <h2>Recent Distributed Events</h2>
          <p class="sub">Latest gossip, validation, failures, consent updates, and aggregation decisions.</p>
          <div class="feed" id="eventFeed"></div>
        </div>
      </div>

      <div class="stack">
        <div class="panel">
          <h2>Researcher-Visible Convergence</h2>
          <p class="sub">Average model loss exposed through the privacy-preserving researcher view.</p>
          <div id="lossChart" class="chart"></div>
        </div>
        <div class="panel">
          <h2>Distributed Event Volume</h2>
          <p class="sub">How often the major system behaviors occurred in the selected log.</p>
          <div id="eventChart" class="chart"></div>
        </div>
        <div class="panel">
          <h2>Validator & Krum Summary</h2>
          <p class="sub">Decision pressure from validator votes and the most common Krum winners.</p>
          <div id="validatorSummary"></div>
          <div class="table-wrap" style="margin-top:14px;">
            <table>
              <thead><tr><th>Krum Winner</th><th>Count</th></tr></thead>
              <tbody id="krumRows"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section class="panel" style="margin-top:18px;">
      <h2>Node Health Table</h2>
      <p class="sub">Final node states after local training, failures, consent changes, and distributed aggregation.</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Node</th>
              <th>Status</th>
              <th>Loss</th>
              <th>Checkpoint</th>
              <th>Failed Peers</th>
              <th>Revoked Peers</th>
            </tr>
          </thead>
          <tbody id="nodeRows"></tbody>
        </table>
      </div>
    </section>
  </div>

<script>
let networkInstance = null;
let currentState = null;

const metricsEl = document.getElementById('metrics');
const eventFeedEl = document.getElementById('eventFeed');
const validatorSummaryEl = document.getElementById('validatorSummary');
const krumRowsEl = document.getElementById('krumRows');
const nodeRowsEl = document.getElementById('nodeRows');
const statusLineEl = document.getElementById('statusLine');
const runBtnEl = document.getElementById('runBtn');
const refreshBtnEl = document.getElementById('refreshBtn');
const logPickerEl = document.getElementById('logPicker');

function metricCard(label, value, color) {
  return `<div class="metric"><div class="metric-label">${label}</div><div class="metric-value" style="color:${color}">${value}</div></div>`;
}

function statusLabel(node, byzantineSet, dropoutSet) {
  if (!node.consent) return { label: 'Revoked', color: '#b53d35' };
  if (node.failed) return { label: 'Failed', color: '#b66a1e' };
  if (byzantineSet.has(node.node)) return { label: 'Byzantine', color: '#8c4bcb' };
  if (dropoutSet.has(node.node)) return { label: 'Dropout Candidate', color: '#dfb44a' };
  return { label: 'Active', color: '#1f6f78' };
}

function renderMetrics(state) {
  const metrics = state.metrics || {};
  const summary = state.global_summary || {};
  metricsEl.innerHTML = [
    metricCard('Active Nodes', metrics.active_nodes ?? 0, '#1f6f78'),
    metricCard('Failed Nodes', metrics.failed_nodes ?? 0, '#b66a1e'),
    metricCard('Revoked Nodes', metrics.revoked_nodes ?? 0, '#b53d35'),
    metricCard('Avg Final Loss', metrics.avg_final_loss ?? 'n/a', '#c45b35'),
    metricCard('Ledger Entries', summary.ledger_entries ?? 0, '#2f7d4b'),
    metricCard('IPFS Objects', summary.ipfs_objects ?? 0, '#1f6f78'),
    metricCard('DHT Keys', summary.dht_keys ?? 0, '#dfb44a'),
    metricCard('Byzantine Nodes', (state.byzantine_nodes || []).length, '#8c4bcb'),
    metricCard('Dropout Nodes', (state.dropout_nodes || []).length, '#b66a1e'),
    metricCard('Validator Approvals', (state.validator_votes || {}).approved || 0, '#2f7d4b'),
    metricCard('Validator Rejections', (state.validator_votes || {}).rejected || 0, '#b53d35'),
    metricCard('Researcher Samples', (state.event_counts || {}).researcher_view || 0, '#1f6f78')
  ].join('');
}

function renderNetwork(state) {
  const byzantineSet = new Set(state.byzantine_nodes || []);
  const dropoutSet = new Set(state.dropout_nodes || []);
  const nodes = (state.node_summaries || []).map(node => {
    const status = statusLabel(node, byzantineSet, dropoutSet);
    const influence = (node.failed_peers || []).length + (node.revoked || []).length;
    return {
      id: node.node,
      label: node.node,
      color: status.color,
      size: 24 + Math.min(influence, 8),
      font: { color: '#182028', size: 16, face: 'Segoe UI' },
      title: `
        <div style="padding:8px 10px; max-width:280px;">
          <strong>${node.node}</strong><br/>
          Status: ${status.label}<br/>
          Loss: ${node.loss ?? 'n/a'}<br/>
          Checkpoint: ${node.checkpoint || '-'}<br/>
          Failed peers: ${(node.failed_peers || []).join(', ') || '-'}<br/>
          Revoked peers: ${(node.revoked || []).join(', ') || '-'}
        </div>
      `
    };
  });
  const edges = (state.gossip_edges || []).map(edge => ({
    from: edge.source.replace('node.', ''),
    to: edge.target,
    width: Math.min(8, 1 + edge.count / 4),
    color: { color: 'rgba(24,32,40,.22)', highlight: '#c45b35' },
    arrows: 'to',
    smooth: { type: 'dynamic' },
    title: `Gossip count: ${edge.count}`
  }));

  const container = document.getElementById('network');
  const data = { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(edges) };
  const options = {
    physics: {
      stabilization: false,
      barnesHut: { gravitationalConstant: -5600, springLength: 170, springConstant: 0.04 }
    },
    interaction: { hover: true, tooltipDelay: 120, navigationButtons: true },
    nodes: { borderWidth: 2, shadow: true },
    edges: { shadow: false },
    layout: { improvedLayout: true }
  };
  if (networkInstance) {
    networkInstance.destroy();
  }
  networkInstance = new vis.Network(container, data, options);
}

function renderLossChart(state) {
  const series = state.loss_series || [];
  const trace = {
    x: series.map(item => item.timestamp),
    y: series.map(item => item.avg_loss),
    mode: 'lines+markers',
    fill: 'tozeroy',
    fillcolor: 'rgba(31,111,120,.1)',
    line: { color: '#1f6f78', width: 3 },
    marker: { color: '#c45b35', size: 8 },
    hovertemplate: 'Time %{x}<br>Avg loss %{y}<extra></extra>'
  };
  Plotly.newPlot('lossChart', [trace], {
    margin: { l: 40, r: 10, t: 8, b: 40 },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    xaxis: { title: 'Timestamp' },
    yaxis: { title: 'Avg Loss' }
  }, { displayModeBar: false, responsive: true });
}

function renderEventChart(state) {
  const counts = state.event_counts || {};
  const labels = ['Gossip', 'Krum', 'Reject', 'Replication', 'Failure', 'Consent'];
  const values = [counts.gossip || 0, counts.krum || 0, counts.validator_reject || 0, counts.replication || 0, counts.peer_timeout || 0, counts.consent_enforced || 0];
  Plotly.newPlot('eventChart', [{
    type: 'bar',
    x: labels,
    y: values,
    marker: { color: ['#c45b35', '#1f6f78', '#b53d35', '#dfb44a', '#59616b', '#2f7d4b'] },
    text: values,
    textposition: 'outside',
    hovertemplate: '%{x}: %{y}<extra></extra>'
  }], {
    margin: { l: 34, r: 10, t: 8, b: 40 },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)'
  }, { displayModeBar: false, responsive: true });
}

function renderTables(state) {
  const byzantineSet = new Set(state.byzantine_nodes || []);
  const dropoutSet = new Set(state.dropout_nodes || []);
  nodeRowsEl.innerHTML = (state.node_summaries || []).map(node => {
    const status = statusLabel(node, byzantineSet, dropoutSet);
    return `
      <tr>
        <td>${node.node}</td>
        <td><span style="display:inline-block; padding:4px 10px; border-radius:999px; background:${status.color}16; color:${status.color}; font-weight:700;">${status.label}</span></td>
        <td>${node.loss ?? 'n/a'}</td>
        <td><code>${node.checkpoint || '-'}</code></td>
        <td>${(node.failed_peers || []).join(', ') || '-'}</td>
        <td>${(node.revoked || []).join(', ') || '-'}</td>
      </tr>`;
  }).join('');

  const votes = state.validator_votes || {};
  validatorSummaryEl.innerHTML = `
    <div style="display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:12px; margin-top:6px;">
      <div class="metric"><div class="metric-label">Approved Votes</div><div class="metric-value" style="color:#2f7d4b">${votes.approved || 0}</div></div>
      <div class="metric"><div class="metric-label">Rejected Votes</div><div class="metric-value" style="color:#b53d35">${votes.rejected || 0}</div></div>
    </div>`;

  krumRowsEl.innerHTML = (state.krum_winners || []).map(item => `
    <tr><td>${item.node}</td><td>${item.count}</td></tr>`).join('');

  eventFeedEl.innerHTML = (state.recent_events || []).slice(-45).reverse().map(item => `
    <div class="feed-item">
      <div class="feed-meta">${item.timestamp} · ${item.level} · ${item.component}</div>
      <div>${item.message}</div>
    </div>`).join('');
}

function populateLogPicker(logs, selected) {
  logPickerEl.innerHTML = logs.map(log => `<option value="${log}" ${log === selected ? 'selected' : ''}>${log}</option>`).join('');
}

async function fetchState() {
  const params = new URLSearchParams();
  if (logPickerEl.value) params.set('log', logPickerEl.value);
  const response = await fetch(`/api/state?${params.toString()}`);
  const state = await response.json();
  currentState = state;
  populateLogPicker(state.logs || [], state.selected_log || '');
  renderMetrics(state);
  renderNetwork(state);
  renderLossChart(state);
  renderEventChart(state);
  renderTables(state);
  runBtnEl.disabled = !!state.run_status?.running;
  statusLineEl.textContent = state.run_status?.message || 'Ready.';
}

async function runSimulation() {
  runBtnEl.disabled = true;
  statusLineEl.textContent = 'Starting a fresh simulation. New log output will appear shortly...';
  const response = await fetch('/api/run', { method: 'POST' });
  const data = await response.json();
  statusLineEl.textContent = data.message;
  await fetchState();
}

runBtnEl.addEventListener('click', runSimulation);
refreshBtnEl.addEventListener('click', fetchState);
logPickerEl.addEventListener('change', fetchState);
fetchState();
setInterval(fetchState, 3000);
</script>
</body>
</html>'''


class AppState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.process: subprocess.Popen[str] | None = None
        self.log_path = DEFAULT_LOG if DEFAULT_LOG.exists() else UI_LOG
        self.status_message = f"Ready. Reading {self.log_path.name if self.log_path.exists() else 'available logs when found'}."

    def available_logs(self) -> list[str]:
        return sorted(path.name for path in LOGS_DIR.glob('*.log'))

    def current_status(self) -> dict:
        running = self.process is not None and self.process.poll() is None
        if self.process is not None and not running:
            self.process = None
            self.status_message = f"Simulation finished. Reading {self.log_path.name}."
        return {"running": running, "message": self.status_message}

    def start_simulation(self) -> str:
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                return f"Simulation already running. Streaming to {self.log_path.name}."
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            self.log_path = UI_LOG
            handle = self.log_path.open('w', encoding='utf-8')
            self.process = subprocess.Popen(
                [sys.executable, '-m', 'clinical_trial.simulation'],
                cwd=PROJECT_ROOT,
                stdout=handle,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.status_message = f"Simulation running in background. Live output is being written to {self.log_path.name}."
            return self.status_message


app_state = AppState()
app = Flask(__name__)


def enrich_state(state: dict) -> dict:
    graph = nx.DiGraph()
    for node in state.get('node_summaries', []):
        graph.add_node(node['node'])
    for edge in state.get('gossip_edges', []):
        source = edge['source'].replace('node.', '')
        target = edge['target']
        if source in graph and target in graph:
            graph.add_edge(source, target, weight=edge['count'])
    centrality = nx.degree_centrality(graph) if graph.number_of_nodes() else {}
    state['node_centrality'] = {node: round(score, 3) for node, score in centrality.items()}
    return state


@app.get('/')
def index() -> str:
    return render_template_string(HTML_TEMPLATE)


@app.get('/api/state')
def api_state():
    log_name = request.args.get('log')
    if log_name:
        selected = LOGS_DIR / Path(log_name).name
    else:
        selected = app_state.log_path if app_state.log_path.exists() else DEFAULT_LOG
    state = parse_simulation_log(selected)
    state = enrich_state(state)
    state['logs'] = app_state.available_logs()
    state['selected_log'] = selected.name
    state['run_status'] = app_state.current_status()
    return jsonify(state)


@app.post('/api/run')
def api_run():
    message = app_state.start_simulation()
    return jsonify({"message": message, "log": app_state.log_path.name, "running": True})


@app.get('/api/run-status')
def api_run_status():
    return jsonify(app_state.current_status())


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False)



