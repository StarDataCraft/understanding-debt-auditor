"""Markdown and self-contained HTML reports. Answers to experiments are never included."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import evidence, graph
from .assess import Assessor

STATUS_TEXT = {"detected": "tests notice a change", "silent": "results change, tests still pass", "no-effect": "tests run it but cannot tell a change apart",
               "not-reached": "no test reaches it", "unknown": "not measured"}


def when(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def payload(a: Assessor) -> dict:
    """Everything the interface needs, with no sealed answers and no mutation text."""
    q = a.queue()
    rows = []
    for r in q:
        d = r["decision"]
        rows.append({"id": d.id, "title": d.title, "where": str(d.loc), "symbol": d.loc.symbol, "node_type": d.node_type, "family": d.family, "why": d.why,
                     "snippet": d.snippet, "risk": d.risk, "status": d.risk["verification_status"], "status_text": STATUS_TEXT[d.risk["verification_status"]],
                     "detail": d.verification.get("detail", ""), "rationale": [vars(x) for x in d.rationale], "entry_points": d.entry_points[:12],
                     "n_entry_points": len(d.entry_points), "contradictions": d.contradictions, "priority": r["priority"], "coverage": r["coverage"],
                     "borrowed": r["borrowed"], "dimensions": r["dimensions"], "provisional": r["provisional"],
                     "siblings": [{"id": s.id, "where": str(s.loc), "title": s.title, "status": s.risk["verification_status"]} for s in r["siblings"]]})
    au = a.audit
    return {"project": au["project"], "created": when(au["created"]), "provenance": au["provenance"], "counts": au["counts"], "baseline": au["baseline"],
            "skipped": au["skipped"], "unrecognised": au.get("unrecognised_changes", []), "modules": au["modules"], "queue": rows, "claims": au["claims"], "graph": au["graph"],
            "experiments": [a.view(e) for e in au["experiments"]], "weights": au["weights"], "factor_meaning": au["factor_meaning"], "evolution": au["evolution"],
            "attempts": [{k: v for k, v in x.items() if k not in ("fingerprint",)} | {"when": when(x["ts"]), "title": a.decisions[x["decision_id"]].title
                          if x["decision_id"] in a.decisions else "(decision no longer in the project)"} for x in a.store.attempts(au["project"])],
            "notes": [n | {"when": when(n["ts"])} for n in a.store.notes(au["project"])], "calibration": a.store.calibration(),
            "plans": {str(m): [{"id": c["exp"]["id"], "title": c["exp"]["title"], "minutes": c["exp"]["minutes"], "why": c["why"]} for c in a.plan(m)] for m in (5, 10, 20, 45)},
            "supplied_tests": Path(au["supplied_tests"]).name if au["supplied_tests"] else None, "rules": evidence.__doc__}


def html(a: Assessor, token: str | None = None) -> str:
    tpl = (Path(__file__).parent / "web" / "app.html").read_text(encoding="utf-8")
    data = json.dumps(payload(a) | {"live": bool(token), "token": token}).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return tpl.replace("/*UDA_DATA*/", data, 1)


def markdown(a: Assessor, top: int = 10) -> str:
    p, L = payload(a), []
    c, b = p["counts"], p["baseline"]
    L += [f"# Understanding audit: {p['project']}", "",
          f"Audited {p['created']}" + (f" at commit `{p['provenance']['commit'][:12]}`" if p["provenance"]["commit"] else "") + ".", ""]
    if all(r["provisional"] for r in p["queue"]):
        L += ["**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. "
              "It says nothing about what you know.", ""]
    st = {}
    for r in p["queue"]:
        for x in (r, *r["siblings"]):
            st[x["status"]] = st.get(x["status"], 0) + 1
    L += ["## Overview", "", f"- {c['decisions']} decisions in {c['source_files']} source files; {c['measured']} were tested by changing them and rerunning the tests.",
          f"- Baseline: " + (f"{b['passed']} tests pass ({b['isolation']} isolation)." + (f" {b['note']}." if b["note"] else "") if b["ok"] else f"not available. {b['reason']}")]
    if p["supplied_tests"]:
        L += ["- The tests used were supplied for this audit and are not part of the project."]
    L += [f"- {STATUS_TEXT[k].capitalize()}: {v}" for k, v in sorted(st.items(), key=lambda kv: -kv[1])] + [""]
    if a.audit.get("unrecognised_changes"):
        L += ["## Changed code to read yourself", "", "The patch changes these functions, but UDA recognised no decision in the changed lines.", ""]
        L += [f"- `{x}`" for x in a.audit["unrecognised_changes"]] + [""]
    L += ["## What to look at first", "", "| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |", "|--|--|--|--|--|--|"]
    for i, r in enumerate(p["queue"][:top], 1):
        more = f" (+{len(r['siblings'])} similar)" if r["siblings"] else ""
        t = r["title"].replace("|", "\\|")
        L.append(f"| {i} | {t}{more} | `{r['where']}` | {r['risk']['band']} ({r['risk']['rank_low']}–{r['risk']['rank_high']}) | {r['status_text']} | {r['risk']['rationale_level']} |")
    L += ["", "The rank range shows where the decision lands when every scoring weight is varied between half and double.", ""]
    exps = {}
    for e in p["experiments"]:
        exps.setdefault(e["decision_id"], []).append(e)
    for i, r in enumerate(p["queue"][:top], 1):
        L += [f"### {i}. {r['title']}", "", f"`{r['where']}` in `{r['symbol']}`", "", "```python", r["snippet"], "```", "", f"- Why it matters: {r['why']}",
              f"- Tests: {r['detail']}", f"- Reached from {r['n_entry_points']} public entry point(s)" + (f", such as {', '.join('`' + x + '`' for x in r['entry_points'][:3])}." if r["entry_points"] else ".")]
        for x in r["rationale"][:2]:
            L.append(f"- {'Stated reason' if x['gives_reason'] else 'Mentioned'} at `{x['file']}:{x['line']}`: {x['text'][:220]}")
        L += [f"- Contradiction: {x}" for x in r["contradictions"]]
        ev = "; ".join(f"{k}: {v['state']}" for k, v in r["dimensions"].items())
        L += [f"- Your evidence: {ev}", "- Try: " + ", ".join(f"`uda do {e['id']}` ({e['type']}, about {e['minutes']} min)" for e in exps.get(r["id"], [])[:4]), ""]
    wrong = [x for x in p["claims"] if x.get("checked") == "contradicted"]
    if wrong:
        L += ["## Claims that do not match their own numbers", ""]
        L += [f"- `{x['loc']['file']}:{x['loc']['line']}`: {x['text'][:240]} **{x['check_detail']}**" for x in wrong] + [""]
    if p["claims"]:
        L += ["## Claims without support in the artifact", "", "UDA checks only whether a reference or example is attached, not whether the claim is true. Changes stated as \"from A to B\" and comparisons with a table in the same document are recomputed.", ""]
        L += [f"- `{x['loc']['file']}:{x['loc']['line']}` ({x['kind']}, {x['epistemic']}): {x['text'][:240]}" for x in p["claims"] if x["support"] == "none" and not x.get("checked")][:10] + [""]
    if p["evolution"]:
        e = p["evolution"]
        L += ["## Since the last audit", "", f"- {len(e['added'])} decisions added, {len(e['removed'])} removed, {len(e['code_changed'])} changed."]
        L += [f"- Changed: {x['title']}" for x in e["code_changed"][:10]] + [""]
    L += ["## Decision graph", "", "```mermaid", graph.mermaid(p["graph"]), "```", ""]
    if p["skipped"]:
        L += ["## Not analysed", ""] + [f"- `{f}`: {why}" for f, why in p["skipped"][:20]] + [""]
    return "\n".join(L)
