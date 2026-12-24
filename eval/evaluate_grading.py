"""Does the evidence model separate simulated answerers? A check of the scoring logic only.

These are programs, not people. The result says nothing about whether UDA helps anyone learn.
  knower   right 90% of the time
  guesser  picks options at random
  parrot   always asks for the answer first, then repeats it
  unsure   always says "unsure"
"""
import json
import random
from pathlib import Path
from statistics import mean

from uda import audit as A
from uda.assess import Assessor
from uda.evidence import Store

out = {}
for who in ("knower", "guesser", "parrot", "unsure"):
    demo = wrong_flag = n = 0
    cov = []
    for proj in ("rank_bm25", "micrograd", "itsdangerous", "tenacity", "cachetools"):
        for seed in range(20):
            a, rng = Assessor(A.load(proj), Store(":memory:")), random.Random(f"{who}{seed}")
            for e in a.audit["experiments"]:
                if e["type"] not in ("prediction", "assumption-removal", "blast-radius"):
                    continue
                truth = a.sealed[e["id"]]["answers"]
                pick = lambda: [rng.choice(list(i["options"])) for i in e["items"]]
                if who == "parrot":
                    a.reveal(e["id"])
                ans = {"knower": truth if rng.random() < .9 else pick(), "guesser": pick(), "parrot": truth, "unsure": "unsure"}[who]
                r = a.submit(e["id"], ans)
                n += 1
                st = a.store.dimension_state(proj, a.decisions[e["decision_id"]], e["dimension"])
                demo += st["state"].startswith("demonstrated")
                cov.append(st["coverage"])
    out[who] = {"exercises": n, "ends as demonstrated": round(demo / n, 3), "mean coverage": round(mean(cov), 3)}
    print(who, out[who])
(Path(__file__).parent / "results_grading.json").write_text(json.dumps({"note": "Simulated answerers, not people.", **out}, indent=1))
