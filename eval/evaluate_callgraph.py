"""How often does the static call graph miss a call that really happens?

Runs each project's tests with a profiler and records direct calls between
project functions. Reports the share the static graph also contains.
"""
import json, os, shutil, sys, tempfile
from pathlib import Path
from uda import sandbox
from uda.callgraph import CallGraph
from uda.ingest import load

PLUGIN = '''
import json, os, sys
ROOT, OUT, seen = os.environ["DYN_ROOT"], os.environ["DYN_OUT"], set()
def prof(fr, ev, arg):
    if ev != "call" or not fr.f_code.co_filename.startswith(ROOT): return
    b = fr.f_back
    while b is not None and not b.f_code.co_filename.startswith(ROOT): b = b.f_back
    if b is not None:
        seen.add((b.f_code.co_filename, b.f_code.co_firstlineno, fr.f_code.co_filename, fr.f_code.co_firstlineno))
sys.setprofile(prof)
real = os.path.realpath
def pytest_sessionfinish(session, exitstatus):
    sys.setprofile(None); json.dump(sorted({(real(a), b, real(c), d) for a, b, c, d in seen}), open(OUT, "w"))
'''
corpus, out = Path(sys.argv[1]), {}
for name in sys.argv[2:]:
    art = load(corpus / name); g = CallGraph(art)
    with sandbox.workspace(corpus / name) as ws:
        (ws / "tmp/plugin").mkdir(); (ws / "tmp/plugin/dynp.py").write_text(PLUGIN)
        sandbox.run(ws, [sys.executable, "-m", "pytest", "-q", "-p", "dynp", "-p", "no:cacheprovider"], env={"DYN_ROOT": str(ws / "work"), "DYN_OUT": str(ws / "tmp/o.json")}, timeout=120)
        pairs = json.loads((ws / "tmp/o.json").read_text()); root = str(ws / "work") + "/"
    at = {(f.file, f.line): k for k, f in g.funcs.items()}
    real = {(at.get((a.replace(root, ""), b)), at.get((c.replace(root, ""), d))) for a, b, c, d in pairs}
    real = {(a, b) for a, b in real if a and b and a != b}
    miss = sorted((a, b) for a, b in real if b not in g.calls.get(a, {}))
    reach = sum(b in g.descendants(a) for a, b in real)
    out[name] = {"observed_calls": len(real), "in_static_graph": len(real) - len(miss), "reachable_in_static_graph": reach, "examples_missed": miss[:8]}
    print(name, len(real), "observed;", len(real) - len(miss), "direct,", reach, "reachable", miss[:4])
(Path(__file__).parent / "results_callgraph.json").write_text(json.dumps(out, indent=1))
