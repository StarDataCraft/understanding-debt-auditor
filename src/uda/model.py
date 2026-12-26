"""Plain data types shared by every stage. No behaviour beyond (de)serialisation."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict
from typing import Any

DIMENSIONS = ("architectural", "causal", "verification", "operational", "epistemic")


def short_hash(*parts: object, n: int = 8) -> str:
    return hashlib.sha1("\x1f".join(map(str, parts)).encode()).hexdigest()[:n]


@dataclass
class Location:
    file: str
    line: int
    end_line: int = 0
    symbol: str = ""

    def __str__(self) -> str:
        return f"{self.file}:{self.line}"


@dataclass
class Rationale:
    """Text in the artifact that mentions or explains a decision."""
    file: str
    line: int
    text: str
    gives_reason: bool = False
    link: str = ""


@dataclass
class Mutation:
    """A line-count-preserving edit. Offsets are absolute character offsets."""
    id: str
    label: str
    file: str
    start: int
    end: int
    replacement: str
    original: str
    kind: str


@dataclass
class Decision:
    id: str
    title: str
    node_type: str          # design | assumption | algorithm | failure_mode
    family: str             # concept family, the unit of transfer
    loc: Location
    snippet: str
    name: str = ""
    value: str = ""
    consequence: float = 0.5
    why: str = ""
    fingerprint: str = ""
    executable: bool = True
    rationale: list[Rationale] = field(default_factory=list)
    mutations: list[Mutation] = field(default_factory=list)
    observers: list[tuple[str, int, str]] = field(default_factory=list)
    entry_points: list[str] = field(default_factory=list)
    test_mentions: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    changed_by_patch: bool = False
    verification: dict[str, Any] = field(default_factory=dict)
    risk: dict[str, Any] = field(default_factory=dict)


@dataclass
class Claim:
    id: str
    text: str
    loc: Location
    kind: str               # quantitative | guarantee | comparative | security | assumption | speculation
    epistemic: str          # how the text presents itself
    support: str            # reference | code_example | none
    support_detail: str = ""
    checked: str = ""       # consistent | contradicted | "" when nothing could be checked
    check_detail: str = ""


def to_dict(obj: Any) -> Any:
    return asdict(obj)


def decision_from_dict(d: dict) -> Decision:
    d = dict(d)
    d["loc"] = Location(**d["loc"])
    d["rationale"] = [Rationale(**r) for r in d["rationale"]]
    d["mutations"] = [Mutation(**m) for m in d["mutations"]]
    d["observers"] = [tuple(o) for o in d["observers"]]
    return Decision(**d)


def claim_from_dict(d: dict) -> Claim:
    d = dict(d)
    d["loc"] = Location(**d["loc"])
    return Claim(**d)
