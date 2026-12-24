import pytest

from uda import score
from uda.evidence import Store
from uda.model import Decision, Location


def dec(i="d1", family="threshold", fp="v1"):
    return Decision(i, i, "design", family, Location("m.py", 1, 1, "f"), "x", fingerprint=fp, mutations=[object()])


def put(s, d=None, outcome="correct", project="p", exp_id="e", **kw):
    return s.record(project, d or dec(), dimension="causal", exp_type="prediction", exp_id=exp_id, answer=["x"], outcome=outcome,
                    chance=kw.pop("chance", 0.0), observed=None, **kw)


@pytest.fixture
def s(clock):
    return Store(":memory:", now=clock)


state = lambda s, d=None: s.dimension_state("p", d or dec(), "causal")


def test_nothing_recorded_means_not_assessed(s):
    assert state(s)["state"] == "not assessed" and s.coverage("p", dec())["provisional"]


def test_hints_and_guessing_lower_weight(s):
    full, hinted, guessy = (put(s, exp_id=str(i), **k)["weight"] for i, k in enumerate(({}, {"hints": 1}, {"chance": 0.5})))
    assert full > hinted > 0 and guessy == pytest.approx(full / 2)
    assert put(s, hints=3)["weight"] == 0


def test_skip_leaves_no_trace_on_state(s):
    put(s, outcome="skipped")
    assert state(s)["state"] == "not assessed"


def test_repeating_the_same_exercise_adds_nothing_until_a_delay(s, clock):
    put(s)
    one = state(s)["coverage"]
    put(s)
    assert state(s)["coverage"] == one
    clock.days(2)
    assert put(s)["delayed"]
    assert state(s)["coverage"] > one


def test_wrong_answer_caps_earlier_success(s):
    put(s)
    put(s, outcome="incorrect", confidence=95)
    assert state(s)["state"] == "misconception" and state(s)["coverage"] <= 0.25


def test_evidence_fades_and_goes_stale(s, clock):
    put(s)
    c = state(s)["coverage"]
    assert state(s, dec(fp="v2"))["coverage"] == pytest.approx(c / 2, abs=0.01)
    clock.days(90)
    assert state(s)["coverage"] == pytest.approx(c / 2, abs=0.01)


def test_transfer_and_borrowed_credit_are_limited(s):
    put(s, project="other", d=dec("z"))
    cov = s.coverage("p", dec())
    assert 0 < cov["borrowed"] <= 0.2 and cov["provisional"]
    assert put(s)["transfer"]


def test_review_schedule_expands(s, clock):
    put(s)
    assert s.due("p") == {}
    clock.days(1)
    assert ("d1", "causal") in s.due("p")
    put(s)
    clock.days(6)
    assert s.due("p") == {}
    clock.days(1)
    assert s.due("p")


def test_help_resets_after_a_day(s, clock):
    s.expose("p", "e", 3)
    s.expose("p", "e", 1)
    assert s.exposure("p", "e") == 3
    clock.days(1)
    assert s.exposure("p", "e") == 0


def test_calibration_needs_ten_answers(s):
    for i in range(9):
        put(s, exp_id=str(i), confidence=80)
    assert s.calibration() is None
    put(s, outcome="incorrect", confidence=80)
    assert s.calibration() == {"n": 10, "mean_confidence": 80, "accuracy": 90}


def test_persists_on_disk(tmp_path):
    a = Store(tmp_path / "x.db")
    put(a)
    a.close()
    assert len(Store(tmp_path / "x.db").attempts("p")) == 1


def test_complexity_alone_cannot_make_high_risk():
    f = {"consequence": 0.3, "reach": 0.0, "verification_gap": 0.15, "rationale_gap": 0.1, "obscurity": 1.0}
    assert score._combine(f, score.WEIGHTS)[2] < 0.25
