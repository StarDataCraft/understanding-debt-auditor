# Understanding audit: t-389aab8

Audited 2026-12-24 23:20 UTC at commit `a09999688c8d`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 6 decisions in 12 source files; 6 were tested by changing them and rerunning the tests.
- Baseline: 178 tests pass (namespace isolation).
- Tests notice a change: 4
- Tests run it but cannot tell a change apart: 2

## Changed code to read yourself

The patch changes these functions, but UDA recognised no decision in the changed lines.

- `tenacity/wait.py:98 wait_combine.__init__`
- `tenacity/wait.py:102 wait_combine.__call__`

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | BaseRetrying._run_wait: sets retry_state.upcoming_sleep = 0.0 | `tenacity/__init__.py:423` | high (1–1) | tests run it but cannot tell a change apart | none |
| 2 | AsyncRetrying._run_wait: sets retry_state.upcoming_sleep = 0.0 | `tenacity/asyncio/__init__.py:153` | moderate (2–2) | tests run it but cannot tell a change apart | none |
| 3 | BaseRetrying._run_wait: branches on not self.wait | `tenacity/__init__.py:422` | low (3–4) | tests notice a change | mentioned |
| 4 | wait_base.__radd__: branches on isinstance(other, int) | `tenacity/wait.py:45` | low (3–5) | tests notice a change | none |
| 5 | AsyncRetrying._run_wait: branches on not self.wait | `tenacity/asyncio/__init__.py:152` | low (4–5) | tests notice a change | mentioned |
| 6 | wait_base.__radd__: branches on other == 0 | `tenacity/wait.py:50` | low (6–6) | tests notice a change | reason given |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. BaseRetrying._run_wait: sets retry_state.upcoming_sleep = 0.0

`tenacity/__init__.py:423` in `BaseRetrying._run_wait`

```python
retry_state.upcoming_sleep = 0.0
```

- Why it matters: Later updates build on this starting value.
- Tests: Tests run this code, but changing it (retry_state.upcoming_sleep: 0.0 → 1.0) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 13 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.iter`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 312bfa9c` (counterexample, about 12 min), `uda do 503f295a` (blast-radius, about 4 min), `uda do 41a9d7aa` (provenance, about 3 min)

### 2. AsyncRetrying._run_wait: sets retry_state.upcoming_sleep = 0.0

`tenacity/asyncio/__init__.py:153` in `AsyncRetrying._run_wait`

```python
retry_state.upcoming_sleep = 0.0
```

- Why it matters: Later updates build on this starting value.
- Tests: Tests run this code, but changing it (retry_state.upcoming_sleep: 0.0 → 1.0) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 7 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.iter`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 5e82f92f` (counterexample, about 12 min), `uda do c37dee68` (blast-radius, about 4 min), `uda do 39828f3c` (provenance, about 3 min)

### 3. BaseRetrying._run_wait: branches on not self.wait

`tenacity/__init__.py:422` in `BaseRetrying._run_wait`

```python
if not self.wait:  # type: ignore[truthy-bool]
```

- Why it matters: It decides which path runs. Reversed or incomplete conditions often still look right.
- Tests: Changing it (negate `not self.wait`) made the suite hang.
- Reached from 13 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.iter`.
- Mentioned at `tenacity/__init__.py:418`: `wait` is annotated as always set, so a type checker sees this guard as always true -- but untyped callers legitimately pass `None` or `0` to mean "no wait", and `sum([])` over an empty list of strategies yields the int 
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do 5fbc4490` (blast-radius, about 4 min), `uda do c3913dd2` (provenance, about 3 min)

### 4. wait_base.__radd__: branches on isinstance(other, int)

`tenacity/wait.py:45` in `wait_base.__radd__`

```python
if isinstance(other, int):
```

- Why it matters: It decides which path runs. Reversed or incomplete conditions often still look right.
- Tests: Changing it (negate `isinstance(other, int)`) made 3 test(s) fail.
- Reached from 1 public entry point(s), such as `wait_base.__radd__`.
- Your evidence: causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do 4e35d163` (prediction, about 5 min), `uda do b22ff99c` (provenance, about 3 min)

### 5. AsyncRetrying._run_wait: branches on not self.wait

`tenacity/asyncio/__init__.py:152` in `AsyncRetrying._run_wait`

```python
if not self.wait:  # type: ignore[truthy-bool]
```

- Why it matters: It decides which path runs. Reversed or incomplete conditions often still look right.
- Tests: Changing it (negate `not self.wait`) made 1 test(s) fail.
- Reached from 7 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.iter`.
- Mentioned at `tenacity/asyncio/__init__.py:150`: See BaseRetrying._run_wait: falsy `wait` values mean "no wait" and reach us from untyped callers.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do 0441d22d` (blast-radius, about 4 min), `uda do bc83a434` (provenance, about 3 min)

### 6. wait_base.__radd__: branches on other == 0

`tenacity/wait.py:50` in `wait_base.__radd__`

```python
if other == 0:
```

- Why it matters: It decides which path runs. Reversed or incomplete conditions often still look right.
- Tests: Changing it (negate `other == 0`) made 2 test(s) fail.
- Reached from 1 public entry point(s), such as `wait_base.__radd__`.
- Stated reason at `tenacity/wait.py:46`: `sum()` seeds its accumulator with the int 0; treat that as identity so summing a list of strategies works. Any other number is not a wait strategy, and saying so here raises TypeError at the `+` rather than building a c
- Your evidence: causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do 7808623a` (prediction, about 5 min), `uda do 970c8cf7` (provenance, about 3 min)

## Since the last audit

- 4 decisions added, 0 removed, 0 changed.

## Decision graph

```mermaid
flowchart LR
  n0["BaseRetrying._run_wait: sets retry_state.upcoming_sleep = 0.0"]
  n1["AsyncRetrying._run_wait: sets retry_state.upcoming_sleep = 0.0"]
  n2["BaseRetrying._run_wait: branches on not self.wait"]
  n3["wait_base.__radd__: branches on isinstance(other, int)"]
  n4["AsyncRetrying._run_wait: branches on not self.wait"]
  n5["wait_base.__radd__: branches on other == 0"]
  n6[["BaseRetrying.iter"]]
  n7[["TornadoRetrying.__call__"]]
  n8[["BaseRetrying.__iter__"]]
  n9[["AsyncRetrying.iter"]]
  n10[["AsyncRetrying.__anext__"]]
  n11[["AsyncRetrying.__call__"]]
  n12(["TestAfterLogFormat::test_01_default"])
  n13(["TestAfterLogFormat::test_02_custom_sec_format"])
  n14[["wait_base.__radd__"]]
  n15(["TestWaitConditions::test_wait_arbitrary_sum"])
  n16(["TestWaitConditions::test_wait_radd_plain_callable"])
  n17(["TestAsyncio::test_wait_falsy_values_mean_no_wait"])
  n18["'sum()' seeds its accumulator with the int 0; treat that as identity s"]
  n19(["TestWaitConditions::test_wait_radd_rejects_non_zero_number"])
  n0 -->|affects| n6
  n0 -->|affects| n7
  n0 -->|affects| n8
  n1 -->|affects| n9
  n1 -->|affects| n10
  n1 -->|affects| n11
  n1 -->|depends on| n0
  n2 -->|affects| n6
  n2 -->|affects| n7
  n2 -->|affects| n8
  n2 -->|verified by| n12
  n2 -->|verified by| n13
  n3 -->|affects| n14
  n3 -->|verified by| n15
  n3 -->|verified by| n16
  n4 -->|affects| n9
  n4 -->|affects| n10
  n4 -->|affects| n11
  n4 -->|verified by| n17
  n4 -->|depends on| n0
  n5 -->|affects| n14
  n5 -->|justified by| n18
  n5 -->|verified by| n15
  n5 -->|verified by| n19
```
