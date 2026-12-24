"""Static, name-based call graph.

Python cannot be resolved exactly without running it. Each edge therefore keeps
a confidence: "resolved" (name, self, super or import lookup) or "guess"
(a method name defined by at most two project classes). Operator overloading,
getattr and callbacks passed as values are not followed, so `add_observed` merges
calls seen while the project's tests ran ("observed").
"""
from __future__ import annotations

import ast
from collections import defaultdict, deque
from dataclasses import dataclass, field

from .ingest import Artifact, PyFile

FN = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass
class Func:
    key: str                # module:qualname
    qualname: str
    file: str
    line: int               # as reported by co_firstlineno (includes decorators)
    node: ast.AST = field(repr=False)
    cls: str | None = None
    public: bool = True
    overload: bool = False


class CallGraph:
    def __init__(self, art: Artifact, files: list[PyFile] | None = None):
        self.funcs: dict[str, Func] = {}
        self.classes: dict[str, dict] = {}         # module:Class -> {bases, methods}
        self.imports: dict[str, dict[str, str]] = {}
        self.calls: dict[str, dict[str, str]] = defaultdict(dict)
        self.attr_reads: dict[str, set[str]] = defaultdict(set)   # func -> attribute names loaded from self/cls
        self.name_reads: dict[str, set[str]] = defaultdict(set)
        self.by_method: dict[str, list[str]] = defaultdict(list)
        files = files if files is not None else art.source
        self.modules = {f.module for f in files}
        for f in files:
            self._index(f)
        for f in files:
            for fn in [x for x in self.funcs.values() if x.file == f.path]:
                self._resolve(f, fn)
        self.callers: dict[str, set[str]] = defaultdict(set)
        for a, outs in self.calls.items():
            for b in outs:
                self.callers[b].add(a)

    # -- indexing -------------------------------------------------------
    def _index(self, f: PyFile) -> None:
        imp: dict[str, str] = {}
        pkg = f.module if f.path.endswith("__init__.py") else f.module.rpartition(".")[0]
        for n in ast.walk(f.tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    imp[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
            elif isinstance(n, ast.ImportFrom):
                mod = n.module or ""
                if n.level:
                    up = pkg.split(".") if pkg else []
                    up = up[: len(up) - (n.level - 1)]
                    mod = ".".join(up + ([mod] if mod else []))
                for a in n.names:
                    imp[a.asname or a.name] = f"{mod}:{a.name}"
        self.imports[f.module] = imp

        def visit(body, prefix, cls, private):
            for n in body:
                if isinstance(n, FN):
                    q = prefix + n.name
                    line = min([n.lineno] + [d.lineno for d in n.decorator_list])
                    over = any(ast.unparse(d).split(".")[-1] == "overload" for d in n.decorator_list)
                    priv = private or (n.name.startswith("_") and not n.name.startswith("__"))
                    fn = Func(f"{f.module}:{q}", q, f.path, line, n, cls, not priv, over)
                    if over:
                        continue
                    self.funcs[fn.key] = fn
                    if cls:
                        self.classes[cls]["methods"][n.name] = fn.key
                        self.by_method[n.name].append(fn.key)
                    visit(n.body, q + ".<locals>.", None, True)
                elif isinstance(n, ast.ClassDef):
                    q = prefix + n.name
                    key = f"{f.module}:{q}"
                    self.classes[key] = {"bases": [ast.unparse(b).split("[")[0] for b in n.bases], "methods": {},
                                         "module": f.module, "node": n}
                    visit(n.body, q + ".", key, private or n.name.startswith("_"))
                elif isinstance(n, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                    visit([c for c in ast.iter_child_nodes(n) if isinstance(c, ast.stmt)], prefix, cls, private)
        visit(f.tree.body, "", None, False)

    # -- lookup ---------------------------------------------------------
    def _named(self, module: str, name: str) -> str | None:
        """Resolve a bare or dotted name to a function or class key."""
        head, _, rest = name.partition(".")
        for table in (self.funcs, self.classes):
            if f"{module}:{name}" in table:
                return f"{module}:{name}"
        target = self.imports.get(module, {}).get(head)
        if not target:
            return None
        if ":" in target:
            mod, sym = target.split(":")
            full = f"{sym}.{rest}" if rest else sym
            for cand in (f"{mod}:{full}",):
                if cand in self.funcs or cand in self.classes:
                    return cand
            sub = f"{mod}.{sym}" if mod else sym
            if rest and sub in self.modules:
                return self._named(sub, rest)
            # follow one level of re-export
            again = self.imports.get(mod, {}).get(sym)
            if again and ":" in again and again != target:
                m2, s2 = again.split(":")
                cand = f"{m2}:{s2}.{rest}" if rest else f"{m2}:{s2}"
                if cand in self.funcs or cand in self.classes:
                    return cand
        elif rest:
            mod, _, sym = (target + "." + rest).rpartition(".")
            if f"{mod}:{sym}" in self.funcs or f"{mod}:{sym}" in self.classes:
                return f"{mod}:{sym}"
        return None

    def bases(self, cls: str) -> list[str]:
        out, todo = [], [cls]
        while todo:
            c = todo.pop(0)
            for b in self.classes.get(c, {}).get("bases", []):
                k = self._named(self.classes[c]["module"], b)
                if k and k in self.classes and k not in out:
                    out.append(k)
                    todo.append(k)
        return out

    def subclasses(self, cls: str) -> list[str]:
        return [c for c in self.classes if c != cls and cls in self.bases(c)]

    def method(self, cls: str, name: str, skip_self: bool = False) -> str | None:
        for c in ([] if skip_self else [cls]) + self.bases(cls):
            m = self.classes.get(c, {}).get("methods", {}).get(name)
            if m:
                return m
        return None

    # -- edges ----------------------------------------------------------
    def _own_nodes(self, fn: Func):
        """Walk a function body without descending into nested functions."""
        todo = list(ast.iter_child_nodes(fn.node))
        while todo:
            n = todo.pop()
            yield n
            if not isinstance(n, FN + (ast.ClassDef,)):
                todo.extend(ast.iter_child_nodes(n))

    def _resolve(self, f: PyFile, fn: Func) -> None:
        cls = fn.cls
        if cls is None and ".<locals>." in fn.qualname:      # closures see the enclosing self
            outer = self.funcs.get(f"{f.module}:{fn.qualname.split('.<locals>.')[0]}")
            cls = outer.cls if outer else None
        add = self.calls[fn.key]

        def target(key: str | None, conf: str) -> None:
            if key in self.classes:
                key = self.method(key, "__init__")
            if key and key in self.funcs and key != fn.key:
                add.setdefault(key, conf)

        for n in self._own_nodes(fn):
            if isinstance(n, FN):
                target(f"{f.module}:{fn.qualname}.<locals>.{n.name}", "resolved")
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                self.name_reads[fn.key].add(n.id)
            elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
                if isinstance(n.value, ast.Name) and n.value.id in ("self", "cls"):
                    self.attr_reads[fn.key].add(n.attr)
                    prop = cls and self.method(cls, n.attr)
                    if prop:
                        target(prop, "resolved")
                self.name_reads[fn.key].add(n.attr)
            if isinstance(n, ast.Call):
                c = n.func
                if isinstance(c, ast.Name):
                    target(self._named(f.module, c.id), "resolved")
                elif isinstance(c, ast.Attribute):
                    v = c.value
                    if isinstance(v, ast.Name) and v.id in ("self", "cls") and cls:
                        target(self.method(cls, c.attr), "resolved")
                        for s in self.subclasses(cls):
                            target(self.classes[s]["methods"].get(c.attr), "resolved")
                    elif isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "super" and cls:
                        target(self.method(cls, c.attr, skip_self=True), "resolved")
                    else:
                        try:
                            dotted = ast.unparse(c)
                        except Exception:
                            dotted = ""
                        k = self._named(f.module, dotted) if dotted.replace(".", "").isidentifier() else None
                        if k:
                            target(k, "resolved")
                        elif len(self.by_method.get(c.attr, [])) in (1, 2) and not hasattr(dict, c.attr) \
                                and not hasattr(str, c.attr) and not hasattr(list, c.attr):
                            for m in self.by_method[c.attr]:
                                target(m, "guess")

    # -- queries --------------------------------------------------------
    def add_observed(self, edges: list) -> int:
        """Merge calls seen while the tests ran: callbacks, duck typing, operators."""
        at = {(f.file, f.line): k for k, f in self.funcs.items()}
        n = 0
        for fa, la, fb, lb in edges:
            a, b = at.get((fa, la)), at.get((fb, lb))
            if a and b and a != b and b not in self.calls[a]:
                self.calls[a][b] = "observed"
                self.callers[b].add(a)
                n += 1
        return n

    def _strangers(self, key: str) -> set[str]:
        """Classes that share a base with this function's class but are on another branch.

        A base method that calls self.x() is linked to every override. Seen from one
        subclass, the overrides in its sibling classes cannot run.
        """
        cls = self.funcs[key].cls if key in self.funcs else None
        if not cls:
            return set()
        mine = {cls, *self.bases(cls), *self.subclasses(cls)}
        return {c for b in self.bases(cls) for c in self.subclasses(b)} - mine

    def ancestors(self, key: str) -> dict[str, int]:
        """Every function that can transitively call key, with distance."""
        dist, q, no = {key: 0}, deque([key]), self._strangers(key)
        while q:
            k = q.popleft()
            for c in self.callers.get(k, ()):
                if c not in dist and self.funcs[c].cls not in no:
                    dist[c] = dist[k] + 1
                    q.append(c)
        return dist

    def descendants(self, key: str) -> dict[str, int]:
        dist, q, no = {key: 0}, deque([key]), self._strangers(key)
        while q:
            k = q.popleft()
            for c in self.calls.get(k, ()):
                if c not in dist and self.funcs[c].cls not in no:
                    dist[c] = dist[k] + 1
                    q.append(c)
        return dist

    def public(self) -> list[Func]:
        return [f for f in self.funcs.values() if f.public and ".<locals>." not in f.qualname]

    def attr_readers(self, cls: str, attr: str) -> list[str]:
        family = {cls, *self.bases(cls), *self.subclasses(cls)}
        return sorted((k for k, attrs in self.attr_reads.items()
                       if attr in attrs and self.funcs[k].cls in family), key=lambda k: self.funcs[k].line)

    def name_readers(self, module: str, name: str) -> list[str]:
        out = []
        for k, names in self.name_reads.items():
            if name in names:
                m = k.split(":")[0]
                if m == module or self.imports.get(m, {}).get(name, "").startswith(module + ":") or \
                        any(v.replace(":", ".").strip(".") == module for v in self.imports.get(m, {}).values()):
                    out.append(k)
        return sorted(out)
