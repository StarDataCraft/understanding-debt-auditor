# Understanding audit: micrograd

Audited 2026-12-24 14:30 UTC at commit `7bc720e951fe`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 24 decisions in 5 source files; 13 were tested by changing them and rerunning the tests.
- Baseline: 22 tests pass (namespace isolation).
- The tests used were supplied for this audit and are not part of the project.
- Not measured: 11
- Tests notice a change: 7
- Tests run it but cannot tell a change apart: 4
- Results change, tests still pass: 1
- No test reaches it: 1

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | Value.relu.<locals>._backward: accumulates self.grad | `micrograd/engine.py:49` | high (1–3) | results change, tests still pass | none |
| 2 | Value.relu: boundary self.data < 0 | `micrograd/engine.py:46` | high (1–2) | tests run it but cannot tell a change apart | none |
| 3 | loss: formula for data_loss | `demo.ipynb:38` | moderate (2–5) | not measured | none |
| 4 | Value.__pow__.<locals>._backward: accumulates self.grad | `micrograd/engine.py:40` | moderate (3–5) | tests run it but cannot tell a change apart | none |
| 5 | Neuron: default nonlin=True | `micrograd/nn.py:15` | moderate (4–10) | tests run it but cannot tell a change apart | none |
| 6 | draw_dot: assumes rankdir in ['LR', 'TB'] | `trace_graph.ipynb:21` | moderate (5–9) | not measured | none |
| 7 | Module.zero_grad: sets p.grad = 0 | `micrograd/nn.py:8` | moderate (6–11) | no test reaches it | none |
| 8 | loss: boundary yi > 0 (+1 similar) | `demo.ipynb:45` | moderate (5–14) | not measured | mentioned |
| 9 | loss: random source np.random.permutation | `demo.ipynb:29` | moderate (8–11) | not measured | none |
| 10 | Neuron.__init__: random source random.uniform | `micrograd/nn.py:16` | moderate (11–15) | not measured | none |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. Value.relu.<locals>._backward: accumulates self.grad

`micrograd/engine.py:49` in `Value.relu.<locals>._backward`

```python
self.grad += (out.data > 0) * out.grad
```

- Why it matters: Adding and overwriting give the same answer until a value is updated twice.
- Tests: Changing it (overwrite instead of accumulate (`+=` → `=`)) altered 1 of 7 traced results, and every test still passed.
- Reached from 6 public entry point(s), such as `Layer.__call__`, `MLP.__call__`, `Neuron.__call__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 0606d778` (prediction, about 5 min), `uda do f01bea6f` (test-writing, about 12 min), `uda do 6ed00257` (blast-radius, about 4 min), `uda do 073852b6` (provenance, about 3 min)

### 2. Value.relu: boundary self.data < 0

`micrograd/engine.py:46` in `Value.relu`

```python
out = Value(0 if self.data < 0 else self.data, (self,), 'ReLU')
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Tests run this code, but changing it (boundary < → <= in `self.data < 0`) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 5 public entry point(s), such as `Layer.__call__`, `MLP.__call__`, `Neuron.__call__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do bc2bbaa9` (counterexample, about 12 min), `uda do da90797e` (blast-radius, about 4 min), `uda do ef68b8d7` (provenance, about 3 min)

### 3. loss: formula for data_loss

`demo.ipynb:38` in `loss [cell 6 line 17]`

```python
data_loss = sum(losses) * (1.0 / len(losses))
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: This decision is prose or a notebook cell; nothing was executed.
- Reached from 1 public entry point(s), such as `loss`.
- Your evidence: epistemic: not assessed
- Try: `uda do c41d9156` (provenance, about 3 min)

### 4. Value.__pow__.<locals>._backward: accumulates self.grad

`micrograd/engine.py:40` in `Value.__pow__.<locals>._backward`

```python
self.grad += (other * self.data**(other-1)) * out.grad
```

- Why it matters: Adding and overwriting give the same answer until a value is updated twice.
- Tests: Tests run this code, but changing it (overwrite instead of accumulate (`+=` → `=`)) altered nothing. Either no test covers a case where the two versions differ, or no such case exists. In the documentation's own examples, 3 of 3 traced results do change.
- Reached from 3 public entry point(s), such as `Value.__pow__`, `Value.__truediv__`, `Value.backward`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 72ce4ef6` (prediction, about 5 min), `uda do 45bf2413` (counterexample, about 12 min), `uda do 7da1090c` (blast-radius, about 4 min), `uda do 5d5257a0` (provenance, about 3 min)

### 5. Neuron: default nonlin=True

`micrograd/nn.py:15` in `Neuron.__init__`

```python
def __init__(self, nin, nonlin=True):
```

- Why it matters: It switches a behaviour on or off for callers who do not choose.
- Tests: Tests run this code, but changing it (default nonlin: True → False) altered nothing. Either no test covers a case where the two versions differ, or no such case exists. In the documentation's own examples, 1 of 2 traced results do change.
- Reached from 3 public entry point(s), such as `Neuron.__call__`, `Neuron.__init__`, `Neuron.__repr__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do ce5e2966` (prediction, about 5 min), `uda do c0625dea` (counterexample, about 12 min), `uda do d0bf9e5f` (provenance, about 3 min)

### 6. draw_dot: assumes rankdir in ['LR', 'TB']

`trace_graph.ipynb:21` in `draw_dot [cell 2 line 17]`

```python
assert rankdir in ['LR', 'TB']
```

- Why it matters: The code after this line relies on the condition being true.
- Tests: This decision is prose or a notebook cell; nothing was executed.
- Reached from 1 public entry point(s), such as `draw_dot`.
- Your evidence: epistemic: not assessed
- Try: `uda do 8d8e9206` (provenance, about 3 min)

### 7. Module.zero_grad: sets p.grad = 0

`micrograd/nn.py:8` in `Module.zero_grad`

```python
p.grad = 0
```

- Why it matters: Later updates build on this starting value.
- Tests: No test reaches this code, so changing it (p.grad: 0 → 1) goes unnoticed.
- Reached from 1 public entry point(s), such as `Module.zero_grad`.
- Your evidence: causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do d2945fa1` (test-writing, about 12 min), `uda do 7575288a` (provenance, about 3 min)

### 8. loss: boundary yi > 0

`demo.ipynb:45` in `loss [cell 6 line 24]`

```python
accuracy = [(yi > 0) == (scorei.data > 0) for yi, scorei in zip(yb, scores)]
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: This decision is prose or a notebook cell; nothing was executed.
- Reached from 1 public entry point(s), such as `loss`.
- Mentioned at `demo.ipynb:44`: also get accuracy
- Your evidence: epistemic: not assessed
- Try: `uda do 2d63b67b` (provenance, about 3 min)

### 9. loss: random source np.random.permutation

`demo.ipynb:29` in `loss [cell 6 line 8]`

```python
ri = np.random.permutation(X.shape[0])[:batch_size]
```

- Why it matters: Results vary between runs unless the source of randomness is controlled.
- Tests: This decision is prose or a notebook cell; nothing was executed.
- Reached from 1 public entry point(s), such as `loss`.
- Your evidence: epistemic: not assessed
- Try: `uda do b6a3b88b` (provenance, about 3 min)

### 10. Neuron.__init__: random source random.uniform

`micrograd/nn.py:16` in `Neuron.__init__`

```python
self.w = [Value(random.uniform(-1,1)) for _ in range(nin)]
```

- Why it matters: Results vary between runs unless the source of randomness is controlled.
- Tests: UDA has no safe automatic change for this kind of decision.
- Reached from 1 public entry point(s), such as `Neuron.__init__`.
- Your evidence: epistemic: not assessed
- Try: `uda do aa69c6dd` (provenance, about 3 min)

## Claims without support in the artifact

UDA checks only whether a reference or example is attached, not whether the claim is true.

- `README.md:47` (comparative, asserted as fact): It builds on a more efficient and better version of the autograd engine here (storing local gradients at forward time instead of per-op backward closures), and is the complete algorithm in a single file — everything else is just efficiency.

## Decision graph

```mermaid
flowchart LR
  n0["Value.relu.'locals'._backward: accumulates self.grad"]
  n1["Value.relu: boundary self.data ' 0"]
  n2["loss: formula for data_loss"]
  n3["Value.__pow__.'locals'._backward: accumulates self.grad"]
  n4["Neuron: default nonlin=True"]
  n5{{"draw_dot: assumes rankdir in ''LR', 'TB''"}}
  n6["Module.zero_grad: sets p.grad = 0"]
  n7["loss: boundary yi ' 0"]
  n8["loss: random source np.random.permutation"]
  n9["Neuron.__init__: random source random.uniform"]
  n10["y = y*2 - 1"]
  n11{{"Value.__pow__: assumes isinstance(other, (int, float))"}}
  n12["Value.relu.'locals'._backward: boundary out.data ' 0"]
  n13["Value.__add__.'locals'._backward: accumulates self.grad"]
  n14["Value.__add__.'locals'._backward: accumulates other.grad"]
  n15[["Value.backward"]]
  n16[["Value.relu"]]
  n17[["loss"]]
  n18[["Neuron.__call__"]]
  n19[["Value.__pow__"]]
  n20[["Value.__truediv__"]]
  n21[["Neuron.__init__"]]
  n22[["Neuron.__repr__"]]
  n23[["draw_dot"]]
  n24[["Module.zero_grad"]]
  n25["random (standard library)"]
  n26["numpy"]
  n27(["test_gradient'-1.5-2.0-deep'"])
  n28(["test_gradient'-1.5-2.0-relu'"])
  n29[["Value.__add__"]]
  n30(["test_gradient'0.5--0.25-deep'"])
  n31(["test_gradient'2.0-3.0-deep'"])
  n0 -->|affects| n15
  n0 -->|affects| n16
  n0 -->|affects| n17
  n1 -->|affects| n16
  n1 -->|affects| n17
  n1 -->|affects| n18
  n1 -->|depends on| n0
  n2 -->|affects| n17
  n2 -->|depends on| n1
  n3 -->|affects| n19
  n3 -->|affects| n15
  n3 -->|affects| n20
  n4 -->|affects| n18
  n4 -->|affects| n21
  n4 -->|affects| n22
  n4 -->|depends on| n1
  n4 -->|depends on| n13
  n5 -->|affects| n23
  n6 -->|affects| n24
  n7 -->|affects| n17
  n7 -->|depends on| n1
  n8 -->|affects| n17
  n8 -->|depends on| n1
  n8 -->|depends on| n25
  n8 -->|depends on| n26
  n9 -->|affects| n21
  n9 -->|depends on| n25
  n10 -->|affects| n17
  n10 -->|depends on| n1
  n11 -->|affects| n19
  n11 -->|affects| n20
  n11 -->|depends on| n3
  n12 -->|affects| n15
  n12 -->|affects| n16
  n12 -->|affects| n17
  n12 -->|verified by| n27
  n12 -->|verified by| n28
  n13 -->|affects| n29
  n13 -->|affects| n15
  n13 -->|affects| n18
  n13 -->|verified by| n27
  n13 -->|verified by| n30
  n14 -->|affects| n29
  n14 -->|affects| n15
  n14 -->|affects| n18
  n14 -->|verified by| n30
  n14 -->|verified by| n31
```
