"""One question for a pull request, as GitHub Markdown.

The reader sees real one-line edits to the code under review and decides which
of them the tests would miss. The answer is folded, so attempting comes first.
"""
from __future__ import annotations

import random
import re

from .assess import Assessor
from .audit import runner_of
from .experiments import _line_diff

MARK = "<!-- understanding-debt-auditor -->"
MISSED = ("silent", "no-effect", "not-reached")


def _fence(text: str, lang: str = "") -> str:
    """A code fence longer than any run of backticks in the text, so project text cannot close it."""
    n = max([2] + [len(r) for r in re.findall(r"`+", text)]) + 1
    return f"{'`' * n}{lang}\n{text}\n{'`' * n}"


def _code(text: str) -> str:
    t = " ".join(text.split()).replace("`", "'")
    return f"`{t}`"


def edits(a: Assessor, limit: int = 4) -> list[dict]:
    if limit < 1 or limit > 4:
        raise ValueError("Show between 1 and 4 edits.")
    files = {f.path: f for f in runner_of(a.audit).art.py}
    out, seen = [], set()
    for d in a.decisions.values():
        runs = d.verification.get("runs", [])
        if not runs and d.verification.get("status") == "not-reached":
            # No test imports the file, so no run was needed: every edit to it goes unnoticed.
            runs = [{"mutation": m.id, "status": "not-reached"} for m in d.mutations[:2]]
        for r in runs:
            m = next(m for m in d.mutations if m.id == r["mutation"])
            diff = _line_diff(m, files[m.file])
            if diff in seen:
                continue
            seen.add(diff)
            line = files[m.file].text[:m.start].count("\n") + 1
            out.append({"diff": diff, "where": f"{m.file}:{line}", "missed": r["status"] in MISSED, "run": r, "decision": d})
    missed, caught = [e for e in out if e["missed"]], [e for e in out if not e["missed"]]
    # Show both kinds when both exist; misses come first because they need a person.
    n = max(limit - len(caught), limit - limit // 2)
    pick = missed[:n]
    pick += caught[: limit - len(pick)]
    random.Random("".join(sorted(e["diff"] for e in pick))).shuffle(pick)
    return pick


def _verdict(e: dict, skipped: int = 0) -> str:
    r = e["run"]
    if r["status"] == "detected":
        if r["how"]:
            return f"**Caught.** The test suite {r['how']}."
        return f"**Caught** by {r['n_failing']} test{'s' * (r['n_failing'] != 1)}, such as {_code(r['failing_tests'][0].split('::', 1)[-1])}."
    if r["status"] == "silent":
        return f"**Missed.** {r['n_changed']} of {r['n_calls']} recorded results changed, and every test still passed."
    if r["status"] == "not-reached":
        return "**Missed.** No test that ran here reaches this line." if skipped else "**Missed.** No test runs this line."
    return "**Missed.** The tests run this line and saw no difference. Either a test is missing, or the two versions really do behave the same. Which is it?"


def markdown(a: Assessor, limit: int = 4) -> str:
    au, pick = a.audit, edits(a, limit)
    unread = au.get("unrecognised_changes") or []
    skipped = au["baseline"].get("skipped") or 0
    L = [MARK]
    if pick:
        n = len(pick)
        L += ["### Before you merge: which of these would your tests miss?", "",
              f"Each edit below changes one line {'that this pull request adds' if au['patch'] else 'of this project'}. "
              f"UDA made {'it' if n == 1 else 'each one'} in a separate copy and ran the {au['baseline']['passed']} tests that pass today. "
              "Decide before you open the answer. Any number can be right, including none.", ""]
        if skipped:
            L += [f"{skipped} more test{'s were' if skipped != 1 else ' was'} skipped in the sandbox. An edit that only skipped tests would catch counts as missed here.", ""]
        for k, e in zip("ABCD", pick):
            L += [f"**{k}.** {_code(e['where'])}", "", _fence(e["diff"], "diff"), ""]
        L += ["<details>", "<summary>Show the answer</summary>", ""]
        L += [f"- **{k}.** {_verdict(e, skipped)}" for k, e in zip("ABCD", pick)]
        if any(e["missed"] for e in pick):
            L += ["", "For a missed edit, you are the only check. If you can say what would go wrong, you understand the line. A test that fails on the edit would keep that knowledge in the project."]
        L += ["", "</details>", ""]
    else:
        L += ["### Nothing here that UDA can test", "", au["baseline"].get("reason") or "UDA recognised no decision that it can change and test.", ""]
    if unread:
        L += [f"UDA also found {len(unread)} changed function{'s' * (len(unread) != 1)} it could not read. Please check {'these' if len(unread) != 1 else 'this one'} yourself:", ""]
        L += [f"- {_code(x)}" for x in unread[:10]] + ([f"- and {len(unread) - 10} more"] if len(unread) > 10 else []) + [""]
    L += ["<sub>This does not block merging and records nothing about you.</sub>", ""]
    return "\n".join(L)
