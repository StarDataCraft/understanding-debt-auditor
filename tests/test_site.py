"""The introduction must say the same in every language, and match the measured results."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "site"))
from build import build
from content import ALL
from play_content import PLAY


def test_languages_have_the_same_parts():
    shape = lambda v: [shape(x) for x in v] if isinstance(v, (list, tuple)) else type(v).__name__
    deep = lambda v: {k: deep(x) for k, x in v.items()} if isinstance(v, dict) else [deep(x) for x in v] if isinstance(v, (list, tuple)) else type(v).__name__
    assert len({json.dumps({k: shape(v) for k, v in sorted(t.items())}) for t in ALL}) == 1
    assert len({json.dumps(deep(t), sort_keys=True) for t in PLAY.values()}) == 1


def test_languages_state_the_same_numbers():
    text = lambda t: json.dumps([t[k] for k in ("sum", "why", "idea", "ask", "answer", "did", "found", "mean", "use", "use2", "alt")], ensure_ascii=False)
    nums = [sorted(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(\d),(\d)", r"\1.\2", text(t)))) for t in ALL]
    assert set(nums[0]) == set(nums[1]) == set(nums[2])


def test_published_pages_are_current_and_load_nothing_external():
    for p, html in build().items():
        assert p.read_text(encoding="utf-8") == html, f"run python site/build.py ({p.name})"
        assert p.suffix == ".md" or not re.search(r'(src=|url\()"?https?:', html)


def test_readme_links_exist():
    for f in ("README.md", "README.zh.md", "README.de.md"):
        for link in re.findall(r"\]\((?!https?:|#)([^)#]+)", (ROOT / f).read_text(encoding="utf-8")):
            assert (ROOT / link).exists(), (f, link)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_interactive_page_computes_what_it_claims():
    js = """const l = require(process.argv[1]), s = (d, o) => l.bm25plus(d, o).map(r => +r.score.toFixed(3)), o = (d, m) => l.order(l.bm25plus(d, m));
    const inputs = [...Array(2001).keys()].map(i => (i - 1000) / 10);
    console.log(JSON.stringify({s0: s(0), s5: s(5), flat: [0, .5, 1, 2, 3, 4, 5].map(d => o(d, false)), only: o(5, true), idle: l.idle(3, 2),
      shop: inputs.filter(x => l.rounds[0].old(x) !== l.rounds[0].now(x)), wait: l.rounds[1].choices.map(c => l.rounds[1].old(c[1]) !== l.rounds[1].now(c[1])),
      relu: inputs.filter(x => l.rounds[2].old(x) !== l.rounds[2].now(x)), known: [20, 80].map(x => l.rounds[0].old(x) === l.rounds[0].now(x))}))"""
    r = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "site/play.js")], capture_output=True, text=True, check=True).stdout)
    # From rank_bm25 47aa3dd: BM25Plus(docs, delta=0 and 5).get_scores(["agent", "memory"])
    assert r["s0"] == [1.639, 1.196, 1.284, 0] and r["s5"] == [10.802, 10.359, 10.447, 9.163]
    assert all(x == r["flat"][0] for x in r["flat"]) and r["only"][0] == 1 != r["flat"][0][0]
    assert r["idle"] == {"old": 6, "now": 2} and r["shop"] == [50] and r["wait"] == [False, False, True, True] and r["relu"] == [] and r["known"] == [True, True]


def test_redirects_reach_the_pages():
    for p in ("", "zh", "de"):
        target = re.search(r"url=([^\"]+)", (ROOT / p / "index.html").read_text(encoding="utf-8"))[1]
        assert (ROOT / p / target / "index.html").exists()
