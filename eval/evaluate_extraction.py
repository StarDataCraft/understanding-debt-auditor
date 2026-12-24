"""Compare UDA's ranking with the pre-registered lists and with simpler rankings.

Recall@k: share of listed decisions among the first k queue entries (an entry
includes its folded siblings). Baselines rank the same extracted decisions, or
the functions, by simpler signals. See gold.json for who wrote the lists.
"""
import ast
import json
import random
import re
import sys
from pathlib import Path

from uda import audit as A
from uda.assess import Assessor
from uda.callgraph import CallGraph
from uda.evidence import Store
from uda.ingest import load

HERE, corpus = Path(__file__).parent, Path(sys.argv[1])
gold = json.loads((HERE / "gold.json").read_text())


def lines_of(art, graph, item):
    file, sym, rx, _ = item
    f = next(f for f in art.py if f.path == file)
    lo, hi = 1, len(f.lines)
    if sym:
        node = next((x.node for x in graph.funcs.values() if x.file == file and x.qualname == sym), None) or \
            next(c["node"] for k, c in graph.classes.items() if k == f"{f.module}:{sym}")
        lo, hi = node.lineno, node.end_lineno
    hits = [i for i in range(lo, hi + 1) if re.search(rx, f.lines[i - 1])]
    assert hits, item
    return file, set(hits), re.search(rx, f.lines[hits[0] - 1]).group(0)


def matches(d, g):
    if d.loc.file != g[0] or not (set(range(d.loc.line, d.loc.end_line + 1)) & g[1]):
        return False
    # Several parameters can share one line, so a named decision must also match by name.
    return not d.name or d.name in g[2] or len(g[1]) == 0


def recall(groups, golds, k):
    return sum(any(matches(d, g) for grp in groups[:k] for d in grp) for g in golds) / len(golds)


out = {}
for split, names in gold["splits"].items():
    for name in names:
        au = A.load(name)
        a = Assessor(au, Store(":memory:"))
        art = load(au["root"])
        graph = CallGraph(art)
        golds = [lines_of(art, graph, i) for i in gold["projects"][name]]
        q = [[r["decision"], *r["siblings"]] for r in a.queue()]
        n = len(q)
        flat = {"consequence only": lambda g: -g[0].consequence, "reach only": lambda g: -g[0].risk["factors"]["reach"],
                "complexity only": lambda g: -g[0].risk["factors"]["obscurity"]}
        row = {"split": split, "listed": len(golds), "extracted": len(a.decisions), "queue": n, "found anywhere": recall(q, golds, n)}
        for k in (10, 20):
            row[f"UDA@{k}"] = recall(q, golds, k)
            for lab, key in flat.items():
                row[f"{lab}@{k}"] = recall(sorted(q, key=key), golds, k)
            rs = []
            for s in range(200):
                x = q[:]
                random.Random(s).shuffle(x)
                rs.append(recall(x, golds, k))
            row[f"random@{k}"] = sum(rs) / len(rs)
        row["missed"] = [i[1] + ": " + i[3] for i, g in zip(gold["projects"][name], golds) if not any(matches(d, g) for d in a.decisions.values())]
        out[name] = {k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()}
(HERE / "results_extraction.json").write_text(json.dumps(out, indent=1))
cols = ["found anywhere", "UDA@10", "consequence only@10", "reach only@10", "complexity only@10", "random@10", "UDA@20", "random@20"]
print(f"{'':13}" + "".join(f"{c:>21}" for c in cols))
for n, r in out.items():
    print(f"{n:13}" + "".join(f"{r[c]:>21}" for c in cols) + f"   ({r['listed']} listed, queue {r['queue']}, {r['split']})")
for n, r in out.items():
    print(n, "missed:", r["missed"])
