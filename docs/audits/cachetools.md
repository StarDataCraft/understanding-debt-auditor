# Understanding audit: cachetools

Audited 2026-12-24 14:34 UTC at commit `e1d6511a04d6`.

**Provisional.** No understanding evidence has been recorded, so the order below reflects risk in the artifact only. It says nothing about what you know.

## Overview

- 83 decisions in 7 source files; 40 were tested by changing them and rerunning the tests.
- Baseline: 500 tests pass (namespace isolation).
- Not measured: 43
- Tests notice a change: 30
- Tests run it but cannot tell a change apart: 9
- Results change, tests still pass: 1

## What to look at first

| # | Decision | Where | Artifact risk (rank range) | Do the tests protect it? | Stated reason |
|--|--|--|--|--|--|
| 1 | TLRUCache._Item.__lt__: boundary self.expires < other.expires | `src/cachetools/__init__.py:720` | high (1–2) | results change, tests still pass | none |
| 2 | TLRUCache.expire: boundary len(order) > len(items) * self.__HEAP_CLEANUP_FACTOR | `src/cachetools/__init__.py:814` | moderate (1–6) | tests run it but cannot tell a change apart | mentioned |
| 3 | TTLCache.__setitem__: boundary expires < prev.expires | `src/cachetools/__init__.py:593` | moderate (2–11) | tests run it but cannot tell a change apart | none |
| 4 | TLRUCache.__HEAP_CLEANUP_FACTOR = 2 | `src/cachetools/__init__.py:708` | moderate (3–13) | tests run it but cannot tell a change apart | mentioned |
| 5 | cached: default key=keys.hashkey | `src/cachetools/__init__.py:873` | moderate (4–19) | not measured | none |
| 6 | fifo_cache: default maxsize=128 (+4 similar) | `src/cachetools/func.py:39` | moderate (4–24) | tests run it but cannot tell a change apart | mentioned |
| 7 | ttl_cache: default ttl=600 | `src/cachetools/func.py:95` | moderate (8–28) | tests run it but cannot tell a change apart | mentioned |
| 8 | Cache.__setitem__: boundary maxsize < 1 | `src/cachetools/__init__.py:65` | moderate (3–25) | tests notice a change | none |
| 9 | Cache.__setitem__: boundary self.__currsize + 1 > maxsize | `src/cachetools/__init__.py:70` | moderate (4–26) | tests notice a change | none |
| 10 | Cache.__setitem__: boundary self.__currsize + diffsize > maxsize (+1 similar) | `src/cachetools/__init__.py:82` | moderate (5–27) | tests notice a change | none |

The rank range shows where the decision lands when every scoring weight is varied between half and double.

### 1. TLRUCache._Item.__lt__: boundary self.expires < other.expires

`src/cachetools/__init__.py:720` in `TLRUCache._Item.__lt__`

```python
return self.expires < other.expires
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Changing it (boundary < → <= in `self.expires < other.expires`) altered 116 of 145 traced results, and every test still passed.
- Reached from 10 public entry point(s), such as `Cache.__setitem__`, `Cache.setdefault`, `FIFOCache.__setitem__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 5404aa55` (prediction, about 5 min), `uda do 3603d787` (test-writing, about 12 min), `uda do 07b218f4` (blast-radius, about 4 min), `uda do 3bd74721` (provenance, about 3 min)

### 2. TLRUCache.expire: boundary len(order) > len(items) * self.__HEAP_CLEANUP_FACTOR

`src/cachetools/__init__.py:814` in `TLRUCache.expire`

```python
if len(order) > len(items) * self.__HEAP_CLEANUP_FACTOR:
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Tests run this code, but changing it (boundary > → >= in `len(order) > len(items) * self.__HEAP_CLEANUP_FACT`) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 5 public entry point(s), such as `Cache.__setitem__`, `Cache.setdefault`, `TLRUCache.__setitem__`.
- Mentioned at `src/cachetools/__init__.py:813`: clean up the heap if too many items are marked as removed
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 2af767a5` (counterexample, about 12 min), `uda do 83775367` (blast-radius, about 4 min), `uda do 80d78eba` (provenance, about 3 min)

### 3. TTLCache.__setitem__: boundary expires < prev.expires

`src/cachetools/__init__.py:593` in `TTLCache.__setitem__`

```python
if prev is not root and expires < prev.expires:
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Tests run this code, but changing it (boundary < → <= in `expires < prev.expires`) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 2 public entry point(s), such as `Cache.setdefault`, `TTLCache.__setitem__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do c8e0d7cf` (counterexample, about 12 min), `uda do aa0f18af` (provenance, about 3 min)

### 4. TLRUCache.__HEAP_CLEANUP_FACTOR = 2

`src/cachetools/__init__.py:708` in `TLRUCache`

```python
__HEAP_CLEANUP_FACTOR = 2  # clean up the heap if size > N * len(items)
```

- Why it matters: Several places may depend on this value.
- Tests: Tests run this code, but changing it (__HEAP_CLEANUP_FACTOR: 2 → 4) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 5 public entry point(s), such as `Cache.__setitem__`, `Cache.setdefault`, `TLRUCache.__setitem__`.
- Mentioned at `src/cachetools/__init__.py:708`: clean up the heap if size > N * len(items)
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do f4a3815c` (counterexample, about 12 min), `uda do 3cf89815` (blast-radius, about 4 min), `uda do f48cb2bf` (provenance, about 3 min)

### 5. cached: default key=keys.hashkey

`src/cachetools/__init__.py:873` in `cached`

```python
def cached(cache, key=keys.hashkey, lock=None, condition=None, info=False):
```

- Why it matters: The default object sets behaviour for every caller who does not choose.
- Tests: UDA has no safe automatic change for this kind of decision.
- Reached from 6 public entry point(s), such as `cached`, `fifo_cache`, `lfu_cache`.
- Your evidence: architectural: not assessed; epistemic: not assessed
- Try: `uda do 0493a91c` (blast-radius, about 4 min), `uda do ff236b54` (provenance, about 3 min)

### 6. fifo_cache: default maxsize=128

`src/cachetools/func.py:39` in `fifo_cache`

```python
def fifo_cache(maxsize=128, typed=False):
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: Tests run this code, but changing it (default maxsize: 128 → 256) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 1 public entry point(s), such as `fifo_cache`.
- Mentioned at `.github/copilot-review.md:24`: items (`maxsize=100` for evicting inserts, new keys from `itertools.count()`, 20 ns
- Mentioned at `.github/copilot-review.md:67`: | 4 | Info | `LFUCache.__touch` | A hit that moves its key to the next use-count link costs 232 ns against 143 for a key alone in its link. Evicting inserts stay flat with size: 543 ns at `maxsize` 10 000, 541 at 100 000
- Your evidence: causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 8d121af5` (counterexample, about 12 min), `uda do 2316c164` (provenance, about 3 min)

### 7. ttl_cache: default ttl=600

`src/cachetools/func.py:95` in `ttl_cache`

```python
def ttl_cache(maxsize=128, ttl=600, timer=time.monotonic, typed=False):
```

- Why it matters: Every caller who does not pass this argument inherits the value.
- Tests: Tests run this code, but changing it (default ttl: 600 → 1200) altered nothing. Either no test covers a case where the two versions differ, or no such case exists.
- Reached from 1 public entry point(s), such as `ttl_cache`.
- Mentioned at `README.rst:49`: @cached(cache=TTLCache(maxsize=1024, ttl=600))
- Mentioned at `docs/index.rst:154`: cache = TTLCache(maxsize=10, ttl=60)
- Your evidence: causal: not assessed; verification: not assessed; epistemic: not assessed
- Try: `uda do 0e4f4650` (counterexample, about 12 min), `uda do 80a71387` (provenance, about 3 min)

### 8. Cache.__setitem__: boundary maxsize < 1

`src/cachetools/__init__.py:65` in `Cache.__setitem__`

```python
if maxsize < 1:
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Changing it (boundary < → <= in `maxsize < 1`) made 40 test(s) fail.
- Reached from 8 public entry point(s), such as `Cache.__setitem__`, `Cache.setdefault`, `FIFOCache.__setitem__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do 9766da53` (prediction, about 5 min), `uda do f7752f7d` (blast-radius, about 4 min), `uda do 27d62570` (provenance, about 3 min)

### 9. Cache.__setitem__: boundary self.__currsize + 1 > maxsize

`src/cachetools/__init__.py:70` in `Cache.__setitem__`

```python
while self.__currsize + 1 > maxsize:
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Changing it (boundary > → >= in `self.__currsize + 1 > maxsize`) made 181 test(s) fail.
- Reached from 8 public entry point(s), such as `Cache.__setitem__`, `Cache.setdefault`, `FIFOCache.__setitem__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do e8fd7077` (prediction, about 5 min), `uda do 131580ee` (blast-radius, about 4 min), `uda do 4958cfd1` (provenance, about 3 min)

### 10. Cache.__setitem__: boundary self.__currsize + diffsize > maxsize

`src/cachetools/__init__.py:82` in `Cache.__setitem__`

```python
while self.__currsize + diffsize > maxsize:
```

- Why it matters: The boundary decides which side of a rule each case falls on.
- Tests: Changing it (boundary > → >= in `self.__currsize + diffsize > maxsize`) made 31 test(s) fail.
- Reached from 8 public entry point(s), such as `Cache.__setitem__`, `Cache.setdefault`, `FIFOCache.__setitem__`.
- Your evidence: architectural: not assessed; causal: not assessed; verification: not assessed; operational: not assessed; epistemic: not assessed
- Try: `uda do 142e5d75` (prediction, about 5 min), `uda do 69068ba8` (blast-radius, about 4 min), `uda do c2f39a54` (provenance, about 3 min)

## Claims without support in the artifact

UDA checks only whether a reference or example is attached, not whether the claim is true.

- `.github/SECURITY.md:9` (security, asserted as fact): If you have discovered a security vulnerability in this project, please report it privately.
- `.github/SECURITY.md:13` (security, speculation): As such, vulnerability reports will be investigated and fixed or disclosed as soon as possible, but there may be delays in response time due to the maintainer's other commitments.
- `.github/copilot-instructions.md:40` (quantitative, asserted as fact): Before calling a moved figure a change, rerun it and the base release in the same session: timed-cache hits differ by 20 ns and the 1000-item rows by 15% between processes.
- `.github/copilot-review.md:11` (quantitative, asserted as fact): **Coverage:** 100% on 3.11 and 3.12; 3.14 lacks `_descriptor.py:36`.
- `.github/copilot-review.md:53` (quantitative, asserted as fact): `list()` of 1000 items: 3.7 for the untimed cache classes, `TTLCache` 195, `TLRUCache` 197; `list(c.items())`, one run on 2026-11-28 like the lock-plus-condition row: `Cache` 53, `LRUCache` 115, `LFUCache` 273, `TTLCache` 430, `TLRUCache` 4
- `.github/copilot-instructions.md:14` (guarantee, asserted as fact): **Resolved issues are removed**, never marked resolved. - Run `git status` and `git log` first: the maintainer rebases and amends, so the base, hashes and staged work change between looks.
- `.github/copilot-instructions.md:68` (guarantee, asserted as fact): Issue text, when asked for: title, minimal example with output, cause, affected releases ("not a regression" if it never worked), expected behavior; one long line per paragraph. - Docs promise only what is meant to last: leave implementatio
- `.github/copilot-instructions.md:81` (guarantee, asserted as fact): Never state an unchecked claim as fact. - This file and the review differ per branch; after a rebase onto a release, make sure both are still this branch's versions, and check `git stash list` and the last commit for findings another sessio
- `AGENTS.md:48` (guarantee, speculation): With the default `getsizeof` the size dict is `None` and `getsizeof()` is never called: keep that fast path. - Cache subclasses override `__setitem__`, `__delitem__`, `popitem()`, `clear()` and optionally `__getitem__`; after the parent `__
- `AGENTS.md:90` (guarantee, speculation): - Never edit `CHANGELOG.rst` or bump `__version__` unless the maintainer asks. - Never promise or rely on cross-version pickle compatibility; any release may break it.

## Decision graph

```mermaid
flowchart LR
  n0["TLRUCache._Item.__lt__: boundary self.expires ' other.expires"]
  n1["TLRUCache.expire: boundary len(order) ' len(items) * self.__HEAP_CLEAN"]
  n2["TTLCache.__setitem__: boundary expires ' prev.expires"]
  n3["TLRUCache.__HEAP_CLEANUP_FACTOR = 2"]
  n4["cached: default key=keys.hashkey"]
  n5["fifo_cache: default maxsize=128"]
  n6["ttl_cache: default ttl=600"]
  n7["Cache.__setitem__: boundary maxsize ' 1"]
  n8["Cache.__setitem__: boundary self.__currsize + 1 ' maxsize"]
  n9["Cache.__setitem__: boundary self.__currsize + diffsize ' maxsize"]
  n10["typedkey: ordering sorted"]
  n11{{"Cache.__setitem__: rejects itemsize ' maxsize"}}
  n12{{"Cache.__setitem__: rejects itemsize ' 0"}}
  n13["TLRUCache.expire: boundary time ' order'0'.expires"]
  n14["TLRUCache.expire: boundary time ' order'0'.expires"]
  n15[["TLRUCache.__setitem__"]]
  n16[["TLRUCache.expire"]]
  n17[["Cache.setdefault"]]
  n18[["TLRUCache.popitem"]]
  n19[["TTLCache.__setitem__"]]
  n20[["cached"]]
  n21[["fifo_cache"]]
  n22[["lfu_cache"]]
  n23[["ttl_cache"]]
  n24["time (standard library)"]
  n25[["Cache.__setitem__"]]
  n26[["FIFOCache.__setitem__"]]
  n27(["CacheTest::test_copy_maxsize"])
  n28(["CacheTest::test_deepcopy_maxsize"])
  n29(["CacheTest::test_clear"])
  n30(["CacheTest::test_copy"])
  n31(["CacheTest::test_cache_getsizeof"])
  n32(["CacheTest::test_copy_getsizeof"])
  n33[["typedkey"]]
  n34(["CacheTest::test_getsizeof_param"])
  n35(["CacheMethodTest::test_value_too_large"])
  n36(["CacheTest::test_getsizeof_negative"])
  n37(["FIFOCacheTest::test_getsizeof_negative"])
  n38(["TLRUCacheTest::test_timed"])
  n39(["TLRUCacheTest::test_timed_expire"])
  n40>"An item whose size exceeds :attr:'~Cache.maxsize' cannot be stored, an"]
  n0 -->|affects| n15
  n0 -->|affects| n16
  n0 -->|affects| n17
  n1 -->|affects| n16
  n1 -->|affects| n15
  n1 -->|affects| n18
  n1 -->|depends on| n0
  n2 -->|affects| n19
  n2 -->|affects| n17
  n2 -->|depends on| n7
  n3 -->|affects| n16
  n3 -->|affects| n15
  n3 -->|affects| n18
  n3 -->|depends on| n0
  n4 -->|affects| n20
  n4 -->|affects| n21
  n4 -->|affects| n22
  n5 -->|affects| n21
  n5 -->|depends on| n4
  n6 -->|affects| n23
  n6 -->|depends on| n4
  n6 -->|depends on| n24
  n7 -->|affects| n25
  n7 -->|affects| n17
  n7 -->|affects| n26
  n7 -->|verified by| n27
  n7 -->|verified by| n28
  n7 -->|depends on| n1
  n8 -->|affects| n25
  n8 -->|affects| n17
  n8 -->|affects| n26
  n8 -->|verified by| n29
  n8 -->|verified by| n30
  n8 -->|depends on| n1
  n9 -->|affects| n25
  n9 -->|affects| n17
  n9 -->|affects| n26
  n9 -->|verified by| n31
  n9 -->|verified by| n32
  n9 -->|depends on| n1
  n10 -->|affects| n33
  n11 -->|affects| n25
  n11 -->|affects| n17
  n11 -->|affects| n26
  n11 -->|verified by| n31
  n11 -->|verified by| n34
  n11 -->|depends on| n1
  n12 -->|affects| n25
  n12 -->|affects| n17
  n12 -->|affects| n26
  n12 -->|verified by| n35
  n12 -->|verified by| n36
  n12 -->|verified by| n37
  n12 -->|depends on| n1
  n13 -->|affects| n16
  n13 -->|affects| n15
  n13 -->|affects| n18
  n13 -->|verified by| n38
  n13 -->|verified by| n39
  n13 -->|depends on| n0
  n14 -->|affects| n16
  n14 -->|affects| n15
  n14 -->|affects| n18
  n14 -->|verified by| n38
  n14 -->|verified by| n39
  n14 -->|depends on| n0
  n40 -->|depends on| n5
```
