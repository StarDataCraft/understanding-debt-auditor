"""One question about the latest change, asked by a terminal or an AI assistant instead of a report."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from . import audit as A
from .assess import Assessor
from .evidence import Store

# Answered by choosing options, with the outcome already measured by running code.
QUICK = ("prediction", "assumption-removal")
NOTHING = "UDA found no question it can check about this change. That does not mean the change is safe or understood."


def _git(repo: Path, *args: str, ok=(0,)) -> subprocess.CompletedProcess:
    env = {"PATH": os.environ.get("PATH", ""), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
    r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-C", str(repo), *args], capture_output=True, env=env, timeout=120)
    if r.returncode not in ok:
        raise ValueError(f"git {args[0]} failed: {r.stderr.decode(errors='replace').strip()[:300]}")
    return r


def audit_change(repo: str | Path, since: str | None = None, *, python: str, budget: int = 3, allow_weak: bool = False, progress=lambda *_: None) -> dict | None:
    """Audit the difference between a revision and the working tree. None if nothing changed. The repository is not modified."""
    repo = Path(repo).expanduser().resolve()
    root = Path(_git(repo, "rev-parse", "--show-toplevel").stdout.decode().strip())
    if since is None:
        dirty = _git(root, "diff", "--quiet", "--no-ext-diff", "HEAD", "--", ok=(0, 1)).returncode
        since = "HEAD" if dirty else "HEAD~1"
    base = _git(root, "rev-parse", "--verify", "--end-of-options", since + "^{commit}").stdout.decode().strip()
    if since not in ("HEAD", "HEAD~1"):
        base = _git(root, "merge-base", base, "HEAD").stdout.decode().strip()
    diff = _git(root, "diff", "--binary", "--no-ext-diff", "--no-textconv", "--no-color", "--src-prefix=a/", "--dst-prefix=b/", base, "--").stdout
    if not diff.strip():
        return None
    name = f"{root.name}-change"
    folder = A.project_dir(name)
    folder.mkdir(parents=True, exist_ok=True)
    patch = folder / "change.diff"
    patch.write_bytes(diff)
    with tempfile.TemporaryDirectory(prefix="uda-base-") as tmp:
        _git(root, "clone", "-q", "--shared", "--no-checkout", str(root), tmp + "/base")
        _git(Path(tmp, "base"), "checkout", "-q", "--detach", base)
        return A.run_audit(Path(tmp, "base"), name=name, python=python, budget=budget, allow_weak=allow_weak, patch=patch, quick=True, progress=progress)


def why_none(a: Assessor) -> str:
    if any(e["type"] in QUICK for e in a.audit["experiments"]):
        return "You have already attempted every quick question about this change."
    return " ".join(filter(None, [NOTHING, a.audit["baseline"].get("reason")]))


def pick(a: Assessor) -> dict | None:
    """The most valuable quick experiment not attempted yet."""
    done = {x["exp_id"] for x in a.store.attempts(a.project)}
    order = {r["decision"].id: i for i, r in enumerate(a.queue())}
    left = [e for e in a.audit["experiments"] if e["type"] in QUICK and e["id"] not in done and a.store.exposure(a.project, e["id"]) < 3]
    return min(left, key=lambda e: (order.get(e["decision_id"], len(order)), QUICK.index(e["type"]), e["id"]), default=None)


def question_for_change(repo, since, store: Store, **options) -> tuple[Assessor | None, dict | None]:
    au = audit_change(repo, since, **options)
    if au is None:
        return None, None
    a = Assessor(au, store)
    return a, pick(a)
