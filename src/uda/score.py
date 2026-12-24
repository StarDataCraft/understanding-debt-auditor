"""Three separate quantities. None of them is a measure of a person's ability.

  Artifact risk          = impact x exposure                (artifact only)
  Understanding evidence = what recorded attempts support   (person only)
  Debt priority          = artifact risk x evidence gap     (what to look at first)

Values run 0-1 and are ordinal: use them to compare decisions within one audit.
0.6 is not "twice as risky" as 0.3. The weights are judgements, so every rank
is reported with the range it takes when the weights are varied.
"""
from __future__ import annotations

import random

from .callgraph import CallGraph
from .model import Decision

WEIGHTS = {
    "impact": {"consequence": 0.65, "reach": 0.35},
    "exposure": {"verification_gap": 0.55, "rationale_gap": 0.30, "obscurity": 0.15},
}
# How much protection the tests give, by measured status.
VERIFICATION_GAP = {"silent": 1.0, "not-reached": 0.9, "no-effect": 0.8, "unknown": 0.6, "detected": 0.15}
RATIONALE_GAP = {"none": 1.0, "mentioned": 0.65, "reason given": 0.3, "reason and source": 0.1}
FACTOR_MEANING = {
    "consequence": "Prior for this kind of decision: how much damage a wrong belief about it tends to do.",
    "reach": "Share of the project's public entry points that can reach this code, relative to the most reached decision.",
    "verification_gap": "How little the tests would notice. Measured by changing the decision when possible.",
    "rationale_gap": "How little the artifact says about why this choice was made.",
    "obscurity": "Nesting and branching of the enclosing function. Capped at a small weight: complexity is not debt.",
}


def rationale_level(d: Decision) -> str:
    if not d.rationale:
        return "none"
    if any(r.gives_reason and r.link for r in d.rationale):
        return "reason and source"
    return "reason given" if any(r.gives_reason for r in d.rationale) else "mentioned"


def attach_reach(decisions: list[Decision], graph: CallGraph, tests: list) -> None:
    by_loc = {(f.file, f.line): f for f in graph.funcs.values()}
    public = {f.key for f in graph.public()}
    for d in decisions:
        reach: set[str] = set()
        for o in d.observers:
            fn = by_loc.get((o[0], o[1]))
            if fn:
                reach |= set(graph.ancestors(fn.key)) & public
        d.entry_points = sorted(graph.funcs[k].qualname for k in reach)
        syms = {o[2].split(".")[-1] for o in d.observers} | {o[2].split(".")[0] for o in d.observers}
        d.test_mentions = sorted({t.path for t in tests if any(s in t.text for s in syms if len(s) > 3 and not s.startswith("__"))})[:5]


def _obscurity(d: Decision, graph: CallGraph) -> float:
    import ast
    fn = next((f for f in graph.funcs.values() if d.observers and (f.file, f.line) == tuple(d.observers[-1][:2])), None)
    if not fn:
        return 0.2
    branches = sum(isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.BoolOp, ast.IfExp, ast.comprehension)) for n in ast.walk(fn.node))
    return min(1.0, branches / 12)


def _combine(f: dict[str, float], w: dict) -> tuple[float, float, float]:
    impact = sum(f[k] * v for k, v in w["impact"].items()) / sum(w["impact"].values())
    exposure = sum(f[k] * v for k, v in w["exposure"].items()) / sum(w["exposure"].values())
    return impact, exposure, impact * exposure


def score(decisions: list[Decision], graph: CallGraph, draws: int = 200, seed: int = 0) -> None:
    """Fill decision.risk and sort by artifact risk."""
    top = max([len(d.entry_points) for d in decisions] + [1])
    factors = {}
    for d in decisions:
        status = d.verification.get("status", "unknown")
        lvl = rationale_level(d)
        gap = RATIONALE_GAP[lvl] if not d.contradictions else 1.0
        factors[d.id] = {"consequence": d.consequence, "reach": round((len(d.entry_points) / top) ** 0.5, 2),
                         "verification_gap": VERIFICATION_GAP[status], "rationale_gap": gap, "obscurity": round(_obscurity(d, graph), 2)}
        imp, exp, risk = _combine(factors[d.id], WEIGHTS)
        d.risk = {"factors": factors[d.id], "impact": round(imp, 3), "exposure": round(exp, 3), "score": round(risk, 3),
                  "rationale_level": lvl, "verification_status": status,
                  "band": "high" if risk >= 0.45 else "moderate" if risk >= 0.25 else "low"}
    decisions.sort(key=lambda d: (-d.risk["score"], d.loc.file, d.loc.line, d.id))
    # Rank ranges: scale every weight by an independent factor in [0.5, 2].
    rng, ranks = random.Random(seed), {d.id: [] for d in decisions}
    for _ in range(draws):
        w = {g: {k: v * 2 ** rng.uniform(-1, 1) for k, v in ws.items()} for g, ws in WEIGHTS.items()}
        order = sorted(decisions, key=lambda d: -_combine(factors[d.id], w)[2])
        for i, d in enumerate(order, 1):
            ranks[d.id].append(i)
    for i, d in enumerate(decisions, 1):
        r = sorted(ranks[d.id])
        d.risk |= {"rank": i, "rank_low": r[int(0.05 * draws)], "rank_high": r[int(0.95 * draws) - 1]}


def sibling_key(d: Decision) -> str:
    """Repeated instances of one decision, e.g. the same k1 default in three classes."""
    body = d.name + "=" + d.value if d.name else " ".join(d.snippet.split())
    return f"{d.loc.file}|{d.family}|{body}"


def queue(decisions: list[Decision], coverage) -> list[dict]:
    """Rank by priority and fold repeated decisions into one entry."""
    rows, seen = [], {}
    for d in decisions:
        cov = coverage(d)
        rows.append({"decision": d, "priority": round(d.risk["score"] * (1 - cov["coverage"]), 3), **cov, "siblings": []})
    rows.sort(key=lambda r: (-r["priority"], r["decision"].risk["rank"]))
    out = []
    for r in rows:
        k = sibling_key(r["decision"])
        if k in seen:
            seen[k]["siblings"].append(r["decision"])
        else:
            seen[k] = r
            out.append(r)
    return out
