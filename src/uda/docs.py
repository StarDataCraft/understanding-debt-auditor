"""Rationale lookup, documentation claims, ADRs, and doc/code contradictions.

Everything here is lexical. It reports what the text says, never whether the
text is true, except for documented defaults, which are compared with the code,
and the arithmetic and table checks in checks.py.
"""
from __future__ import annotations

import ast
import re
import tokenize
import io

from .callgraph import FN
from .checks import check_prose_defaults, check_sentence, tables
from .ingest import Artifact, DocFile, PyFile, redact
from .model import Claim, Decision, Location, Rationale, short_hash

REASON = re.compile(r"\b(because|since|so that|in order to|to (?:prevent|avoid|ensure|allow|support|keep|mediate)|otherwise|"
                    r"prevents?|avoids?|ensures?|must not|cannot be|due to|the reason|this (?:allows|means|sets)|"
                    r"rather than|instead of|trade-?off|compatib\w+|suitable for|recommended)\b", re.I)
URL = re.compile(r"https?://[^\s)>\]]+|\barXiv:\d{4}\.\d{4,5}|\bdoi:\S+|\[@[\w:-]+\]|\\cite\w*\{[^}]+\}|\bSee \[[^\]]+\]", re.I)

CUES: list[tuple[str, re.Pattern]] = [
    ("quantitative", re.compile(r"(\d+(\.\d+)?\s?(%|x\b|×)\s|\b\d+(\.\d+)? times (faster|slower|more|less|better)|\b(accuracy|recall|precision|f1|auc|loss|speed-?up|bleu|perplexity)\b[^.]{0,40}\d)", re.I)),
    ("comparative", re.compile(r"\b(faster|slower|outperform\w*|state[- ]of[- ]the[- ]art|more (efficient|accurate|robust)|better than|superior|significantly|optimal|best)\b", re.I)),
    ("security", re.compile(r"\b(secure(ly)?|tamper\w*|untrusted|attacker\w*|vulnerab\w*|cryptograph\w*|constant[- ]time|unsafe)\b", re.I)),
    ("guarantee", re.compile(r"\b(guarantee\w*|always|never|ensures?|cannot|will not|impossible|thread[- ]safe|deterministic\w*)\b", re.I)),
    ("assumption", re.compile(r"\b(assum\w+|suppose|presum\w+|we take|provided that|neglect\w*|approximately|w\.l\.o\.g|without loss of generality)\b|\\approx", re.I)),
]
SPECULATIVE = re.compile(r"\b(may|might|could|likely|possibly|probably|we (believe|expect|hypothesi[sz]e)|suggests?|appears? to|seems?)\b", re.I)
OBSERVED = re.compile(r"\b(we (observe|measure|find|found|observed|measured)|measured|results? show|experiments? show|benchmark\w*|in our (tests|experiments)|table \d|figure \d)\b", re.I)


# -- rationale ----------------------------------------------------------
def _comments(f: PyFile) -> dict[int, str]:
    out: dict[int, str] = {}
    try:
        for t in tokenize.generate_tokens(io.StringIO(f.text).readline):
            if t.type == tokenize.COMMENT:
                out[t.start[0]] = t.string.lstrip("#: ").strip()
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return out


def _mk(file: str, line: int, text: str) -> Rationale:
    link = URL.search(text)
    return Rationale(file, line, redact(" ".join(text.split()))[:400], bool(REASON.search(text)), link.group(0)[:200] if link else "")


def _doc_entry(doc: str, name: str) -> tuple[int, str] | None:
    """The docstring paragraph for a parameter: reST, Google or NumPy style."""
    lines = doc.split("\n")
    for i, ln in enumerate(lines):
        if re.match(rf"\s*(:param\s+(?:[\w\[\], |]+\s+)?{re.escape(name)}\s*:|\*{{0,2}}{re.escape(name)}\s*(\([^)]*\))?\s*:|:?`+{re.escape(name)}`+)", ln):
            ind = len(ln) - len(ln.lstrip())
            j = i + 1
            while j < len(lines) and lines[j].strip() and len(lines[j]) - len(lines[j].lstrip()) > ind:
                j += 1
            return i, "\n".join(lines[i:j])
    return None


def attach_rationale(art: Artifact, decisions: list[Decision]) -> None:
    files = {f.path: f for f in art.source}
    comments = {p: _comments(f) for p, f in files.items()}
    scopes: dict[str, list] = {}
    for p, f in files.items():
        scopes[p] = [(n, n.body[0]) for n in ast.walk(f.tree)
                     if isinstance(n, FN + (ast.ClassDef,)) and ast.get_docstring(n, clean=False) is not None]
    doc_lines = [(d, i, ln) for d in art.docs for i, ln in enumerate(d.text.split("\n"), 1) if ln.strip()]
    names: dict[str, int] = {}
    for d in decisions:
        names[d.name] = names.get(d.name, 0) + 1

    for d in decisions:
        f, cm = files[d.loc.file], comments[d.loc.file]
        found: list[Rationale] = []
        for ln in range(d.loc.line, d.loc.end_line + 1):
            if ln in cm and not cm[ln].startswith(("type:", "noqa", "pragma", "pyright")):
                found.append(_mk(f.path, ln, cm[ln]))
        # contiguous comment block above the statement that contains the decision
        ln, block = d.loc.line - 1, []
        while ln in cm and f.lines[ln - 1].lstrip().startswith("#"):
            block.insert(0, cm[ln])
            ln -= 1
        if block:
            found.append(_mk(f.path, ln + 1, " ".join(block)))
        # enclosing docstrings
        for node, expr in scopes[f.path]:
            if not (node.lineno <= d.loc.line <= node.end_lineno):
                continue
            doc = expr.value.value
            entry = _doc_entry(doc, d.name) if d.name else None
            if entry:
                r = _mk(f.path, expr.lineno + entry[0], entry[1])
                found.append(r)
                _check_default(d, entry[1], f"{f.path}:{expr.lineno + entry[0]}")
            else:
                toks = {t for t in re.findall(r"[A-Za-z_]{4,}", d.name or "") } or \
                    {t for t in re.findall(r"[A-Za-z_]{4,}", d.snippet) if t not in ("self", "return", "None", "True", "False", "raise", "except", "Exception", "assert")}
                for i, para in enumerate(re.split(r"(?<=[.!?])\s+", doc)):
                    if REASON.search(para) and any(re.search(rf"\b{re.escape(t.strip('_'))}\b", para, re.I) for t in toks):
                        off = doc[: doc.find(para)].count("\n")
                        found.append(_mk(f.path, expr.lineno + off, para))
                        break
        # project documentation that names the parameter or constant in code style
        if d.name and (len(d.name) >= 5 or names[d.name] == 1 and len(d.name) >= 3):
            rx = re.compile(rf"(`+[\w.]*\b{re.escape(d.name)}\b[^`]*`+|\b{re.escape(d.name)}\s*=)")
            for doc, i, text in doc_lines:
                if rx.search(text):
                    found.append(_mk(doc.path, i, text))
                    if sum(r.file == doc.path for r in found) >= 2:
                        break
        uniq = {(r.file, r.line): r for r in found}
        d.rationale = list(uniq.values())[:6]
    check_prose_defaults(art, decisions)


DEFAULT_CLAIM = re.compile(r"\bdefaults?\s*(?:value\s*)?(?:is|to|:|=|of)?\s*(?:is\s+|to\s+)?`*(True|False|None|-?\d+(?:\.\d+)?|\"[^\"]*\"|'[^']*')`*", re.I)


def _check_default(d: Decision, text: str, where: str) -> None:
    if d.family not in ("numeric-default", "flag-default", "string-default"):
        return
    m = DEFAULT_CLAIM.search(text)
    if not m:
        return
    try:
        said, real = ast.literal_eval(m.group(1)), ast.literal_eval(d.value)
    except (ValueError, SyntaxError):
        return
    if said != real:
        d.contradictions.append(f"{where} documents the default of `{d.name}` as {said!r}; the code uses {real!r}.")


# -- claims -------------------------------------------------------------
def _blocks(doc: DocFile):
    """Yield (line, paragraph, previous_or_next_is_code) for prose only."""
    lines, out, buf, start, fence = doc.text.split("\n"), [], [], 0, False
    code_at = set()
    for i, ln in enumerate(lines, 1):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
            code_at.add(i)
            if buf:
                out.append((start, buf)); buf = []
            continue
        is_code = fence or (doc.kind in ("rst", "markdown", "adr") and ln.startswith("    ")) or ln.lstrip().startswith((">>>", ".. ", "|", "#"))
        if is_code or not ln.strip():
            if is_code:
                code_at.add(i)
            if buf:
                out.append((start, buf)); buf = []
            continue
        if not buf:
            start = i
        buf.append(ln)
    if buf:
        out.append((start, buf))
    for s, b in out:
        near = any(k in code_at and lines[k - 1].strip().startswith((">>>", "```", "~~~", "    ")) for k in range(s + len(b), s + len(b) + 4))
        yield s, b, near


def extract_claims(art: Artifact, limit: int = 60) -> list[Claim]:
    out: list[Claim] = []
    for doc in art.docs:
        tabs = tables(doc.text)
        for start, buf, near_code in _blocks(doc):
            para = "\n".join(buf)
            pos = 0
            for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z`*\[])", para):
                at = para.find(sent, pos)
                pos = at + len(sent)
                clean = " ".join(sent.split())
                if len(clean) < 25 or len(clean) > 500:
                    continue
                check = check_sentence(clean, tabs)
                kind = next((k for k, rx in CUES if rx.search(clean)), "quantitative" if check else None)
                if not kind:
                    continue
                line = start + para[:at].count("\n")
                link = URL.search(clean) or re.search(r"\]\([^)]+\)|`[^`]+ <[^>]+>`_|:\w+:`[^`]+`", clean)
                support, detail = ("reference", link.group(0)[:160]) if link else \
                    ("code_example", "code block follows") if near_code else ("none", "")
                epi = "assumption" if kind == "assumption" else "speculation" if SPECULATIVE.search(clean) else \
                    "observation" if OBSERVED.search(clean) else "asserted as fact"
                sym = doc.line_origin.get(line, "")
                out.append(Claim(short_hash(doc.path, clean), redact(clean), Location(doc.path, line, line, sym), kind, epi, support, detail,
                                 "" if check is None else "consistent" if check[0] else "contradicted", redact(check[1]) if check else ""))
    order = {"security": 0, "quantitative": 1, "guarantee": 2, "assumption": 3, "comparative": 4}
    out.sort(key=lambda c: (c.checked != "contradicted", c.support != "none", order[c.kind], c.loc.file, c.loc.line))
    return out[:limit]


# -- decision records and prose decisions -------------------------------
SECTION = re.compile(r"^#{1,4}\s*(.+?)\s*#*$", re.M)


def extract_doc_decisions(art: Artifact) -> list[Decision]:
    """ADRs, plus assumptions stated in manuscripts, reports and derivations."""
    out = []
    for doc in art.docs:
        if doc.kind == "adr":
            heads = [(m.start(), m.group(1)) for m in SECTION.finditer(doc.text)]
            sec = {}
            for (s, h), nxt in zip(heads, heads[1:] + [(len(doc.text), "")]):
                sec[h.lower().split()[0]] = (doc.text[:s].count("\n") + 1, doc.text[s:nxt[0]].split("\n", 1)[-1].strip())
            if "decision" not in sec:
                continue
            line, body = sec["decision"]
            title = heads[0][1] if heads else doc.path
            d = Decision(short_hash(doc.path, "adr"), f"ADR: {title[:80]}", "design", "constant",
                         Location(doc.path, line, line + body.count("\n") + 1, title), redact(body[:400]), consequence=0.7,
                         why="A recorded architecture decision; later work assumes it still holds.",
                         fingerprint=short_hash(" ".join(body.split()), n=12), executable=False)
            for key in ("context", "rationale", "consequences"):
                if sec.get(key, (0, ""))[1]:
                    d.rationale.append(_mk(doc.path, sec[key][0], sec[key][1]))
            if not any(k.startswith(("alternative", "option", "considered")) for k in sec):
                d.why += " It lists no alternatives considered."
            out.append(d)
        elif doc.kind in ("latex", "notebook") or re.search(r"(paper|report|manuscript|derivation|experiment)", doc.path, re.I):
            rx = dict(CUES)["assumption"]
            for i, ln in enumerate(doc.text.split("\n"), 1):
                if rx.search(ln) and len(ln.strip()) > 25 and not ln.lstrip().startswith(("%", "#")):
                    text = " ".join(ln.split())
                    d = Decision(short_hash(doc.path, text), f"Stated assumption: {text[:80]}", "assumption", "guard",
                                 Location(doc.path, i, i, doc.line_origin.get(i, "")), redact(text[:400]), consequence=0.6,
                                 why="Conclusions later in the document depend on this holding.",
                                 fingerprint=short_hash(text, n=12), executable=False)
                    r = _mk(doc.path, i, text)
                    if r.gives_reason or r.link:
                        d.rationale.append(r)
                    out.append(d)
    return out
