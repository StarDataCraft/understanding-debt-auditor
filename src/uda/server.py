"""Local interface. Binds to 127.0.0.1 and requires a per-run token for every action."""
from __future__ import annotations

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import audit as A, report
from .assess import Assessor
from .evidence import Store


def make(project: str, port: int = 8765, db=None) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(24)
    A.load(project)

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _ok_host(self) -> bool:            # blocks DNS rebinding
            return self.headers.get("Host", "") in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

        def _send(self, code: int, body: str, kind="application/json"):
            raw = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if not self._ok_host() or self.path != "/":
                return self._send(404, '{"error": "not found"}')
            store = Store(db)
            try:
                self._send(200, report.html(Assessor(A.load(project), store), token), "text/html")
            finally:
                store.close()

        def do_POST(self):
            if not self._ok_host() or not secrets.compare_digest(self.headers.get("X-UDA-Token", ""), token):
                return self._send(403, '{"error": "forbidden"}')
            size = int(self.headers.get("Content-Length") or 0)
            if size > 200_000:
                return self._send(413, '{"error": "too large"}')
            store = Store(db)
            try:
                q = json.loads(self.rfile.read(size))
                a = Assessor(A.load(project), store)
                act = q.get("action")
                if act == "submit":
                    ans = q["answer"]
                    if isinstance(ans, dict):
                        raise ValueError("Use the command line to check a repaired folder.")
                    out = a.submit(q["id"], ans, q.get("confidence"), str(q.get("reason", ""))[:4000])
                elif act == "hint":
                    out = {"feedback": a.hint(q["id"])}
                elif act == "reveal":
                    out = {"feedback": a.reveal(q["id"])["text"]}
                elif act == "note":
                    store.note(project, str(q["text"])[:10_000], "question" if q.get("kind") == "question" else "note")
                    out = {}
                elif act == "explain":
                    out = a.explain(q["id"], str(q["text"]), str(q["affects"]), str(q["falsifier"]))
                else:
                    raise ValueError("unknown action")
                self._send(200, json.dumps({"result": out, "data": report.payload(a) | {"live": True, "token": token}}))
            except (KeyError, ValueError, TypeError, RuntimeError) as e:
                self._send(400, json.dumps({"error": str(e.args[0] if e.args else e)}))
            finally:
                store.close()

    return ThreadingHTTPServer(("127.0.0.1", port), H), token
