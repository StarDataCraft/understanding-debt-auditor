"""pytest plugin injected into the sandbox. Needs only pytest.

Records test outcomes, and calls to selected functions: arguments, result,
exception, and whether given lines ran. Objects are never repr()'d, because a
project's own __repr__ can change state (cachetools' TTL caches expire items).
"""
import json
import os
import random
import re
import sys

import pytest

CFG = json.loads(os.environ.get("UDA_TRACE", "{}"))
TARGETS = {}
for _f, _line, _q in CFG.get("functions", []):
    TARGETS[(os.path.realpath(os.path.join(CFG["root"], _f)), _line)] = f"{_f}|{_line}|{_q}"
FILES = {k[0] for k in TARGETS}
LINES = {(os.path.realpath(os.path.join(CFG.get("root", "."), f)), ln): f"{f}:{ln}" for f, a, b in CFG.get("lines", []) for ln in range(a, b + 1)}
PER_TEST, PER_FUNCTION = 6, 300
out = {"tests": {}, "calls": [], "lines": [], "errors": {}, "files_loaded": []}
ROOT = os.path.realpath(CFG.get("root", ".")) + os.sep
EDGES = set() if CFG.get("edges") else None
hit, current, counts, real, totals = set(), ["<import>"], {}, {}, {}
RAN = set()          # project files that executed, however they were loaded (importlib by path, runpy, exec of a file)


def show(v, depth=0):
    t = type(v)
    if v is None or t in (bool, int):
        return repr(v)[:200]
    if t is float:
        return repr(round(v, 12))
    if t in (str, bytes, bytearray):
        return repr(v)[:160]
    if depth > 3:
        return "…"
    if t in (list, tuple, set, frozenset, dict):
        n = len(v)
        if t is dict:
            body = [f"{show(k, depth + 1)}: {show(x, depth + 1)}" for k, x in list(v.items())[:12]]
        else:
            body = [show(x, depth + 1) for x in list(v)[:12]]
            if t in (set, frozenset):
                body.sort()
        s = ", ".join(body) + (f", … {n} items" if n > 12 else "")
        return {list: f"[{s}]", tuple: f"({s}{',' if n == 1 else ''})", dict: "{" + s + "}"}.get(t, "{" + s + "}" if n else "set()")
    if t.__module__.split(".")[0] == "numpy":
        try:
            if getattr(v, "ndim", 1) == 0:
                return show(v.item(), depth)
            return "array(" + show(v.ravel()[:12].tolist(), depth + 1) + (f", shape={v.shape}" if v.size > 12 or v.ndim > 1 else "") + ")"
        except Exception:
            return "array"
    if isinstance(v, BaseException):
        return f"{t.__name__}({', '.join(show(a, depth + 1) for a in v.args[:3])})"
    if t.__name__ in ("function", "method", "type", "builtin_function_or_method"):
        return f"<{getattr(v, '__qualname__', t.__name__)}>"
    if depth <= 1:
        try:
            st = object.__getattribute__(v, "__dict__")
        except Exception:
            st = None
        if type(st) is dict and st:
            items = [f"{k}={show(x, depth + 2)}" for k, x in list(st.items())[:10]]
            return f"{t.__name__}({', '.join(items)})"
    return f"<{t.__name__}>"


def nums(v):
    """Flat numeric view for direction comparisons, or None."""
    t = type(v)
    if t in (int, float):
        return [float(v)]
    if t.__module__.split(".")[0] == "numpy" and hasattr(v, "ravel"):
        try:
            return [float(x) for x in v.ravel()[:200]]
        except Exception:
            return None
    if t in (list, tuple) and v and len(v) <= 200 and all(type(x) in (int, float) for x in v):
        return [float(x) for x in v]
    if t is dict and v and len(v) <= 200 and all(type(x) in (int, float) for x in v.values()):
        return [float(x) for x in v.values()]
    return None


def leaves(v, path="result", depth=0, acc=None):
    """Named numbers inside a result, e.g. {"self.idf['is']": 0.109}. Bounded in size and depth."""
    acc = {} if acc is None else acc
    t = type(v)
    if len(acc) >= 120:
        return acc
    if t in (int, float):
        acc[path] = round(float(v), 10)
    elif depth > 3:
        pass
    elif t.__module__.split(".")[0] == "numpy" and hasattr(v, "ravel"):
        try:
            if v.ndim <= 1:
                for i, x in enumerate(v.ravel()[:40].tolist()):
                    leaves(x, f"{path}[{i}]" if v.ndim else path, depth + 1, acc)
        except Exception:
            pass
    elif t is dict:
        for k, x in list(v.items())[:60]:
            if type(k) in (str, int, bytes):
                leaves(x, f"{path}[{k!r}]"[:120], depth + 1, acc)
    elif t in (list, tuple):
        for i, x in enumerate(v[:40]):
            leaves(x, f"{path}[{i}]", depth + 1, acc)
    elif depth <= 1:
        try:
            st = object.__getattribute__(v, "__dict__")
        except Exception:
            return acc
        if type(st) is dict:
            for k, x in list(st.items())[:20]:
                leaves(x, f"{path}.{k}", depth + 1, acc)
    return acc


def tracer(frame, event, arg):
    if event != "call":
        return None
    code = frame.f_code
    fn = code.co_filename
    path = real.get(fn)
    if path is None:
        path = real[fn] = os.path.realpath(fn)
        if path.startswith(ROOT):
            RAN.add(path[len(ROOT):])
    if EDGES is not None and path.startswith(ROOT):
        b = frame.f_back
        while b is not None:
            bn = b.f_code.co_filename
            bp = real.get(bn) or real.setdefault(bn, os.path.realpath(bn))
            if bp.startswith(ROOT):
                EDGES.add((bp[len(ROOT):], b.f_code.co_firstlineno, path[len(ROOT):], code.co_firstlineno))
                break
            b = b.f_back
    if path not in FILES:
        return None
    key = TARGETS.get((path, code.co_firstlineno))
    if key is None:
        return None
    test = current[0]
    n = counts.get((test, key), 0)
    counts[(test, key)] = n + 1
    rec = None
    if n < PER_TEST and totals.get(key, 0) < PER_FUNCTION:
        totals[key] = totals.get(key, 0) + 1
        names = code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
        extra = code.co_varnames[len(names): len(names) + bool(code.co_flags & 4) + bool(code.co_flags & 8)]
        loc = frame.f_locals
        rec = {"test": test, "fn": key, "i": n, "args": {a: show(loc[a]) for a in names + extra if a in loc}}
        out["calls"].append(rec)
    state = {"exc": None}

    def local(fr, ev, a):
        if ev == "line":
            k = (path, fr.f_lineno)
            if k in LINES:
                hit.add(LINES[k])
        elif ev == "exception":
            state["exc"] = a
            state["at"] = fr.f_lineno
        elif ev == "return":
            if rec is not None and "ret" not in rec:
                e = state["exc"]
                # A None return right after an exception on the same line means it propagated.
                if a is None and e is not None and fr.f_lineno == state["at"] and _propagates(fr):
                    rec["exc"] = f"{e[0].__name__}: {show(getattr(e[1], 'args', ()))}"[:300]
                else:
                    rec["ret"] = show(a)
                    rec["num"] = nums(a)
                    rec["leaves"] = leaves(a)
                    if a is None and "self" in fr.f_locals:
                        rec["leaves"] = leaves(fr.f_locals["self"], "self")
                        rec["ret"] = "None; self is now " + show(fr.f_locals["self"], 0)[:1200]
        return local
    return local


def _propagates(fr):
    """RETURN opcodes mean a normal return; anything else is an unwinding frame."""
    import opcode
    op = opcode.opname[fr.f_code.co_code[fr.f_lasti]]
    return not op.startswith(("RETURN", "YIELD", "INSTRUMENTED_RETURN"))


def pytest_collection(session):
    # Many suites build objects at import time, so trace collection as well.
    if TARGETS:
        sys.settrace(tracer)


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    current[0] = item.nodeid
    random.seed(0)
    if "numpy" in sys.modules:
        try:
            sys.modules["numpy"].random.seed(0)
        except Exception:
            pass
    if TARGETS:
        sys.settrace(tracer)


def pytest_runtest_teardown(item):
    sys.settrace(None)


def pytest_runtest_logreport(report):
    if report.when == "call" or report.outcome != "passed":
        prev = out["tests"].get(report.nodeid)
        if prev != "failed":
            out["tests"][report.nodeid] = report.outcome
        if report.outcome == "failed":
            crash = getattr(getattr(report.longrepr, "reprcrash", None), "message", None) or str(report.longrepr)[-300:]
            out["errors"][report.nodeid] = re.sub(r"0x[0-9a-f]+", "0x…", crash)[:500]


def pytest_collectreport(report):
    if report.failed:
        out["errors"][report.nodeid or "collection"] = str(report.longrepr)[-500:]
        out["collection_failed"] = True


def note_loaded():
    """Project files imported so far, from the copy. Called again at the end, because tests may import late."""
    root = os.path.realpath(CFG.get("root", "."))
    now = {os.path.relpath(os.path.realpath(m.__file__), root) for m in list(sys.modules.values())
           if getattr(m, "__file__", None) and os.path.realpath(m.__file__).startswith(root + os.sep)}
    out["files_loaded"] = sorted(now | RAN | set(out["files_loaded"]))


def pytest_collection_finish(session):
    sys.settrace(None)
    note_loaded()


def pytest_sessionfinish(session, exitstatus):
    sys.settrace(None)
    note_loaded()
    out["exit"] = int(exitstatus)
    out["lines"] = sorted(hit)
    out["edges"] = sorted(EDGES or ())
    for c in out["calls"]:
        for k in ("ret", "exc"):
            if k in c:
                c[k] = re.sub(r"0x[0-9a-f]+", "0x…", c[k])
    with open(CFG["out"], "w") as fh:
        json.dump(out, fh)
