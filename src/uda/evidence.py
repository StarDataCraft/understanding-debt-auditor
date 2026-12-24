"""Persistent record of what a person has demonstrated. SQLite, local only.

Rules (all adjustable constants, none empirically calibrated):
  * Reading, viewing hints and revealing answers never add evidence.
  * An attempt counts in proportion to how hard it is to pass by guessing.
  * Hints reduce the weight; a revealed answer sets it to zero.
  * "I'm not sure" is recorded as uncertain, never as wrong.
  * A wrong answer caps what earlier right answers in that dimension support.
  * Evidence fades with time and is halved when the code it was about changes.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

from .model import DIMENSIONS, Decision

STRENGTH = {"prediction": 0.60, "assumption-removal": 0.60, "blast-radius": 0.50, "provenance": 0.35, "test-writing": 0.80,
            "counterexample": 0.75, "failure-injection": 0.75, "replication": 0.65, "explanation": 0.15}
HINT_FACTOR = {0: 1.0, 1: 0.75, 2: 0.4}
TRANSFER_BONUS, DELAY_BONUS = 1.25, 1.25
HALF_LIFE_DAYS = 90
FAMILY_CREDIT = 0.20          # ceiling for evidence borrowed from the same concept elsewhere
WRONG_CAP = 0.25
REVIEW_DAYS = (1, 7, 30, 90)
DAY = 86400.0

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts(
  id INTEGER PRIMARY KEY, ts REAL NOT NULL, project TEXT NOT NULL, decision_id TEXT NOT NULL, family TEXT NOT NULL,
  dimension TEXT NOT NULL, exp_type TEXT NOT NULL, exp_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
  answer TEXT NOT NULL, confidence INTEGER, reason TEXT NOT NULL DEFAULT '', hints INTEGER NOT NULL DEFAULT 0,
  outcome TEXT NOT NULL CHECK(outcome IN ('correct','partial','incorrect','unsure','skipped','recorded')),
  chance REAL NOT NULL, weight REAL NOT NULL, observed TEXT NOT NULL, delayed INTEGER NOT NULL DEFAULT 0, transfer INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS by_decision ON attempts(project, decision_id);
CREATE TABLE IF NOT EXISTS exposure(project TEXT, exp_id TEXT, level INTEGER, ts REAL, PRIMARY KEY(project, exp_id));
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, ts REAL NOT NULL, project TEXT NOT NULL, decision_id TEXT, kind TEXT NOT NULL, text TEXT NOT NULL);
"""


def home() -> Path:
    return Path(os.environ.get("UDA_HOME", Path.home() / ".uda"))


def applicable(d: Decision) -> tuple[str, ...]:
    """Dimensions that can be tested for a decision."""
    if not d.executable:
        return ("epistemic",)
    dims = ["architectural"] if len(d.entry_points) >= 2 else []
    if d.mutations:
        dims += ["causal", "verification"]
        if d.verification.get("status") == "detected":
            dims.append("operational")
    return tuple(dims + ["epistemic"])


class Store:
    def __init__(self, path: str | Path | None = None, now=time.time):
        self.path = Path(path) if path else home() / "evidence.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.now = now

    def close(self) -> None:
        self.db.close()

    # -- writing --------------------------------------------------------
    def expose(self, project: str, exp_id: str, level: int) -> int:
        """Record how much help was shown (1, 2 = hints, 3 = answer)."""
        with self.db:
            self.db.execute("INSERT INTO exposure VALUES(?,?,?,?) ON CONFLICT(project,exp_id) DO UPDATE SET "
                            "level=MAX(level,excluded.level), ts=excluded.ts", (project, exp_id, level, self.now()))
        return self.exposure(project, exp_id)

    def exposure(self, project: str, exp_id: str) -> int:
        r = self.db.execute("SELECT level, ts FROM exposure WHERE project=? AND exp_id=?", (project, exp_id)).fetchone()
        if not r:
            return 0
        # Seeing an answer stops counting against a retry once some forgetting could have happened.
        return 0 if self.now() - r["ts"] >= DAY else r["level"]

    def record(self, project: str, d: Decision, *, dimension: str, exp_type: str, exp_id: str, answer, outcome: str, chance: float,
               observed, confidence: int | None = None, reason: str = "", hints: int = 0, score: float | None = None) -> dict:
        if dimension not in DIMENSIONS:
            raise ValueError(dimension)
        past = self.db.execute("SELECT MAX(ts) t, SUM(outcome='correct') ok FROM attempts WHERE project=? AND decision_id=? AND dimension=?",
                               (project, d.id, dimension)).fetchone()
        delayed = bool(past["ok"]) and self.now() - past["t"] >= DAY
        transfer = not past["t"] and bool(self.db.execute(
            "SELECT 1 FROM attempts WHERE family=? AND dimension=? AND outcome='correct' AND NOT (project=? AND decision_id=?) LIMIT 1",
            (d.family, dimension, project, d.id)).fetchone())
        frac = {"correct": 1.0, "partial": 0.5 if score is None else score}.get(outcome, 0.0)
        w = STRENGTH[exp_type] * (1 - chance) * HINT_FACTOR.get(hints, 0.0) * frac
        if frac:
            w *= (DELAY_BONUS if delayed else 1) * (TRANSFER_BONUS if transfer else 1)
        w = round(min(w, 0.95), 3)
        with self.db:
            cur = self.db.execute(
                "INSERT INTO attempts(ts,project,decision_id,family,dimension,exp_type,exp_id,fingerprint,answer,confidence,reason,hints,"
                "outcome,chance,weight,observed,delayed,transfer) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (self.now(), project, d.id, d.family, dimension, exp_type, exp_id, d.fingerprint, json.dumps(answer), confidence, reason,
                 hints, outcome, round(chance, 4), w, json.dumps(observed), delayed, transfer))
        return {"id": cur.lastrowid, "weight": w, "delayed": delayed, "transfer": transfer}

    def note(self, project: str, text: str, kind: str = "note", decision_id: str | None = None) -> None:
        with self.db:
            self.db.execute("INSERT INTO notes(ts,project,decision_id,kind,text) VALUES(?,?,?,?,?)", (self.now(), project, decision_id, kind, text))

    # -- reading --------------------------------------------------------
    def attempts(self, project: str | None = None, decision_id: str | None = None) -> list[dict]:
        q, a = "SELECT * FROM attempts WHERE 1=1", []
        for col, v in (("project", project), ("decision_id", decision_id)):
            if v:
                q += f" AND {col}=?"
                a.append(v)
        return [dict(r) for r in self.db.execute(q + " ORDER BY ts, id", a)]

    def notes(self, project: str) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM notes WHERE project=? ORDER BY ts, id", (project,))]

    def dimension_state(self, project: str, d: Decision, dim: str, rows: list[dict] | None = None) -> dict:
        rows = [r for r in (rows if rows is not None else self.attempts(project, d.id)) if r["dimension"] == dim and r["outcome"] != "skipped"]
        if not rows:
            return {"state": "not assessed", "coverage": 0.0, "n": 0}
        miss, stale = 1.0, False
        best: dict[str, float] = {}
        for r in rows:
            w = r["weight"] * 0.5 ** ((self.now() - r["ts"]) / DAY / HALF_LIFE_DAYS)
            if r["fingerprint"] != d.fingerprint:
                w, stale = w * 0.5, True
            # Repeating the same exercise is not new evidence, unless it was after a delay.
            k = r["exp_id"] + (f"@{r['id']}" if r["delayed"] else "")
            best[k] = max(best.get(k, 0), w)
        for w in best.values():
            miss *= 1 - w
        cov, last = 1 - miss, [r for r in rows if r["outcome"] != "recorded"]
        latest = last[-1] if last else None
        if latest and latest["outcome"] == "incorrect":
            cov = min(cov, WRONG_CAP)
            state = "misconception" if (latest["confidence"] or 0) >= 70 else "not yet demonstrated"
        elif latest and latest["outcome"] == "unsure":
            state = "uncertain"
        elif cov >= 0.45:
            state = "demonstrated"
        elif cov > 0.05:
            state = "partial evidence"
        else:
            state = "uncertain"
        return {"state": state + (" (code changed since)" if stale else ""), "coverage": round(cov, 3), "n": len(rows), "last": rows[-1]["ts"]}

    def coverage(self, project: str, d: Decision) -> dict:
        rows = self.attempts(project, d.id)
        dims = {dim: self.dimension_state(project, d, dim, rows) for dim in applicable(d)}
        own = sum(s["coverage"] for s in dims.values()) / len(dims)
        borrowed = 0.0
        if not rows:
            r = self.db.execute("SELECT COALESCE(MAX(weight),0) w FROM attempts WHERE family=? AND outcome='correct' AND NOT (project=? AND decision_id=?)",
                                (d.family, project, d.id)).fetchone()
            borrowed = round(min(FAMILY_CREDIT, r["w"] * 0.3), 3)
        return {"coverage": round(max(own, borrowed), 3), "borrowed": borrowed, "dimensions": dims, "provisional": not rows}

    def due(self, project: str) -> dict[tuple[str, str], float]:
        """(decision, dimension) pairs whose delayed re-test date has passed -> days overdue."""
        hist: dict[tuple[str, str], list[dict]] = {}
        for r in self.attempts(project):
            if r["outcome"] in ("correct", "incorrect"):
                hist.setdefault((r["decision_id"], r["dimension"]), []).append(r)
        out = {}
        for k, rows in hist.items():
            spaced, last_day = 0, None
            for r in rows:
                if r["outcome"] == "incorrect":
                    spaced = 0
                elif last_day is None or r["ts"] - last_day >= DAY:
                    spaced += 1
                last_day = r["ts"]
            wait = REVIEW_DAYS[min(max(spaced - 1, 0), len(REVIEW_DAYS) - 1)]
            over = (self.now() - rows[-1]["ts"]) / DAY - wait
            if over >= 0:
                out[k] = round(over, 1)
        return out

    def calibration(self) -> dict | None:
        """Mean confidence against accuracy. Withheld until there is enough data to mean anything."""
        rows = [r for r in self.attempts() if r["confidence"] is not None and r["outcome"] in ("correct", "incorrect") and not r["hints"]]
        if len(rows) < 10:
            return None
        hit = sum(r["outcome"] == "correct" for r in rows) / len(rows)
        return {"n": len(rows), "mean_confidence": round(sum(r["confidence"] for r in rows) / len(rows)), "accuracy": round(100 * hit)}
