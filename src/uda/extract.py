"""Find consequential decisions in Python source by AST pattern.

Each pattern names a *concept family*. A family carries a prior for how much
damage a misunderstanding tends to do. These priors are judgements, written
down here so they can be argued with; `uda audit --explain-model` prints them.
"""
from __future__ import annotations

import ast
import re
import textwrap

from .callgraph import CallGraph, FN
from .ingest import Artifact, PyFile, redact
from .model import Decision, Location, Mutation, short_hash

# family: (consequence prior, why a misunderstanding matters)
FAMILIES: dict[str, tuple[float, str]] = {
    "security-choice": (0.95, "A wrong belief here can remove a security property without any visible failure."),
    "numeric-default": (0.70, "Every caller who does not pass this argument inherits the value."),
    "formula": (0.75, "The result stays plausible when this expression is wrong, so errors look like data."),
    "threshold": (0.65, "The boundary decides which side of a rule each case falls on."),
    "guard": (0.60, "The code after this line relies on the condition being true."),
    "type-guard": (0.30, "It rejects unsupported input types; misuse fails loudly."),
    "exception-policy": (0.60, "It decides which failures callers can see."),
    "ordering": (0.60, "Order changes which item wins, and ties are easy to overlook."),
    "accumulation": (0.55, "Adding and overwriting give the same answer until a value is updated twice."),
    "clock": (0.55, "Wall-clock and monotonic time differ when the system clock moves."),
    "randomness": (0.50, "Results vary between runs unless the source of randomness is controlled."),
    "concurrency": (0.60, "Failures here depend on timing and rarely show up in a single test run."),
    "deserialisation": (0.90, "Loading untrusted data this way can execute code."),
    "behaviour-default": (0.55, "The default object sets behaviour for every caller who does not choose."),
    "flag-default": (0.40, "It switches a behaviour on or off for callers who do not choose."),
    "string-default": (0.40, "Callers inherit this value, and stored data may depend on it."),
    "constant": (0.55, "Several places may depend on this value."),
    "condition": (0.50, "It decides which path runs. Reversed or incomplete conditions often still look right."),
    "offset": (0.40, "An off-by-one shift here moves every later result by one step."),
    "initial-state": (0.45, "Later updates build on this starting value."),
}
SECURITY_CONTEXT = re.compile(r"(sign(er|ature|ing)|secret|crypt|passw|hmac|digest|authent|salt)", re.I)
SKIP_CONST = {"__version__", "__all__", "__author__", "__license__", "__email__", "__copyright__", "__slots__"}
ORDER_OPS = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
FLIP = {"<": "<=", "<=": "<", ">": ">=", ">=": ">"}
ARITH = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.MatMult)

CALLS: list[tuple[re.Pattern, str, str, str]] = [
    (re.compile(r"(^|\.)compare_digest$"), "security-choice", "algorithm", "Constant-time comparison"),
    (re.compile(r"^hashlib\.\w+$"), "security-choice", "algorithm", "Hash function"),
    (re.compile(r"^hmac\.new$"), "security-choice", "algorithm", "MAC construction"),
    (re.compile(r"^(pickle|cPickle|dill|marshal|joblib)\.loads?$|^yaml\.load$|^(eval|exec)$|^torch\.load$"),
     "deserialisation", "algorithm", "Loads or executes data"),
    (re.compile(r"^(np\.|numpy\.)?random\.\w+$|^secrets\.\w+$"), "randomness", "algorithm", "Random source"),
    (re.compile(r"^time\.(time|monotonic|perf_counter)$|(^|\.)(utcnow)$|^datetime\.now$"), "clock", "algorithm", "Clock source"),
    (re.compile(r"(^|\.)(argsort|argpartition|sort|sorted|reversed|lexsort|nlargest|nsmallest)$"), "ordering", "algorithm", "Ordering"),
    (re.compile(r"(^|\.)(Pool|ThreadPoolExecutor|ProcessPoolExecutor|Thread|Process)$|^threading\.\w+$|^asyncio\.(gather|Lock|Semaphore)$"),
     "concurrency", "algorithm", "Concurrency"),
]


def _num(node: ast.AST | None):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _num(node.operand)
        return None if v is None else -v
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    return None


def perturb(v):
    """A change large enough to matter and small enough to stay meaningful."""
    if isinstance(v, int):
        return {0: 1, 1: 2}.get(v, v * 2)
    if v == 0:
        return 1.0
    return v / 2 if 0 < abs(v) < 1 else v * 2


class Extractor:
    def __init__(self, art: Artifact, graph: CallGraph, conditions: bool = False):
        self.art, self.graph, self.conditions = art, graph, conditions
        self.out: dict[str, Decision] = {}
        self.seen_spans: set[tuple[str, int, int]] = set()

    def run(self) -> list[Decision]:
        for f in self.art.source:
            self._file(f)
        return list(self.out.values())

    # -- helpers --------------------------------------------------------
    def _mut(self, f: PyFile, node_or_span, repl: str, label: str, kind: str) -> Mutation:
        a, b = node_or_span if isinstance(node_or_span, tuple) else f.span(node_or_span)
        orig = f.text[a:b]
        missing = orig.count("\n") - repl.count("\n")
        if missing > 0:                       # keep line numbers stable for tracing
            repl += "\n" * missing
        return Mutation(short_hash(f.path, a, b, repl), label, f.path, a, b, repl, orig, kind)

    def _gap(self, f: PyFile, left: ast.AST, right: ast.AST, token: str) -> tuple[int, int] | None:
        a, b = f.span(left)[1], f.span(right)[0]
        i = f.text[a:b].find(token)
        return None if i < 0 or "#" in f.text[a:a + i] else (a + i, a + i + len(token))

    def _emit(self, f: PyFile, node: ast.AST, scope, *, title, node_type, family, name="", value="",
              mutations=(), readers=(), cmod=0.0, why="", snippet=None, stable="") -> None:
        fn, cls_name = scope
        span = f.span(node)
        if (f.path, *span) in self.seen_spans:
            return
        self.seen_spans.add((f.path, *span))
        qual = fn.qualname if fn else cls_name
        cons, reason = FAMILIES[family]
        ctx = f"{f.path} {qual} {name}"
        if family not in ("security-choice", "type-guard", "deserialisation") and SECURITY_CONTEXT.search(ctx):
            cons = min(1.0, cons + 0.2)
            reason += " This sits in security-related code."
        if fn is not None and not fn.public:
            cons -= 0.05
        cons = max(0.05, min(1.0, cons + cmod))
        base = stable or name or " ".join((snippet or f.src(node)).split())
        did = short_hash(f.path, qual, family, base)
        k = 2
        while did in self.out:
            did, k = short_hash(f.path, qual, family, base, k), k + 1
        lines = f.lines[node.lineno - 1: min(node.end_lineno, node.lineno + 5)]
        loc = Location(f.path, node.lineno, node.end_lineno, qual or "<module>")
        if f.line_origin:
            loc.symbol = f"{loc.symbol} [{f.line_origin.get(node.lineno, '')}]"
        # Changing the enclosing function's code (not its comments) makes evidence stale.
        holder = fn.node if fn else node
        observers = list(dict.fromkeys(
            [(self.graph.funcs[k].file, self.graph.funcs[k].line, self.graph.funcs[k].qualname) for k in readers]
            + ([(fn.file, fn.line, fn.qualname)] if fn else [])))[:5]
        if redact(f.src(node)) != f.src(node) or redact(title) != title:
            # A hard-coded credential: report that it is there, never what it is.
            title, value, mutations = f"{qual or '<module>'}: {name or 'value'} holds a hard-coded secret", "[REDACTED]", ()
        mutations = [m for m in mutations if m and redact(m.original + m.label) == m.original + m.label]
        self.out[did] = Decision(
            did, title, node_type, family, loc, redact(textwrap.dedent("\n".join(lines)).rstrip()), name=name,
            value=redact(value)[:80], consequence=round(cons, 2), why=why or reason,
            fingerprint=short_hash(ast.dump(holder), n=12),
            executable=f.origin == "file", mutations=mutations, observers=observers)

    def _condition(self, f: PyFile, n: ast.AST, scope) -> None:
        text = f.src(n.test)
        if any(isinstance(c, ast.Compare) and type(c.ops[0]) in ORDER_OPS for c in ast.walk(n.test)) or not scope[0]:
            return
        self._emit(f, n.test, scope, title=f"{scope[0].qualname}: branches on {' '.join(text.split())[:70]}", node_type="design", family="condition",
                   mutations=[self._mut(f, n.test, f"not ({text})", f"negate `{' '.join(text.split())[:60]}`", "negate")])

    def _returned_condition(self, f: PyFile, n: ast.Return, scope) -> None:
        """`return a or b`, `return x is None`: the caller branches on it, so it decides as much as an `if` does."""
        v, muts = n.value, []
        if not scope[0] or any(isinstance(c, ast.Compare) and type(c.ops[0]) in ORDER_OPS for c in ast.walk(v)):
            return
        text = " ".join(f.src(v).split())[:60]
        if isinstance(v, ast.BoolOp):
            old, new = ("and", "or") if isinstance(v.op, ast.And) else ("or", "and")
            gap = self._gap(f, v.values[0], v.values[1], old)
            if gap and len(v.values) == 2:
                muts.append(self._mut(f, gap, new, f"`{old}` becomes `{new}` in `{text}`", "boolean"))
        elif isinstance(v, ast.Compare) or isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not):
            muts.append(self._mut(f, v, f"(not ({f.src(v)}))", f"negate `{text}`", "negate"))
        if muts:
            self._emit(f, v, scope, title=f"{scope[0].qualname}: returns {text}", node_type="design", family="condition", mutations=muts)

    # -- traversal ------------------------------------------------------
    def _file(self, f: PyFile) -> None:
        docstrings = set()
        for n in ast.walk(f.tree):
            if isinstance(n, FN + (ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr) \
                    and isinstance(n.body[0].value, ast.Constant):
                docstrings.add(id(n.body[0]))

        def visit(node, scope, cls_key):
            fn, cls_name = scope
            for n in ast.iter_child_nodes(node):
                if id(n) in docstrings:
                    continue
                if isinstance(n, ast.ClassDef):
                    q = f"{cls_name}.{n.name}" if cls_name else n.name
                    visit(n, (None, q), f"{f.module}:{q}")
                elif isinstance(n, FN):
                    q = (fn.qualname + ".<locals>." if fn else (cls_name + "." if cls_name else "")) + n.name
                    inner = self.graph.funcs.get(f"{f.module}:{q}")
                    if inner is None or inner.node is not n:     # overload stub or conditional redefinition
                        continue
                    self._defaults(f, n, inner, cls_key)
                    visit(n, (inner, cls_name), cls_key)
                else:
                    if fn is None and isinstance(n, (ast.Assign, ast.AnnAssign)):
                        self._constant(f, n, scope, cls_key)
                    else:
                        self._node(f, n, scope)
                        if self.conditions and isinstance(n, (ast.If, ast.IfExp, ast.While)):
                            self._condition(f, n, scope)
                        elif self.conditions and isinstance(n, ast.Return) and n.value is not None:
                            self._returned_condition(f, n, scope)
                    visit(n, scope, cls_key)
        visit(f.tree, (None, ""), None)

    # -- patterns -------------------------------------------------------
    def _defaults(self, f: PyFile, node, fn, cls_key) -> None:
        a = node.args
        pos = a.posonlyargs + a.args
        pairs = list(zip(pos[len(pos) - len(a.defaults):], a.defaults)) + \
            [(p, d) for p, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None]
        for arg, d in pairs:
            readers = []
            if cls_key and node.name == "__init__":
                for s in ast.walk(node):
                    if isinstance(s, (ast.Assign, ast.AnnAssign)) and s.value is not None and \
                            any(isinstance(x, ast.Name) and x.id == arg.arg for x in ast.walk(s.value)):
                        for t in (s.targets if isinstance(s, ast.Assign) else [s.target]):
                            if isinstance(t, ast.Attribute):
                                readers += self.graph.attr_readers(cls_key, t.attr)
            span_node = ast.copy_location(ast.Constant(0), arg)
            span_node.end_lineno, span_node.end_col_offset = d.end_lineno, d.end_col_offset
            common = dict(name=arg.arg, readers=readers, stable=arg.arg, snippet=f"{arg.arg}={f.src(d)}")
            owner = fn.qualname.removesuffix(".__init__")
            v = _num(d)
            if v is not None:
                new = perturb(v)
                self._emit(f, span_node, (fn, ""), title=f"{owner}: default {arg.arg}={f.src(d)}", node_type="design",
                           family="numeric-default", value=f.src(d), **common,
                           mutations=[self._mut(f, d, repr(new), f"default {arg.arg}: {f.src(d)} → {new!r}", "value")])
            elif isinstance(d, ast.Constant) and isinstance(d.value, bool):
                self._emit(f, span_node, (fn, ""), title=f"{owner}: default {arg.arg}={d.value}", node_type="design",
                           family="flag-default", value=str(d.value), **common,
                           mutations=[self._mut(f, d, str(not d.value), f"default {arg.arg}: {d.value} → {not d.value}", "flag")])
            elif isinstance(d, ast.Constant) and isinstance(d.value, (str, bytes)) and d.value:
                new = d.value + (b"x" if isinstance(d.value, bytes) else "x")
                self._emit(f, span_node, (fn, ""), title=f"{owner}: default {arg.arg}={f.src(d)[:40]}", node_type="design",
                           family="string-default", value=f.src(d), **common,
                           mutations=[self._mut(f, d, repr(new), f"default {arg.arg}: {f.src(d)[:40]} → {new!r}", "value")])
            elif isinstance(d, (ast.Name, ast.Attribute, ast.Call)):
                text = f.src(d)
                tail = text.split("(")[0].split(".")[-1]
                if tail.startswith("__") or tail.startswith("_") and "sentinel" in tail.lower() or tail in ("_unset", "_missing", "MISSING", "UNSET", "Ellipsis"):
                    continue
                fam = next((fm for rx, fm, _, _ in CALLS if rx.search(text.split("(")[0])), "behaviour-default")
                self._emit(f, span_node, (fn, ""), title=f"{owner}: default {arg.arg}={text[:40]}", node_type="design",
                           family=fam, value=text, **common)

    def _constant(self, f: PyFile, n, scope, cls_key) -> None:
        targets = n.targets if isinstance(n, ast.Assign) else [n.target]
        if n.value is None or len(targets) != 1 or not isinstance(targets[0], ast.Name):
            return
        name = targets[0].id
        if name in SKIP_CONST or (name.startswith("__") and not cls_key):
            return
        val, v, muts, family = f.src(n.value), _num(n.value), [], None
        if v is not None:
            family = "constant"
            muts = [self._mut(f, n.value, repr(perturb(v)), f"{name}: {val} → {perturb(v)!r}", "value")]
        elif isinstance(n.value, ast.Constant) and isinstance(n.value.value, bool):
            family = "flag-default"
            muts = [self._mut(f, n.value, str(not n.value.value), f"{name}: {val} → {not n.value.value}", "flag")]
        elif isinstance(n.value, ast.Constant) and isinstance(n.value.value, (str, bytes)) and n.value.value \
                and (cls_key or name.isupper()):
            family = "string-default"
            new = n.value.value + (b"x" if isinstance(n.value.value, bytes) else "x")
            muts = [self._mut(f, n.value, repr(new), f"{name}: {val[:40]} → {new!r}", "value")]
        elif isinstance(n.value, ast.BinOp) and any(_num(x) is not None for x in ast.walk(n.value)):
            family = "constant"
            c = next(x for x in ast.walk(n.value) if _num(x) is not None)
            muts = [self._mut(f, c, repr(perturb(_num(c))), f"{name}: {val} with {f.src(c)} → {perturb(_num(c))!r}", "value")]
        elif cls_key and (name.startswith(("default", "DEFAULT")) or name.endswith("_class")) and \
                isinstance(n.value, (ast.Name, ast.Attribute, ast.Call)):
            family = "behaviour-default"
        if not family:
            return
        readers = self.graph.attr_readers(cls_key, name) if cls_key else self.graph.name_readers(f.module, name)
        owner = scope[1] + "." if scope[1] else ""
        self._emit(f, n, scope, title=f"{owner}{name} = {val[:50]}", node_type="design", family=family,
                   name=name, value=val, mutations=muts, readers=readers, stable=name)

    def _node(self, f: PyFile, n: ast.AST, scope) -> None:
        fn = scope[0]
        if fn is None and not isinstance(n, ast.Expr):
            return
        where = fn.qualname if fn else "<module>"
        # guards: if <cond>: raise ... / assert <cond>
        if isinstance(n, (ast.If, ast.Assert)):
            is_raise = isinstance(n, ast.If) and isinstance(n.body[0], ast.Raise) and not n.orelse
            if isinstance(n, ast.Assert) or is_raise:
                raised = ast.unparse(n.body[0].exc) if is_raise and n.body[0].exc else ""
                if raised.startswith("NotImplementedError"):
                    return
                text = f.src(n.test)
                soft = "isinstance(" in text or "callable(" in text or re.search(r"\bis (not )?None\b|^not \w+$", text)
                muts = [self._mut(f, n.test, "True" if isinstance(n, ast.Assert) else "False",
                                  f"remove the check `{' '.join(text.split())[:60]}`", "guard-removal")]
                muts = self._flips(f, n.test) + muts if not soft else muts
                self._emit(f, n.test, scope, title=f"{where}: " + ("assumes " if isinstance(n, ast.Assert) else "rejects ")
                           + " ".join(text.split())[:70], node_type="assumption",
                           family="type-guard" if soft else "guard", mutations=muts, name="")
                for c in ast.walk(n.test):
                    if isinstance(c, ast.Compare):
                        self.seen_spans.add((f.path, *f.span(c)))
                return
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in ORDER_OPS:
            text = " ".join(f.src(n).split())
            trivial = "len(" in text and _num(n.comparators[0]) in (0, 1)
            self._emit(f, n, scope, title=f"{where}: boundary {text[:70]}", node_type="design", family="threshold",
                       mutations=self._flips(f, n), cmod=-0.25 if trivial else 0)
        elif isinstance(n, ast.ExceptHandler):
            broad = n.type is None or ast.unparse(n.type) in ("Exception", "BaseException")
            last = n.body[-1]
            swallows = not any(isinstance(x, ast.Raise) for b in n.body for x in ast.walk(b))
            reraises = len(n.body) == 1 and isinstance(last, ast.Raise) and last.exc is None
            if not (broad or swallows or reraises):
                return
            caught = ast.unparse(n.type) if n.type else "everything"
            muts = []
            if not reraises:
                a, b = f.span(n.body[0])[0], f.span(last)[1]
                muts = [self._mut(f, (a, b), "raise", f"let {caught} propagate instead of handling it", "raise")]
            verb = "re-raises" if reraises else "hides" if swallows else "translates"
            self._emit(f, n, scope, title=f"{where}: {verb} {caught}", node_type="failure_mode",
                       family="exception-policy", mutations=muts, cmod=0.1 if broad and swallows else (0 if broad or reraises else -0.15))
        elif isinstance(n, ast.AugAssign) and isinstance(n.op, ast.Add) and isinstance(n.target, ast.Attribute) \
                and _num(n.value) is None:
            gap = self._gap(f, n.target, n.value, "+=")
            muts = [self._mut(f, gap, "= ", "overwrite instead of accumulate (`+=` → `=`)", "accumulate")] if gap else []
            self._emit(f, n, scope, title=f"{where}: accumulates {ast.unparse(n.target)}", node_type="algorithm",
                       family="accumulation", mutations=muts)
        elif isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Return)) and n.value is not None:
            self._statement(f, n, scope, where)
        elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice) and n.slice.step is not None and _num(n.slice.step) == -1:
            self._emit(f, n, scope, title=f"{where}: reverses order {' '.join(f.src(n).split())[:60]}", node_type="algorithm",
                       family="ordering", mutations=[self._mut(f, n.slice.step, "1", "keep ascending order (`[::-1]` → `[::1]`)", "order")])
        elif isinstance(n, ast.Call):
            self._call(f, n, scope, where)

    def _flips(self, f: PyFile, test: ast.AST) -> list[Mutation]:
        out = []
        for c in ast.walk(test):
            if isinstance(c, ast.Compare) and len(c.ops) == 1 and type(c.ops[0]) in ORDER_OPS:
                op = ORDER_OPS[type(c.ops[0])]
                gap = self._gap(f, c.left, c.comparators[0], op)
                if gap:
                    out.append(self._mut(f, gap, FLIP[op], f"boundary {op} → {FLIP[op]} in `{' '.join(f.src(c).split())[:50]}`", "boundary"))
        return out[:1]

    def _statement(self, f: PyFile, n, scope, where) -> None:
        v = n.value
        targets = getattr(n, "targets", None) or ([n.target] if hasattr(n, "target") else [])
        tname = ast.unparse(targets[0]) if targets else "return value"
        num = _num(v)
        if num is not None and targets and isinstance(targets[0], ast.Attribute) and isinstance(n, ast.Assign) \
                and not where.endswith("__init__"):
            self._emit(f, n, scope, title=f"{where}: sets {tname} = {f.src(v)}", node_type="design", family="initial-state",
                       value=f.src(v), mutations=[self._mut(f, v, repr(perturb(num)), f"{tname}: {f.src(v)} → {perturb(num)!r}", "value")])
            return
        ops = [x for x in ast.walk(v) if isinstance(x, ast.BinOp) and isinstance(x.op, ARITH)
               and not any(isinstance(s, ast.JoinedStr) or isinstance(s, ast.Constant) and isinstance(s.value, (str, bytes))
                           for s in (x.left, x.right))]
        consts = [x for x in ast.walk(v) if _num(x) is not None and not isinstance(x, ast.UnaryOp)]
        maths = any(isinstance(x, ast.Call) and re.match(r"(math|np|numpy|torch|jnp)\.(log\w*|exp\w*|sqrt|pow|sum|mean)$", ast.unparse(x.func))
                    for x in ast.walk(v))
        floats = [c for c in consts if isinstance(c.value, float)]
        odd = [c for c in consts if c.value not in (0, 1, 2)]
        if len(ops) >= 3 or (ops and maths) or (ops and floats) or (ops and odd):
            muts = []
            pick = (floats or odd)
            if pick:
                c = pick[0]
                muts.append(self._mut(f, c, repr(perturb(c.value)), f"constant {f.src(c)} → {perturb(c.value)!r} in the formula", "value"))
            for x in sorted(ops, key=lambda x: (x.lineno, x.col_offset)):
                sw = {ast.Add: ("+", "-"), ast.Sub: ("-", "+")}.get(type(x.op))
                gap = sw and self._gap(f, x.left, x.right, sw[0])
                if gap:
                    muts.append(self._mut(f, gap, sw[1], f"`{' '.join(f.src(x).split())[:50]}`: {sw[0]} → {sw[1]}", "operator"))
                    break
            self._emit(f, n, scope, title=f"{where}: formula for {tname[:40]}", node_type="algorithm", family="formula",
                       mutations=muts[:2], stable=" ".join(ast.unparse(v).split()))
        elif len(ops) == 1 and _num(ops[0].right) == 1 and ops[0] is v and isinstance(ops[0].op, (ast.Add, ast.Sub)):
            self._emit(f, n, scope, title=f"{where}: offset {tname[:30]} = {f.src(v)[:50]}", node_type="design", family="offset",
                       mutations=[self._mut(f, ops[0].right, "0", f"drop the offset in `{f.src(v)[:50]}`", "value")])

    def _call(self, f: PyFile, n: ast.Call, scope, where) -> None:
        name = ast.unparse(n.func)
        for rx, family, ntype, label in CALLS:
            if not rx.search(name):
                continue
            muts = []
            if name == "reversed":
                muts = [self._mut(f, n.func, "list", "iterate forwards (`reversed` → `list`)", "order")]
            elif name.endswith("compare_digest"):
                muts = [self._mut(f, n.func, "(lambda a, b: a == b)", "ordinary `==` instead of constant-time comparison", "security")]
            elif re.match(r"hashlib\.(sha1|md5)$", name):
                muts = [self._mut(f, n.func, "hashlib.sha256", f"{name} → hashlib.sha256", "security")]
            elif re.match(r"hashlib\.sha\d+$", name):
                muts = [self._mut(f, n.func, "hashlib.sha1", f"{name} → hashlib.sha1", "security")]
            mod = 0.0
            if family == "security-choice" and name == "hmac.new":
                mod = -0.2
            self._emit(f, n, scope, title=f"{where}: {label.lower()} {name}", node_type=ntype, family=family,
                       mutations=muts, cmod=mod)
            return


def extract(art: Artifact, graph: CallGraph, conditions: bool = False) -> list[Decision]:
    """`conditions` adds every branch condition. Useful for a patch, far too much for a whole repository."""
    return Extractor(art, graph, conditions).run()
