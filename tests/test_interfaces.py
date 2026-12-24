"""CLI, local server and model adapter."""
import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from conftest import by, exp, write
from uda import audit as A, llm, report
from uda.assess import Assessor
from uda.cli import main
from uda.evidence import Store
from uda.server import make

OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@pytest.fixture
def server(audit, tmp_path):
    srv, token = make("shop", 0, tmp_path / "e.db")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/", token
    srv.shutdown()
    srv.server_close()


def post(url, body, **head):
    return json.load(OPEN.open(urllib.request.Request(url, json.dumps(body).encode(), head)))


def test_server_refuses_strangers(server):
    url, token = server
    with pytest.raises(urllib.error.HTTPError, match="403"):
        post(url, {"action": "note", "text": "x"})
    with pytest.raises(urllib.error.HTTPError, match="403"):
        post(url, {"action": "note", "text": "x"}, **{"X-UDA-Token": token, "Host": "evil.test"})
    with pytest.raises(urllib.error.HTTPError, match="404"):
        OPEN.open(urllib.request.Request(url, headers={"Host": "evil.test"}))


def test_server_round_trip(server, audit):
    url, token = server
    a = Assessor(audit, Store(":memory:"))
    e = exp(a, by(a, name="rate"), "prediction")
    h = {"X-UDA-Token": token}
    assert "UDA_DATA" not in OPEN.open(url).read().decode()
    r = post(url, {"action": "submit", "id": e["id"], "answer": a.sealed[e["id"]]["answers"], "confidence": 70, "reason": "it multiplies"}, **h)
    assert r["result"]["outcome"] == "correct" and len(r["data"]["attempts"]) == 1 and len(r["data"]["notes"]) == 2
    with pytest.raises(urllib.error.HTTPError, match="400"):
        post(url, {"action": "submit", "id": e["id"], "answer": {"dir": "/"}}, **h)


def test_project_text_cannot_break_out_of_the_page(home, tmp_path):
    evil = "</script><script>alert(1)</script>"
    root = write(tmp_path / "evil", {"m.py": f'def f(k="{evil}"):\n    return k\n', "README.md": f"This is always safe {evil} to open here.\n"})
    A.run_audit(root, name="evil", execute=False)
    html = report.html(Assessor(A.load("evil"), Store(":memory:")))
    assert evil not in html and html.count("</script>") == 2


def test_cli_flow(home, audit, capsys):
    a = Assessor(audit, Store(":memory:"))
    e = exp(a, by(a, name="rate"), "prediction")
    run = lambda *x: (main(["-p", "shop", *x]), capsys.readouterr())
    assert "No evidence recorded" in run("evidence")[1].out
    code, out = run("do", e["id"], "--answer", ",".join(a.sealed[e["id"]]["answers"]), "--confidence", "80", "--reason", "scales")
    assert code == 0 and "Correct." in out.out
    assert "causal" in run("evidence")[1].out and "scales" in run("notebook")[1].out
    for c in (["queue"], ["session", "10"], ["show", by(a, name="rate").id], ["graph"], ["experiments"], ["explain-model"]):
        code, out = run(*c)
        assert code == 0 and out.out
    code, out = run("show", "zzz")
    assert code == 2 and "No decision matches" in out.err
    assert main(["-p", "nope", "queue"]) == 2


def test_remote_model_needs_explicit_consent():
    with pytest.raises(PermissionError):
        llm.ChatEndpoint("https://api.example.com/v1", "m")
    assert not llm.is_local("http://localhost.evil.com/v1")
    llm.ChatEndpoint("https://api.example.com/v1", "m", allow_remote=True)


def test_local_model_adapter(a, monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    got = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x): pass
        def do_POST(self):
            got.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = b'{"choices": [{"message": {"content": "Q1?"}}]}'
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    out = llm.challenge(by(a, name="rate"), llm.ChatEndpoint(f"http://127.0.0.1:{srv.server_port}/v1", "tiny"))
    srv.shutdown(); srv.server_close()
    assert out == "Q1?" and "untrusted data" in got["messages"][0]["content"] and a.store.attempts() == []
