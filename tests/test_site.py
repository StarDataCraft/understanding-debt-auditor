"""The introduction must say the same in every language, and match the measured results."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "site"))
from build import build
from content import ALL


def test_languages_have_the_same_parts():
    shape = lambda v: [shape(x) for x in v] if isinstance(v, (list, tuple)) else type(v).__name__
    assert len({json.dumps({k: shape(v) for k, v in sorted(t.items())}) for t in ALL}) == 1


def test_languages_state_the_same_numbers():
    text = lambda t: json.dumps([t[k] for k in ("sum", "why", "idea", "ask", "answer", "did", "found", "mean", "use", "use2", "alt")], ensure_ascii=False)
    nums = [sorted(re.findall(r"\d+(?:\.\d+)?", text(t))) for t in ALL]
    assert set(nums[0]) == set(nums[1]) == set(nums[2])


def test_published_pages_are_current_and_load_nothing_external():
    for p, html in build().items():
        assert p.read_text(encoding="utf-8") == html, f"run python site/build.py ({p.name})"
        assert p.suffix == ".md" or not re.search(r'(src=|url\()"?https?:', html)


def test_readme_links_exist():
    for f in ("README.md", "README.zh.md", "README.de.md"):
        for link in re.findall(r"\]\((?!https?:|#)([^)#]+)", (ROOT / f).read_text(encoding="utf-8")):
            assert (ROOT / link).exists(), (f, link)
