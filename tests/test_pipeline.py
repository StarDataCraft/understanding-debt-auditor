"""The full pipeline on a toy project whose right answers are known in advance."""
import hashlib
import json
from pathlib import Path

import pytest

from conftest import by, exp, write
from uda import audit as A, report, sandbox
from uda.assess import Assessor
from uda.evidence import Store

pytestmark = pytest.mark.skipif(not sandbox.available(), reason="needs Linux namespaces")


def test_sandbox_blocks_escape():
    r = sandbox.self_test()
    assert r.pop("write inside copy") == "ALLOWED"
    assert r.pop("isolation") == "namespace"
    assert set(r.values()) == {"blocked"}


def test_no_execution_without_isolation(monkeypatch, shop):
    monkeypatch.setattr(sandbox, "available", lambda *_: False)
    with sandbox.workspace(shop) as ws, pytest.raises(sandbox.IsolationUnavailable):
        sandbox.run(ws, ["true"])


@pytest.mark.parametrize("match,status", [
    ({"name": "rate"}, "detected"),
    ({"name": "bonus"}, "silent"),                       # test_loyalty_runs asserts nothing
    ({"name": "floor"}, "no-effect"),                    # 1 and 50 are far from the boundary
    ({"title": "unused: boundary"}, "not-reached"),
    ({"title": "rejects amount < 0"}, "no-effect"),      # the boundary flip at 0 is never tried
])
def test_known_verification_status(a, match, status):
    assert by(a, **match).verification["status"] == status


def test_clock_values_are_not_reported_as_effects(audit):
    pairs = [p for d in audit["decisions"] for r in d["verification"].get("runs", []) for p in r["pairs"]]
    assert pairs and not any("'at'" in x["path"] for p in pairs for x in p["leaves"])


def test_docs_example_supplies_observations(a):
    d = by(a, title="unused: formula")
    assert d.verification["status"] == "not-reached" and d.verification["docs"]["n_changed"]
    assert "documentation" in exp(a, d, "prediction")["action"]


def test_project_is_untouched(shop, audit):
    before = {p: hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(shop).rglob("*") if p.is_file()}
    A.run_audit(shop, name="again", budget=2)
    assert before == {p: hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(shop).rglob("*") if p.is_file()}


def test_reports_never_contain_answers(a):
    e = exp(a, by(a, name="rate"), "prediction")
    s = a.sealed[e["id"]]
    html, md = report.html(a), report.markdown(a)
    for text in (html, md):
        assert "sealed" not in text and s["diff"].splitlines()[1] not in text
    seen = next(x for x in report.payload(a)["experiments"] if x["id"] == e["id"])
    assert seen["hints"] == [] and "answers" not in seen
    blind = [x for x in report.payload(a)["experiments"] if x["type"] == "failure-injection"]
    assert blind and all(x["decision_id"] == "" and x["family"] == "" for x in blind)
    assert "Provisional" in md


def test_every_experiment_is_complete(audit):
    for e in audit["experiments"]:
        for k in ("concept", "prior", "minutes", "action", "verification", "outcome", "completion"):
            assert e[k], (e["type"], k)
        assert 3 <= e["minutes"] <= 15 and 0 <= e["chance"] <= 0.5


def test_prediction_right_wrong_unsure(a):
    e = exp(a, by(a, name="rate"), "prediction")
    truth = a.sealed[e["id"]]["answers"]
    assert a.submit(e["id"], "unsure")["outcome"] == "unsure"
    assert a.store.dimension_state("shop", by(a, name="rate"), "causal")["state"] == "uncertain"
    wrong = [next(k for k in i["options"] if k != t) for i, t in zip(e["items"], truth)]
    assert a.submit(e["id"], wrong, confidence=90)["state"] == "misconception"
    b = Assessor(a.audit, Store(":memory:"))
    r = b.submit(e["id"], truth)
    assert r["outcome"] == "correct" and r["weight"] > 0
    with pytest.raises(ValueError):
        b.submit(e["id"], ["nonsense"] * len(truth))


def test_test_writing_is_checked_by_running(a):
    e = exp(a, by(a, name="bonus"), "test-writing", "counterexample")
    imp = "from shop.price import Pricer\n"
    bad = a.submit(e["id"], imp + "def test_x():\n    assert Pricer().loyalty(2) == 99\n")
    blind = a.submit(e["id"], imp + "def test_x():\n    Pricer().loyalty(2)\n")
    assert bad["outcome"] == blind["outcome"] == "not yet" and a.store.attempts("shop") == []
    assert a.submit(e["id"], imp + "def test_x():\n    assert Pricer().loyalty(2) == 6\n")["outcome"] == "correct"


def test_blind_debugging_by_location_and_by_repair(a):
    e = next(e for e in a.audit["experiments"] if e["type"] == "failure-injection")
    s = a.sealed[e["id"]]
    ws = a.workspace(e["id"])
    broken = (ws / s["file"]).read_text()
    assert broken != (Path(a.audit["root"]) / s["file"]).read_text()
    assert a.submit(e["id"], {"dir": str(ws)})["outcome"] == "not yet"
    miss = a.submit(e["id"], f"{s['file']}:1")
    assert miss["outcome"] == "incorrect" and s["diff"] not in miss["feedback"]
    (ws / s["file"]).write_text((Path(a.audit["root"]) / s["file"]).read_text())
    assert a.submit(e["id"], {"dir": str(ws)})["outcome"] == "correct"
    b = Assessor(a.audit, Store(":memory:"))
    assert b.submit(e["id"], f"{s['file']}:{s['line']}")["outcome"] == "correct"


def test_explanation_alone_never_demonstrates(a):
    d = by(a, name="rate")
    text = "The rate multiplies every amount, so raising it raises every total in proportion to the amount."
    ok = a.explain(d.id, text, "Pricer.total", "a total that ignores rate")
    odd = a.explain(d.id, "Completely different but long enough wording about taxes being added on top of the sum.", "Pricer.total", "totals that stay the same")
    assert ok["outcome"] == odd["outcome"] == "correct"
    assert a.store.dimension_state("shop", d, "epistemic")["state"] == "partial evidence"


@pytest.mark.parametrize("m", [5, 10, 20, 45])
def test_sessions_fit_and_shrink_once_demonstrated(a, m):
    plan = a.plan(m)
    assert plan and sum(c["exp"]["minutes"] for c in plan) <= m
    assert len({c["decision_id"] for c in plan}) == len(plan)
    first = next((c for c in plan if c["exp"]["type"] == "prediction"), None)
    if first:
        a.submit(first["exp"]["id"], a.sealed[first["exp"]["id"]]["answers"])
        assert first["exp"]["id"] not in [c["exp"]["id"] for c in a.plan(m)]


def test_graph_edges(audit, a):
    g = audit["graph"]
    ids = {n["id"] for n in g["nodes"]}
    assert all(e["from"] in ids and e["to"] in ids for e in g["edges"])
    kinds = {e["type"] for e in g["edges"]}
    assert {"affects", "verified by", "justified by", "contradicts"} <= kinds
    attached = {e["from"] for e in g["edges"]} | {e["to"] for e in g["edges"]}
    assert all(n["id"] in attached or n.get("rank") for n in g["nodes"])


def test_patch_audit_covers_only_added_lines(home, shop, tmp_path):
    import difflib
    old = (Path(shop) / "shop/price.py").read_text().splitlines(True)
    at = next(i for i, ln in enumerate(old) if ln.startswith("def unused")) - 1
    new = old[:at] + ["    def tip(self, bill, share=0.15):\n", "        return bill * share + 0.25\n", "\n"] + old[at:]
    p = tmp_path / "x.diff"
    p.write_text("".join(difflib.unified_diff(old, new, "a/shop/price.py", "b/shop/price.py")))
    au = A.run_audit(shop, name="patched", patch=p)
    assert {d["loc"]["symbol"] for d in au["decisions"]} == {"Pricer.tip"}
    assert all(d["verification"]["status"] == "not-reached" for d in au["decisions"])
    assert "def tip" not in (Path(shop) / "shop/price.py").read_text()


def test_patch_without_a_recognised_decision_says_so(home, shop, tmp_path):
    p = tmp_path / "y.diff"
    old = (Path(shop) / "shop/price.py").read_text().splitlines(True)
    new = [ln.replace("return self.bonus * years", "return years * self.bonus") for ln in old]
    import difflib
    p.write_text("".join(difflib.unified_diff(old, new, "a/shop/price.py", "b/shop/price.py")))
    au = A.run_audit(shop, name="patched2", patch=p)
    assert au["decisions"] == [] and [x.split()[-1] for x in au["unrecognised_changes"]] == ["Pricer.loyalty"]


def test_patch_conditions_are_decisions(home, shop, tmp_path):
    import difflib
    old = (Path(shop) / "shop/price.py").read_text().splitlines(True)
    new = [ln.replace("return self.bonus * years", "return 0 if years is None else self.bonus * years") for ln in old]
    p = tmp_path / "z.diff"
    p.write_text("".join(difflib.unified_diff(old, new, "a/shop/price.py", "b/shop/price.py")))
    d, = A.run_audit(shop, name="patched3", patch=p)["decisions"]
    assert d["family"] == "condition" and d["verification"]["status"] == "silent"


def test_evolution_and_stale_evidence(home, tmp_path, clock):
    from conftest import FILES
    root = write(tmp_path / "evo", FILES)
    au = A.run_audit(root, name="evo", budget=8)
    store = Store(":memory:", now=clock)
    a = Assessor(au, store)
    d = by(a, name="rate")
    e = exp(a, d, "prediction")
    a.submit(e["id"], a.sealed[e["id"]]["answers"])
    before = store.dimension_state("evo", d, "causal")["coverage"]
    f = root / "shop/price.py"
    f.write_text(f.read_text().replace("self.bonus = bonus", "self.bonus = bonus + 1"))
    au2 = A.run_audit(root, name="evo", budget=8)
    assert "rate" in " ".join(x["title"] for x in au2["evolution"]["code_changed"])
    after = store.dimension_state("evo", by(Assessor(au2, store), name="rate"), "causal")
    assert after["coverage"] == pytest.approx(before / 2, abs=0.01) and "code changed" in after["state"]


def test_supplied_tests_and_pack(home, tmp_path):
    root = write(tmp_path / "bare", {"m.py": "def f(k=2):\n    return k * 10\n"})
    t = tmp_path / "t.py"
    t.write_text("from m import f\ndef test_f():\n    assert f() == 20\n")
    pack = tmp_path / "p.toml"
    pack.write_text('[[experiment]]\ntitle="R"\nfile="m.py"\nmatch="default k"\ndimension="causal"\nconcept="c"\nprior="none"\nminutes=5\nquestion="f()?"\naction="think"\noutcome="o"\nexplain="because"\n'
                    'script="""\nimport json, m\nprint(json.dumps({"answer": str(m.f()), "observations": {}}))\n"""\n[experiment.options]\n20="20"\n30="30"\n')
    assert A.run_audit(root, name="none")["baseline"]["ok"] is False
    au = A.run_audit(root, name="bare", supplied_tests=t, packs=[pack])
    a = Assessor(au, Store(":memory:"))
    assert by(a, name="k").verification["status"] == "detected"
    e = next(e for e in au["experiments"] if e["type"] == "replication")
    assert a.submit(e["id"], ["30"])["outcome"] == "incorrect"


def test_saved_audit_has_no_secret(home, tmp_path):
    key = "AKIA" + "ABCDEFGHIJKLMNOP"
    root = write(tmp_path / "sec", {"m.py": f'class C:\n    api_key = "{key}"\n    def f(self):\n        return self.api_key\n'})
    a = Assessor(A.run_audit(root, name="sec", execute=False), Store(":memory:"))
    for p in A.project_dir("sec").glob("*.json"):
        assert key not in p.read_text()
    assert key not in report.html(a)


def test_question_folds_the_answer_and_matches_the_measurements(a):
    from uda.question import edits, markdown
    pick, text = edits(a), markdown(a)
    question, answer = text.split("<details>")
    assert 2 <= len(pick) <= 4 and {e["missed"] for e in pick} == {True, False}
    assert "Missed" not in question and "Caught" not in question
    for k, e in zip("ABCD", pick):
        line = next(x for x in answer.splitlines() if x.startswith(f"- **{k}.**"))
        assert ("Caught" in line) == (e["run"]["status"] == "detected") and e["diff"] in question


def test_question_cannot_be_escaped_by_project_text():
    from uda.question import _code, _fence
    assert _fence("a ``` b").startswith("````\n") and _fence("x").startswith("```\n")
    assert _code("a`b\n@user") == "`a'b @user`"


def test_question_covers_files_that_no_test_imports(home, tmp_path):
    from uda.question import markdown
    root = write(tmp_path / "alone", {"used.py": "X = 1\n", "lonely.py": "def f(k=3):\n    return k\n", "tests/test_used.py": "import used\ndef test_x():\n    assert used.X\n"})
    text = markdown(Assessor(A.run_audit(root, name="alone"), Store(":memory:")))
    assert "lonely.py:1" in text and "No test runs this line" in text


def test_question_limit(a):
    from uda.question import edits
    assert len(edits(a, 1)) == 1 and edits(a, 1)[0]["missed"]


def test_import_inside_a_test_counts_as_tested(home, tmp_path):
    root = write(tmp_path / "late", {"late.py": "def f(k=3):\n    return k\n", "tests/test_late.py": "def test_x():\n    from late import f\n    assert f() == 3\n"})
    a = Assessor(A.run_audit(root, name="late"), Store(":memory:"))
    assert by(a, name="k").verification["status"] == "detected"


def test_question_says_when_tests_were_skipped(home, tmp_path):
    from uda.question import markdown
    root = write(tmp_path / "skips", {"m.py": "def f(k=3):\n    return k\n", "tests/test_m.py": "import m, pytest\ndef test_a():\n    m.f()\n@pytest.mark.skip\ndef test_b():\n    assert m.f() == 3\n"})
    assert "1 more test was skipped" in markdown(Assessor(A.run_audit(root, name="skips"), Store(":memory:")))


@pytest.mark.skipif(not sandbox.available(), reason="needs Linux namespaces")
def test_files_used_without_a_normal_import_are_not_called_untested(home, tmp_path):
    """Found on evenhand: a test loaded a script by its path, and UDA reported 29 false gaps in it."""
    tests = '''
import importlib.util, subprocess, sys
from pathlib import Path
here = Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location("solo", here / "app/by_path.py")
solo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solo)
def test_path():
    assert solo.f(4) == 9
def test_process():
    assert subprocess.run([sys.executable, str(here / "app/by_process.py")], capture_output=True, text=True).stdout.strip() == "9"
'''
    f = "def f(x):\n    if x >= 4:\n        return 9\n    return 0\n"
    root = write(tmp_path / "p", {"app/by_path.py": f, "app/by_process.py": f + "print(f(4))\n", "app/unused.py": f, "tests/test_all.py": tests})
    a = A.run_audit(root, name="paths")
    status = {d["loc"]["file"]: d["verification"]["status"] for d in a["decisions"] if d["loc"]["symbol"] == "f"}
    assert status == {"app/by_path.py": "detected", "app/by_process.py": "detected", "app/unused.py": "not-reached"}
