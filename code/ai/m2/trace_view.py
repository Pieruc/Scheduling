"""Visore dal vivo delle decisioni della policy M2 (il file scritto con ``FLOWSYNC_M2_TRACE``).

    FLOWSYNC_M2_TRACE=../../dati/tracce/m2.jsonl \\
    FLOWSYNC_POLICY_MODEL=../../dati/modelli/pubblicati/m2-lgbm-1.0.0 \\
        .venv/bin/python -m uvicorn dispatcher.service:app --port 8000
    .venv/bin/python -m m2.trace_view ../../dati/tracce/m2.jsonl          # http://localhost:8765

Solo libreria standard: un server HTTP che manda la pagina e, con Server-Sent Events, ogni riga
nuova del file appena viene scritta. Legge il file e basta: non tocca il servizio.
"""

from __future__ import annotations

import argparse
import json
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .features import FEATURES


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, path: Path, **kwargs):
        self.trace = path
        super().__init__(*args, **kwargs)

    def log_message(self, fmt, *args):          # niente log a ogni richiesta
        pass

    def do_GET(self):
        if self.path == "/":
            body = PAGE.replace("__FEATURES__", json.dumps(FEATURES, ensure_ascii=False)) \
                       .replace("__FILE__", str(self.trace)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith("/events"):
            self.stream(from_end="end" in self.path)
        else:
            self.send_error(404)

    def stream(self, from_end: bool):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        while not self.trace.exists():
            time.sleep(0.5)
        try:
            with self.trace.open(encoding="utf-8") as f:
                if from_end:
                    f.seek(0, 2)
                idle = 0.0
                while True:
                    line = f.readline()
                    if line.endswith("\n"):
                        self.wfile.write(b"data: " + line.rstrip("\n").encode("utf-8") + b"\n\n")
                        idle = 0.0
                        continue
                    if line:                    # riga scritta a metà: si rilegge dopo
                        f.seek(f.tell() - len(line.encode("utf-8")))
                    self.wfile.flush()
                    time.sleep(0.2)
                    idle += 0.2
                    if idle >= 15:              # tiene viva la connessione
                        self.wfile.write(b": ping\n\n")
                        idle = 0.0
        except (BrokenPipeError, ConnectionResetError):
            pass


def main() -> None:
    ap = argparse.ArgumentParser(description="Visore dal vivo delle decisioni della policy M2")
    ap.add_argument("trace", type=Path, help="file JSON Lines di FLOWSYNC_M2_TRACE")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, path=args.trace.resolve()))
    print(f"Visore M2 su http://localhost:{args.port}  (file: {args.trace})")
    server.serve_forever()


PAGE = r"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<title>M2 dal vivo</title>
<style>
  :root { --bg:#f6f5f2; --panel:#fff; --ink:#1d1d1b; --mute:#77756f; --line:#e4e1da;
          --pick:#0f6e56; --pick-bg:#e3f2ec; --accent:#b4531f; }
  * { box-sizing:border-box; }
  body { margin:0; font:14px/1.4 system-ui,-apple-system,sans-serif; color:var(--ink); background:var(--bg); }
  header { display:flex; align-items:baseline; gap:18px; padding:12px 20px; border-bottom:1px solid var(--line);
           background:var(--panel); position:sticky; top:0; z-index:2; }
  header h1 { font-size:16px; margin:0; }
  header .mute { color:var(--mute); font-size:12px; }
  .dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:#bbb; margin-right:6px; }
  .dot.on { background:#1d9e75; }
  label { font-size:13px; color:var(--mute); cursor:pointer; }
  main { display:grid; grid-template-columns:320px 1fr; height:calc(100vh - 49px); }
  #runs { overflow:auto; border-right:1px solid var(--line); background:var(--panel); }
  .run { padding:9px 14px; border-bottom:1px solid var(--line); cursor:pointer; }
  .run:hover { background:#faf9f6; }
  .run.sel { background:var(--pick-bg); }
  .run b { font-variant-numeric:tabular-nums; }
  .run .w { font:12px ui-monospace,monospace; color:var(--mute); }
  #detail { overflow:auto; padding:16px 20px 60px; }
  .empty { color:var(--mute); padding:40px; text-align:center; }
  .step { background:var(--panel); border:1px solid var(--line); border-radius:6px; margin:0 0 12px; }
  .step h3 { margin:0; padding:8px 12px; font-size:13px; font-weight:600; border-bottom:1px solid var(--line);
             display:flex; gap:14px; }
  .step h3 span { color:var(--mute); font-weight:400; }
  .step.forced h3 { color:var(--mute); border:0; }
  table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; }
  th, td { padding:4px 8px; text-align:right; white-space:nowrap; border-bottom:1px solid #f0eee9; }
  th { font-size:11px; color:var(--mute); font-weight:500; position:sticky; top:0; background:var(--panel); }
  td.l, th.l { text-align:left; }
  tr.pick td { background:var(--pick-bg); font-weight:600; }
  tr.pick td:first-child { box-shadow:inset 3px 0 0 var(--pick); }
  .bar { display:inline-block; height:8px; background:var(--accent); border-radius:2px; vertical-align:middle;
         margin-right:6px; opacity:.75; }
  .wrap { overflow-x:auto; }
  td.f { font:12px ui-monospace,monospace; }
  .summary { display:flex; gap:24px; margin:0 0 14px; font-size:13px; }
  .summary div b { display:block; font-size:18px; }
</style>
</head>
<body>
<header>
  <h1>Policy M2 dal vivo</h1>
  <span class="mute"><span id="dot" class="dot"></span><span id="status">connessione…</span></span>
  <span class="mute" id="count"></span>
  <label><input type="checkbox" id="follow" checked> segui l'ultimo piano</label>
  <label><input type="checkbox" id="feats" checked> mostra le 23 feature</label>
  <span class="mute" style="margin-left:auto">__FILE__</span>
</header>
<main>
  <div id="runs"><div class="empty">In attesa di una richiesta…<br>Genera i piani dal frontend o da Swagger.</div></div>
  <div id="detail"><div class="empty">Ogni riga a sinistra è un piano costruito dalla policy: il servizio ne
    costruisce uno per ogni insieme di pesi del portafoglio, poi sceglie il più economico tra questi ed ATC/EDD.</div></div>
</main>
<script>
const FEATURES = __FEATURES__;
const runs = new Map();          // id -> {meta, steps:[]}
let selected = null, nSteps = 0, pending = false;
const $ = id => document.getElementById(id);
const fmt = (v, d=2) => v == null ? '–' : Number(v).toFixed(d);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const hhmmss = ts => new Date(ts*1000).toLocaleTimeString('it-IT');

function weightsText(w) {
  if (!w) return 'pesi: solo makespan';
  return `makespan ${fmt(w.makespan)} · ritardo ${fmt(w.weighted_tardiness)} · setup ${fmt(w.setup)}`;
}

function renderRuns() {
  const box = $('runs');
  if (!runs.size) return;
  box.innerHTML = [...runs.values()].reverse().map(r => {
    const m = r.meta, choices = r.steps.filter(s => s.candidates.length > 1).length;
    return `<div class="run ${r.meta.run === selected ? 'sel' : ''}" data-id="${m.run}">
      <b>#${m.run}</b> ${esc(m.request || '')} <span class="w">${hhmmss(m.ts)}</span><br>
      <span class="w">${weightsText(m.weights)}</span><br>
      <span class="w">${r.steps.length} passi, ${choices} con una scelta · ${m.n_activities} attività</span></div>`;
  }).join('');
  box.querySelectorAll('.run').forEach(el => el.onclick = () => {
    selected = Number(el.dataset.id); $('follow').checked = false; renderRuns(); renderDetail();
  });
}

function stepHtml(s, names) {
  if (s.candidates.length === 1) {
    const c = s.candidates[0];
    return `<div class="step forced"><h3>Passo ${s.step} <span>t = ${s.t} · un solo candidato:
      ${esc(c.activity)} su ${esc(c.resources.join('+'))}, ${c.start}→${c.end} (il modello non viene interpellato)</span></h3></div>`;
  }
  const scores = s.candidates.map(c => c.score);
  const lo = Math.min(...scores), hi = Math.max(...scores), span = (hi - lo) || 1;
  const order = s.candidates.map((c, i) => i).sort((a, b) => scores[b] - scores[a]);
  const showF = $('feats').checked;
  const head = `<tr><th class="l">attività</th><th class="l">job</th><th class="l">risorsa</th><th>inizio</th><th>fine</th>
    <th>durata</th><th>setup</th><th class="l">punteggio</th>${showF ? names.map(n =>
      `<th title="${esc(n + ': ' + (FEATURES[n] || ''))}">${esc(n)}</th>`).join('') : ''}</tr>`;
  const rows = order.map(i => {
    const c = s.candidates[i], w = Math.round(6 + 80 * (c.score - lo) / span);
    return `<tr class="${i === s.chosen ? 'pick' : ''}"><td class="l">${i === s.chosen ? '★ ' : ''}${esc(c.activity)}</td>
      <td class="l">${esc(c.job)}</td><td class="l">${esc(c.resources.join('+'))}</td><td>${c.start}</td><td>${c.end}</td>
      <td>${c.duration}</td><td>${c.setup}</td><td class="l"><span class="bar" style="width:${w}px"></span>${fmt(c.score, 3)}</td>
      ${showF ? (c.features || []).map(v => `<td class="f">${fmt(v)}</td>`).join('') : ''}</tr>`;
  }).join('');
  return `<div class="step"><h3>Passo ${s.step} <span>t = ${s.t} · ${s.candidates.length} candidati ·
    scelto ${esc(s.candidates[s.chosen].activity)} su ${esc(s.candidates[s.chosen].resources.join('+'))}</span></h3>
    <div class="wrap"><table>${head}${rows}</table></div></div>`;
}

function renderDetail() {
  const r = runs.get(selected);
  if (!r) return;
  const m = r.meta, steps = r.steps;
  const choices = steps.filter(s => s.candidates.length > 1);
  const end = Math.max(0, ...steps.map(s => s.candidates[s.chosen].end));
  const notFirst = choices.filter(s => {
    const starts = s.candidates.map(c => c.start); return s.candidates[s.chosen].start > Math.min(...starts);
  }).length;
  $('detail').innerHTML = `
    <div class="summary">
      <div><span class="mute">piano</span><b>#${m.run} ${esc(m.request || '')}</b></div>
      <div><span class="mute">modello</span><b>${esc(m.model)}</b></div>
      <div><span class="mute">input: pesi dell'obiettivo</span><b style="font-size:14px">${weightsText(m.weights)}</b></div>
      <div><span class="mute">decisioni del modello</span><b>${choices.length} / ${steps.length}</b></div>
      <div><span class="mute">scelte che non partono subito</span><b>${notFirst}</b></div>
      <div><span class="mute">fine finora</span><b>${end}</b></div>
    </div>` + steps.slice().reverse().map(s => stepHtml(s, m.features)).join('');
}

function schedule() {
  if (pending) return;
  pending = true;
  requestAnimationFrame(() => { pending = false; renderRuns(); renderDetail();
    $('count').textContent = `${runs.size} piani · ${nSteps} passi`; });
}

$('feats').onchange = renderDetail;
const es = new EventSource('/events');
es.onopen = () => { $('dot').className = 'dot on'; $('status').textContent = 'in ascolto'; };
es.onerror = () => { $('dot').className = 'dot'; $('status').textContent = 'connessione persa, riprovo…'; };
es.onmessage = e => {
  const ev = JSON.parse(e.data);
  if (ev.type === 'run') {
    runs.set(ev.run, {meta: ev, steps: []});
    if ($('follow').checked || selected == null) selected = ev.run;
  } else if (ev.type === 'step' && runs.has(ev.run)) {
    runs.get(ev.run).steps.push(ev); nSteps++;
  }
  schedule();
};
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
