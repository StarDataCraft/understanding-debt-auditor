"""Does artifact risk point at code that later needed a bug fix?

Rank the functions of an old snapshot by UDA's risk (without running tests), then follow the later history. A function counts as
positive if a later commit whose subject reads like a bug fix changed lines inside it. Compared with function length and with the
number of branches. Static only; no project code is run.

    python eval/defect_history.py CLONES_WITH_FULL_HISTORY...
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from uda import docs, extract, ingest, score
from uda.audit import patch_lines
from uda.callgraph import CallGraph

FIX = re.compile(r"\b(fix(e[sd])?|bug|regression|incorrect|wrong|broken|crash|leak|race)\b", re.I)
NOT = re.compile(r"\b(typo|docs?|readme|ci|lint|flake|mypy|typing|type|test|tests|spelling|format|release|pre-commit|workflow)\b", re.I)
K = 10


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True, errors="replace").stdout


def auc(scores, pos):
    p, n = [v for k, v in scores.items() if k in pos], [v for k, v in scores.items() if k not in pos]
    return round(sum((a > b) + 0.5 * (a == b) for a in p for b in n) / (len(p) * len(n)), 3) if p and n else None


def functions_in(root):
    art = ingest.load(root)
    g = CallGraph(art)
    return art, g, {f.key: f for f in g.funcs.values()}


def name(f):
    return f.file.rsplit("/", 1)[-1], f.qualname       # files move between folders, for example into src/


def study(repo, frac):
    log = [ln.split("\t", 1) for ln in git(repo, "log", "--first-parent", "--no-merges", "--reverse", "--format=%H\t%s").splitlines()]
    cut = int(len(log) * frac)
    with tempfile.TemporaryDirectory() as d:
        git(repo, "clone", "-q", "--shared", "--no-checkout", str(Path(repo).resolve()), d + "/r")
        git(d + "/r", "checkout", "-q", "--detach", log[cut][0])
        art, g, funcs = functions_in(Path(d, "r"))
        ds = extract.extract(art, g)
        docs.attach_rationale(art, ds)
        score.attach_reach(ds, g, art.tests)
        score.score(ds, g, draws=1)
        risk = dict.fromkeys(funcs, 0.0)
        for x in ds:
            around = [f for f in funcs.values() if f.file == x.loc.file and f.node.lineno <= x.loc.line <= f.node.end_lineno]
            if around:
                f = max(around, key=lambda f: f.node.lineno)
                risk[f.key] = max(risk[f.key], x.risk["score"])
        import ast
        ranks = {"uda_risk": risk, "length": {k: f.node.end_lineno - f.node.lineno + 1 for k, f in funcs.items()},
                 "branches": {k: sum(isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.BoolOp, ast.IfExp, ast.comprehension)) for n in ast.walk(f.node)) for k, f in funcs.items()}}
        hit, fixes = set(), 0
        for h, subject in log[cut + 1:]:
            if not FIX.search(subject) or NOT.search(subject):
                continue
            fixes += 1
            # The reversed diff "adds" the lines as they were before the fix.
            for path, lines in patch_lines(git(repo, "diff", "-U0", "--no-prefix", "--no-ext-diff", "-R", h + "^", h, "--", "*.py")).items():
                if not lines:
                    continue
                w = Path(d, "one")
                w.mkdir(exist_ok=True)
                for old in w.iterdir():
                    old.unlink()
                try:
                    (w / Path(path).name).write_text(git(repo, "show", f"{h}^:{path}"), encoding="utf-8")
                except subprocess.CalledProcessError:
                    continue
                hit |= {name(f) for f in functions_in(w)[2].values() if lines & set(range(f.node.lineno, f.node.end_lineno + 1))}
        pos = {k for k, f in funcs.items() if name(f) in hit}
    return {"project": Path(repo).name, "head": git(repo, "rev-parse", "--short=10", "HEAD").strip(), "snapshot": log[cut][0][:10], "position_in_history": frac, "functions": len(funcs),
            "later_fix_commits": fixes, "later_fixed_functions": len(pos), "auc": {n: auc(s, pos) for n, s in ranks.items()},
            "first_10": {n: sum(k in pos for k in sorted(s, key=lambda k: (-s[k], k))[:K]) for n, s in ranks.items()}, "first_10_by_chance": round(K * len(pos) / max(1, len(funcs)), 1)}


if __name__ == "__main__":
    rows = [study(r, f) for r in sys.argv[1:] for f in (0.5, 0.7)]
    mean = {n: round(sum(r["auc"][n] for r in rows) / len(rows), 3) for n in rows[0]["auc"]}
    tot = {n: sum(r["first_10"][n] for r in rows) for n in rows[0]["first_10"]}
    out = {"mean_auc": mean, "first_10_total": tot, "first_10_by_chance": round(sum(r["first_10_by_chance"] for r in rows), 1), "snapshots": rows}
    Path(__file__).with_name("results_defects.json").write_text(json.dumps(out, indent=1))
    for r in rows:
        print(json.dumps(r))
    print(mean, tot, out["first_10_by_chance"])
