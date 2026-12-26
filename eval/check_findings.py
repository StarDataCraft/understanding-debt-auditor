"""Confirm the two examples used in docs/booklet. Runs in UDA's sandbox.

    python eval/check_findings.py CORPUS_DIR [PYTHON]        # needs tenacity and rank_bm25 at the commits in the README
"""
import sys
from pathlib import Path

from uda import ingest
from uda.model import Mutation
from uda.verify import Runner

IDLE = '''
from tenacity import retry, stop_after_attempt, wait_fixed

def test_idle_time_adds_up_over_retries():
    calls = []
    @retry(wait=wait_fixed(2), stop=stop_after_attempt(4), sleep=lambda s: None)
    def f():
        calls.append(1)
        if len(calls) < 4:
            raise ValueError
    f()
    assert f.statistics["idle_for"] == 6
'''
DELTA = '''
import random
import numpy as np
from rank_bm25 import BM25Plus

def test_delta_shifts_every_document_equally():
    rng = random.Random(0)
    for _ in range(300):
        docs = [[rng.choice("abcdefgh") for _ in range(rng.randint(1, 12))] for _ in range(8)]
        query = [rng.choice("abcdefgh") for _ in range(2)]
        shift = BM25Plus(docs, delta=1).get_scores(query) - BM25Plus(docs, delta=0).get_scores(query)
        assert np.allclose(shift, shift[0])
'''


def main(corpus, python=sys.executable):
    r = Runner(ingest.load(Path(corpus, "tenacity")), python)
    f = next(f for f in r.art.py if f.path == "tenacity/__init__.py")
    old = 'self.statistics["idle_for"] += sleep'
    at = f.text.index(old)
    change = Mutation("idle", "+= becomes =", f.path, at, at + len(old), old.replace("+=", "="), old, "assign")
    passed = lambda res: sum(o == "passed" for o in res["tests"].values())
    a, b = r.pytest(), r.pytest(mutation=change)
    c, d = r.pytest(extra_file=("test_idle.py", IDLE)), r.pytest(extra_file=("test_idle.py", IDLE), mutation=change)
    print(f"tenacity: {passed(a)} tests pass before the change and {passed(b)} after it")
    print(f"tenacity: a new test of the total {'passes' if passed(c) else 'fails'} before and {'passes' if passed(d) else 'fails'} after")
    e = Runner(ingest.load(Path(corpus, "rank_bm25")), python).pytest(extra_file=("test_delta.py", DELTA))
    print(f"rank_bm25: delta adds the same amount to every document in 300 random collections: {bool(passed(e))}")
    return 0 if passed(a) == passed(b) > 0 and passed(c) and not passed(d) and passed(e) else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
