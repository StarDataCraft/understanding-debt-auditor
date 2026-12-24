# Understanding audit: t-b6201ec

Audited 2026-12-24 23:18 UTC at commit `4a74682e0186`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 1 decisions in 12 source files; 1 were tested by changing them and rerunning the tests.
- Baseline: 184 tests pass (namespace isolation).
- Tests notice a change: 1

## Changed code to read yourself

The patch changes these functions, but UDA recognised no decision in the changed lines.

- `tenacity/__init__.py:190 _is_no_wait`
- `tenacity/__init__.py:429 BaseRetrying._run_wait`
- `tenacity/asyncio/__init__.py:154 AsyncRetrying._run_wait`

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | BaseRetrying.__init__: branches on _is_no_wait(wait) | `tenacity/__init__.py:276` | moderate (1–1) | tests notice a change | none |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. BaseRetrying.__init__: branches on _is_no_wait(wait)

`tenacity/__init__.py:276` in `BaseRetrying.__init__`

```python
self.wait = wait_none() if _is_no_wait(wait) else wait
```

- Why it matters: It decides which path runs. Reversed or incomplete conditions often still look right.
- Tests: Changing it (negate `_is_no_wait(wait)`) made the suite hang.
- Reached from 7 public entry point(s), such as `AsyncRetrying.__init__`, `AsyncRetrying.wraps`, `BaseRetrying.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do c2263ca2` (blast-radius, about 4 min), `uda do 61d5e62c` (provenance, about 3 min)

## Since the last audit

- 1 decisions added, 0 removed, 0 changed.

## Decision graph

```mermaid
flowchart LR
  n0["BaseRetrying.__init__: branches on _is_no_wait(wait)"]
  n1[["BaseRetrying.__init__"]]
  n2[["AsyncRetrying.__init__"]]
  n3[["TornadoRetrying.__init__"]]
  n4(["TestAfterLogFormat::test_01_default"])
  n5(["TestAfterLogFormat::test_02_custom_sec_format"])
  n0 -->|affects| n1
  n0 -->|affects| n2
  n0 -->|affects| n3
  n0 -->|verified by| n4
  n0 -->|verified by| n5
```
