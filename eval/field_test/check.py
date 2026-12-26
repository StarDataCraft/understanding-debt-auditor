"""Confirm the gaps reported in docs/FIELD_TEST.md, in UDA's sandbox.

    python eval/field_test/check.py EVENHAND_CLONE PYTHON     # evenhand at b31f85d; PYTHON needs pytest, numpy and scipy

For each edit: do evenhand's own 48 tests notice it, and does a new test?
"""
import sys
from pathlib import Path

from uda import ingest
from uda.model import Mutation
from uda.verify import Runner

EDITS = [("evenhand/cli.py", "{(x - 1) * 100:+.1f}", "{(x + 1) * 100:+.1f}"), ("evenhand/cli.py", "{(x - 1) * 100:+.1f}", "{(x - 1) * 200:+.1f}"),
         ("evenhand/cli.py", "{100*(1-a.alpha):g}", "{100*(1+a.alpha):g}"), ("standalone/evenhand.py", "((r - 1) * 100)", "((r + 1) * 100)"),
         ("standalone/evenhand.py", "((r - 1) * 100)", "((r - 1) * 200)"), ("evenhand/runner.py", "el / 1e9", "el / 2e9")]
NEW = ("tests/test_shown_numbers.py", Path(__file__).with_name("test_shown_numbers.py").read_text(encoding="utf-8"))


def outcome(res):
    return sum(o == "passed" for o in res["tests"].values()), sum(o == "failed" for o in res["tests"].values())


def main(repo, python):
    r = Runner(ingest.load(Path(repo)), python)
    good = outcome(r.pytest(extra_file=NEW)) == (3, 0)
    print("unchanged: own tests", outcome(r.pytest()), "new tests", outcome(r.pytest(extra_file=NEW)), "(passed, failed)")
    for file, old, new in EDITS:
        f = next(f for f in r.art.py if f.path == file)
        assert f.text.count(old) == 1, (file, old)
        at = f.text.index(old)
        m = Mutation("x", "edit", file, at, at + len(old), new, old, "field")
        own, mine = outcome(r.pytest(mutation=m)), outcome(r.pytest(mutation=m, extra_file=NEW))
        good &= own == (48, 0) and mine[1] >= 1
        print(f"{file}: {old}  ->  {new}\n    own tests {own}, new tests {mine}")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
