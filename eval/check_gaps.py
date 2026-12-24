"""Run the hand-written gap checks through UDA's own grading path, with a throwaway evidence store."""
import json
import sys
from collections import Counter
from pathlib import Path

from uda import audit as A
from uda.assess import Assessor
from uda.evidence import Store

sys.path.insert(0, str(Path(__file__).parent / "gap_checks"))
from checks import CHECKS

rows = []
for (proj, where, name), text in CHECKS.items():
    a = Assessor(A.load(proj), Store(":memory:"))
    d = next(d for d in a.decisions.values() if str(d.loc) == where and d.name == name)
    e = next(e for e in a.audit["experiments"] if e["decision_id"] == d.id and e["type"] in ("test-writing", "counterexample"))
    if text is None:
        res = {"outcome": "argued equivalent", "feedback": ""}
    else:
        res = a.submit(e["id"], text)
    rows.append({"project": proj, "where": where, "decision": d.title, "status": d.verification["status"], "change": e["change"],
                 "result": "gap confirmed" if res["outcome"] == "correct" else res["outcome"], "note": "" if res["outcome"] == "correct" else res["feedback"][:300]})
    print(f"{rows[-1]['result']:18} {d.verification['status']:12} {where:40} {e['change']}  {rows[-1]['note']}")
for proj in sorted({r["project"] for r in rows}):       # the sample must cover the queue as it stands now
    a, n = Assessor(A.load(proj), Store(":memory:")), 0
    for q in a.queue():
        d = q["decision"]
        if n < 5 and any(e["decision_id"] == d.id and e["type"] in ("test-writing", "counterexample") for e in a.audit["experiments"]):
            n += 1
            assert (proj, str(d.loc), d.name) in CHECKS, f"not sampled: {proj} {d.loc} {d.name}"
print("The five highest-queued unprotected decisions of each project are all in the sample.")
print(Counter(r["result"] for r in rows))
(Path(__file__).parent / "results_gaps.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
