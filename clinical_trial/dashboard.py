from __future__ import annotations

import json
import subprocess
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from clinical_trial.log_parser import parse_simulation_log

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
DEFAULT_LOG = LOGS_DIR / "simulation_clean.log"
UI_LOG = LOGS_DIR / "simulation_ui.log"

HTML = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Decentralized Clinical Trial Dashboard</title>
<style>
:root {
  --bg: #f5efe4;
  --panel: #fffaf1;
  --ink: #182028;
  --muted: #586270;
  --accent: #c45b35;
  --accent2: #1f6f78;
  --accent3: #dfb44a;
  --good: #2f7d4b;
  --warn: #b66a1e;
  --bad: #b53d35;
  --line: rgba(24,32,40,.12);
  --shadow: 0 20px 50px rgba(24,32,40,.08);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Segoe UI", Tahoma, sans-serif;
  color: var(--ink);
  background:
    radial-gradient(circle at top left, rgba(196,91,53,.18), transparent 28%),
    radial-gradient(circle at top right, rgba(31,111,120,.18), transparent 24%),
    linear-gradient(180deg, #f9f4ea 0%, var(--bg) 100%);
}
header { padding: 32px 28px 18px; }
.hero {
  max-width: 1280px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1.4fr .9fr;
  gap: 20px;
}
.hero-card, .panel {
  background: rgba(255,250,241,.88);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(24,32,40,.08);
  border-radius: 24px;
  box-shadow: var(--shadow);
}
.hero-card { padding: 28px; }
.hero h1 {
  font-family: Georgia, "Times New Roman", serif;
  font-size: clamp(2rem, 3vw, 3.4rem);
  line-height: 1.05;
  margin: 0 0 12px;
}
.hero p {
  color: var(--muted);
  font-size: 1rem;
  line-height: 1.65;
}
.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 20px;
}
button {
  border: 0;
  border-radius: 999px;
  padding: 12px 18px;
  font-weight: 700;
  cursor: pointer;
}
button.primary { background: var(--accent); color: white; }
button.secondary { background: rgba(24,32,40,.08); color: var(--ink); }
.main {
  max-width: 1280px;
  margin: 0 auto;
  padding: 8px 28px 40px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(12, 1fr);
  gap: 18px;
}
.panel { padding: 20px; }
.metrics {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}
.metric {
  padding: 16px;
  border-radius: 18px;
  background: white;
  border: 1px solid var(--line);
}
.metric .label {
  color: var(--muted);
  font-size: .84rem;
  margin-bottom: 6px;
}
.metric .value {
  font-size: 1.8rem;
  font-weight: 800;
}
.span-8 { grid-column: span 8; }
.span-4 { grid-column: span 4; }
.span-6 { grid-column: span 6; }
.span-12 { grid-column: span 12; }
.panel h2 { margin: 0 0 14px; font-size: 1.15rem; }
.panel p.sub { margin: -4px 0 14px; color: var(--muted); }
svg.chart {
  width: 100%;
  height: 270px;
  display: block;
  background: linear-gradient(180deg, rgba(255,255,255,.6), rgba(255,255,255,.96));
  border-radius: 16px;
}
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  color: var(--muted);
  font-size: .92rem;
  margin-top: 12px;
}
.table-wrap {
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 18px;
}
table {
  width: 100%;
  border-collapse: collapse;
  background: white;
}
th, td {
  text-align: left;
  padding: 12px 14px;
  border-bottom: 1px solid var(--line);
  font-size: .94rem;
}
th { color: var(--muted); font-weight: 700; }
.tag {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: .8rem;
  font-weight: 700;
}
.tag.good { background: rgba(47,125,75,.12); color: var(--good); }
.tag.warn { background: rgba(182,106,30,.14); color: var(--warn); }
.tag.bad { background: rgba(181,61,53,.12); color: var(--bad); }
.event-feed {
  max-height: 420px;
  overflow: auto;
  display: grid;
  gap: 10px;
}
.event-item {
  padding: 12px 14px;
  border-radius: 16px;
  background: white;
  border: 1px solid var(--line);
}
.event-meta {
  font-size: .8rem;
  color: var(--muted);
  margin-bottom: 6px;
}
.arch {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 10px;
}
.arch-step {
  padding: 14px;
  border-radius: 18px;
  background: white;
  border: 1px solid var(--line);
}
.arch-step strong { display: block; margin-bottom: 6px; }
.muted { color: var(--muted); }
.small { font-size: .88rem; }
.status-box {
  padding: 18px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.status-line { color: var(--muted); margin-top: 8px; }
@media (max-width: 1080px) {
  .hero, .metrics, .arch, .grid { grid-template-columns: 1fr; }
  .span-8, .span-4, .span-6, .span-12 { grid-column: span 1; }
}
</style>
</head>
<body>
<header>
  <div class="hero">
    <div class="hero-card">
      <div class="tag warn">Distributed Systems + ML Visualizer</div>
      <h1>Decentralized Clinical Trial Dashboard</h1>
      <p>
        This UI turns the simulation logs into an interactive story: private edge training, gossip-based federated learning,
        validator consensus, consent enforcement, checkpoint replication, and eventual convergence.
      </p>
      <div class="hero-actions">
        <button class="primary" id="runBtn">Run Fresh Simulation</button>
        <button class="secondary" id="refreshBtn">Refresh Dashboard</button>
      </div>
      <p class="status-line" id="runStatus">Ready. Reading the latest available simulation log.</p>
    </div>
    <div class="hero-card status-box">
      <div>
        <h2>Architecture Flow</h2>
        <p class="sub">How data moves through the system without a central coordinator.</p>
      </div>
      <div class="arch">
        <div class="arch-step"><strong>1. Edge Data</strong><span class="small muted">FHIR-like local records remain on-device.</span></div>
        <div class="arch-step"><strong>2. DP Training</strong><span class="small muted">Local PyTorch updates add Gaussian privacy noise.</span></div>
        <div class="arch-step"><strong>3. Gossip</strong><span class="small muted">Peers exchange protobuf model updates over encrypted channels.</span></div>
        <div class="arch-step"><strong>4. Validation</strong><span class="small muted">Validators reject anomalous Byzantine updates.</span></div>
        <div class="arch-step"><strong>5. Krum + Storage</strong><span class="small muted">Nodes aggregate robustly and replicate checkpoints via DHT/IPFS logic.</span></div>
      </div>
    </div>
  </div>
</header>
<main class="main">
  <section class="panel span-12">
    <h2>System Snapshot</h2>
    <div class="metrics" id="metricGrid"></div>
  </section>
  <section class="grid">
    <div class="panel span-8">
      <h2>Convergence Trend</h2>
      <p class="sub">Researcher-visible average loss over time, without exposing raw patient data.</p>
      <svg class="chart" id="lossChart" viewBox="0 0 760 270"></svg>
    </div>
    <div class="panel span-4">
      <h2>Event Volume</h2>
      <p class="sub">Key distributed behaviors observed in the log.</p>
      <svg class="chart" id="eventChart" viewBox="0 0 420 270"></svg>
    </div>
    <div class="panel span-6">
      <h2>Node Health Matrix</h2>
      <p class="sub">Each patient node's final status after failures, consent updates, and local training.</p>
      <div class="table-wrap"><table><thead><tr><th>Node</th><th>Status</th><th>Loss</th><th>Checkpoint</th><th>Failed Peers</th><th>Revoked</th></tr></thead><tbody id="nodeRows"></tbody></table></div>
    </div>
    <div class="panel span-6">
      <h2>Gossip and Validator Signals</h2>
      <p class="sub">Most active peer links, validator vote totals, and the most frequent Krum winners.</p>
      <div class="table-wrap"><table><thead><tr><th>Top Gossip Edge</th><th>Count</th></tr></thead><tbody id="gossipRows"></tbody></table></div>
      <div class="metrics" style="margin-top:14px; grid-template-columns: repeat(3, 1fr);" id="validatorMetrics"></div>
      <div class="table-wrap" style="margin-top:14px;"><table><thead><tr><th>Krum Winner</th><th>Times Selected</th></tr></thead><tbody id="krumRows"></tbody></table></div>
    </div>
    <div class="panel span-12">
      <h2>Recent Distributed Events</h2>
      <p class="sub">A scrolling feed of the latest actions captured from the simulation log.</p>
      <div class="event-feed" id="eventFeed"></div>
    </div>
  </section>
</main>
<script>
const metricGrid = document.getElementById('metricGrid');
const nodeRows = document.getElementById('nodeRows');
const gossipRows = document.getElementById('gossipRows');
const krumRows = document.getElementById('krumRows');
const eventFeed = document.getElementById('eventFeed');
const validatorMetrics = document.getElementById('validatorMetrics');
const runStatus = document.getElementById('runStatus');
const runBtn = document.getElementById('runBtn');
const refreshBtn = document.getElementById('refreshBtn');

function metricCard(label, value) {
  return `<div class="metric"><div class="label">${label}</div><div class="value">${value}</div></div>`;
}

function statusTag(node) {
  if (!node.consent) return '<span class="tag bad">Revoked</span>';
  if (node.failed) return '<span class="tag warn">Failed</span>';
  return '<span class="tag good">Active</span>';
}

function drawLineChart(svg, points, color) {
  svg.innerHTML = '';
  const width = 760, height = 270, pad = 32;
  if (!points.length) {
    svg.innerHTML = `<text x="40" y="140" fill="#586270">No convergence data available yet.</text>`;
    return;
  }
  const vals = points.map(p => p.avg_loss);
  const min = Math.min(...vals), max = Math.max(...vals);
  const span = Math.max(max - min, 0.001);
  const path = points.map((p, i) => {
    const x = pad + (i * (width - pad * 2) / Math.max(points.length - 1, 1));
    const y = height - pad - ((p.avg_loss - min) / span) * (height - pad * 2);
    return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(' ');
  const grid = Array.from({length: 4}, (_, i) => {
    const y = pad + i * ((height - pad * 2) / 3);
    return `<line x1="${pad}" y1="${y}" x2="${width - pad}" y2="${y}" stroke="rgba(24,32,40,.12)" />`;
  }).join('');
  svg.innerHTML = `${grid}<path d="${path}" fill="none" stroke="${color}" stroke-width="4" stroke-linecap="round" /><text x="${pad}" y="22" fill="#586270">Loss range ${min.toFixed(3)} - ${max.toFixed(3)}</text>`;
}

function drawBarChart(svg, items, colorA, colorB) {
  svg.innerHTML = '';
  const width = 420, height = 270, pad = 28;
  if (!items.length) {
    svg.innerHTML = `<text x="30" y="140" fill="#586270">No event data available yet.</text>`;
    return;
  }
  const max = Math.max(...items.map(i => i.value), 1);
  const slot = (width - pad * 2) / items.length;
  const barWidth = Math.max(slot - 12, 18);
  const bars = items.map((item, i) => {
    const h = (item.value / max) * (height - pad * 2);
    const x = pad + i * slot + 6;
    const y = height - pad - h;
    const color = i % 2 === 0 ? colorA : colorB;
    return `<rect x="${x}" y="${y}" width="${barWidth}" height="${h}" rx="10" fill="${color}" />` +
      `<text x="${x + barWidth / 2}" y="${height - 8}" text-anchor="middle" fill="#586270" font-size="11">${item.label}</text>` +
      `<text x="${x + barWidth / 2}" y="${Math.max(16, y - 8)}" text-anchor="middle" fill="#182028" font-size="11">${item.value}</text>`;
  }).join('');
  svg.innerHTML = bars;
}

function renderState(state) {
  const metrics = state.metrics || {};
  const summary = state.global_summary || {};
  metricGrid.innerHTML = [
    metricCard('Active Nodes', metrics.active_nodes ?? 0),
    metricCard('Failed Nodes', metrics.failed_nodes ?? 0),
    metricCard('Revoked Nodes', metrics.revoked_nodes ?? 0),
    metricCard('Avg Final Loss', metrics.avg_final_loss ?? 'n/a'),
    metricCard('Ledger Entries', summary.ledger_entries ?? 0),
    metricCard('IPFS Objects', summary.ipfs_objects ?? 0),
    metricCard('DHT Keys', summary.dht_keys ?? 0),
    metricCard('Byzantine Nodes', (state.byzantine_nodes || []).length),
    metricCard('Dropout Nodes', (state.dropout_nodes || []).length),
    metricCard('Log File', state.available ? 'Loaded' : 'Missing')
  ].join('');

  drawLineChart(document.getElementById('lossChart'), state.loss_series || [], '#1f6f78');
  const counts = state.event_counts || {};
  drawBarChart(document.getElementById('eventChart'), [
    {label: 'Gossip', value: counts.gossip || 0},
    {label: 'Krum', value: counts.krum || 0},
    {label: 'Reject', value: counts.validator_reject || 0},
    {label: 'Repl', value: counts.replication || 0},
    {label: 'Fail', value: counts.peer_timeout || 0},
    {label: 'Consent', value: counts.consent_enforced || 0}
  ], '#c45b35', '#dfb44a');

  nodeRows.innerHTML = (state.node_summaries || []).map(node => `
    <tr>
      <td>${node.node}</td>
      <td>${statusTag(node)}</td>
      <td>${node.loss ?? 'n/a'}</td>
      <td><code>${node.checkpoint || '-'}</code></td>
      <td>${(node.failed_peers || []).join(', ') || '-'}</td>
      <td>${(node.revoked || []).join(', ') || '-'}</td>
    </tr>`).join('');

  gossipRows.innerHTML = (state.gossip_edges || []).slice(0, 8).map(edge => `
    <tr><td>${edge.source.replace('node.', '')} -&gt; ${edge.target}</td><td>${edge.count}</td></tr>`).join('');

  const votes = state.validator_votes || {};
  validatorMetrics.innerHTML = [
    metricCard('Validator Approvals', votes.approved || 0),
    metricCard('Validator Rejections', votes.rejected || 0),
    metricCard('Researcher Views', (state.event_counts || {}).researcher_view || 0)
  ].join('');

  krumRows.innerHTML = (state.krum_winners || []).map(item => `
    <tr><td>${item.node}</td><td>${item.count}</td></tr>`).join('');

  eventFeed.innerHTML = (state.recent_events || []).slice(-40).reverse().map(item => `
    <div class="event-item">
      <div class="event-meta">${item.timestamp} · ${item.level} · ${item.component}</div>
      <div>${item.message}</div>
    </div>`).join('');

  const updated = state.last_updated ? new Date(state.last_updated * 1000).toLocaleString() : 'n/a';
  runStatus.textContent = `Dashboard loaded from ${state.log_path}. Last updated: ${updated}.`;
}

async function loadState() {
  const response = await fetch('/api/state');
  const data = await response.json();
  renderState(data);
}

async function runSimulation() {
  runBtn.disabled = true;
  runStatus.textContent = 'Simulation started. The dashboard will refresh automatically as the new log is produced.';
  const response = await fetch('/api/run', { method: 'POST' });
  const data = await response.json();
  runStatus.textContent = data.message;
  runBtn.disabled = !!data.started;
}

runBtn.addEventListener('click', runSimulation);
refreshBtn.addEventListener('click', loadState);
loadState();
setInterval(loadState, 2500);
setInterval(async () => {
  const response = await fetch('/api/run-status');
  const data = await response.json();
  if (!data.running) runBtn.disabled = false;
  if (data.message) runStatus.textContent = data.message;
}, 2500);
</script>
</body>
</html>'''


class DashboardState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.process: subprocess.Popen[str] | None = None
        self.log_path = DEFAULT_LOG if DEFAULT_LOG.exists() else UI_LOG
        self.status_message = "Ready."

    def snapshot(self) -> dict:
        with self.lock:
            if self.process and self.process.poll() is not None:
                self.process = None
                self.status_message = f"Simulation finished. Reading {self.log_path}."
            data = parse_simulation_log(self.log_path)
            data["run_status"] = {
                "running": self.process is not None,
                "message": self.status_message,
            }
            return data

    def run_simulation(self) -> tuple[bool, str]:
        with self.lock:
            if self.process and self.process.poll() is None:
                return False, "A simulation is already running."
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
            self.status_message = f"Simulation running in background. Writing live output to {self.log_path}."
            return True, self.status_message

    def run_status(self) -> dict:
        with self.lock:
            running = self.process is not None and self.process.poll() is None
            if not running and self.process is not None:
                self.process = None
                self.status_message = f"Simulation finished. Reading {self.log_path}."
            return {"running": running, "message": self.status_message}


APP_STATE = DashboardState()


class DashboardHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self) -> None:
        body = HTML.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        if route == "/":
            self._send_html()
            return
        if route == "/api/state":
            self._send_json(APP_STATE.snapshot())
            return
        if route == "/api/run-status":
            self._send_json(APP_STATE.run_status())
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        if route == "/api/run":
            started, message = APP_STATE.run_simulation()
            self._send_json({"started": started, "message": message})
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def log_message(self, format: str, *args) -> None:
        return


def main(host: str = "127.0.0.1", port: int = 8080) -> None:
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    print(f"Dashboard running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
