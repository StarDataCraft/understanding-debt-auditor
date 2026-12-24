# Understanding audit: itsdangerous

Audited 2026-12-24 23:11 UTC at commit `672971d66a2e`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 41 decisions in 8 source files; 31 were tested by changing them and rerunning the tests.
- Baseline: 297 tests pass (namespace isolation).
- Tests notice a change: 20
- Not measured: 10
- Tests run it but cannot tell a change apart: 8
- Results change, tests still pass: 2
- No test reaches it: 1

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | TimestampSigner.unsign: rejects sig_error | `src/itsdangerous/timed.py:103` | high (1–1) | results change, tests still pass | none |
| 2 | Signer.verify_signature: hides Exception | `src/itsdangerous/signer.py:231` | high (2–4) | no test reaches it | none |
| 3 | TimestampSigner.unsign: rejects age > max_age | `src/itsdangerous/timed.py:141` | high (2–5) | tests run it but cannot tell a change apart | none |
| 4 | TimestampSigner.unsign: rejects age < 0 | `src/itsdangerous/timed.py:148` | high (3–6) | tests run it but cannot tell a change apart | none |
| 5 | SigningAlgorithm.verify_signature: constant-time comparison hmac.compare_digest | `src/itsdangerous/signer.py:28` | high (3–6) | tests run it but cannot tell a change apart | none |
| 6 | Signer.verify_signature: ordering reversed | `src/itsdangerous/signer.py:236` | high (6–8) | tests run it but cannot tell a change apart | none |
| 7 | Signer: default salt=b"itsdangerous.Signer" | `src/itsdangerous/signer.py:132` | high (3–11) | results change, tests still pass | mentioned |
| 8 | base64_decode: formula for string | `src/itsdangerous/encoding.py:33` | high (7–9) | tests run it but cannot tell a change apart | none |
| 9 | HMACAlgorithm.get_signature: mac construction hmac.new | `src/itsdangerous/signer.py:63` | high (8–12) | not measured | none |
| 10 | want_bytes: default errors="strict" | `src/itsdangerous/encoding.py:12` | high (7–20) | tests run it but cannot tell a change apart | none |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. TimestampSigner.unsign: rejects sig_error

`src/itsdangerous/timed.py:103` in `TimestampSigner.unsign`

```python
if sig_error:
```

- Why it matters: The code after this line relies on the condition being true. This sits in security-related code.
- Tests: Changing it (remove the check `sig_error`) altered 6 of 145 traced results, and every test still passed.
- Reached from 9 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do f2fbbf2e` (test-writing, about 12 min), `uda do 16a6bb98` (blast-radius, about 4 min), `uda do 9e31f091` (provenance, about 3 min)

### 2. Signer.verify_signature: hides Exception

`src/itsdangerous/signer.py:231` in `Signer.verify_signature`

```python
except Exception:
    return False
```

- Why it matters: It decides which failures callers can see. This sits in security-related code.
- Tests: No test reaches this code, so changing it (let Exception propagate instead of handling it) goes unnoticed.
- Reached from 11 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 91d1179c` (test-writing, about 12 min), `uda do 4f671adf` (blast-radius, about 4 min), `uda do 1c1fa58d` (provenance, about 3 min)

### 3. TimestampSigner.unsign: rejects age > max_age

`src/itsdangerous/timed.py:141` in `TimestampSigner.unsign`

```python
if age > max_age:
```

- Why it matters: The code after this line relies on the condition being true. This sits in security-related code.
- Tests: Tests run this code, but changing it (boundary > → >= in `age > max_age`) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 9 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do e5f31ab8` (assumption-removal, about 5 min), `uda do b816e3ec` (counterexample, about 12 min), `uda do 63b93909` (blast-radius, about 4 min), `uda do 66a7f4eb` (provenance, about 3 min)

### 4. TimestampSigner.unsign: rejects age < 0

`src/itsdangerous/timed.py:148` in `TimestampSigner.unsign`

```python
if age < 0:
```

- Why it matters: The code after this line relies on the condition being true. This sits in security-related code.
- Tests: Tests run this code, but changing it (boundary < → <= in `age < 0`) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 9 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 7d616f5e` (assumption-removal, about 5 min), `uda do b03cca76` (counterexample, about 12 min), `uda do e140cee3` (blast-radius, about 4 min), `uda do e03755a2` (provenance, about 3 min)

### 5. SigningAlgorithm.verify_signature: constant-time comparison hmac.compare_digest

`src/itsdangerous/signer.py:28` in `SigningAlgorithm.verify_signature`

```python
return hmac.compare_digest(sig, self.get_signature(key, value))
```

- Why it matters: A wrong belief here can remove a security property without any visible failure.
- Tests: Tests run this code, but changing it (ordinary `==` instead of constant-time comparison) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 12 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 5d3117e0` (counterexample, about 12 min), `uda do 0e6c6d19` (blast-radius, about 4 min), `uda do c84dd621` (provenance, about 3 min)

### 6. Signer.verify_signature: ordering reversed

`src/itsdangerous/signer.py:236` in `Signer.verify_signature`

```python
for secret_key in reversed(self.secret_keys):
```

- Why it matters: Order changes which item wins, and ties are easy to overlook. This sits in security-related code.
- Tests: Tests run this code, but changing it (iterate forwards (`reversed` → `list`)) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 11 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 74e0a57b` (counterexample, about 12 min), `uda do 52e6e8cd` (blast-radius, about 4 min), `uda do 6edcb769` (provenance, about 3 min)

### 7. Signer: default salt=b"itsdangerous.Signer"

`src/itsdangerous/signer.py:132` in `Signer.__init__`

```python
salt: str | bytes | None = b"itsdangerous.Signer",
```

- Why it matters: Callers inherit this value, and stored data may depend on it. This sits in security-related code.
- Tests: Changing it (default salt: b"itsdangerous.Signer" → b'itsdangerous.Signerx') altered 79 of 600 traced results, and every test still passed.
- Reached from 21 public entry point(s), such as `Serializer.dump`, `Serializer.dumps`, `Serializer.iter_unsigners`.
- Mentioned at `src/itsdangerous/signer.py:87`: :param salt: Extra key to combine with ``secret_key`` to distinguish signatures in different contexts.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 19eb360b` (prediction, about 5 min), `uda do 67b4ac66` (test-writing, about 12 min), `uda do 108c4eb5` (blast-radius, about 4 min), `uda do b504e1fe` (provenance, about 3 min)

### 8. base64_decode: formula for string

`src/itsdangerous/encoding.py:33` in `base64_decode`

```python
string += b"=" * (-len(string) % 4)
```

- Why it matters: The result stays plausible when this expression is wrong, so errors look like data.
- Tests: Tests run this code, but changing it (constant 4 → 8 in the formula) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 13 public entry point(s), such as `Serializer.load`, `Serializer.load_unsafe`, `Serializer.loads`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do b525d3e9` (counterexample, about 12 min), `uda do 0e420a66` (blast-radius, about 4 min), `uda do 42c2c6c4` (provenance, about 3 min)

### 9. HMACAlgorithm.get_signature: mac construction hmac.new

`src/itsdangerous/signer.py:63` in `HMACAlgorithm.get_signature`

```python
mac = hmac.new(key, msg=value, digestmod=self.digest_method)
```

- Why it matters: A wrong belief here can remove a security property without any visible failure.
- Tests: UDA has no safe automatic change for this kind of decision.
- Reached from 18 public entry point(s), such as `HMACAlgorithm.get_signature`, `Serializer.dump`, `Serializer.dumps`.
- Your evidence: architectural: not assessed; epistemic: not assessed
- Try: `uda do 06b7ac45` (blast-radius, about 4 min), `uda do 9946c6f8` (provenance, about 3 min)

### 10. want_bytes: default errors="strict"

`src/itsdangerous/encoding.py:12` in `want_bytes`

```python
s: str | bytes, encoding: str = "utf-8", errors: str = "strict"
```

- Why it matters: Callers inherit this value, and stored data may depend on it.
- Tests: Tests run this code, but changing it (default errors: "strict" → 'strictx') altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 28 public entry point(s), such as `Serializer.__init__`, `Serializer.dump`, `Serializer.dump_payload`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 224260b7` (counterexample, about 12 min), `uda do 0e62ac2b` (blast-radius, about 4 min), `uda do 7b585c46` (provenance, about 3 min)

## Claims without support in the artifact

UDA checks only whether a reference or example is attached, not whether the claim is true.

- `README.md:7` (security, asserted as fact): Various helpers to pass data to untrusted environments and to get it back safe and sound.
- `README.md:8` (security, asserted as fact): Data is cryptographically signed to ensure that a token has not been tampered with.
- `docs/concepts.rst:27` (security, asserted as fact): If an attacker learns the secret key, they can change and resign data to look valid.
- `docs/concepts.rst:104` (security, asserted as fact): Key rotation can provide an extra layer of mitigation against an attacker discovering a secret key.
- `docs/concepts.rst:107` (security, asserted as fact): If it takes four weeks for an attacker to crack a key, but the key is rotated out after three weeks, they will not be able to use any keys they crack.
- `docs/concepts.rst:147` (security, asserted as fact): In fact, even MD5 is still secure in HMAC.
- `docs/index.rst:10` (security, asserted as fact): Sometimes you want to send some data to untrusted environments, then get it back later.
- `docs/index.rst:14` (security, asserted as fact): Given a key only you know, you can cryptographically sign your data and hand it over to someone else.
- `docs/index.rst:15` (security, asserted as fact): When you get the data back you can ensure that nobody tampered with it.
- `docs/index.rst:42` (security, asserted as fact): - Signed objects can be stored in cookies or other untrusted sources

## Decision graph

```mermaid
flowchart LR
  n0{{"TimestampSigner.unsign: rejects sig_error"}}
  n1["Signer.verify_signature: hides Exception"]
  n2{{"TimestampSigner.unsign: rejects age ' max_age"}}
  n3{{"TimestampSigner.unsign: rejects age ' 0"}}
  n4["SigningAlgorithm.verify_signature: constant-time comparison hmac.compa"]
  n5["Signer.verify_signature: ordering reversed"]
  n6["Signer: default salt=b'itsdangerous.Signer'"]
  n7["base64_decode: formula for string"]
  n8["HMACAlgorithm.get_signature: mac construction hmac.new"]
  n9["want_bytes: default errors='strict'"]
  n10["TimestampSigner.get_timestamp: clock source time.time"]
  n11["Serializer: default salt=b'itsdangerous'"]
  n12["TimestampSigner.unsign: hides Exception"]
  n13["URLSafeSerializerMixin.dump_payload: boundary len(compressed) ' (len(j"]
  n14["TimedSerializer.default_signer = TimestampSigner"]
  n15[["TimestampSigner.unsign"]]
  n16[["Serializer.loads"]]
  n17[["Signer.validate"]]
  n18[["Signer.verify_signature"]]
  n19[["Signer.unsign"]]
  n20(["TestTimedSerializer::test_max_age"])
  n21(["TestTimestampSigner::test_max_age"])
  n22(["TestTimestampSigner::test_future_age"])
  n23[["SigningAlgorithm.verify_signature"]]
  n24["hmac (standard library)"]
  n25[["Signer.__init__"]]
  n26[["Signer.derive_key"]]
  n27[["Serializer.iter_unsigners"]]
  n28[["base64_decode"]]
  n29[["HMACAlgorithm.get_signature"]]
  n30[["Signer.get_signature"]]
  n31[["want_bytes"]]
  n32[["base64_encode"]]
  n33[["TimestampSigner.get_timestamp"]]
  n34[["TimestampSigner.sign"]]
  n35["time (standard library)"]
  n36[["Serializer.__init__"]]
  n37[["Serializer.make_signer"]]
  n38(["TestTimestampSigner::test_malformed_timestamp"])
  n39[["URLSafeSerializerMixin.dump_payload"]]
  n40[["Serializer.dumps"]]
  n41[["Serializer.dump"]]
  n0 -->|affects| n15
  n0 -->|affects| n16
  n0 -->|affects| n17
  n0 -->|depends on| n7
  n0 -->|depends on| n9
  n0 -->|depends on| n10
  n1 -->|affects| n18
  n1 -->|affects| n19
  n1 -->|affects| n16
  n1 -->|depends on| n7
  n1 -->|depends on| n9
  n1 -->|depends on| n6
  n1 -->|depends on| n4
  n2 -->|affects| n15
  n2 -->|affects| n16
  n2 -->|affects| n17
  n2 -->|verified by| n20
  n2 -->|verified by| n21
  n2 -->|depends on| n7
  n2 -->|depends on| n9
  n2 -->|depends on| n10
  n3 -->|affects| n15
  n3 -->|affects| n16
  n3 -->|affects| n17
  n3 -->|verified by| n22
  n3 -->|depends on| n7
  n3 -->|depends on| n9
  n3 -->|depends on| n10
  n4 -->|affects| n23
  n4 -->|affects| n18
  n4 -->|affects| n19
  n4 -->|depends on| n8
  n4 -->|depends on| n24
  n5 -->|affects| n18
  n5 -->|affects| n19
  n5 -->|affects| n16
  n5 -->|depends on| n7
  n5 -->|depends on| n9
  n5 -->|depends on| n6
  n5 -->|depends on| n4
  n6 -->|affects| n25
  n6 -->|affects| n26
  n6 -->|affects| n27
  n6 -->|depends on| n9
  n7 -->|affects| n28
  n7 -->|affects| n18
  n7 -->|affects| n15
  n7 -->|depends on| n9
  n8 -->|affects| n29
  n8 -->|affects| n30
  n8 -->|affects| n23
  n8 -->|depends on| n24
  n9 -->|affects| n31
  n9 -->|affects| n28
  n9 -->|affects| n32
  n10 -->|affects| n33
  n10 -->|affects| n34
  n10 -->|affects| n15
  n10 -->|depends on| n35
  n11 -->|affects| n36
  n11 -->|affects| n27
  n11 -->|affects| n37
  n11 -->|depends on| n6
  n11 -->|depends on| n9
  n12 -->|affects| n15
  n12 -->|affects| n16
  n12 -->|affects| n17
  n12 -->|verified by| n38
  n12 -->|depends on| n7
  n12 -->|depends on| n9
  n12 -->|depends on| n10
  n13 -->|affects| n39
  n13 -->|affects| n40
  n13 -->|affects| n41
  n13 -->|depends on| n9
  n14 -->|affects| n36
  n14 -->|depends on| n9
```
