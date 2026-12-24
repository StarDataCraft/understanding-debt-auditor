"""Choose what to do with the next N minutes.

value = priority of the decision x expected gain in coverage x modifiers
At most one experiment per decision; repeated types and concepts count for less.
"""
from __future__ import annotations

from .evidence import STRENGTH, Store, applicable
from .model import Decision

EXPECTED_SUCCESS = 0.6        # assumed, not calibrated


def candidates(project: str, decisions: dict[str, Decision], exps: list[dict], sealed: dict, store: Store, queue: list[dict],
               edges: list[dict] = ()) -> list[dict]:
    due = store.due(project)
    prio = {r["decision"].id: r for r in queue}
    fam_count: dict[str, int] = {}
    for d in decisions.values():
        fam_count[d.family] = fam_count.get(d.family, 0) + 1
    base_for: dict[str, int] = {}
    for x in edges:                # A depends on B: learning B first makes A easier
        if x["type"] == "depends on" and x["from"] in decisions and x["to"] in decisions:
            base_for[x["to"]] = base_for.get(x["to"], 0) + 1
    out = []
    for e in exps:
        did = e["decision_id"] or sealed[e["id"]].get("decision_id")
        d = decisions[did]
        row = prio.get(did)
        if row is None:            # folded into a sibling entry
            continue
        dims = row["dimensions"]
        st = dims.get(e["dimension"], {"coverage": 0.0, "state": "not assessed"})
        overdue = (did, e["dimension"]) in due
        if st["coverage"] >= 0.45 and not overdue:
            continue
        gain = STRENGTH[e["type"]] * (1 - e["chance"]) * (1 - (0.5 * st["coverage"] if overdue else st["coverage"])) * EXPECTED_SUCCESS / len(applicable(d))
        why = [f"artifact risk {d.risk['band']} (rank {d.risk['rank']})"]
        mod = 1.0
        if e["type"] != "provenance" and e["type"] != "blast-radius":
            mod *= 1.3
            why.append("checked by running code")
        if fam_count[d.family] >= 4:
            mod *= 1.1
            why.append(f"same concept appears {fam_count[d.family]} times here")
        if n := base_for.get(did, 0):
            mod *= 1 + 0.1 * min(n, 3)
            why.append(f"{n} other top decision(s) depend on it")
        if overdue:
            mod *= 1.5
            why.append("a delayed re-test is due")
        if st["state"].startswith("misconception"):
            mod *= 1.5
            why.append("a confident answer was wrong last time")
        # Hidden debugging must not leak which decision it concerns.
        if not e["decision_id"]:
            why = ["practises finding a fault from symptoms", "checked by running code"]
        elif row["provisional"]:
            why.append("no evidence recorded yet")
        out.append({"exp": e, "decision_id": did, "value": d.risk["score"] * gain * mod, "why": why})
    out.sort(key=lambda c: (-c["value"], c["exp"]["id"]))
    return out


def _value(items: tuple) -> float:
    """Repeating an exercise type or a concept in one sitting is worth less each time."""
    types, fams, total = {}, {}, 0.0
    for c in sorted(items, key=lambda c: -c["value"]):
        t, f = c["exp"]["type"], c["exp"]["family"] or c["decision_id"]
        total += c["value"] * 0.5 ** types.get(t, 0) * 0.75 ** fams.get(f, 0)
        types[t], fams[f] = types.get(t, 0) + 1, fams.get(f, 0) + 1
    return total


def plan(cands: list[dict], minutes: int, width: int = 60) -> list[dict]:
    """Beam search over sets that fit the time. Near-optimal, and fast enough to run on every request."""
    pool = cands[:60]
    beam, best = [((), 0.0, 0)], ((), 0.0)
    while beam:
        nxt = {}
        for items, _, used in beam:
            have = {c["decision_id"] for c in items}
            for c in pool:
                m = used + c["exp"]["minutes"]
                if m <= minutes and c["decision_id"] not in have:
                    s = tuple(sorted(items + (c,), key=lambda c: c["exp"]["id"]))
                    k = tuple(x["exp"]["id"] for x in s)
                    if k not in nxt:
                        nxt[k] = (s, _value(s), m)
        beam = sorted(nxt.values(), key=lambda b: -b[1])[:width]
        if beam and beam[0][1] > best[1]:
            best = beam[0][:2]
    return sorted(best[0], key=lambda c: -c["value"])
