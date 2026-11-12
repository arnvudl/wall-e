"""The page of the automatic mode: the queue, the camera, Marche / Arrêter. Nothing else.

A small local server (127.0.0.1 only). The page reads state.json and view.jpg every second and writes control.json when
a button is pressed; the controller (another thread or process) does the work. No outside library, no network.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from robot_control.auto.state import AUTO_DIR, read_json, write_json

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SO-101 automatique</title><style>
:root{--bg:#f4f5f7;--card:#fff;--text:#1d2330;--mute:#667085;--line:#e3e6ec;--ok:#1f9d55;--bad:#d64545;--warn:#c98a00;--accent:#2f5bea}
@media (prefers-color-scheme:dark){:root{--bg:#10131a;--card:#181c26;--text:#e8ebf2;--mute:#9aa3b5;--line:#272d3b;--ok:#3ecf7a;--bad:#ff6b6b;--warn:#f0b429;--accent:#6c8cff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:16px;display:grid;gap:16px;grid-template-columns:minmax(0,3fr) minmax(0,2fr)}
@media(max-width:800px){main{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
h1{font-size:18px;margin:0 0 4px}h2{font-size:14px;margin:0 0 8px;color:var(--mute);font-weight:600;text-transform:uppercase;letter-spacing:.04em}
img{width:100%;border-radius:8px;display:block;background:#000}
.bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
button{font:inherit;border:0;border-radius:8px;padding:10px 18px;color:#fff;cursor:pointer}
#go{background:var(--ok)}#stop{background:var(--bad)}button:disabled{opacity:.4;cursor:default}
.status{font-weight:700}.mute{color:var(--mute)}
table{width:100%;border-collapse:collapse}td,th{padding:6px 4px;border-bottom:1px solid var(--line);text-align:left;font-size:14px}
.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;color:#fff}
.conform{background:var(--ok)}.non{background:var(--bad)}.cours{outline:2px solid var(--warn)}
.counters{display:flex;gap:18px}.counters b{font-size:22px;display:block}
pre{margin:0;white-space:pre-wrap;font:13px/1.5 ui-monospace,Consolas,monospace;color:var(--mute)}
</style></head><body><main>
<section class="card"><div class="bar"><h1>SO-101 automatique</h1><span id="status" class="status mute">…</span></div>
<div class="bar"><button id="go">Marche</button><button id="stop">Arrêter</button><span id="msg" class="mute"></span></div>
<img id="view" alt="vue du dessus"></section>
<section class="card"><h2>Compteurs</h2><div class="counters"><div><b id="delivered">0</b>déposées</div><div><b id="trashed">0</b>jetées</div><div><b id="failed">0</b>échecs</div></div>
<h2 style="margin-top:14px">File d'attente</h2><table><thead><tr><th>#</th><th>Pièce</th><th>Verdict</th><th>État</th></tr></thead><tbody id="queue"></tbody></table>
<h2 style="margin-top:14px">Journal</h2><pre id="log"></pre></section></main>
<script>
const $=id=>document.getElementById(id);
async function tick(){try{const s=await (await fetch('/state.json',{cache:'no-store'})).json();
$('status').textContent=s.status;$('status').style.color=s.status==='marche'?'var(--ok)':'var(--mute)';
$('msg').textContent=s.message||'';$('delivered').textContent=s.delivered;$('trashed').textContent=s.trashed;$('failed').textContent=s.failed;
$('queue').innerHTML=(s.queue||[]).map(p=>`<tr class="${p.etat==='en cours'?'cours':''}"><td>${p.n}</td><td>${p.label}</td><td><span class="pill ${p.conform?'conform':'non'}">${p.conform?'conforme':'non conforme'}</span>${p.conform?'':' <span class="mute">'+(p.raisons||[]).join(', ')+'</span>'}</td><td>${p.etat}</td></tr>`).join('')||'<tr><td colspan=4 class="mute">Aucune pièce.</td></tr>';
$('log').textContent=(s.log||[]).join('\\n');$('view').src='/view.jpg?'+Math.floor(s.updated*10);}catch(e){$('status').textContent='page sans réponse'}}
async function control(run){await fetch('/control',{method:'POST',body:JSON.stringify({run})});tick()}
$('go').onclick=()=>control(true);$('stop').onclick=()=>control(false);tick();setInterval(tick,1000);
</script></body></html>"""


def make_handler(folder: Path):
    folder = Path(folder)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):          # keep the terminal for the controller's own lines
            pass

        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            route = self.path.split("?")[0]
            if route == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif route == "/state.json":
                self._send(200, json.dumps(read_json(folder / "state.json", {"status": "…", "queue": [], "log": []})).encode("utf-8"),
                           "application/json")
            elif route == "/view.jpg" and (folder / "view.jpg").is_file():
                self._send(200, (folder / "view.jpg").read_bytes(), "image/jpeg")
            else:
                self._send(404, b"", "text/plain")

        def do_POST(self):
            if self.path != "/control":
                self._send(404, b"", "text/plain")
                return
            length = int(self.headers.get("Content-Length") or 0)
            try:
                run = bool(json.loads(self.rfile.read(length) or b"{}").get("run"))
            except ValueError:
                run = False
            write_json(folder / "control.json", {"run": run})
            self._send(200, b"{}", "application/json")

    return Handler


def serve(folder: Path = AUTO_DIR, port: int = 8765) -> ThreadingHTTPServer:
    """Start the page (in the calling thread's background: call `.serve_forever()` or use `start_in_thread`)."""
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(folder))


def start_in_thread(folder: Path = AUTO_DIR, port: int = 8765) -> ThreadingHTTPServer:
    import threading

    server = serve(folder, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
