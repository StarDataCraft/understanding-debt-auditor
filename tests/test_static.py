"""Ingestion, extraction, documents, call graph. Nothing is executed here."""
import ast
import json

import pytest

from conftest import write
from uda import audit as A, docs, extract, ingest
from uda.callgraph import CallGraph


def analyse(root, files):
    art = ingest.load(write(root, files))
    g = CallGraph(art)
    ds = extract.extract(art, g)
    docs.attach_rationale(art, ds)
    return art, g, ds


def test_mutations_keep_line_numbers_and_compile(tmp_path):
    src = '''
        import hmac
        LIMIT = 3
        def f(a, b=0.5, *, c=True, d="é", e=b"x"):
            """é"""
            s = "é"; ok = a < b
            if (a >
                    b and
                    c):
                raise ValueError
            try:
                x = a * 0.5 + b - 3
                y = 1
            except Exception:
                x = 0
                y = 0
            assert a <= 9, "no"
            for i in reversed([1, 2]):
                pass
            return hmac.compare_digest(a, b)
        '''
    art, _, ds = analyse(tmp_path, {"m.py": src})
    f = art.py[0]
    muts = [m for d in ds for m in d.mutations]
    assert len(muts) >= 11
    for m in muts:
        assert f.text[m.start:m.end] == m.original
        new = f.text[:m.start] + m.replacement + f.text[m.end:]
        assert new != f.text and new.count("\n") == f.text.count("\n")
        ast.parse(new)


def test_ids_survive_edits_elsewhere_and_fingerprint_ignores_comments(tmp_path):
    one = {"m.py": "def f(k=2):\n    return k * 0.3 + 1\n"}
    two = {"m.py": "import os\n\ndef f(k=2):\n    # why\n    return k * 0.3 + 1\n"}
    three = {"m.py": "def f(k=2):\n    return k * 0.3 + 2\n"}
    k = [next(d for d in analyse(tmp_path / str(i), x)[2] if d.name == "k") for i, x in enumerate((one, two, three))]
    assert k[0].id == k[1].id == k[2].id
    assert k[0].fingerprint == k[1].fingerprint != k[2].fingerprint


def test_overload_stubs_and_tests_are_not_decisions(tmp_path):
    _, _, ds = analyse(tmp_path, {
        "m.py": "import typing as t\n@t.overload\ndef f(a: int = 1): ...\ndef f(a=2):\n    return a\n",
        "tests/test_m.py": "def test(x=5): pass\n", ".github/bench.py": "def b(n=9): pass\n"})
    assert [d.value for d in ds] == ["2"]


def test_rationale_and_documented_default_contradiction(tmp_path):
    _, _, ds = analyse(tmp_path, {"m.py": '"""x"""\ndef f(rate=0.1):\n    """Do.\n\n    :param rate: tax rate. Defaults to 0.2.\n    """\n    # Reject refunds because the ledger is unsigned.\n    if rate < 0:\n        raise ValueError\n'})
    rate = next(d for d in ds if d.name == "rate")
    assert "0.2" in rate.contradictions[0] and "0.1" in rate.contradictions[0]
    guard = next(d for d in ds if d.family == "guard")
    assert guard.rationale[0].gives_reason and guard.rationale[0].line == 7


def test_example_call_is_not_a_documented_default(tmp_path):
    _, _, ds = analyse(tmp_path, {"m.py": 'def f(rate=0.1):\n    """Use rate=0.9 for luxury goods."""\n    return rate\n'})
    assert ds[0].contradictions == []


def test_call_graph_does_not_link_sibling_classes(tmp_path):
    _, g, _ = analyse(tmp_path, {"m.py": "class B:\n    def __init__(self):\n        self.go()\n    def go(self):\n        raise NotImplementedError\nclass X(B):\n    def go(self):\n        return 1\nclass Y(B):\n    def __init__(self):\n        super().__init__()\n    def go(self):\n        return 2\n"})
    up = {g.funcs[k].qualname for k in g.ancestors("m:X.go")}
    assert "B.__init__" in up and "Y.__init__" not in up


def test_secrets_are_skipped_or_redacted(tmp_path):
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    art, _, ds = analyse(tmp_path, {".env": "X=1", "m.py": f'class C:\n    api_key = "{key}"\n    password = "hunter2hunter2"\n', "note.md": f"It is always safe to use {key} here in public.\n"})
    assert art.skipped == [(".env", "possible secret; not read")]
    shown = json.dumps([vars(d) for d in ds] + [c.text for c in docs.extract_claims(art)], default=str)
    assert key not in shown and "hunter2" not in shown
    assert sum("hard-coded secret" in d.title for d in ds) == 2


def test_notebook_latex_and_adr(tmp_path):
    nb = {"cells": [{"cell_type": "markdown", "source": ["We assume the noise is Gaussian in every run.\n"]},
                    {"cell_type": "code", "source": ["%matplotlib inline\n", "def f(lr=0.01):\n", "    return lr\n"]}]}
    root = write(tmp_path, {
        "paper.tex": "We assume that the loss is convex near the optimum.\nOur method outperforms all baselines by a wide margin.\n",
        "docs/adr/0001.md": "# Use SQLite\n\n## Status\nAccepted\n\n## Context\nWe need local storage because users work offline.\n\n## Decision\nStore evidence in SQLite.\n",
        "broken.py": "def (:\n"})
    (root / "run.ipynb").write_text(json.dumps(nb))
    art = ingest.load(root)
    ds = extract.extract(art, CallGraph(art)) + docs.extract_doc_decisions(art)
    titles = " | ".join(d.title for d in ds)
    assert "loss is convex" in titles and "noise is Gaussian" in titles and "ADR: Use SQLite" in titles
    lr = next(d for d in ds if d.name == "lr")
    assert "cell 1 line 2" in lr.loc.symbol and not lr.executable
    adr = next(d for d in ds if d.title.startswith("ADR"))
    assert adr.rationale[0].gives_reason and "no alternatives" in adr.why
    assert any("outperforms" in c.text and c.support == "none" for c in docs.extract_claims(art))
    assert art.skipped[0][0] == "broken.py"


def test_patch_line_numbers():
    diff = "--- a/m.py\n+++ b/m.py\n@@ -1,3 +1,4 @@\n a\n-b\n+c\n+++ d\n e\n@@ -10 +11,2 @@\n x\n+y\n"
    assert A.patch_lines(diff) == {"m.py": {2, 3, 12}}


def test_symlink_out_of_project_is_not_read(tmp_path):
    (tmp_path / "out.py").write_text("SECRET = 5\n")
    p = tmp_path / "proj"
    p.mkdir()
    (p / "in.py").symlink_to(tmp_path / "out.py")
    assert ingest.load(p).py == []


def test_question_limit_is_validated():
    from uda.question import edits
    for bad in (0, 9):
        with pytest.raises(ValueError):
            edits(None, bad)
