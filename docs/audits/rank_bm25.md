# Understanding audit: rank_bm25

Audited 2026-12-24 14:30 UTC at commit `47aa3ddf8dc1`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 30 decisions in 1 source files; 28 were tested by changing them and rerunning the tests.
- Baseline: 2 tests pass (namespace isolation).
- No test reaches it: 22
- Results change, tests still pass: 4
- Not measured: 2
- Tests run it but cannot tell a change apart: 1
- Tests notice a change: 1

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | BM25Okapi: default k1=1.5 (+2 similar) | `rank_bm25.py:79` | high (1–12) | no test reaches it | none |
| 2 | BM25Okapi: default b=0.75 (+2 similar) | `rank_bm25.py:79` | high (2–13) | no test reaches it | none |
| 3 | BM25L: default delta=0.5 | `rank_bm25.py:138` | high (4–15) | no test reaches it | none |
| 4 | BM25Plus: default delta=1 | `rank_bm25.py:176` | high (8–19) | no test reaches it | none |
| 5 | BM25Okapi._calc_idf: formula for idf | `rank_bm25.py:96` | high (1–13) | results change, tests still pass | none |
| 6 | BM25Okapi.get_scores: formula for score (+1 similar) | `rank_bm25.py:119` | high (1–13) | no test reaches it | none |
| 7 | BM25L.get_scores: formula for ctd (+1 similar) | `rank_bm25.py:155` | high (2–14) | no test reaches it | none |
| 8 | BM25L.get_scores: formula for score (+1 similar) | `rank_bm25.py:156` | high (3–15) | no test reaches it | none |
| 9 | BM25Plus.get_scores: formula for score (+1 similar) | `rank_bm25.py:193` | high (4–16) | no test reaches it | none |
| 10 | BM25L._calc_idf: formula for idf | `rank_bm25.py:147` | high (10–18) | results change, tests still pass | none |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. BM25Okapi: default k1=1.5

`rank_bm25.py:79` in `BM25Okapi.__init__`

```python
def __init__(self, corpus, tokenizer=None, k1=1.5, b=0.75, epsilon=0.25):
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: No test reaches this code, so changing it (default k1: 1.5 → 3.0) goes unnoticed. In the documentation's own examples, 2 of 3 traced results do change.
- Reached from 4 public entry point(s), such as `BM25.get_top_n`, `BM25Okapi.__init__`, `BM25Okapi.get_batch_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do fcf7ed00` (prediction, about 5 min), `uda do a81efbe6` (test-writing, about 12 min), `uda do c51c43fb` (provenance, about 3 min)

### 2. BM25Okapi: default b=0.75

`rank_bm25.py:79` in `BM25Okapi.__init__`

```python
def __init__(self, corpus, tokenizer=None, k1=1.5, b=0.75, epsilon=0.25):
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: No test reaches this code, so changing it (default b: 0.75 → 0.375) goes unnoticed. In the documentation's own examples, 2 of 3 traced results do change.
- Reached from 4 public entry point(s), such as `BM25.get_top_n`, `BM25Okapi.__init__`, `BM25Okapi.get_batch_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 93e81df8` (prediction, about 5 min), `uda do 77d92e1a` (test-writing, about 12 min), `uda do 895ea7e2` (provenance, about 3 min)

### 3. BM25L: default delta=0.5

`rank_bm25.py:138` in `BM25L.__init__`

```python
def __init__(self, corpus, tokenizer=None, k1=1.5, b=0.75, delta=0.5):
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: No test reaches this code, so changing it (default delta: 0.5 → 0.25) goes unnoticed.
- Reached from 4 public entry point(s), such as `BM25.get_top_n`, `BM25L.__init__`, `BM25L.get_batch_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do e8df28b6` (test-writing, about 12 min), `uda do 9ef56201` (provenance, about 3 min)

### 4. BM25Plus: default delta=1

`rank_bm25.py:176` in `BM25Plus.__init__`

```python
def __init__(self, corpus, tokenizer=None, k1=1.5, b=0.75, delta=1):
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: No test reaches this code, so changing it (default delta: 1 → 2) goes unnoticed.
- Reached from 4 public entry point(s), such as `BM25.get_top_n`, `BM25Plus.__init__`, `BM25Plus.get_batch_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 36f25088` (test-writing, about 12 min), `uda do 3a095bd0` (provenance, about 3 min)

### 5. BM25Okapi._calc_idf: formula for idf

`rank_bm25.py:96` in `BM25Okapi._calc_idf`

```python
idf = math.log(self.corpus_size - freq + 0.5) - math.log(freq + 0.5)
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: Changing it (constant 0.5 → 0.25 in the formula) altered 2 of 2 traced results, and every test still passed.
- Reached from 2 public entry point(s), such as `BM25.__init__`, `BM25Okapi.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 5129c604` (prediction, about 5 min), `uda do 570f1b1a` (test-writing, about 12 min), `uda do 0f765148` (blast-radius, about 4 min), `uda do ddcb5ccf` (provenance, about 3 min)

### 6. BM25Okapi.get_scores: formula for score

`rank_bm25.py:119` in `BM25Okapi.get_scores`

```python
score += (self.idf.get(q) or 0) * (q_freq * (self.k1 + 1) /
                                   (q_freq + self.k1 * (1 - self.b + self.b * doc_len / self.avgdl)))
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: No test reaches this code, so changing it (`self.k1 + 1`: + → -) goes unnoticed. In the documentation's own examples, 2 of 2 traced results do change.
- Reached from 2 public entry point(s), such as `BM25.get_top_n`, `BM25Okapi.get_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 69d52989` (prediction, about 5 min), `uda do b07b1a7e` (test-writing, about 12 min), `uda do 5da1d27b` (provenance, about 3 min)

### 7. BM25L.get_scores: formula for ctd

`rank_bm25.py:155` in `BM25L.get_scores`

```python
ctd = q_freq / (1 - self.b + self.b * doc_len / self.avgdl)
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: No test reaches this code, so changing it (`1 - self.b + self.b * doc_len / self.avgdl`: + → -) goes unnoticed.
- Reached from 2 public entry point(s), such as `BM25.get_top_n`, `BM25L.get_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 63bfd606` (test-writing, about 12 min), `uda do 980dcc50` (provenance, about 3 min)

### 8. BM25L.get_scores: formula for score

`rank_bm25.py:156` in `BM25L.get_scores`

```python
score += (self.idf.get(q) or 0) * (self.k1 + 1) * (ctd + self.delta) / \
         (self.k1 + ctd + self.delta)
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: No test reaches this code, so changing it (`self.k1 + 1`: + → -) goes unnoticed.
- Reached from 2 public entry point(s), such as `BM25.get_top_n`, `BM25L.get_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 0091df4d` (test-writing, about 12 min), `uda do 8d111da7` (provenance, about 3 min)

### 9. BM25Plus.get_scores: formula for score

`rank_bm25.py:193` in `BM25Plus.get_scores`

```python
score += (self.idf.get(q) or 0) * (self.delta + (q_freq * (self.k1 + 1)) /
                                   (self.k1 * (1 - self.b + self.b * doc_len / self.avgdl) + q_freq))
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: No test reaches this code, so changing it (`self.delta + (q_freq * (self.k1 + 1)) / (self.k1 *`: + → -) goes unnoticed.
- Reached from 2 public entry point(s), such as `BM25.get_top_n`, `BM25Plus.get_scores`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do fd07a414` (test-writing, about 12 min), `uda do 4a676177` (provenance, about 3 min)

### 10. BM25L._calc_idf: formula for idf

`rank_bm25.py:147` in `BM25L._calc_idf`

```python
idf = math.log(self.corpus_size + 1) - math.log(freq + 0.5)
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: Changing it (constant 0.5 → 0.25 in the formula) altered 1 of 1 traced results, and every test still passed.
- Reached from 2 public entry point(s), such as `BM25.__init__`, `BM25L.__init__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 7f56aed2` (prediction, about 5 min), `uda do 9f10b858` (test-writing, about 12 min), `uda do d2aed673` (blast-radius, about 4 min), `uda do 41cfaab1` (provenance, about 3 min)

## Claims without support in the artifact

UDA checks only whether a reference or example is attached, not whether the claim is true.


## Decision graph

```mermaid
flowchart LR
  n0["BM25Okapi: default k1=1.5"]
  n1["BM25Okapi: default b=0.75"]
  n2["BM25L: default delta=0.5"]
  n3["BM25Plus: default delta=1"]
  n4["BM25Okapi._calc_idf: formula for idf"]
  n5["BM25Okapi.get_scores: formula for score"]
  n6["BM25L.get_scores: formula for ctd"]
  n7["BM25L.get_scores: formula for score"]
  n8["BM25Plus.get_scores: formula for score"]
  n9["BM25L._calc_idf: formula for idf"]
  n10["BM25Plus._calc_idf: formula for idf"]
  n11["BM25Okapi: default epsilon=0.25"]
  n12["BM25.get_top_n: default n=5"]
  n13["BM25Okapi._calc_idf: boundary idf ' 0"]
  n14{{"BM25Okapi.get_batch_scores: assumes all(di ' len(self.doc_freqs) for d"}}
  n15[["BM25Okapi.__init__"]]
  n16[["BM25Okapi.get_batch_scores"]]
  n17[["BM25Okapi.get_scores"]]
  n18[["BM25L.__init__"]]
  n19[["BM25L.get_batch_scores"]]
  n20[["BM25L.get_scores"]]
  n21[["BM25Plus.__init__"]]
  n22[["BM25Plus.get_batch_scores"]]
  n23[["BM25Plus.get_scores"]]
  n24[["BM25.__init__"]]
  n25["math (standard library)"]
  n26[["BM25.get_top_n"]]
  n0 -->|affects| n15
  n0 -->|affects| n16
  n0 -->|affects| n17
  n0 -->|depends on| n4
  n1 -->|affects| n15
  n1 -->|affects| n16
  n1 -->|affects| n17
  n1 -->|depends on| n4
  n2 -->|affects| n18
  n2 -->|affects| n19
  n2 -->|affects| n20
  n2 -->|depends on| n9
  n3 -->|affects| n21
  n3 -->|affects| n22
  n3 -->|affects| n23
  n3 -->|depends on| n10
  n4 -->|affects| n24
  n4 -->|affects| n15
  n4 -->|depends on| n25
  n5 -->|affects| n17
  n5 -->|affects| n26
  n6 -->|affects| n20
  n6 -->|affects| n26
  n7 -->|affects| n20
  n7 -->|affects| n26
  n8 -->|affects| n23
  n8 -->|affects| n26
  n9 -->|affects| n24
  n9 -->|affects| n18
  n9 -->|depends on| n25
  n10 -->|affects| n24
  n10 -->|affects| n21
  n10 -->|depends on| n25
  n11 -->|affects| n15
  n11 -->|affects| n24
  n12 -->|affects| n26
  n12 -->|depends on| n2
  n12 -->|depends on| n0
  n12 -->|depends on| n3
  n13 -->|affects| n24
  n13 -->|affects| n15
  n14 -->|affects| n16
```
