#!/usr/bin/env python3
"""Minimal HTTP "tool" for the docker port-forward example.

Stand-in for ANY basic tool that listens on a port. It keeps a small bit of
state (a label) in /workspace/state.json and serves:

  GET  /api/status   -> the tool's status + data  (inline get-status)
  POST /api/set-label-> update the label          (inline set-label)
  GET  /             -> a tiny browser UI (relative urls, works through the
                        registry reverse proxy)

The registry waits for port 8080 to accept connections, then exposes the
session web URL and proxies all traffic here. RADAR36_WORKSPACE redirects the
state dir for bare-host testing.
"""
import html
import json
import os
import pathlib
import signal
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORKSPACE = pathlib.Path(os.environ.get("RADAR36_WORKSPACE", "/workspace"))
STATE = WORKSPACE / "state.json"
PORT = int(os.environ.get("PORT", "8080"))
TOOL_NAME = os.environ.get("TOOL_NAME", "Port-Forward Tool")
STATE_LOCK = threading.RLock()


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"label": "default", "count": 0}


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=STATE.parent, delete=False) as staged:
        staged_path = pathlib.Path(staged.name)
        try:
            staged.write(json.dumps(state, indent=2))
            staged.close()
            os.replace(staged_path, STATE)
        finally:
            staged_path.unlink(missing_ok=True)


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _state(self):
        with STATE_LOCK:
            s = load_state()
            s["count"] += 1
            save_state(s)
        return s

    def do_GET(self):
        if self.path == "/api/status":
            return self._json({"ok": True, "tool": TOOL_NAME, "state": self._state()})
        if self.path in ("/", "/index.html"):
            return self._html()
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/api/set-label":
            return self._json({"error": "not found"}, 404)
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            return self._json({"error": "one Content-Length header is required"}, 400)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                return self._json({"error": "invalid Content-Length"}, 400)
            if length > 65536:
                return self._json({"error": "body exceeds 64 KiB"}, 413)
            self.connection.settimeout(5)
            raw = self.rfile.read(length)
            if len(raw) != length:
                return self._json({"error": "incomplete request body"}, 400)
            payload = json.loads(raw or b"{}")
        except TimeoutError:
            return self._json({"error": "request body timed out"}, 408)
        except (ValueError, UnicodeError):
            return self._json({"error": "invalid JSON body"}, 400)
        if not isinstance(payload, dict):
            return self._json({"error": "JSON body must be an object"}, 400)
        label = payload.get("label")
        if not isinstance(label, str) or not label:
            return self._json({"error": "'label' must be a non-empty string"}, 400)
        with STATE_LOCK:
            s = load_state()
            s["label"] = label
            s["count"] += 1
            save_state(s)
        return self._json({"ok": True, "tool": TOOL_NAME, "state": s})

    def _html(self):
        s = load_state()
        body = _HTML.format(
            tool=html.escape(TOOL_NAME),
            label=html.escape(str(s.get("label", ""))),
            count=s.get("count", 0),
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


_HTML = """<!doctype html><html><head><meta charset="utf-8"><title>{tool}</title>
<style>body{{font-family:system-ui;margin:2rem auto;max-width:520px}}
button{{padding:.5rem 1rem;background:#0a6cff;color:#fff;border:0;border-radius:4px}}</style></head>
<body>
<h1>{tool}</h1>
<p>This page is served through the <b>docker port-forward</b> (web-URL). Any tool
that listens on a port can be exposed this way — swap the container image.</p>
<p>Label: <b id="label">{label}</b> · calls: <b id="count">{count}</b></p>
<input id="new" placeholder="new label">
<button id="set">Set label (inline API)</button>
<p id="status"></p>
<script>
const $=(s)=>document.querySelector(s);
$('#set').onclick=async()=>{{
  const r=await fetch('api/set-label',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{label:$('#new').value}})}});
  const d=await r.json(); if(d.ok){{$('#label').textContent=d.state.label;$('#count').textContent=d.state.count;}}
  $('#status').textContent=r.ok?'saved ✓':(d.error||'failed');}};
</script></body></html>"""


def main():
    signal.signal(signal.SIGTERM, lambda _signal, _frame: sys.exit(0))
    with ThreadingHTTPServer(("0.0.0.0", PORT), Handler) as server:
        server.daemon_threads = False
        server.serve_forever()


if __name__ == "__main__":
    main()
