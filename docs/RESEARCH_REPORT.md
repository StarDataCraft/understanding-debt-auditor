# Research report

Everything below was executed on 24–25 December 2026 at the commits listed in the README. No people took part, so **nothing here shows that UDA improves anyone's understanding**.

## Summary

- UDA's reports of missing test protection were accurate where checked: 24 of 26 were proved by a test that passes on the original and fails on the change. The other two are, by argument, equivalent changes.
- Across four projects, 64 of 139 changed decisions went unnoticed by the project's own tests. In 38 of those, the tests did run the code.
- Extraction finds most decisions on a list written in advance (0.75 to 1.0). Ranking is weak: on the two held-out projects the first ten entries held 17% to 25% of the list, against 10% to 12% for random order.
- Risk does not predict where bugs are later fixed: mean AUC 0.58, against 0.69 for function length, and 0.49 among functions of similar length.
- The static call graph alone misses 14% to 60% of real calls on the three larger projects, so UDA merges calls seen while the tests run.

## Related evidence

| Finding | Source | How it shaped UDA |
|--|--|--|
| Developers who learned a library with AI help averaged 50% on a quiz, against 67% without; the largest gap was in debugging | [Shen & Tamkin 2026](https://arxiv.org/abs/2601.20245), [summary](https://www.anthropic.com/research/AI-assistance-coding-skills) | Blind debugging. How people used AI mattered, so UDA does not assume debt from AI authorship |
| In a crossover with 35 people, participants found about 11% more introduced mutations in code they wrote themselves than in generated code | [Oertel, Klünder & Hebig 2026](https://arxiv.org/abs/2611.24216) | Mutations as a probe of comprehension |
| Practice testing transfers to new situations, with a mean effect around d = 0.4 that depends strongly on how similar the answers are | [Pan & Rickard 2018](https://doi.org/10.1037/bul0000151) | Exercises are tests, and transfer earns only limited credit |
| People overestimate how well they can explain things until they try | Rozenblit & Keil 2002, discussed in [this 2023 study](https://doi.org/10.1017/jdm.2023.24) | Attempt first; explanations count for little |
| A simulated tutor kept about 70% of the ideal time saving when its model of the reader fitted, and about 15% when it did not | [Koomullil 2026](https://arxiv.org/abs/2612.13798) (simulation only) | UDA keeps a simple, visible record and does not infer a hidden "knowledge state" |

These sources motivate the design. None of them tests it. They were read as abstracts, summaries and search excerpts, not in full.

## Results on public projects

| Project | Tests passing | Decisions | Changed and tested | Detected | No effect | Silent | Not reached |
|--|--|--|--|--|--|--|--|
| rank_bm25 | 2 | 30 | 28 | 1 | 1 | 4 | 22 |
| micrograd | 22, supplied¹ | 24 | 13 | 7 | 4 | 1 | 1 |
| itsdangerous | 297 | 41 | 31 | 20 | 8 | 2 | 1 |
| tenacity | 184 | 100 | 40 | 24 | 10 | 3 | 3 |
| cachetools | 500 | 83 | 40 | 30 | 9 | 1 | 0 |

¹ micrograd's own tests need PyTorch, which was not installed. The audit used finite-difference tests written for this purpose (`eval/supplied_tests/`), so its row says nothing about micrograd's suite and is left out of the totals.

Findings confirmed by running a test:

- **itsdangerous, `timed.py:148`.** If `age < 0` became `age <= 0`, every token checked against `max_age` in the second it was signed would be rejected. All 297 tests would still pass.
- **itsdangerous, `timed.py:141`.** No test covers a token whose age is exactly `max_age`.
- **itsdangerous, `signer.py:231`.** No test covers a signature that is not valid base64. Without the handler, `BadData` would escape in place of `BadSignature`.
- **rank_bm25.** The two tests never call the scoring functions. In a two-document corpus, a query word found in one document gives both documents a score of 0.
- **tenacity, `__init__.py:492`.** If `statistics["idle_for"] += sleep` became `=`, a call that waits three times for 2 seconds would report 2 seconds of waiting, not 6. All 184 tests would still pass (`eval/check_findings.py`).
- **tenacity, `wait.py:188`.** The default increment of 100 seconds could double unnoticed.

These are gaps in tests, not bugs: the current behaviour is correct as far as this audit can tell.

One thing found by reading a function that UDA had listed as untested, not by UDA itself: `BM25Plus.get_scores` in rank_bm25 adds `delta` for every document, including those without the query word. In 300 random collections, changing `delta` moved all scores of a query by the same amount. In this implementation the parameter therefore cannot change a ranking. We have not asked the maintainers whether that is intended.

### Are the reported gaps real?

The sample holds 26 unprotected decisions, including the five highest-queued in each of four projects. (The other six topped the queue before the call graph was corrected.) Tests were written for 24 and run through UDA's own grader (`eval/check_gaps.py`). All 24 were confirmed. Three of the tests were wrong at first, and the grader rejected them until they were corrected. The two not attempted are `hmac.compare_digest` → `==`, which differs only in timing, and `<` → `<=` in cachetools' expiry clamp, which assigns the same value either way. The sample covers the top of the queue only.

### Does it find and rank what matters?

Ten to twelve important decisions per project were listed, and committed to git, before the extractor was written. The lists were written by the same AI model that built the tool, so they are not independent.

| Project | Found anywhere | First 10 | Random 10 | First 20 | Random 20 |
|--|--|--|--|--|--|
| rank_bm25 | 0.92 | 0.50 | 0.49 | 0.92 | 0.92 |
| micrograd | 0.90 | 0.50 | 0.42 | 0.80 | 0.79 |
| itsdangerous | 0.83 | 0.42 | 0.22 | 0.67 | 0.42 |
| tenacity (held out) | 1.00 | 0.17 | 0.12 | 0.33 | 0.24 |
| cachetools (held out) | 0.75 | 0.33 | 0.12 | 0.42 | 0.25 |

On the two small projects the ranking is no better than chance. On tenacity, sorting by reach alone does better (0.33).

The held-out numbers above come after two fixes prompted by looking at those projects: CI scripts were treated as source, and part of the measuring budget was wasted. The untouched first run gave 0.17 and 0.25 in the first ten (`results_extraction_frozen_v1.json`). Part of the shortfall is by design, because UDA ranks well-tested decisions lower and the lists did not consider tests.

### Does risk point at code that later needed a fix?

No better than simpler measures. The functions of ten old snapshots (attrs, cachetools, click, requests and tenacity, each at half and at 70% of its history) were ranked by risk. A function counts as positive if a later bug-fix commit changed it (`eval/defect_history.py`).

| | UDA risk | Function length | Number of branches |
|--|--|--|--|
| Mean AUC | 0.582 | 0.687 | 0.681 |
| Fixed functions in the first ten, all snapshots | 27 | 48 | 47 |

Chance would give about 19 in the first ten. The label favours long functions, which offer more lines to change, and depends on the wording of commit messages. At the earlier tenacity snapshot 113 of 148 functions count as fixed, so that row says little. Risk here is the static score, without the measured test protection that the full audit adds. It is also meant to express consequence, not the likelihood of a defect. Even so, this is the only comparison with outside data, and it does not support the ranking.

The comparison was run again unchanged, with identical results, and then recomputed with separate labelling code (`eval/defect_history_recheck.py`), which gave the same means. Two further checks make the result worse for UDA:

| Mean AUC | UDA risk | Function length |
|--|--|--|
| Without bulk commits (more than ten functions changed) | 0.575 | 0.699 |
| Only among functions of similar length | 0.489 | not applicable |

Without bulk commits, length wins in all five projects. Among functions of similar length, risk is no better than chance, so what little signal it has comes from length.

A second implementation of UDA, built separately from the same brief by the same AI model, gave nearly the same result (0.585 against 0.688).

### Is the call graph good enough to grade with?

Compared with calls recorded during each project's tests, the static graph contained 76 of 88 direct calls in itsdangerous, 119 of 210 in tenacity and 136 of 344 in cachetools. Callbacks, properties and duck typing account for the examples inspected. UDA now adds the observed calls before it writes any exercise. Calls that are neither visible in the source nor made by a test are still missed, so "trace the reach" answers can be wrong.

### Does it work on real patches?

Three tenacity commits were audited. Two gave 1 and 6 decisions; one gave none. In each case UDA listed the changed functions it had nothing to say about, 7 in all. Treat a patch audit as a partial reading aid.

### Does the evidence model behave?

Simulated answerers, not people, attempted 3,800 exercises each.

| Answerer | Exercises ending as *demonstrated* |
|--|--|
| Right 90% of the time | 87% |
| Guessing | 5% |
| Shows the answer first, then repeats it | 0% |
| Always "not sure" | 0% |

This checks the arithmetic. It is not evidence that the labels match human understanding.

## Defects found while testing

- Clock readings inside objects made harmless changes look silent. UDA now keeps only values that repeat.
- Storing an edited default counted as an effect. It no longer does.
- Sibling classes were linked in the call graph, which put wrong answers in an exercise key.
- A hard-coded password could reach the saved audit through a decision's title. It is now replaced everywhere, and a test guards this.
- Running UDA on its own pull request showed two more. Files that a test imports only while it runs were reported as untested, and a changed file that no test imports produced no question at all. Both are fixed. Neither case occurred in the audits reported here.
- Tests that need the sandbox are skipped inside it, so UDA's audit of itself understates its own tests. The pull-request question now says how many tests were skipped.

## Answers to the research questions, so far

| Question | Status |
|--|--|
| Can the debt be defined operationally? | Yes, as in MODEL.md, with stated ways to fail |
| How is understanding told apart from familiarity? | By acting before seeing. Not validated with people |
| Which decisions matter most? | Partly answered. Missing protection is measured well; importance is a hand-set prior, and ranking suffers for it |
| How are dangerous gaps detected? | Changes that alter results while tests pass, or that no test reaches |
| Do small experiments beat reading? | **Not tested** |
| Does understanding transfer? | **Not tested.** UDA records transfer but has no human data |
| How is the illusion of understanding avoided? | Attempt first, graded hints, no credit for reading, delayed re-tests. Effect on people **not tested** |
| How does debt change as a project evolves? | Changed code halves its evidence, and each audit lists what changed. The factor is an assumption |

## Limitations

1. No human data. The strengths, thresholds, half-life and time estimates are assumptions.
2. Python only. Notebooks and prose are read but never executed.
3. One or two small edits stand in for a whole decision. Passing an exercise shows understanding of that edit.
4. Decisions are recognised by pattern. Choices made by omission, across files, or in configuration are invisible. In whole-repository audits, so are plain `==` and `None` conditions.
5. Claims and reasons are found by keyword, and UDA can take an ordinary sentence for a reason. It judges a claim only when the claim can be recomputed from its own sentence, from a table in the same document, or from a signature.
6. An audit measures 40 decisions by default. In tenacity that left 29 of 69 testable decisions unmeasured; `--budget` raises the limit.
7. The projects audited have 1 to 12 source files. Behaviour on large codebases, or with slow test suites, is unknown: cost is roughly the test time multiplied by the number of edits.
8. Strong isolation needs Linux. It relies on kernel namespaces, not a virtual machine, so a kernel exploit could escape it.
9. Answers are stored in plain text on the user's own disk.
10. One AI model wrote the tool, the lists and the gap tests.

## Roadmap for assessing understanding

1. **Validate the labels.** Do people marked *demonstrated* succeed on new, delayed tasks more often than others? Without this, nothing else matters. Protocol: STUDY_PROTOCOL.md, part 1.
2. **Compare with reading and AI explanations.** Part 2 of the protocol.
3. **Calibrate.** Fit exercise difficulty, time and decay to real attempts, replacing the assumed constants.
4. **Replace the importance prior.** Collect independent lists from maintainers, and learn from which past changes caused bugs.
5. **Broaden edits and recognition**: conditions across whole repositories, configuration, and choices spanning several files.
6. **Execute notebooks and experiment scripts** in the sandbox, so that results in manuscripts can be replicated.
7. **Support a second language** behind the same interfaces, then macOS isolation.
