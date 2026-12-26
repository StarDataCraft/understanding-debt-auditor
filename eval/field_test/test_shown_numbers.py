"""The percentages people read must match the measured ratio. A takes 1.2 times as long as B, exactly."""
import importlib.util
import re
from pathlib import Path

import pytest

import evenhand.cli as cli
from evenhand import runner

ROOT = Path(cli.__file__).resolve().parents[1]


def shown(text):
    ratio = float(re.search(r"([+-][\d.]+)%", text)[1])
    return ratio, re.search(r"(\d+)% interval", text)


def test_package_prints_the_measured_ratio(monkeypatch, capsys):
    monkeypatch.setattr(runner, "time_once", lambda argv, *a, **k: 1.2 if argv[0] == "a" else 1.0)
    assert cli.main(["a", "b"]) == 0
    text = capsys.readouterr().out
    ratio, level = shown(text)
    assert ratio == pytest.approx(20.0, abs=0.05)
    assert level and level[1] == "95"


def test_single_file_edition_prints_the_measured_ratio(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("solo_shown", ROOT / "standalone/evenhand.py")
    solo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(solo)
    monkeypatch.setattr(solo, "time_once", lambda argv, *a, **k: 1.2 if argv[0] == "a" else 1.0)
    assert solo.main(["a", "b"]) == 0
    assert shown(capsys.readouterr().out)[0] == pytest.approx(20.0, abs=0.05)


def test_times_are_in_seconds():
    assert 0.2 <= runner.time_once(["sleep", "0.2"]) < 0.4
