"""Turn measured decisions into small exercises with executed ground truth.

Answers live in a separate sealed file and are shown only after an attempt or
an explicit reveal. Nothing here asks a question whose answer UDA has not
observed, computed from the call graph, or can check by running something.
"""
from __future__ import annotations

import random
import tomllib
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .callgraph import CallGraph
from .ingest import Artifact
from .model import Decision, Mutation, short_hash

DIMENSION = {"prediction": "causal", "assumption-removal": "causal", "test-writing": "verification", "counterexample": "verification",
             "blast-radius": "architectural", "provenance": "epistemic", "failure-injection": "operational", "explanation": "epistemic"}
MINUTES = {"prediction": 5, "assumption-removal": 5, "test-writing": 12, "counterexample": 12, "blast-radius": 4, "provenance": 3,
           "failure-injection": 12, "explanation": 5}
RELATION_TEXT = {"same": "unchanged", "higher": "higher", "lower": "lower", "mixed": "some values higher, some lower", "different": "a different result",
                 "raises": "raises an exception", "stops raising": "no longer raises"}


@dataclass
class Experiment:
    id: str
    decision_id: str            # empty for blind debugging until it has been answered
    type: str
    dimension: str
    title: str
    concept: str
    prior: str
    minutes: int
    action: str
    verification: str
    outcome: str
    completion: str
    items: list[dict] = field(default_factory=list)      # {prompt, options:{key: text}}
    hints: list[str] = field(default_factory=list)
    chance: float = 0.0
    family: str = ""
    change: str = ""            # what is altered, in words


def _line_diff(m: Mutation, f) -> str:
    line = f.text[:m.start].count("\n")
    before = f.lines[line]
    after = (f.text[:m.start] + m.replacement + f.text[m.end:]).split("\n")[line]
    return f"- {before.strip()}\n+ {after.strip()}"


def _items(pairs: list[dict]) -> list[dict]:
    """Candidate questions, most specific first: one named number beats a whole object."""
    out = []
    for p in pairs:
        args = ", ".join(f"{k}={v}" for k, v in p["args"].items() if k != "self" or len(v) < 200)
        head = f"{p['fn']}({args[:500]})"
        lv = p.get("leaves") or []
        if p["before"].startswith("raises ") or p["relation"] in ("raises", "stops raising"):
            out.append({"head": f"{head}\n{p['before'][:300]}" if p["before"].startswith("raises") else f"{head}\nreturned: {p['before'][:300]}", "rel": p["relation"], "what": "the result",
                        "after": p["after"], "keys": ["same", "stops raising"] if p["before"].startswith("raises ") else ["same", "different", "raises"], "pair": p})
        elif any(x["relation"] != "same" for x in lv):
            for x in lv:
                out.append({"head": f"{head}\nleaves {x['path']} = {x['before']:.6g}" if x["path"].startswith("self") else f"{head}\nreturned: {p['before'][:300]}",
                            "rel": x["relation"], "what": x["path"], "after": f"{x['after']:.6g}", "keys": ["higher", "lower", "same"], "pair": p})
        else:
            out.append({"head": f"{head}\nreturned: {p['before'][:400]}", "rel": p["relation"], "what": "the result", "after": p["after"], "keys": ["same", "different", "raises"], "pair": p})
    return [x for x in out if x["rel"] in x["keys"]]


def _prediction(d: Decision, run: dict, m: Mutation, f, source: str) -> tuple[Experiment, dict] | None:
    cand = _items(run["pairs"])
    if not any(x["rel"] != "same" for x in cand):
        return None
    rng = random.Random(d.id + m.id)
    pools: dict[str, list] = {}
    for x in cand:
        pools.setdefault(x["rel"], []).append(x)
    # Mix outcomes, always with an unchanged case when one exists, so "it changes" is not a safe guess.
    pools["same"] = pools.get("same", [])[:1]
    pick, seen = [], set()
    order = sorted(pools, key=lambda r: (r == "same", -len(pools[r])))
    while len(pick) < 3 and any(pools.values()):
        for r in order:
            while pools[r]:
                x = pools[r].pop(0)
                k = (x["what"].split("[")[0], x["after"], x["rel"], x["head"].split("\n")[-1].split(" = ")[-1] if " = " in x["head"] else x["what"])
                if k not in seen:
                    seen.add(k)
                    if len(pick) < 3:
                        pick.append(x)
                    break
    rng.shuffle(pick)
    items, chance, groups = [], 1.0, set()
    for x in pick:
        items.append({"prompt": f"{x['head']}\nAfter the change, {x['what']} is…", "options": {k: RELATION_TEXT[k] for k in x["keys"]}})
        # Values in one collection usually move together, so a second one with the same outcome adds no difficulty.
        g = (x["what"].split("[")[0], x["rel"])
        if g not in groups:
            chance /= len(x["keys"])
        groups.add(g)
    kind = "assumption-removal" if m.kind == "guard-removal" else "prediction"
    exp = Experiment(
        short_hash(d.id, kind, m.id), d.id, kind, DIMENSION[kind],
        ("Remove the check and predict" if kind == "assumption-removal" else "Predict the effect") + f": {d.title}",
        f"What depends on {d.name or 'this ' + d.family} and in which direction", f"Read {d.loc} and the function around it", MINUTES[kind],
        f"UDA made this change in a copy: {m.label}. For each real call recorded from {source}, predict the new result.",
        f"Compared with results traced while running {source} on the original and changed copies.",
        "You can say what this choice controls before you see it happen.",
        "Every prediction matches the traced result, without a revealed answer.", items,
        [f"Follow the value from {d.loc}. It is used in: {', '.join(o[2] for o in d.observers[:4])}.",
         f"One more observed case: {_worked(cand, pick)}"], chance, d.family, m.label)
    return exp, {"answers": [x["rel"] for x in pick], "after": [x["after"][:400] for x in pick], "tests": [x["pair"]["test"] for x in pick], "diff": _line_diff(m, f)}


def _worked(cand: list[dict], used: list[dict]) -> str:
    rest = [x for x in cand if x not in used and x["rel"] != "same"] or [x for x in cand if x not in used]
    if not rest:
        return "every observed case is already in the question."
    x = rest[0]
    return f"{x['head'][:400]}\n{x['what']} became {x['after'][:160]}."


def _test_writing(d: Decision, run: dict, m: Mutation, f) -> tuple[Experiment, dict]:
    kind = "counterexample" if run["status"] == "no-effect" else "test-writing"
    act = (f"Nothing in the test suite tells these two versions apart: {m.label}. Find an input that does. Write it as a pytest file that passes on "
           "the original and fails on the changed copy." if kind == "counterexample" else
           f"The project's tests do not notice this change: {m.label}. Write a pytest file that passes on the original and fails on the changed copy.")
    if kind == "counterexample":
        act += " If you think no such input exists, answer `equivalent` and say why; UDA records that without grading it."
    exp = Experiment(
        short_hash(d.id, kind, m.id), d.id, kind, DIMENSION[kind], ("Tell them apart" if kind == "counterexample" else "Write the missing test") + f": {d.title}",
        f"How to check {d.name or 'this ' + d.family}", f"Read {d.loc}; know how to construct a {d.loc.symbol.split('.')[0].strip()}", MINUTES[kind], act,
        "UDA runs your file twice in the sandbox: once on the original, once on the changed copy.",
        "A test you wrote now protects this decision, and you know what it protects.",
        "Your test passes on the original and fails on the change.",
        hints=[f"The change is only visible through {', '.join(o[2] for o in d.observers[:3])}. Pick an input at the edge of the rule.",
               "The exact edit:\n" + _line_diff(m, f)], chance=0.02, family=d.family, change=m.label)
    return exp, {"mutation": m.id, "diff": _line_diff(m, f)}


def _blast(d: Decision, graph: CallGraph) -> tuple[Experiment, dict] | None:
    own = {o[2] for o in d.observers} | {d.loc.symbol}
    yes = [e for e in d.entry_points if e not in own]
    no = sorted(f.qualname for f in graph.public() if f.qualname not in set(d.entry_points) | own and not f.qualname.split(".")[-1].startswith("__"))
    if len(yes) < 2 or len(no) < 2:
        return None
    rng = random.Random(d.id)
    k = min(3, len(yes), len(no))
    # Prefer wrong options from the same file: distant ones are too easy to rule out.
    near = [q for q in no if any(f.qualname == q and f.file == d.loc.file for f in graph.funcs.values())]
    picks = rng.sample(yes, k) + (rng.sample(near, k) if len(near) >= k else rng.sample(no, k))
    rng.shuffle(picks)
    exp = Experiment(
        short_hash(d.id, "blast"), d.id, "blast-radius", "architectural", f"Trace the reach: {d.title}", "Which public entry points depend on this decision",
        "A rough picture of the module's main classes", MINUTES["blast-radius"], "Without searching the code, mark which of these can reach the decision when called.",
        "Compared with UDA's call graph: calls found in the source plus calls seen while the tests ran. It can still miss some. If you disagree, check the code and record why with `uda note`.",
        "You know what to re-check when this decision changes.", "All options marked correctly.",
        [{"prompt": f"Can `{q}` reach {d.loc}?", "options": {"yes": "yes", "no": "no"}} for q in picks],
        [f"The decision is read in: {', '.join(sorted(own - {'<module>'}))}.", f"{sum(p in yes for p in picks)} of the {len(picks)} can reach it."],
        0.5 ** len(picks), d.family)
    return exp, {"answers": ["yes" if p in yes else "no" for p in picks], "basis": "calls found in the source, plus calls seen while the tests ran"}


def _provenance(d: Decision) -> tuple[Experiment, dict]:
    exp = Experiment(
        short_hash(d.id, "provenance"), d.id, "provenance", "epistemic", f"Find the reason: {d.title}", "Whether this choice is explained or only asserted",
        "None", MINUTES["provenance"], "Does the artifact say why this choice was made? Answer with the file:line that gives the reason, or `none`.",
        "Compared with UDA's index of comments, docstrings and docs near the decision. A line UDA has not indexed is recorded, not marked wrong.",
        "You know whether you are relying on a stated reason or on habit.", "You cite an indexed line, or correctly report that there is none.",
        hints=["Look at the comments beside it, the enclosing docstring, and the project's docs.",
               f"UDA indexed {len(d.rationale)} place(s) that mention it; {sum(r.gives_reason for r in d.rationale)} use words that signal a reason."],
        chance=0.5, family=d.family)
    return exp, {"locations": [[r.file, r.line, r.gives_reason, r.text] for r in d.rationale]}


def _blind(d: Decision, run: dict, m: Mutation, f, n: int) -> tuple[Experiment, dict]:
    errs = [f"{t}\n    {e.splitlines()[0][:200]}" for t, e in list(run["errors"].items())[:4]]
    exp = Experiment(
        short_hash(d.id, "blind", m.id), "", "failure-injection", "operational", f"Blind debugging {n}", "Finding a fault from its symptoms",
        "How to run the project's tests", MINUTES["failure-injection"],
        f"UDA broke one thing in a copy of the project and {run['n_failing']} test(s) now fail:\n" + "\n".join(errs) +
        "\nRun `uda workspace <id>` for the broken copy. Answer with file:line, or repair the copy and pass --dir.",
        "The location is compared with the injected fault; a repaired copy is checked by running the full test suite.",
        "You can go from a failing test to the line responsible.", "You name the line (within 2), or your repaired copy passes.",
        hints=[f"The fault is in {d.loc.file}.", f"It is a {d.family.replace('-', ' ')} in {d.loc.symbol}."], chance=0.02)
    return exp, {"decision_id": d.id, "file": m.file, "line": f.text[:m.start].count("\n") + 1, "symbol": d.loc.symbol, "mutation": m.id, "diff": _line_diff(m, f)}


def generate(art: Artifact, graph: CallGraph, decisions: list[Decision], blind: int = 5) -> tuple[list[Experiment], dict]:
    files = {f.path: f for f in art.py}
    exps, sealed = [], {}

    def add(pair):
        if pair and pair[0].id not in sealed:
            exps.append(pair[0])
            sealed[pair[0].id] = pair[1]

    for d in decisions:
        muts = {m.id: m for m in d.mutations}
        runs = d.verification.get("runs", [])
        f = files.get(d.loc.file)
        if f and (runs or d.verification.get("docs")):
            for r in sorted(runs, key=lambda r: -r["n_changed"]):
                p = _prediction(d, r, muts[r["mutation"]], f, "the project's tests")
                if p:
                    add(p)
                    break
            else:
                docs = d.verification.get("docs")
                if docs:
                    add(_prediction(d, docs, muts[docs["mutation"]], f, "the examples in the project's documentation"))
            weak = next((r for r in runs if r["status"] in ("silent", "not-reached", "no-effect")), None)
            if weak:
                add(_test_writing(d, weak, muts[weak["mutation"]], f))
        if d.executable:
            add(_blast(d, graph))
        add(_provenance(d))
    n, used = 0, {}
    for d in decisions:
        for r in d.verification.get("runs", []):
            if n < blind and r["status"] == "detected" and not r["how"] and r["errors"] and r["n_failing"] <= 20 and used.get(d.loc.symbol, 0) < 1:
                n += 1
                used[d.loc.symbol] = 1
                add(_blind(d, r, next(m for m in d.mutations if m.id == r["mutation"]), files[d.loc.file], n))
                break
    return exps, sealed


# -- packs: replications written by a person ----------------------------
def load_pack(path: Path, decisions: list[Decision]) -> tuple[list[Experiment], dict]:
    """A TOML file of experiments whose script prints {"answer": ..., "observations": ...}."""
    exps, sealed = [], {}
    for e in tomllib.loads(path.read_text(encoding="utf-8"))["experiment"]:
        import re
        d = next((d for d in decisions if d.loc.file == e["file"] and re.search(e["match"], d.title + "\n" + d.snippet)), None)
        if not d:
            raise ValueError(f"{path.name}: no decision in {e['file']} matches {e['match']!r}")
        x = Experiment(short_hash(d.id, "pack", e["title"]), d.id, "replication", e["dimension"], e["title"], e["concept"], e["prior"], e["minutes"],
                       e["action"], "UDA runs the script below in the sandbox after you answer.\n" + e["script"], e["outcome"], "Your prediction matches the observed result.",
                       [{"prompt": e["question"], "options": e["options"]}], e.get("hints", [])[:2], 1 / len(e["options"]), d.family)
        exps.append(x)
        sealed[x.id] = {"script": e["script"], "explain": e["explain"]}
    return exps, sealed


def as_dict(e: Experiment) -> dict:
    return asdict(e)
