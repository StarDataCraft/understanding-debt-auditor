"""The question about the latest change, in a terminal and through an assistant."""
import json
import os
import subprocess
import sys

from pathlib import Path

import pytest

from conftest import FILES, write
from uda import ask, mcp_server, sandbox
from uda.evidence import Store

needs_sandbox = pytest.mark.skipif(not sandbox.available(), reason="needs Linux namespaces")


def git(d, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C", str(d), *a], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(home, tmp_path):
    d = write(tmp_path / "shop_repo", FILES)
    git(d, "init", "-q")
    git(d, "add", ".")
    git(d, "commit", "-qm", "a")
    p = d / "shop" / "price.py"
    p.write_text(p.read_text().replace("return self.bonus * years", "return self.bonus * years if years or self.bonus else 0"))
    git(d, "commit", "-qam", "b")
    return d


@needs_sandbox
def test_asks_about_the_change_and_leaves_the_repository_alone(repo):
    before = git(repo, "status", "--porcelain"), git(repo, "worktree", "list"), git(repo, "rev-parse", "HEAD")
    a, e = ask.question_for_change(repo, None, Store(":memory:"), python=sys.executable)
    assert e["type"] in ask.QUICK and "loyalty" in e["title"]
    assert before == (git(repo, "status", "--porcelain"), git(repo, "worktree", "list"), git(repo, "rev-parse", "HEAD"))


@needs_sandbox
def test_uncommitted_work_comes_first(repo):
    p = repo / "shop" / "price.py"
    p.write_text(p.read_text().replace("if amount < 0:", "if amount < 0 or self.rate is None:"))
    a, e = ask.question_for_change(repo, None, Store(":memory:"), python=sys.executable)
    assert {d.loc.symbol for d in a.decisions.values()} == {"Pricer.total"}


def test_no_change_and_bad_revision(repo):
    assert ask.audit_change(repo, "HEAD", python=sys.executable) is None
    for bad in ("no-such-branch", "--output=/tmp/x"):
        with pytest.raises(ValueError, match="git rev-parse failed"):
            ask.audit_change(repo, bad, python=sys.executable)


@needs_sandbox
def test_assistant_gets_no_answer_before_an_attempt(repo):
    store = Store(":memory:")

    def rpc(name, **args):
        r = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, store, sys.executable)["result"]
        return r["content"][0]["text"], r["isError"]
    q, bad = rpc("uda_question", repository=str(repo))
    assert not bad and "word for word" in q
    project, eid = (next(ln.split(": ")[1] for ln in q.splitlines() if ln.startswith(k + ": ")) for k in ("project", "id"))
    from uda import audit as A
    sealed = A.sealed(project)[eid]
    n = len(sealed["answers"])
    assert "observed:" not in q and not store.attempts()
    assert "No evidence" in rpc("uda_evidence", project=project)[0]
    a, bad = rpc("uda_answer", project=project, id=eid, answers=sealed["answers"], confidence=60)
    assert not bad and "Correct" in a and "observed:" in a
    assert len(store.attempts()) == 1 and n
    assert rpc("uda_question", repository="/nonexistent")[1] and rpc("nope")[1]


def test_protocol_over_stdio(home):
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "bogus"}, []]
    r = subprocess.run([sys.executable, "-m", "uda", "mcp"], input="\n".join(map(json.dumps, msgs)) + "\nnot json\n", capture_output=True, text=True, timeout=60,
                       env={**os.environ, "PYTHONPATH": str(Path(__file__).parent.parent / "src")})      # also works without installing UDA
    out = [json.loads(x) for x in r.stdout.splitlines()]
    assert [o["id"] for o in out] == [1, 2, 3, None, None]
    assert {t["name"] for t in out[1]["result"]["tools"]} == {"uda_question", "uda_answer", "uda_hint", "uda_evidence"}


@needs_sandbox
def test_binary_and_non_utf8_files_do_not_stop_the_question(repo):
    """Found on pull request 2: a PDF in the change made the patch impossible to apply."""
    (repo / "logo.png").write_bytes(bytes(range(256)) * 8)
    (repo / "old.txt").write_bytes("caf\u00e9\n".encode("latin-1"))
    git(repo, "add", ".")
    a, e = ask.question_for_change(repo, "HEAD~1", Store(":memory:"), python=sys.executable)
    assert e and "loyalty" in e["title"]


@needs_sandbox
def test_pull_request_script_accepts_binary_files(repo, tmp_path):
    from pathlib import Path
    (repo / "logo.png").write_bytes(bytes(range(256)) * 8)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "c")
    out = tmp_path / "change.diff"
    line = next(x for x in Path(__file__).parents[1].joinpath("scripts/pr_question.sh").read_text().splitlines() if x.startswith("git diff"))
    subprocess.run(["bash", "-c", line], cwd=repo, check=True, env={"PATH": "/usr/bin:/bin", "base": git(repo, "rev-parse", "HEAD~1").strip(), "HEAD_SHA": "HEAD", "work": str(tmp_path)})
    git(repo, "checkout", "-q", "HEAD~1")
    git(repo, "apply", "--check", str(out))
