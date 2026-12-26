"""Checks that need nothing but the document, or the document and a signature.

Three kinds of statement can be verified by arithmetic or lookup:
  * "from A to B, a C% improvement"            recomputed
  * "X outperforms Y on M", "X has the best M"  compared with a table in the same document
  * "`name` defaults to N" in prose             compared with the signature
Anything else stays unchecked; silence here is not agreement.
"""
from __future__ import annotations

import ast
import re

from .ingest import Artifact
from .model import Decision

# Whole numbers only: never the 8 of 86.9.
NUM = r"(?<![\d.])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\d]|\.\d)"
CHANGE = re.compile(rf"from\s+\$?({NUM})\s*(?:\\?%|\w+)?\s+to\s+\$?({NUM})\s*(?:\\?%|\w+)?[^.;\n]{{0,60}}?({NUM})\s*(\\?%|x\b|×|percentage points|percent|pp|points)", re.I)
BETTER = re.compile(r"\boutperforms?\b|\bbetter than\b|\bbeats\b|\bexceeds\b", re.I)
BEST = re.compile(r"\b(highest|best|lowest)\b", re.I)
LOWER_IS_BETTER = re.compile(r"loss|error|latency|time|cost|perplexity|memory", re.I)
PROSE_DEFAULT = re.compile(rf"`(\w+)`[^.`\n]{{0,60}}?\bdefaults?(?: value)?(?: is| to| of|:|=)?\s*`?(True|False|{NUM})\b")


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _g(x: float) -> str:
    return f"{x:.6g}"


def tables(text: str) -> list[dict]:
    """Pipe tables as {line, header, rows}."""
    out, rows, start = [], [], 0
    for i, ln in enumerate(text.split("\n") + [""], 1):
        s = ln.strip()
        if s.startswith("|") and s.count("|") >= 3:
            cells = [c.strip().strip("*`").strip() for c in s.strip("|").split("|")]
            start = start or i
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                rows.append(cells)
            continue
        if len(rows) >= 3:
            out.append({"line": start, "header": rows[0], "rows": rows[1:]})
        rows, start = [], 0
    return out


def check_change(sentence: str) -> tuple[bool, str] | None:
    m = CHANGE.search(sentence)
    if not m:
        return None
    a, b, said, unit = _num(m[1]), _num(m[2]), abs(_num(m[3])), m[4].lower().lstrip("\\")
    if a == 0 or b == 0:
        return None
    rel, diff, ratio = abs(b - a) / abs(a) * 100, abs(b - a), max(abs(a), abs(b)) / min(abs(a), abs(b))
    name, real = ("relative change", rel) if unit in ("%", "percent") else ("ratio", ratio) if unit in ("x", "×") else ("difference", diff)
    tol = max(0.51 * 10 ** -len(m[3].partition(".")[2]), 0.005 * said)
    if abs(real - said) <= tol:
        return True, f"The {name} from {m[1]} to {m[2]} is {_g(real)}, as stated."
    hint = " The stated number is the difference in points." if name == "relative change" and abs(diff - said) <= tol else ""
    return False, f"The {name} from {m[1]} to {m[2]} is {_g(real)}, not {m[3]}.{hint}"


def check_table(sentence: str, tabs: list[dict]) -> tuple[bool, str] | None:
    """Only when row labels and a column name from one table both appear in the sentence."""
    low = sentence.lower()
    for t in tabs:
        rows = {r[0].lower(): r for r in t["rows"] if r and len(r[0]) > 1}
        named = sorted((m.start(), k) for k in rows if (m := re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", low)))
        cols = [i for i, h in enumerate(t["header"]) if i and h and re.search(rf"(?<!\w){re.escape(h.lower())}(?!\w)", low)]
        if not named or len(cols) != 1:
            continue
        c, col = cols[0], t["header"][cols[0]]

        def value(k):
            m = re.fullmatch(rf"({NUM})\s*(?:%|(?:±|\+/-).*)?", rows[k][c]) if c < len(rows[k]) else None
            return _num(m[1]) if m else None
        less = bool(LOWER_IS_BETTER.search(col))
        verb = BETTER.search(low)
        if verb and len(named) == 2 and named[0][0] < verb.start() < named[1][0]:
            x, y = value(named[0][1]), value(named[1][1])
            if x is not None and y is not None:
                ok = x < y if less else x > y
                return ok, f"Table at line {t['line']}, {col}: {rows[named[0][1]][0]} {_g(x)}, {rows[named[1][1]][0]} {_g(y)}."
        elif (w := BEST.search(low)) and len(named) == 1:
            vals = {k: v for k in rows if (v := value(k)) is not None}
            if len(vals) == len(rows) and named[0][1] in vals:
                want_low = w[1] == "lowest" or w[1] == "best" and less
                top = (min if want_low else max)(vals.values())
                lead = [rows[k][0] for k, v in vals.items() if v == top]
                return vals[named[0][1]] == top, f"Table at line {t['line']}, {col}: {w[1]} is {', '.join(lead)} with {_g(top)}; {rows[named[0][1]][0]} has {_g(vals[named[0][1]])}."
    return None


def check_sentence(sentence: str, tabs: list[dict]) -> tuple[bool, str] | None:
    return check_change(sentence) or (check_table(sentence, tabs) if tabs else None)


def check_prose_defaults(art: Artifact, decisions: list[Decision]) -> None:
    """Defaults stated in the README and other prose. Reported only if no parameter of that name has the stated value."""
    named: dict[str, list[Decision]] = {}
    for d in decisions:
        if d.name and d.family in ("numeric-default", "flag-default"):
            named.setdefault(d.name, []).append(d)
    for doc in art.docs:
        for i, ln in enumerate(doc.text.split("\n"), 1):
            for m in PROSE_DEFAULT.finditer(ln):
                ds = named.get(m[1], [])
                try:
                    said, real = ast.literal_eval(m[2].replace(",", "")), [ast.literal_eval(d.value) for d in ds]
                except (ValueError, SyntaxError):
                    continue
                if ds and all(said != r for r in real):
                    for d, r in zip(ds, real):
                        d.contradictions.append(f"{doc.path}:{i} documents the default of `{d.name}` as {said!r}; the code uses {r!r}.")
