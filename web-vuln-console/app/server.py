#!/usr/bin/env python3
"""Radar36 web-mode example: a browser console for one vulnerability.

Reads Envelope 2 from /workspace/input.json (the bound radar.vulnerability is
hydrated server-side into inputs[].data with every detail field), serves a
small HTML UI over HTTP, and exposes two endpoints the registry's external-API
inline functions forward to:

  GET  /api/get-vuln-detail  -> the full vulnerability detail JSON
  POST /api/set-description  -> update the description (persisted for the
                                session in /workspace/state.json)

The UI uses RELATIVE urls (no leading slash) so it works through the registry
reverse proxy: the browser resolves them under /api/registry/sessions/{id}/,
the proxy strips that prefix, and the container sees its own paths.

Runs as PID 1 in the container; the registry waits for the port to accept
connections before exposing the web URL, then proxies all traffic to it.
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

# /workspace is the mounted envelope volume in the container; RADAR36_WORKSPACE
# lets a developer run the server bare on a host (or a test harness redirect it).
WORKSPACE = pathlib.Path(os.environ.get("RADAR36_WORKSPACE", "/workspace"))
INPUT = WORKSPACE / "input.json"
STATE = WORKSPACE / "state.json"
PORT = int(os.environ.get("PORT", "8080"))
STATE_LOCK = threading.RLock()

ALL_FIELDS = [
    "title", "description", "severity", "cvss_score", "cvss_vector",
    "cwe", "cve_id", "endpoint", "remediation", "compliance", "status",
]


def load_vuln() -> dict:
    """Return the hydrated vulnerability detail (empty if the envelope is gone)."""
    try:
        envelope = json.loads(INPUT.read_text())
    except Exception:
        return {}
    for item in envelope.get("inputs", []):
        if item.get("type") == "radar.vulnerability":
            return item.get("data") or {}
    return {}


def load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def save_state(state: dict) -> None:
    # /workspace is a mounted volume in the container, but be tolerant if it is
    # missing (e.g. running the script bare on a host).
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=STATE.parent, delete=False) as staged:
        staged_path = pathlib.Path(staged.name)
        try:
            staged.write(json.dumps(state, indent=2))
            staged.close()
            os.replace(staged_path, STATE)
        finally:
            staged_path.unlink(missing_ok=True)


def vuln_with_edits(vuln: dict) -> dict:
    """Detail dict with the session-edited description applied on top."""
    out = {f: vuln.get(f) for f in ALL_FIELDS}
    state = load_state()
    if "description" in state:
        out["description"] = state["description"]
    return out


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):  # keep logs quiet
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/get-vuln-detail":
            return self._json({"ok": True, "vulnerability": vuln_with_edits(load_vuln())})
        if self.path in ("/", "/index.html"):
            return self._html()
        # static-ish: a tiny style served on demand (relative url from the UI)
        if self.path == "/style.css":
            body = _CSS.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/css")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/api/set-description":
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
        description = payload.get("description")
        if not isinstance(description, str):
            return self._json({"error": "'description' must be a string"}, 400)
        with STATE_LOCK:
            state = load_state()
            state["description"] = description
            save_state(state)
            vulnerability = vuln_with_edits(load_vuln())
        return self._json({"ok": True, "vulnerability": vulnerability})

    def _html(self):
        vuln = vuln_with_edits(load_vuln())
        body = _HTML.format(
            title=_esc(vuln.get("title") or "(no title)"),
            rows=_detail_rows(vuln),
            current_description=_esc(vuln.get("description") or ""),
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _detail_rows(vuln: dict) -> str:
    rows = []
    for f in ALL_FIELDS:
        if f == "description":
            continue  # rendered as the editable textarea
        v = vuln.get(f)
        if isinstance(v, (dict, list)):
            v = json.dumps(v, indent=2)
        rows.append(
            '<tr><th>{}</th><td><pre class="val">{}</pre></td></tr>'.format(
                f, _esc(v) if v is not None else '<span class="muted">(empty)</span>'
            )
        )
    return "\n".join(rows)


def _esc(v) -> str:
    return html.escape(str(v))


_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Vulnerability Console</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<main>
  <h1>Vulnerability Console</h1>
  <h2 id="vtitle">{title}</h2>

  <table>
    <tbody>
{rows}
    </tbody>
  </table>

  <section>
    <h3>Description <em>(session copy)</em></h3>
    <p>Edits are saved only in this temporary session. The Radar36 vulnerability is unchanged.
      Copy any text you want to keep before stopping the session.</p>
    <textarea id="description" rows="5" placeholder="Describe the vulnerability...">{current_description}</textarea>
    <button id="save">Save session copy</button>
    <p id="status" class="status"></p>
  </section>
</main>

<script>
const $ = (s) => document.querySelector(s);
$('#save').addEventListener('click', async () => {{
  const res = await fetch('api/set-description', {{
    method: 'POST',
    headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{description: $('#description').value}}),
  }});
  const data = await res.json();
  $('#status').textContent = res.ok
    ? 'Session copy saved. Radar36 is unchanged.'
    : 'Failed: ' + JSON.stringify(data.error || data);
  if (res.ok) $('#status').className = 'status ok';
  else $('#status').className = 'status err';
}});
</script>
</body>
</html>
"""

_CSS = """\
body{font-family:system-ui,sans-serif;margin:2rem auto;padding:0 1rem;max-width:760px;box-sizing:border-box;overflow-wrap:anywhere;color:#1f2430;line-height:1.5}
h1{font-size:1.5rem}h2{color:#444}h3{margin-top:2rem}
table{border-collapse:collapse;table-layout:fixed;width:100%}th,td{border:1px solid #ddd;padding:.5rem;text-align:left;vertical-align:top}
th{width:clamp(6rem,30%,12rem);background:#f6f7f9}.val{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;font-size:.85rem}
.muted{color:#999}textarea{width:100%;max-width:100%;box-sizing:border-box;font:inherit;padding:.5rem}
button{margin-top:.5rem;padding:.5rem 1rem;background:#0a6cff;color:#fff;border:0;border-radius:4px;cursor:pointer}
.status{margin-top:.5rem;min-height:1.2rem}.ok{color:#0a7d33}.err{color:#c62828}
"""


def main():
    signal.signal(signal.SIGTERM, lambda _signal, _frame: sys.exit(0))
    with ThreadingHTTPServer(("0.0.0.0", PORT), Handler) as server:
        server.daemon_threads = False
        server.serve_forever()


if __name__ == "__main__":
    main()
