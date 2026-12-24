"""The critical decision graph: the top decisions and what they touch.

Trivial nodes are kept out by construction. A node exists only if it is one of
the top decisions or is directly attached to one.
"""
from __future__ import annotations

import re
import sys
from collections import deque

from .callgraph import CallGraph
from .ingest import Artifact
from .model import Claim, Decision, short_hash
from .verify import failing_line


def build(art: Artifact, graph: CallGraph, top: list[Decision], claims: list[Claim]) -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    def node(nid, type_, label, **kw):
        nodes.setdefault(nid, {"id": nid, "type": type_, "label": label[:140], **kw})
        return nid

    def edge(a, b, type_, basis):
        if a != b and not any(e["from"] == a and e["to"] == b and e["type"] == type_ for e in edges):
            edges.append({"from": a, "to": b, "type": type_, "basis": basis})

    key_of = {(f.file, f.line): f for f in graph.funcs.values()}
    home: dict[str, list[Decision]] = {}
    for d in top:
        node(d.id, d.node_type, d.title, where=str(d.loc), rank=d.risk["rank"], band=d.risk["band"], status=d.risk["verification_status"])
        for o in d.observers:
            fn = key_of.get((o[0], o[1]))
            if fn:
                home.setdefault(fn.key, []).append(d)
    stdlib = set(sys.stdlib_module_names)
    for d in top:
        # affects: the nearest public entry points
        dist: dict[str, int] = {}
        for o in d.observers:
            fn = key_of.get((o[0], o[1]))
            if fn:
                for k, n in graph.ancestors(fn.key).items():
                    dist[k] = min(n, dist.get(k, 99))
        pub = [k for k in sorted(dist, key=lambda k: (dist[k], k)) if graph.funcs[k].public and ".<locals>." not in k]
        for k in pub[:3]:
            f = graph.funcs[k]
            edge(d.id, node("fn:" + k, "component", f.qualname, where=f"{f.file}:{f.line}"), "affects", "call graph")
        # justified by
        for r in d.rationale:
            if r.gives_reason:
                edge(d.id, node("why:" + short_hash(r.file, r.line), "rationale", r.text, where=f"{r.file}:{r.line}"), "justified by", "text near the decision")
            if r.link and re.match(r"https?:|arxiv|doi", r.link, re.I):
                edge(d.id, node("ext:" + short_hash(r.link), "external evidence", r.link, where=f"{r.file}:{r.line}"), "justified by", "cited source; not opened by UDA")
        # verified by: tests that failed when the decision changed
        for run in d.verification.get("runs", []):
            for t in run["failing_tests"][:2]:
                edge(d.id, node("test:" + t, "test", t.split("::", 1)[-1], where=t.split("::")[0]), "verified by", f"failed after: {run['label']}")
        for c in d.contradictions:
            edge(node("doc:" + short_hash(c), "claim", c, where=c.split(" ")[0]), d.id, "contradicts", "documented default differs from code")
        # depends on: nearest other decisions reachable through calls
        starts = [key_of[(o[0], o[1])].key for o in d.observers if (o[0], o[1]) in key_of]
        seen, q, found = set(starts), deque(starts), 0
        strangers = set().union(*(graph._strangers(s) for s in starts)) if starts else set()
        while q and found < 3:
            for n in sorted(graph.calls.get(q.popleft(), ())):
                if n in seen or graph.funcs[n].cls in strangers:
                    continue
                seen.add(n)
                other = [x for x in home.get(n, []) if x.id != d.id]
                if other:
                    edge(d.id, other[0].id, "depends on", "call graph")
                    found += 1
                else:
                    q.append(n)
        # dependencies on libraries named in the decision itself
        mod = next((f.module for f in art.py if f.path == d.loc.file), "")
        for name in set(re.findall(r"\b([A-Za-z_]\w*)\.", d.snippet)):
            tgt = graph.imports.get(mod, {}).get(name)
            if tgt and ":" not in tgt and tgt.split(".")[0] not in {m.split(".")[0] for m in graph.modules}:
                edge(d.id, node("dep:" + tgt, "dependency", tgt + (" (standard library)" if tgt.split(".")[0] in stdlib else "")), "depends on", "import")
    # claims that name code containing a decision
    linked = 0
    for c in claims:
        idents = set(re.findall(r"`+:?\w*:?`?([\w.]+)`+|:\w+:`[~.]*([\w.]+)`", c.text))
        words = {w.split(".")[-1] for pair in idents for w in pair if len(w) > 3}
        if linked >= 8 or not words:
            continue
        for d in top:
            if words & (set(d.loc.symbol.split(".")) | {d.name}):
                edge(node("claim:" + c.id, "claim", c.text, where=str(c.loc), support=c.support), d.id, "depends on", "names the same code")
                linked += 1
                break
    return {"nodes": list(nodes.values()), "edges": edges}


def mermaid(g: dict) -> str:
    ids = {n["id"]: f"n{i}" for i, n in enumerate(g["nodes"])}
    shape = {"test": ("([", "])"), "claim": (">", "]"), "external evidence": ("[/", "/]"), "component": ("[[", "]]"), "assumption": ("{{", "}}")}
    out = ["flowchart LR"]
    for n in g["nodes"]:
        a, b = shape.get(n["type"], ("[", "]"))
        label = re.sub(r"[\"\[\]{}<>|`]", "'", n["label"])[:70]
        out.append(f'  {ids[n["id"]]}{a}"{label}"{b}')
    out += [f'  {ids[e["from"]]} -->|{e["type"]}| {ids[e["to"]]}' for e in g["edges"]]
    return "\n".join(out)


__all__ = ["build", "mermaid", "failing_line"]
