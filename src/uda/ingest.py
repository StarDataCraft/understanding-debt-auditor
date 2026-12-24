"""Read an artifact tree into memory. Never imports or executes what it reads."""
from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

SKIP_DIRS = {".git", ".hg", ".tox", ".nox", ".venv", "venv", "env", "node_modules", "__pycache__",
             "build", "dist", ".mypy_cache", ".pytest_cache", "site-packages", "vendor", "_vendor", "third_party"}
SECRET_FILES = re.compile(r"(^\.env)|\.(pem|key|p12|pfx)$|^id_(rsa|ed25519|ecdsa)|credentials|^\.netrc$|^\.npmrc$|^\.pypirc$", re.I)
SECRET_TEXT = re.compile(
    r"(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_\-]{20,}|xox[abpr]-[A-Za-z0-9\-]{10,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
SECRET_ASSIGN = re.compile(
    r"((?:password|passwd|secret|api_?key|access_?token)\w*\s*[:=]\s*[bru]?)([\"'])(?=[^\"']*\d)[^\"'\s]{12,}\2", re.I)
DOC_EXT = {".md": "markdown", ".markdown": "markdown", ".rst": "rst", ".txt": "text", ".tex": "latex"}
MAX_BYTES = 2_000_000
CHANGELOG = re.compile(r"(change(s|log)|history|news|releasenotes|release[-_]notes|license|contributing|code_of_conduct|authors)", re.I)


def redact(text: str) -> str:
    text = SECRET_TEXT.sub("[REDACTED]", text)
    return SECRET_ASSIGN.sub(r"\1\2[REDACTED]\2", text)


def redact_all(x):
    """Redact every string in a JSON-like value. Edit records are left alone; the extractor already drops unsafe ones."""
    if isinstance(x, str):
        return redact(x)
    if isinstance(x, dict):
        return {k: v if k == "mutations" else redact_all(v) for k, v in x.items()}
    return [redact_all(v) for v in x] if isinstance(x, (list, tuple)) else x


@dataclass
class PyFile:
    path: str
    text: str
    tree: ast.Module
    role: str               # source | test | support
    module: str
    origin: str = "file"    # file | notebook
    line_origin: dict[int, str] = field(default_factory=dict)

    def __post_init__(self):
        self.lines = self.text.split("\n")
        # ast columns are UTF-8 byte offsets; convert to absolute character offsets.
        self._starts, pos = [], 0
        for ln in self.lines:
            self._starts.append(pos)
            pos += len(ln) + 1

    def offset(self, line: int, col: int) -> int:
        ln = self.lines[line - 1]
        chars = col if ln.isascii() else len(ln.encode()[:col].decode(errors="ignore"))
        return self._starts[line - 1] + chars

    def span(self, node: ast.AST) -> tuple[int, int]:
        return self.offset(node.lineno, node.col_offset), self.offset(node.end_lineno, node.end_col_offset)

    def src(self, node: ast.AST) -> str:
        a, b = self.span(node)
        return self.text[a:b]


@dataclass
class DocFile:
    path: str
    text: str
    kind: str               # markdown | rst | text | latex | notebook | adr
    line_origin: dict[int, str] = field(default_factory=dict)


@dataclass
class Artifact:
    root: str
    name: str
    py: list[PyFile] = field(default_factory=list)
    docs: list[DocFile] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)

    @property
    def source(self) -> list[PyFile]:
        return [f for f in self.py if f.role == "source"]

    @property
    def tests(self) -> list[PyFile]:
        return [f for f in self.py if f.role == "test"]


def _role(rel: str) -> str:
    parts = Path(rel).parts
    name = parts[-1]
    if any(p in ("tests", "test", "testing") for p in parts[:-1]) or re.match(r"test_.*|.*_test\.py|conftest\.py", name):
        return "test"
    if name in ("setup.py", "conf.py", "noxfile.py", "version.py", "_version.py") or \
            any(p.startswith(".") for p in parts[:-1]) or any(p in ("docs", "doc", "examples", "example", "benchmarks", "scripts", "tools") for p in parts[:-1]):
        return "support"
    return "source"


def _module(rel: str) -> str:
    parts = list(Path(rel).with_suffix("").parts)
    if parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _notebook(rel: str, text: str) -> tuple[PyFile | None, DocFile | None, str]:
    nb = json.loads(text)
    code, md, code_map, md_map = [], [], {}, {}
    for i, cell in enumerate(nb.get("cells", [])):
        src = cell.get("source", "")
        lines = (src if isinstance(src, str) else "".join(src)).split("\n")
        if cell.get("cell_type") == "code":
            for j, ln in enumerate(lines, 1):
                stripped = ln.lstrip()
                if stripped.startswith(("%", "!", "?")):       # IPython magics are not Python
                    ln = ln[: len(ln) - len(stripped)] + "pass"
                code.append(ln)
                code_map[len(code)] = f"cell {i} line {j}"
        elif cell.get("cell_type") == "markdown":
            for j, ln in enumerate(lines, 1):
                md.append(ln)
                md_map[len(md)] = f"cell {i} line {j}"
            md.append("")
    problem = ""
    pf = None
    if code:
        joined = "\n".join(code)
        try:
            pf = PyFile(rel, joined, ast.parse(joined), "source", _module(rel), "notebook", code_map)
        except SyntaxError as e:
            problem = f"notebook code does not parse: {e.msg}"
    df = DocFile(rel, "\n".join(md), "notebook", md_map) if md else None
    return pf, df, problem


ADR_HEAD = re.compile(r"^#{1,4}\s*(status|context|decision|consequences)\b", re.I | re.M)


def load(root: str | Path, name: str | None = None) -> Artifact:
    root = Path(root).resolve()
    if not root.exists():
        raise FileNotFoundError(root)
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    base = root.parent if root.is_file() else root
    art = Artifact(str(base), name or (root.stem if root.is_file() else root.name))
    for p in files:
        rel = p.relative_to(base).as_posix()
        if any(d in SKIP_DIRS for d in Path(rel).parts[:-1]):
            continue
        if SECRET_FILES.search(p.name):
            art.skipped.append((rel, "possible secret; not read"))
            continue
        ext = p.suffix.lower()
        if ext not in (".py", ".ipynb") and ext not in DOC_EXT:
            continue
        if p.is_symlink() and not p.resolve().is_relative_to(base):
            art.skipped.append((rel, "symlink leaves the project"))
            continue
        if p.stat().st_size > MAX_BYTES:
            art.skipped.append((rel, "larger than 2 MB"))
            continue
        try:
            with open(p, encoding="utf-8", newline="") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            art.skipped.append((rel, "not UTF-8"))
            continue
        if ext == ".py":
            if "\r" in text:                     # offsets assume \n; analyse a normalised view
                text = text.replace("\r\n", "\n").replace("\r", "\n")
            try:
                art.py.append(PyFile(rel, text, ast.parse(text), _role(rel), _module(rel)))
            except (SyntaxError, ValueError, RecursionError) as e:
                art.skipped.append((rel, f"does not parse: {e}"))
        elif ext == ".ipynb":
            try:
                pf, df, problem = _notebook(rel, text)
            except (ValueError, AttributeError) as e:
                art.skipped.append((rel, f"invalid notebook: {e}"))
                continue
            if pf:
                art.py.append(pf)
            if df:
                art.docs.append(df)
            if problem:
                art.skipped.append((rel, problem))
        else:
            if CHANGELOG.search(rel) or (ext == ".txt" and "require" in p.name):
                continue
            kind = DOC_EXT[ext]
            if kind == "markdown" and len({m.lower() for m in ADR_HEAD.findall(text)}) >= 2:
                kind = "adr"
            art.docs.append(DocFile(rel, text, kind))
    return art
