# Field test: evenhand

26 December 2026

UDA was run on [evenhand](https://github.com/StarDataCraft/evenhand) at commit `b31f85d`, a command-line tool that tells you which of two commands is faster. It is a new project from the same GitHub account as UDA. It has 48 tests, and one of them works through all 4,096 possible outcomes of twelve coin flips. This is careful work, not an easy target.

![Two versions of evenhand compare the same commands. The original reports +19.2%, the version with one character changed reports +218.9%. Both pass all 48 tests.](img/field-test.png)

## What UDA found

UDA tested 60 of 251 decisions by changing them. The tests noticed 28 changes. They let 26 pass, and never ran the code of the other 6. We checked by hand the ones that looked consequential.

**Confirmed gaps.** Each edit below leaves all 48 tests green. A new test catches every one.

| Place | Edit | What a user would see |
|--|--|--|
| `evenhand/cli.py:32` | `(x - 1)` to `(x + 1)` | "+218.9%" where "+19.2%" is right |
| `evenhand/cli.py:32` | `* 100` to `* 200` | twice the real difference |
| `evenhand/cli.py:37` | `1-a.alpha` to `1+a.alpha` | a "105% interval" |
| `standalone/evenhand.py:202` | the first two edits again | the same wrong numbers in the single-file edition |
| `evenhand/runner.py:29` | `/ 1e9` to `/ 2e9` | half the real times in the JSON output |

The current code is correct. The gap is that nobody would be told if it stopped being so. The statistics are tested thoroughly. The sentence that people read is not tested at all.

**Harmless, as far as we can tell.** Nine are comparisons such as `>=` against `>` between decimal numbers that are almost never exactly equal. We did not go through every remaining change one by one.

## What UDA got wrong

- **A false statement about 29 decisions.** The first run said that no test uses `standalone/evenhand.py`. One test file does, by loading it from its path. UDA only looked at ordinary imports. It now also notices files loaded by path, and it finds scripts that tests start as a separate process by breaking the file and seeing whether a test minds. After the fix, UDA tested 25 decisions in that file, and the tests noticed 14 of the changes. Some of the others are real gaps, such as line 202.
- **The best find was not near the top.** The first confirmed gap was in place 13 of the list, and the percentage in place 18. Most of the places before them are the harmless comparisons above. This fits the earlier result that the order cannot be relied on.
- **Misleading wording.** For the percentage, UDA said that the change "altered nothing". It compares return values, not printed text. It now says so.
- **Slow.** The audit took 23 minutes, because the tests take about 20 seconds and run once for every change.
- **`uda ask` on two real commits.** One gave no question. The other asked about long arrays of numbers, which is hard to answer by thinking.

No person answered any question in this test. It says something about the tool, and nothing about learning.

## Reproduce it

```bash
git clone https://github.com/StarDataCraft/evenhand && git -C evenhand checkout b31f85d
python eval/field_test/check.py evenhand path/to/python      # needs pytest, numpy and scipy; about 2 minutes
```

The new tests are in [`eval/field_test/test_shown_numbers.py`](../eval/field_test/test_shown_numbers.py) and can be copied into evenhand's `tests/` folder.
