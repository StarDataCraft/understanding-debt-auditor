"""Statements in documents that can be recomputed."""
import pytest

from conftest import write
from uda import docs, extract, ingest
from uda.callgraph import CallGraph
from uda.checks import check_change, check_table, tables

TABLE = "| Model | F1 | Latency |\n|---|---|---|\n| Alpha | 0.71 | 20 |\n| Beta | 0.78 ± 0.01 | 35 |\n"


@pytest.mark.parametrize("text,ok", [
    ("rose from 50 to 60, a 20% gain", True), ("rose from 50% to 60%, a 10% improvement", False), ("fell from 200 ms to 50 ms, a 4x speedup", True),
    ("went from 70% to 84%, up 14 percentage points", True), ("dropped from 1,000 to 900, a 10% reduction", True), ("fell from 200\\% to 100\\%, a 50\\% drop", True)])
def test_changes(text, ok):
    assert check_change(text)[0] is ok


@pytest.mark.parametrize("text", ["increased from 75.6% to 86.9%.", "from 2.02% to 60.61% in accuracy with `v2`", "from 0 to 10, a 5% gain", "from Python 3.9 to 3.12"])
def test_nothing_is_invented(text):
    """The first three once produced false alarms because 86.9 was read as 8 and 6.9."""
    assert check_change(text) is None


@pytest.mark.parametrize("text,ok", [
    ("Alpha outperforms Beta on F1.", False), ("Beta has the best F1.", True), ("Alpha beats Beta on latency.", True), ("Beta has the best latency.", False),
    ("Gamma outperforms Beta on F1.", None), ("Alpha is good.", None), ("Alpha outperforms Beta on F1 and latency.", None)])
def test_tables(text, ok):
    r = check_table(text, tables(TABLE))
    assert (r and r[0]) is ok


def test_claims_and_prose_defaults(tmp_path):
    root = write(tmp_path / "p", {"m.py": "def f(size=5, on=True):\n    return size if on else 0\n",
                                  "README.md": "# m\n\nAccuracy rose from 50% to 60%, a 10% improvement over the last release.\n\n`size` defaults to 7. `on` defaults to True.\n"})
    art = ingest.load(root)
    ds = extract.extract(art, CallGraph(art))
    docs.attach_rationale(art, ds)
    assert [x for d in ds for x in d.contradictions] == ["README.md:5 documents the default of `size` as 7; the code uses 5."]
    c = docs.extract_claims(art)[0]
    assert c.checked == "contradicted" and "difference in points" in c.check_detail and c.loc.line == 3
