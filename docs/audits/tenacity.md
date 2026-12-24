# Understanding audit: tenacity

Audited 2026-12-24 23:12 UTC at commit `72a0d432ffbd`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 100 decisions in 12 source files; 40 were tested by changing them and rerunning the tests.
- Baseline: 184 tests pass (namespace isolation).
- Not measured: 60
- Tests notice a change: 24
- Tests run it but cannot tell a change apart: 10
- Results change, tests still pass: 3
- No test reaches it: 3

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | find_ordinal: formula for return value | `tenacity/_utils.py:77` | high (1–1) | results change, tests still pass | none |
| 2 | wait_random: default min=0 (+2 similar) | `tenacity/wait.py:83` | high (2–14) | results change, tests still pass | none |
| 3 | get_callback_name: hides AttributeError | `tenacity/_utils.py:92` | high (2–11) | no test reaches it | none |
| 4 | BaseRetrying._post_stop_check_actions.<locals>.next_action: accumulates rs.idle_for | `tenacity/__init__.py:491` | high (3–14) | tests run it but cannot tell a change apart | none |
| 5 | BaseRetrying: default stop=stop_never | `tenacity/__init__.py:262` | high (2–14) | not measured | none |
| 6 | BaseRetrying: default wait=wait_none() | `tenacity/__init__.py:263` | high (3–15) | not measured | none |
| 7 | retry_if_exception_type: default exception_types=Exception (+3 similar) | `tenacity/retry.py:112` | moderate (5–16) | not measured | none |
| 8 | wait_random: default max=1 | `tenacity/wait.py:83` | moderate (4–33) | tests run it but cannot tell a change apart | none |
| 9 | wait_incrementing: default start=0 | `tenacity/wait.py:187` | moderate (5–34) | tests run it but cannot tell a change apart | none |
| 10 | wait_incrementing: default increment=100 | `tenacity/wait.py:188` | moderate (6–35) | tests run it but cannot tell a change apart | none |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. find_ordinal: formula for return value

`tenacity/_utils.py:77` in `find_ordinal`

```python
return find_ordinal(pos_num % 10)
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: Changing it (constant 10 → 20 in the formula) altered 12 of 19 traced results, and every test still passed.
- Reached from 11 public entry point(s), such as `AsyncRetrying.wraps`, `BaseRetrying.__iter__`, `BaseRetrying.iter`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 9c72d07a` (prediction, about 5 min), `uda do 212833b1` (test-writing, about 12 min), `uda do 63f48a8b` (blast-radius, about 4 min), `uda do cba6f658` (provenance, about 3 min)

### 2. wait_random: default min=0

`tenacity/wait.py:83` in `wait_random.__init__`

```python
self, min: _utils.time_unit_type = 0, max: _utils.time_unit_type = 1
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: Changing it (default min: 0 → 1) altered 4 of 41 traced results, and every test still passed.
- Reached from 2 public entry point(s), such as `wait_random.__call__`, `wait_random.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 13e2e23d` (prediction, about 5 min), `uda do 6b71f1c6` (test-writing, about 12 min), `uda do 20eb40f0` (provenance, about 3 min)

### 3. get_callback_name: hides AttributeError

`tenacity/_utils.py:92` in `get_callback_name`

```python
except AttributeError:
    with contextlib.suppress(AttributeError):
        segments.append(cb.__name__)
```

- Why it matters: It decides which failures callers can see.
- Tests: No test reaches this code, so changing it (let AttributeError propagate instead of handling it) goes unnoticed.
- Reached from 12 public entry point(s), such as `AsyncRetrying.wraps`, `BaseRetrying.__iter__`, `BaseRetrying.iter`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do fff7bcb5` (test-writing, about 12 min), `uda do c070a891` (blast-radius, about 4 min), `uda do e783f82c` (provenance, about 3 min)

### 4. BaseRetrying._post_stop_check_actions.<locals>.next_action: accumulates rs.idle_for

`tenacity/__init__.py:491` in `BaseRetrying._post_stop_check_actions.<locals>.next_action`

```python
rs.idle_for += sleep
```

- Why it matters: Adding and overwriting give the same answer until a value is updated twice.
- Tests: Tests run this code, but changing it (overwrite instead of accumulate (`+=` → `=`)) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 13 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.iter`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 7970d4be` (counterexample, about 12 min), `uda do e9167e71` (blast-radius, about 4 min), `uda do 3591783b` (provenance, about 3 min)

### 5. BaseRetrying: default stop=stop_never

`tenacity/__init__.py:262` in `BaseRetrying.__init__`

```python
stop: "StopBaseT" = stop_never,
```

- Why it matters: The default object sets behaviour for every caller who does not choose.
- Tests: UDA has no safe automatic change for this kind of decision.
- Reached from 18 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.__init__`.
- Your evidence: architectural: not assessed; epistemic: not assessed
- Try: `uda do d97440cb` (blast-radius, about 4 min), `uda do 84cf27f1` (provenance, about 3 min)

### 6. BaseRetrying: default wait=wait_none()

`tenacity/__init__.py:263` in `BaseRetrying.__init__`

```python
wait: "WaitBaseT" = wait_none(),
```

- Why it matters: The default object sets behaviour for every caller who does not choose.
- Tests: UDA has no safe automatic change for this kind of decision.
- Reached from 18 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.__init__`.
- Your evidence: architectural: not assessed; epistemic: not assessed
- Try: `uda do 717b3dc3` (blast-radius, about 4 min), `uda do c7106246` (provenance, about 3 min)

### 7. retry_if_exception_type: default exception_types=Exception

`tenacity/retry.py:112` in `retry_if_exception_type.__init__`

```python
exception_types: type[BaseException]
| tuple[type[BaseException], ...] = Exception,
```

- Why it matters: The default object sets behaviour for every caller who does not choose.
- Tests: UDA has no safe automatic change for this kind of decision.
- Reached from 17 public entry point(s), such as `AsyncRetrying.__anext__`, `AsyncRetrying.__call__`, `AsyncRetrying.__init__`.
- Your evidence: architectural: not assessed; epistemic: not assessed
- Try: `uda do cb008c2d` (blast-radius, about 4 min), `uda do 5094f915` (provenance, about 3 min)

### 8. wait_random: default max=1

`tenacity/wait.py:83` in `wait_random.__init__`

```python
self, min: _utils.time_unit_type = 0, max: _utils.time_unit_type = 1
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: Tests run this code, but changing it (default max: 1 → 2) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 2 public entry point(s), such as `wait_random.__call__`, `wait_random.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do e457b1ed` (counterexample, about 12 min), `uda do 5c7be175` (provenance, about 3 min)

### 9. wait_incrementing: default start=0

`tenacity/wait.py:187` in `wait_incrementing.__init__`

```python
start: _utils.time_unit_type = 0,
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: Tests run this code, but changing it (default start: 0 → 1) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 2 public entry point(s), such as `wait_incrementing.__call__`, `wait_incrementing.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do db22ddb3` (counterexample, about 12 min), `uda do fad3229c` (provenance, about 3 min)

### 10. wait_incrementing: default increment=100

`tenacity/wait.py:188` in `wait_incrementing.__init__`

```python
increment: _utils.time_unit_type = 100,
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: Tests run this code, but changing it (default increment: 100 → 200) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 2 public entry point(s), such as `wait_incrementing.__call__`, `wait_incrementing.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do b3a2b434` (counterexample, about 12 min), `uda do 06c0167d` (provenance, about 3 min)

## Claims without support in the artifact

UDA checks only whether a reference or example is attached, not whether the claim is true.

- `README.rst:743` (guarantee, asserted as fact): Decorating a generator with ``@retry`` will not retry on exceptions raised during iteration — the decorator wraps the function call itself, which for generators simply returns a generator object without executing any of the body.
- `README.rst:748` (guarantee, asserted as fact): Also note that generators passed *as arguments* to a retried function will be exhausted after the first attempt and will not be rewound automatically on retry.
- `doc/source/index.rst:743` (guarantee, asserted as fact): Decorating a generator with ``@retry`` will not retry on exceptions raised during iteration — the decorator wraps the function call itself, which for generators simply returns a generator object without executing any of the body.
- `doc/source/index.rst:748` (guarantee, asserted as fact): Also note that generators passed *as arguments* to a retried function will be exhausted after the first attempt and will not be rewound automatically on retry.

## Decision graph

```mermaid
flowchart LR
  n0["find_ordinal: formula for return value"]
  n1["wait_random: default min=0"]
  n2["get_callback_name: hides AttributeError"]
  n3["BaseRetrying._post_stop_check_actions.'locals'.next_action: accumulate"]
  n4["BaseRetrying: default stop=stop_never"]
  n5["BaseRetrying: default wait=wait_none()"]
  n6["retry_if_exception_type: default exception_types=Exception"]
  n7["wait_random: default max=1"]
  n8["wait_incrementing: default start=0"]
  n9["wait_incrementing: default increment=100"]
  n10["wait_exponential.__call__: boundary self.multiplier ' 0"]
  n11["wait_exponential.__call__: boundary self.max ' 0"]
  n12["wait_exponential.__call__: boundary self.exp_base ' 1"]
  n13["wait_exponential.__call__: boundary exponent ' math.log(self.max, self"]
  n14["RetryCallState.set_result: clock source time.monotonic"]
  n15[["find_ordinal"]]
  n16[["to_ordinal"]]
  n17[["after_log"]]
  n18[["wait_random.__call__"]]
  n19[["wait_random.__init__"]]
  n20[["get_callback_name"]]
  n21[["RetryCallState.get_fn_name"]]
  n22["contextlib (standard library)"]
  n23[["BaseRetrying.iter"]]
  n24[["wrap_to_async_func"]]
  n25[["retry_all.__call__"]]
  n26[["BaseRetrying.__init__"]]
  n27[["BaseRetrying.__repr__"]]
  n28[["BaseRetrying.copy"]]
  n29[["retry_if_exception_type.__init__"]]
  n30[["retry_if_exception.__call__"]]
  n31[["wait_incrementing.__call__"]]
  n32[["wait_incrementing.__init__"]]
  n33[["wait_exponential.__call__"]]
  n34[["wait_random_exponential.__call__"]]
  n35["math (standard library)"]
  n36[["RetryCallState.set_result"]]
  n37[["AsyncRetrying.__call__"]]
  n38[["TornadoRetrying.__call__"]]
  n39["time (standard library)"]
  n0 -->|affects| n15
  n0 -->|affects| n16
  n0 -->|affects| n17
  n1 -->|affects| n18
  n1 -->|affects| n19
  n2 -->|affects| n20
  n2 -->|affects| n21
  n2 -->|affects| n17
  n2 -->|depends on| n22
  n3 -->|affects| n23
  n3 -->|affects| n24
  n3 -->|affects| n25
  n4 -->|affects| n26
  n4 -->|affects| n27
  n4 -->|affects| n28
  n4 -->|depends on| n6
  n4 -->|depends on| n3
  n5 -->|affects| n26
  n5 -->|affects| n27
  n5 -->|affects| n28
  n5 -->|depends on| n6
  n5 -->|depends on| n3
  n6 -->|affects| n29
  n6 -->|affects| n30
  n6 -->|affects| n26
  n7 -->|affects| n18
  n7 -->|affects| n19
  n8 -->|affects| n31
  n8 -->|affects| n32
  n9 -->|affects| n31
  n9 -->|affects| n32
  n10 -->|affects| n33
  n10 -->|affects| n34
  n11 -->|affects| n33
  n11 -->|affects| n34
  n12 -->|affects| n33
  n12 -->|affects| n34
  n13 -->|affects| n33
  n13 -->|affects| n34
  n13 -->|depends on| n35
  n14 -->|affects| n36
  n14 -->|affects| n37
  n14 -->|affects| n38
  n14 -->|depends on| n39
```
