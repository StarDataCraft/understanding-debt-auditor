"""The pipeline: ingest -> extract -> verify -> score -> experiments -> saved audit."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, docs, experiments, extract, graph as dgraph, ingest, score, verify
from .callgraph import CallGraph
from .evidence import home
from .model import Decision, claim_from_dict, decision_from_dict, to_dict

TOP_IN_GRAPH = 15


def project_dir(name: str) -> Path:
    return home() / "projects" / re.sub(r"[^\w.-]", "_", name)


def _provenance(root: Path) -> dict:
    env = {"PATH": os.environ.get("PATH", ""), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    try:
        def git(*a):
            return subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(root), *a], capture_output=True, text=True, env=env, timeout=10)
        r = git("rev-parse", "HEAD")
        if r.returncode == 0:
            url = git("config", "--get", "remote.origin.url").stdout.strip()
            return {"commit": r.stdout.strip(), "origin": re.sub(r"//[^/@]*@", "//", url)}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {"commit": None, "origin": None}


def patch_lines(diff: str) -> dict[str, set[int]]:
    """Line numbers a unified diff adds, by new-side path."""
    out: dict[str, set[int]] = {}
    cur, n, left = None, 0, 0
    for ln in diff.splitlines():
        if left <= 0 and ln.startswith("+++ "):
            p = ln[4:].split("\t")[0].strip()
            cur = None if p == "/dev/null" else re.sub(r"^b/", "", p)
            if cur:
                out.setdefault(cur, set())
        elif m := re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", ln):
            n, left = int(m.group(1)), int(m.group(2) or 1)
        elif left > 0 and cur:
            if ln.startswith("+"):
                out[cur].add(n); n += 1; left -= 1
            elif not ln.startswith(("-", "\\")):
                n += 1; left -= 1
    return out


def apply_patch(root: Path, patch: Path, name: str) -> tuple[Path, dict[str, set[int]]]:
    dst = project_dir(name) / "patched"
    shutil.rmtree(dst, ignore_errors=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    from .sandbox import copy_project
    copy_project(root, dst)
    env = {"PATH": os.environ.get("PATH", ""), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CEILING_DIRECTORIES": str(dst.parent)}
    r = subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch.resolve())], cwd=dst, capture_output=True, text=True, env=env)
    if r.returncode:
        raise ValueError(f"The patch does not apply: {r.stderr.strip()[:300]}")
    return dst, patch_lines(patch.read_text(encoding="utf-8", errors="replace"))


def run_audit(root: str | Path, *, name: str | None = None, python: str = sys.executable, budget: int = 40, execute: bool = True,
              allow_weak: bool = False, patch: Path | None = None, supplied_tests: Path | None = None, packs: list[Path] = (),
              test_args: tuple[str, ...] = (), quick: bool = False, progress=lambda *_: None) -> dict:
    root = Path(root).resolve()
    name = name or (root.stem if root.is_file() else root.name)
    source, t0, changed = root, time.time(), None
    prov = _provenance(root if root.is_dir() else root.parent)
    if patch:
        root, changed = apply_patch(root, patch, name)
    art = ingest.load(root, name)
    cg = CallGraph(art)
    decisions = extract.extract(art, cg, conditions=changed is not None)
    docs.attach_rationale(art, decisions)
    decisions += docs.extract_doc_decisions(art)
    claims = docs.extract_claims(art)
    unread: list[str] = []
    if changed is not None:
        for d in decisions:
            d.changed_by_patch = bool(changed.get(d.loc.file, set()) & set(range(d.loc.line, d.loc.end_line + 1)))
        decisions = [d for d in decisions if d.changed_by_patch]
        touched = [f for f in cg.funcs.values() if changed.get(f.file, set()) & set(range(f.node.lineno, f.node.end_lineno + 1))]
        inner = [f for f in touched if not any(o.file == f.file and o.qualname.startswith(f.qualname + ".") for o in touched)]
        unread = [f"{f.file}:{f.node.lineno} {f.qualname}" for f in inner
                  if not any(d.loc.file == f.file and f.node.lineno <= d.loc.line <= f.node.end_lineno for d in decisions)]
        claims = [c for c in claims if c.loc.line in changed.get(c.loc.file, set())]
    score.attach_reach(decisions, cg, art.tests)
    score.score(decisions, cg, draws=1)                 # provisional order decides what gets measured

    runner = verify.Runner(art, python, allow_weak, test_args)
    runner.quick = quick
    if supplied_tests:
        runner.supplied_tests = ("test_uda_supplied.py", supplied_tests.read_text(encoding="utf-8"))
    # Only decisions UDA can change use up the measuring budget.
    can = [d for d in decisions if d.executable and d.mutations]
    chosen = can[:budget]
    if not execute:
        base = {"ok": False, "reason": "Execution was turned off for this audit."}
    elif not any(d.executable for d in chosen):
        base = {"ok": False, "reason": "UDA recognised no decision that it can test here."}
    else:
        base = verify.baseline(runner, chosen)
    base["edges_added"] = cg.add_observed(base["run"].get("edges", [])) if base["ok"] else 0
    score.attach_reach(decisions, cg, art.tests)
    verify.verify(runner, chosen, base, progress=progress)
    if execute and any(d.executable for d in chosen):
        base["docs_observed"] = verify.observe_docs(runner, chosen)
    skipped_by_budget = {d.id for d in can[budget:]}
    verify.verify(runner, [d for d in decisions if d not in chosen and d.id not in skipped_by_budget], base)
    for d in can[budget:]:
        d.verification = {"status": "unknown", "detail": f"Not measured: outside the budget of {budget} decisions."}
    score.score(decisions, cg)
    exps, sealed = experiments.generate(art, cg, decisions[:max(budget, 60)])
    for p in packs:
        e, s = experiments.load_pack(p, decisions)
        exps, sealed = exps + e, sealed | s
    seen, top = set(), []
    for d in decisions:
        if score.sibling_key(d) not in seen:
            seen.add(score.sibling_key(d))
            top.append(d)
    prev = load(name, missing_ok=True)
    out = {
        "schema": 1, "uda_version": __version__, "project": name, "root": str(root), "source": str(source), "python": python, "created": time.time(),
        "provenance": prov, "seconds": round(time.time() - t0, 1), "test_args": list(test_args),
        "supplied_tests": str(supplied_tests.resolve()) if supplied_tests else None, "allow_weak": allow_weak,
        "patch": str(patch.resolve()) if patch else None,
        "counts": {"source_files": len(art.source), "test_files": len(art.tests), "documents": len(art.docs), "functions": len(cg.funcs),
                   "decisions": len(decisions), "claims": len(claims), "measured": sum(bool(d.verification.get("runs")) for d in decisions)},
        "baseline": {k: base.get(k) for k in ("ok", "reason", "isolation", "note", "nondeterministic_calls", "docs_observed", "edges_added")} | {"passed": len(base.get("passed", [])),
                     "skipped": sum(o == "skipped" for o in base.get("run", {}).get("tests", {}).values())},
        "unrecognised_changes": unread, "skipped": art.skipped, "modules": _modules(art, cg, decisions), "decisions": [to_dict(d) for d in decisions], "claims": [to_dict(c) for c in claims],
        "graph": dgraph.build(art, cg, top[:TOP_IN_GRAPH], claims), "experiments": [experiments.as_dict(e) for e in exps],
        "weights": score.WEIGHTS, "factor_meaning": score.FACTOR_MEANING, "evolution": _evolution(prev, decisions),
    }
    out, sealed = ingest.redact_all(out), ingest.redact_all(sealed)      # traced arguments can hold credentials too
    d = project_dir(name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "sealed_answers.json").write_text(json.dumps(sealed, indent=1), encoding="utf-8")
    (d / "audit.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def _modules(art, cg, decisions) -> list[dict]:
    uses: dict[str, set[str]] = {}
    for a, outs in cg.calls.items():
        for b in outs:
            ma, mb = a.split(":")[0], b.split(":")[0]
            if ma != mb:
                uses.setdefault(ma, set()).add(mb)
    rows = []
    for f in art.source:
        ds = [d for d in decisions if d.loc.file == f.path]
        import ast
        doc = (ast.get_docstring(f.tree) or "").split("\n")[0]
        rows.append({"file": f.path, "module": f.module, "lines": len(f.lines), "uses": sorted(uses.get(f.module, ())), "decisions": len(ds),
                     "summary": doc[:160], "classes": [k.split(":")[1] for k in cg.classes if k.startswith(f.module + ":") and "." not in k.split(":")[1]][:12]})
    return sorted(rows, key=lambda r: -r["decisions"])


def _evolution(prev: dict | None, now: list[Decision]) -> dict | None:
    if not prev:
        return None
    old = {d["id"]: d for d in prev["decisions"]}
    new = {d.id: d for d in now}
    def brief(d):
        return {"id": d["id"] if isinstance(d, dict) else d.id, "title": d["title"] if isinstance(d, dict) else d.title}
    changed = [brief(new[i]) for i in new if i in old and new[i].fingerprint != old[i]["fingerprint"]]
    return {"since": prev["created"], "previous_commit": prev["provenance"]["commit"], "added": [brief(d) for i, d in new.items() if i not in old],
            "removed": [brief(d) for i, d in old.items() if i not in new], "code_changed": changed}


def load(name: str, missing_ok: bool = False) -> dict | None:
    p = project_dir(name) / "audit.json"
    if not p.exists():
        if missing_ok:
            return None
        have = sorted(x.parent.name for x in (home() / "projects").glob("*/audit.json"))
        raise FileNotFoundError(f"No audit called {name!r}. " + (f"Saved audits: {', '.join(have)}." if have else "Run `uda audit PATH` first."))
    return json.loads(p.read_text(encoding="utf-8"))


def sealed(name: str) -> dict:
    return json.loads((project_dir(name) / "sealed_answers.json").read_text(encoding="utf-8"))


def decisions_of(audit: dict) -> dict[str, Decision]:
    return {d["id"]: decision_from_dict(d) for d in audit["decisions"]}


def claims_of(audit: dict):
    return [claim_from_dict(c) for c in audit["claims"]]


def runner_of(audit: dict) -> verify.Runner:
    r = verify.Runner(ingest.load(audit["root"], audit["project"]), audit["python"], audit["allow_weak"], tuple(audit["test_args"]))
    if audit["supplied_tests"]:
        r.supplied_tests = ("test_uda_supplied.py", Path(audit["supplied_tests"]).read_text(encoding="utf-8"))
    return r
