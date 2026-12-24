"""Grade attempts against observable outcomes and store the evidence."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import audit as A, sandbox, score, session, verify
from .evidence import Store
from .model import Decision


class Assessor:
    def __init__(self, audit: dict, store: Store):
        self.audit, self.store = audit, store
        self.project = audit["project"]
        self.decisions = A.decisions_of(audit)
        self.sealed = A.sealed(self.project)
        self.exps = {e["id"]: e for e in audit["experiments"]}

    # -- views ----------------------------------------------------------
    def queue(self) -> list[dict]:
        return score.queue(list(self.decisions.values()), lambda d: self.store.coverage(self.project, d))

    def plan(self, minutes: int) -> list[dict]:
        q = self.queue()
        return session.plan(session.candidates(self.project, self.decisions, self.audit["experiments"], self.sealed, self.store, q, self.audit["graph"]["edges"]), minutes)

    def exp(self, exp_id: str) -> dict:
        hits = [e for i, e in self.exps.items() if i.startswith(exp_id)]
        if len(hits) != 1:
            raise KeyError(f"{'No' if not hits else 'More than one'} experiment matches {exp_id!r}.")
        return hits[0]

    def decision(self, ref: str) -> Decision:
        hits = [d for i, d in self.decisions.items() if i.startswith(ref) or str(d.loc) == ref]
        if len(hits) != 1:
            raise KeyError(f"{'No' if not hits else 'More than one'} decision matches {ref!r}.")
        return hits[0]

    def view(self, e: dict) -> dict:
        """The experiment as the user may see it: hints only up to the level already requested."""
        lvl = self.store.exposure(self.project, e["id"])
        past = [a for a in self.store.attempts(self.project) if a["exp_id"] == e["id"]]
        return {**e, "hints": e["hints"][: min(lvl, 2)], "n_hints": len(e["hints"]), "help_used": lvl, "attempts": len(past),
                "last_outcome": past[-1]["outcome"] if past else None}

    # -- help -----------------------------------------------------------
    def hint(self, exp_id: str) -> str:
        e = self.exp(exp_id)
        lvl = min(self.store.exposure(self.project, e["id"]), 2)
        if lvl >= len(e["hints"]):
            return "There are no more hints. `uda reveal` shows the answer."
        self.store.expose(self.project, e["id"], lvl + 1)
        return e["hints"][lvl]

    def reveal(self, exp_id: str) -> dict:
        e = self.exp(exp_id)
        self.store.expose(self.project, e["id"], 3)
        return self._truth(e)

    def _truth(self, e: dict) -> dict:
        s = self.sealed[e["id"]]
        if e["type"] in ("prediction", "assumption-removal"):
            return {"text": "\n".join(f"{i}. {o}  (observed: {a})" for i, (o, a) in enumerate(zip(
                [e["items"][k]["options"][x] for k, x in enumerate(s["answers"])], s["after"]), 1)) + f"\n\n{s['diff']}"}
        if e["type"] == "blast-radius":
            return {"text": "\n".join(f"{x}: {it['prompt']}" for x, it in zip(s["answers"], e["items"])) + f"\nBasis: {s['basis']}."}
        if e["type"] == "provenance":
            return {"text": "\n".join(f"{f}:{ln} ({'gives a reason' if r else 'mentions it'}) {t[:200]}" for f, ln, r, t in s["locations"]) or "UDA found no text about this choice."}
        if e["type"] == "failure-injection":
            return {"text": f"The fault is at {s['file']}:{s['line']} in {s['symbol']}.\n{s['diff']}"}
        if e["type"] == "replication":
            res = self._run_pack(s)
            return {"text": f"Observed: {e['items'][0]['options'][res['answer']]}\n{json.dumps(res['observations'])}\n{s['explain']}", "result": res}
        return {"text": f"The change is:\n{s['diff']}\nThere is no single right test. Any file that passes on the original and fails on the change is valid."}

    def _run_pack(self, s: dict) -> dict:
        with sandbox.workspace(self.audit["root"]) as ws:
            (ws / "tmp" / "probe.py").write_text(s["script"], encoding="utf-8")
            r = sandbox.run(ws, [self.audit["python"], str(ws / "tmp" / "probe.py")], timeout=60, allow_weak=self.audit["allow_weak"])
        try:
            return json.loads(r.out.strip().splitlines()[-1])
        except (ValueError, IndexError):
            raise RuntimeError(f"The experiment script failed: {r.out[-400:]}")

    # -- grading --------------------------------------------------------
    def submit(self, exp_id: str, answer, confidence: int | None = None, reason: str = "") -> dict:
        e = self.exp(exp_id)
        if confidence is not None and not 0 <= confidence <= 100:
            raise ValueError("Confidence is a percentage from 0 to 100.")
        d = self.decisions[e["decision_id"] or self.sealed[e["id"]]["decision_id"]]
        help_used = self.store.exposure(self.project, e["id"])
        if answer in ("skip", "unsure") or isinstance(answer, list) and answer and all(a == "unsure" for a in answer):
            kind = "skipped" if answer == "skip" else "unsure"
            self._save(e, d, answer, kind, None, confidence, reason, help_used)
            return {"outcome": kind, "feedback": "Skipped. Nothing is held against you." if kind == "skipped" else
                    "Recorded as uncertain, which is not the same as wrong. Ask for a hint, or come back to it.", "weight": 0}
        res = getattr(self, "_" + {"prediction": "choices", "assumption-removal": "choices", "blast-radius": "choices", "replication": "pack",
                                   "test-writing": "test", "counterexample": "test", "provenance": "prov", "failure-injection": "blind"}[e["type"]])(e, d, answer)
        if res.pop("record", True):
            saved = self._save(e, d, answer, res["outcome"], res.get("observed"), confidence, reason, help_used, res.get("score"))
            res |= saved
            if res["outcome"] in ("correct", "partial", "incorrect") and res.pop("shown", True):
                self.store.expose(self.project, e["id"], 3)
        res["state"] = self.store.coverage(self.project, d)["dimensions"].get(e["dimension"], {}).get("state")
        return res

    def _save(self, e, d, answer, outcome, observed, confidence, reason, help_used, score=None) -> dict:
        r = self.store.record(self.project, d, dimension=e["dimension"], exp_type=e["type"], exp_id=e["id"], answer=answer, outcome=outcome,
                              chance=e["chance"], observed=observed, confidence=confidence, reason=reason, hints=help_used, score=score)
        if reason:
            self.store.note(self.project, f"{e['title']} — my reasoning: {reason}", "prediction", d.id)
        if observed is not None and outcome in ("correct", "partial", "incorrect"):
            self.store.note(self.project, f"{e['title']} — {outcome}. Observed: {json.dumps(observed)[:600]}",
                            "correction" if outcome == "incorrect" else "observation", d.id)
        return {"weight": r["weight"], "delayed": r["delayed"], "transfer": r["transfer"]}

    def _choices(self, e, d, answer) -> dict:
        truth = self.sealed[e["id"]]["answers"]
        if not isinstance(answer, list) or len(answer) != len(truth):
            raise ValueError(f"This experiment needs {len(truth)} answers, in order.")
        for a, it in zip(answer, e["items"]):
            if a != "unsure" and a not in it["options"]:
                raise ValueError(f"{a!r} is not an option. Choose from: {', '.join(it['options'])}, unsure.")
        right = sum(a == t for a, t in zip(answer, truth))
        acc = right / len(truth)
        guess = sum(1 / len(it["options"]) for it in e["items"]) / len(truth)
        adj = max(0.0, (acc - guess) / (1 - guess))
        out = "correct" if acc == 1 else "partial" if acc >= 0.5 and adj > 0 else "incorrect"
        return {"outcome": out, "score": round(adj, 2), "observed": self.sealed[e["id"]].get("after") or truth,
                "feedback": f"{right} of {len(truth)} right.\n" + self._truth(e)["text"], "marks": [a == t for a, t in zip(answer, truth)]}

    def _pack(self, e, d, answer) -> dict:
        a = answer[0] if isinstance(answer, list) else answer
        if a not in e["items"][0]["options"]:
            raise ValueError(f"Choose from: {', '.join(e['items'][0]['options'])}.")
        t = self._truth(e)
        ok = a == t["result"]["answer"]
        return {"outcome": "correct" if ok else "incorrect", "observed": t["result"], "feedback": t["text"], "marks": [ok]}

    def _test(self, e, d, answer) -> dict:
        s = self.sealed[e["id"]]
        text = answer if isinstance(answer, str) else ""
        if text.strip().lower().startswith("equivalent"):
            if e["type"] != "counterexample":
                raise ValueError("UDA traced a real difference or found the code unreached, so `equivalent` does not apply here.")
            return {"outcome": "recorded", "feedback": "Recorded, not graded. UDA cannot prove two versions equivalent.", "observed": None}
        if "def test" not in text:
            raise ValueError("Send a pytest file with at least one `def test_…` function.")
        run = A.runner_of(self.audit)
        m = next(m for m in d.mutations if m.id == s["mutation"])
        orig = run.pytest(extra_file=("test_uda_attempt.py", text), timeout=60)
        if orig["exit"] != 0 or not orig["tests"]:
            msg = next(iter(orig["errors"].values()), orig["tail"][-400:])
            return {"outcome": "not yet", "record": False, "weight": 0, "feedback": f"Your test does not pass on the original code yet:\n{msg}\nNothing was recorded; edit it and try again."}
        new = run.pytest(extra_file=("test_uda_attempt.py", text), mutation=m, timeout=60)
        failed = [t for t, o in new["tests"].items() if o == "failed"]
        if not failed and not new["timed_out"] and new["tests"]:
            return {"outcome": "not yet", "record": False, "weight": 0, "feedback": "Your test passes on both versions, so it does not notice the change. Nothing was recorded; edit it and try again."}
        return {"outcome": "correct", "observed": {"original": "passes", "changed": [verify.failing_line(x) for x in new["errors"].values()] or "does not finish"},
                "feedback": "Your test passes on the original and fails on the change. Consider contributing it to the project."}

    def _prov(self, e, d, answer) -> dict:
        locs = self.sealed[e["id"]]["locations"]
        reasons = [x for x in locs if x[2]]
        a = str(answer).strip()
        if a.lower() == "none":
            if not reasons:
                more = " It is mentioned, but without a reason." if locs else ""
                return {"outcome": "correct", "observed": locs, "feedback": "UDA found no stated reason either." + more + " You are relying on an unexplained choice."}
            return {"outcome": "incorrect", "observed": locs, "feedback": "There is text that signals a reason. Judge whether it is one:\n" + self._truth(e)["text"]}
        m = re.fullmatch(r"(.+):(\d+)", a)
        if not m:
            raise ValueError("Answer with file:line, or `none`.")
        near = [x for x in locs if x[0].endswith(m.group(1)) and abs(x[1] - int(m.group(2))) <= 3]
        if near:
            return {"outcome": "correct" if near[0][2] or not reasons else "partial", "score": 0.5, "observed": near, "feedback": f"UDA indexed that passage too: {near[0][3][:300]}"}
        return {"outcome": "recorded", "observed": None, "feedback": "UDA has not indexed that line, so it cannot grade this. Your citation is kept in the record."}

    def _blind(self, e, d, answer) -> dict:
        s = self.sealed[e["id"]]
        if isinstance(answer, dict) and "dir" in answer:
            from . import ingest
            base = verify.Runner(ingest.load(self.audit["root"], self.project), self.audit["python"], self.audit["allow_weak"], tuple(self.audit["test_args"]))
            fixed = verify.Runner(ingest.load(answer["dir"], self.project), base.python, base.allow_weak, base.test_args)
            base.supplied_tests = fixed.supplied_tests = A.runner_of(self.audit).supplied_tests
            want = {t for t, o in base.pytest()["tests"].items() if o == "passed"}
            got = fixed.pytest()
            broken = sorted(t for t in want if got["tests"].get(t) != "passed")
            if broken:
                return {"outcome": "not yet", "record": False, "weight": 0, "feedback": f"{len(broken)} test(s) still fail, for example {broken[0]}. Nothing was recorded."}
            return {"outcome": "correct", "observed": {"repaired": True}, "feedback": "Your repaired copy passes the full suite.\n" + self._truth(e)["text"]}
        m = re.fullmatch(r"(.+):(\d+)", str(answer).strip())
        if not m:
            raise ValueError("Answer with file:line, or send a repaired folder with --dir.")
        same_file = s["file"].endswith(m.group(1)) or m.group(1).endswith(s["file"])
        if same_file and abs(int(m.group(2)) - s["line"]) <= 2:
            return {"outcome": "correct", "observed": {"line": s["line"]}, "feedback": self._truth(e)["text"]}
        if same_file and d.observers and self._in_symbol(d, int(m.group(2))):
            return {"outcome": "partial", "score": 0.5, "observed": {"line": s["line"]}, "feedback": "Right function, wrong line.\n" + self._truth(e)["text"]}
        self.store.expose(self.project, e["id"], min(2, self.store.exposure(self.project, e["id"]) + 1))
        return {"outcome": "incorrect", "shown": False, "observed": None, "feedback": "The fault is somewhere else. The answer is still hidden, so you can try again; each miss lowers the weight, as a hint would."}

    def _in_symbol(self, d: Decision, line: int) -> bool:
        from . import ingest
        from .callgraph import CallGraph
        g = CallGraph(ingest.load(self.audit["root"], self.project))
        return any(f.qualname == d.loc.symbol and f.node.lineno <= line <= f.node.end_lineno for f in g.funcs.values())

    def explain(self, ref: str, text: str, affects: str, falsifier: str) -> dict:
        """Free explanations are stored, with only the checkable part checked. They can never count as `demonstrated`."""
        d = self.decision(ref)
        names = {e.split(".")[-1] for e in d.entry_points} | set(d.entry_points) | {o[2] for o in d.observers}
        ok = affects.strip() in names
        full = len(text.split()) >= 12 and len(falsifier.split()) >= 4
        out = "correct" if ok and full else "recorded"
        r = self.store.record(self.project, d, dimension="epistemic", exp_type="explanation", exp_id=f"explain-{d.id}", chance=0.0,
                              answer={"text": text, "affects": affects, "falsifier": falsifier}, outcome=out, observed={"affects_checked": ok})
        self.store.note(self.project, f"{d.title}: {text}\nWould change my mind: {falsifier}", "explanation", d.id)
        return {"outcome": out, "weight": r["weight"], "feedback": ("`" + affects + "` can reach this decision, as you said. " if ok else
                f"UDA's call graph does not connect `{affects}` to this decision. Check it; the graph can miss dynamic calls. ")
                + "UDA does not grade the rest of the text. An explanation adds little evidence until a prediction or a test backs it up."}

    def workspace(self, exp_id: str) -> Path:
        e = self.exp(exp_id)
        if e["type"] != "failure-injection":
            raise ValueError("Only blind debugging uses a broken copy.")
        s = self.sealed[e["id"]]
        dst = A.project_dir(self.project) / "workspaces" / e["id"]
        shutil.rmtree(dst, ignore_errors=True)
        dst.parent.mkdir(parents=True, exist_ok=True)
        sandbox.copy_project(self.audit["root"], dst)
        m = next(m for m in self.decisions[s["decision_id"]].mutations if m.id == s["mutation"])
        A.runner_of(self.audit).apply(dst, m)
        return dst
