"""Measure whether a project's own tests would notice a decision changing.

For each decision UDA changes one thing in a copy, reruns the tests, and
compares outcomes and traced return values with an unchanged run.

  detected      at least one passing test fails when the decision changes
  silent        a traced return value changed, yet every test still passed
  no-effect     the code ran, but no traced value changed (maybe equivalent)
  not-reached   no test executed the decision
  unknown       could not be measured (no mutation, tests do not run, ...)
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import sandbox
from .ingest import Artifact
from .model import Decision, Mutation

PLUGIN = Path(__file__).with_name("trace_plugin.py")


@dataclass
class Runner:
    art: Artifact
    python: str = sys.executable
    allow_weak: bool = False
    test_args: tuple[str, ...] = ()
    timeout: float = 120
    supplied_tests: tuple[str, str] | None = None     # (file name, text) given by the user, used instead of the project's own

    def apply(self, work: Path, m: Mutation | None) -> None:
        if m is None:
            return
        f = next(f for f in self.art.py if f.path == m.file)
        if f.text[m.start:m.end] != m.original:
            raise ValueError("The project changed since the audit. Run `uda audit` again.")
        (work / m.file).write_text(f.text[:m.start] + m.replacement + f.text[m.end:], encoding="utf-8", newline="")

    def pytest(self, functions=(), lines=(), mutation: Mutation | None = None, extra_file: tuple[str, str] | None = None,
               timeout: float | None = None) -> dict:
        with sandbox.workspace(self.art.root) as ws:
            work = ws / "work"
            self.apply(work, mutation)
            plug = ws / "tmp" / "plugin"
            plug.mkdir()
            shutil.copy(PLUGIN, plug / "uda_trace_plugin.py")
            args = list(self.test_args)
            extra_file = extra_file or self.supplied_tests
            if extra_file:
                (work / extra_file[0]).write_text(extra_file[1], encoding="utf-8")
                args = [extra_file[0]]
            cfg = {"root": str(work), "functions": [list(x) for x in functions], "lines": [list(x) for x in lines], "out": str(ws / "tmp" / "trace.json")}
            cmd = [self.python, "-m", "pytest", "-q", "-p", "uda_trace_plugin", "-p", "no:cacheprovider", "-p", "no:randomly", "-p", "no:xdist", *args]
            res = sandbox.run(ws, cmd, env={"UDA_TRACE": json.dumps(cfg)}, timeout=timeout or self.timeout, allow_weak=self.allow_weak)
            try:
                data = json.loads((ws / "tmp" / "trace.json").read_text())
            except (OSError, ValueError):
                data = {"tests": {}, "calls": [], "lines": [], "errors": {}, "files_loaded": [], "exit": res.code}
            data |= {"timed_out": res.timed_out, "isolation": res.isolation, "tail": res.out[-1500:]}
            return data


def _key(c: dict) -> tuple:
    return c["test"], c["fn"], c["i"]


def _seen(c: dict) -> str:
    return c.get("exc") and f"raises {c['exc']}" or c.get("ret", "(did not return)")


def stable_calls(a: dict, b: dict) -> dict[tuple, dict]:
    """Calls whose inputs and results agree across two unchanged runs."""
    other = {_key(c): c for c in b["calls"]}
    return {_key(c): c for c in a["calls"] if _key(c) in other and _seen(c) == _seen(other[_key(c)]) and c["args"] == other[_key(c)]["args"]
            and "(did not return)" != _seen(c)}


def without(text: str, name: str) -> str:
    """Drop `name=value` from printed object state: the changed attribute itself is not an effect."""
    return re.sub(rf"\b_*{re.escape(name)}=(?:'[^']*'|\"[^\"]*\"|[^,()\[\]]*)(?:, )?", "", text) if name else text


def relation(base: dict, new: dict, name: str = "") -> str:
    be, ne = "exc" in base, "exc" in new
    if ne:
        return "same" if be and base["exc"] == new["exc"] else "raises"
    if be:
        return "stops raising"
    if _seen(base) == _seen(new) or "self is now" in _seen(base) and without(_seen(base), name) == without(_seen(new), name):
        return "same"
    x, y = base.get("num"), new.get("num")
    if x and y and len(x) == len(y):
        up, down = any(q > p for p, q in zip(x, y)), any(q < p for p, q in zip(x, y))
        return "mixed" if up and down else "higher" if up else "lower" if down else "same"
    return "different"


def compare(stable: dict[tuple, dict], mutant: dict, name: str = "") -> list[dict]:
    """Pair traced calls. Only the same position in the same test is compared."""
    new = {_key(c): c for c in mutant["calls"]}
    out = []
    for k, c in stable.items():
        if k in new:
            out.append({"test": k[0], "fn": k[1].split("|")[2], "args": c["args"], "before": _seen(c), "after": _seen(new[k]),
                        "relation": relation(c, new[k], name)})
    return out


def baseline(runner: Runner, decisions: list[Decision]) -> dict:
    if not runner.art.tests and not runner.supplied_tests:
        return {"ok": False, "reason": "The project has no recognisable tests."}
    fns = sorted({tuple(o) for d in decisions for o in d.observers})
    lines = sorted({(d.loc.file, d.loc.line, d.loc.end_line) for d in decisions})
    one, two = runner.pytest(fns, lines), runner.pytest(fns, lines)
    passed = sorted(t for t, o in one["tests"].items() if o == "passed" and two["tests"].get(t) == "passed")
    if not passed:
        msg = next(iter(one["errors"].values()), one["tail"])
        lines = [ln.strip() for ln in msg.strip().splitlines() if ln.strip()]
        return {"ok": False, "reason": "No test passes before any change: " + (lines[-1][:300] if lines else "no output"), "isolation": one["isolation"]}
    if one.get("collection_failed"):
        note = f"Some test files could not be loaded: {', '.join(list(one['errors'])[:3])}"
    else:
        note = ""
    return {"ok": True, "passed": passed, "stable": stable_calls(one, two), "run": one, "lines": set(one["lines"]) | set(two["lines"]),
            "isolation": one["isolation"], "note": note, "nondeterministic_calls": len(one["calls"]) - len(stable_calls(one, two))}


def reached(d: Decision, base: dict) -> bool:
    if d.name:          # defaults and constants take effect wherever they are read
        # If other code reads the value, storing it in __init__ alone does not count.
        users = [o for o in d.observers if not o[2].endswith("__init__")] or d.observers
        want = {"|".join(map(str, o)) for o in users}
        return any(c["fn"] in want for c in base["run"]["calls"])
    return any(f"{d.loc.file}:{ln}" in base["lines"] for ln in range(d.loc.line, d.loc.end_line + 1))


def verify(runner: Runner, decisions: list[Decision], base: dict, workers: int = 2, progress=lambda *_: None) -> None:
    """Fill decision.verification for every decision given."""
    if not base["ok"]:
        for d in decisions:
            d.verification = {"status": "unknown", "detail": base["reason"]}
        return
    loaded = set(base["run"]["files_loaded"])

    def one(job: tuple[Decision, Mutation]) -> tuple[Decision, Mutation, dict]:
        d, m = job
        res = runner.pytest([tuple(o) for o in d.observers], [(d.loc.file, d.loc.line, d.loc.end_line)], m)
        return d, m, res

    jobs = []
    for d in decisions:
        if not d.executable:
            d.verification = {"status": "unknown", "detail": "This decision is prose or a notebook cell; nothing was executed."}
        elif not d.mutations:
            d.verification = {"status": "unknown", "detail": "UDA has no safe automatic change for this kind of decision."}
        elif d.loc.file not in loaded:
            d.verification = {"status": "not-reached", "detail": "No test imports this file.", "runs": []}
        else:
            d.verification = {"runs": []}
            jobs += [(d, m) for m in d.mutations[:2]]
    done = 0
    with ThreadPoolExecutor(workers) as ex:
        for d, m, res in ex.map(one, jobs):
            done += 1
            progress(done, len(jobs), d.title)
            fails = sorted(t for t in base["passed"] if res["tests"].get(t) != "passed")
            broke = res["timed_out"] or res.get("collection_failed") or (not res["tests"] and bool(base["passed"]))
            pairs = compare(base["stable"], res, d.name)
            changed = [p for p in pairs if p["relation"] != "same"]
            ran = reached(d, base)
            if broke:
                status = "detected"
            elif fails:
                status = "detected"
            elif changed:
                status = "silent"
            else:
                status = "no-effect" if ran else "not-reached"
            d.verification["runs"].append({
                "mutation": m.id, "label": m.label, "status": status, "failing_tests": fails[:20], "n_failing": len(fails),
                "how": "timed out" if res["timed_out"] else "could not be imported" if broke else "",
                "errors": {t: res["errors"][t] for t in fails[:5] if t in res["errors"]}, "n_calls": len(pairs), "n_changed": len(changed),
                "pairs": _sample(pairs)})
    rank = {"silent": 0, "not-reached": 1, "no-effect": 2, "detected": 3}
    for d in decisions:
        runs = d.verification.get("runs")
        if runs:
            worst = min(runs, key=lambda r: rank[r["status"]])      # the least protected aspect
            d.verification |= {"status": worst["status"], "detail": _explain(worst), "isolation": base["isolation"]}


def _sample(pairs: list[dict], n: int = 24) -> list[dict]:
    """Keep a varied, bounded set: distinct inputs first, both changed and unchanged."""
    seen, out = set(), []
    for p in sorted(pairs, key=lambda p: (len(json.dumps(p["args"])) > 900, len(p["before"]))):
        k = (p["fn"], json.dumps(p["args"]), p["relation"])
        if k not in seen:
            seen.add(k)
            out.append(p)
    changed = [p for p in out if p["relation"] != "same"][: n * 2 // 3]
    return changed + [p for p in out if p["relation"] == "same"][: n - len(changed)]


def _explain(r: dict) -> str:
    lab = r["label"]
    if r["status"] == "detected":
        return f"Changing it ({lab}) " + (f"made the suite {'hang' if r['how'] == 'timed out' else 'fail to load'}." if r["how"] else f"made {r['n_failing']} test(s) fail.")
    if r["status"] == "silent":
        return f"Changing it ({lab}) altered {r['n_changed']} of {r['n_calls']} traced results, and every test still passed."
    if r["status"] == "no-effect":
        return (f"Tests run this code, but changing it ({lab}) altered nothing. Either no test covers a case where the two "
                "versions differ, or no such case exists.")
    return f"No test reaches this code, so changing it ({lab}) goes unnoticed."


def failing_line(msg: str) -> str:
    return re.sub(r"\s+", " ", msg.split("\n")[0])[:200]
