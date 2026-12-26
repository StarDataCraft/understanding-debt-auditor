# Understanding Debt Auditor (UDA)

[中文](README.zh.md) | [Deutsch](README.de.md) | **English**

**[Read this introduction as a web page](https://stardatacraft.github.io/understanding-debt-auditor/docs/)** | **[Break some code yourself in the interactive page](https://stardatacraft.github.io/understanding-debt-auditor/docs/play/)**

## All tests pass. Would you have noticed?

```diff
- if age < 0:
+ if age <= 0:
```

One character was added to this line. The line belongs to itsdangerous, a Python library that signs tokens, such as the ones in password-reset links. `age` is how many seconds ago a token was signed.

**The library has 297 tests. How many of them fail now? Guess first.**

<details>
<summary>Show the answer</summary>

**None of them fail.** All 297 still pass. Yet a token with a time limit would now be refused if it is checked within the second it was signed. The fault would come and go, which makes it hard to find. The real library is correct. The change was made in a copy.

</details>

## Green is not the same as understood

Imagine a house wired by someone who has since moved away. Every light works. You learn what you don’t know on the day you have to change something.

AI can now write code, analyses and papers faster than anyone can read them. They work, so they get used. The gap between what you own and what you could explain, check or repair is **understanding debt**.

You don’t need to understand every line. You need to understand the few that matter and that nothing else is guarding.

## How UDA finds those lines

1. **Change one thing.** UDA copies your project and changes a single decision in the copy, such as a limit, a default or a check. Your own files stay as they are.
2. **Run your tests.** If a test fails, that decision is guarded. If every test passes, a mistake there could slip through.
3. **Ask you.** The unguarded decisions become short exercises. You predict what a change does, and then see what really happened.

## This is common, even in well-tested code

![One character changed and all 297 tests still passed. Across four projects, tests missed a change to 64 of 139 decisions.](docs/img/result.png)

A missed change can also be harmless. Of 26 that were checked one by one, 24 were real gaps, each shown by a test. The other two make no difference to the result.

## What counts as understanding

Reading a good explanation feels like understanding. UDA therefore gives no credit for reading. It counts only what you do.

| What | The question | How you show it |
|--|--|--|
| Reach | Which parts depend on this decision? | Pick them from a list |
| Cause | What happens if it changes? | Predict, then compare |
| Checking | How would you know it is wrong? | Write a test that notices |
| Repair | Where is the fault? | Find an error planted in a copy |
| Reasons | Why was it done this way? | Cite the place, or say that no reason is given |

- Until you have answered something, UDA makes no statement about what you know.
- “I’m not sure” is never marked as wrong.
- Evidence fades with time, and is halved when the code it was about changes.

## What we don’t know yet

- **Whether it helps people learn.** No one has taken part in a study. The protocol is written but has not been run.
- **How well it ranks.** In two projects held back for testing, its first top ten held 17% and 25% of the decisions listed beforehand. Random order gives 10% to 12%.
- **How it does under independent review.** The same AI model wrote the tool, those lists and the tests that confirmed the gaps.
- It analyses Python only, and needs Linux to run a project’s code safely.

## Set up

Requires Python 3.11 or later. Running project code requires Linux with user namespaces.

```bash
python -m venv .venv && . .venv/bin/activate
pip install ".[run]"
uda doctor          # tries to escape the sandbox and reports what is blocked
```

On macOS and Windows, or in a container that forbids namespaces, UDA still does the static analysis (`--no-exec`). To run code there you must pass `--allow-weak-isolation`, which is not a security boundary, so use it only for projects you trust. UDA has been tested only on Linux with Python 3.13.

## Use

```bash
uda audit path/to/repo --python path/to/project/venv/bin/python
uda session 10                   # what to do with the next 10 minutes
uda do EXPERIMENT_ID             # question first; hints and answers only on request
uda serve                        # the same in a local web page
uda report --out audit.html      # read-only report, without answers
```

`--python` is an interpreter that has the project's test dependencies and pytest.

| To… | Run |
|--|--|
| Audit only what an AI-written patch adds | `uda audit REPO --patch change.diff` |
| Audit a project without usable tests | `uda audit REPO --with-tests my_tests.py` |
| Add your own replication experiments | `uda audit REPO --pack experiments.toml` (see `eval/packs/`) |
| See one decision and its evidence | `uda show DECISION_ID` |
| Practise finding an injected fault | `uda experiments --type failure-injection`, then `uda workspace ID` |
| Record your own explanation | `uda explain DECISION_ID --text … --affects … --falsifier …` |
| See what is due for a re-test | `uda evidence` |
| Print every scoring rule and weight | `uda explain-model` |

Evidence is stored in `~/.uda/evidence.db` (set `UDA_HOME` to change this). Nothing is written to the project. Answers are in `~/.uda/projects/NAME/sealed_answers.json`; they are plain text, so avoiding them is up to you.

## One question in each pull request

Copy [examples/understanding.yml](examples/understanding.yml) to `.github/workflows/` in your project. Each pull request then gets one comment: up to four real one-line edits to the new code, and the question of which ones your tests would miss. The answer is folded. It never blocks a merge and records nothing about the reader. [See a real one](docs/audits/tenacity-pull-request-question.md), made from an upstream tenacity commit.

Locally, `uda audit REPO --patch change.diff` followed by `uda question` prints the same text. The action runs on this repository's own pull requests; [pull request 1](https://github.com/StarDataCraft/understanding-debt-auditor/pull/1) shows the comment. Tests that are skipped in the sandbox cannot catch anything, and the comment says how many there were.

## What it reads

| Artifact | Support |
|--|--|
| Python source | Decisions extracted, changed and tested |
| Unified diffs | Decisions on added lines, including every branch condition; lists changed functions it could not read |
| Jupyter notebooks | Decisions extracted, with cell and line; not executed |
| Markdown, reST, LaTeX | Claims, stated assumptions, and whether a reference or example is attached |
| Architecture decision records | One decision per record, with its stated context |

Other programming languages are not supported.

## Optional model

`uda challenge DECISION_ID --llm-url http://localhost:11434/v1 --llm-model NAME` asks an OpenAI-compatible server for questions about a decision. A server on another machine is refused unless you add `--allow-remote-llm`, because project code would leave your computer. Model output is never stored and never counts as evidence. This was tested against a stub server, not a real model.

## Reproduce the evaluation

```bash
mkdir corpus && cd corpus
get(){ git clone https://github.com/$1.git && git -C $(basename $1) checkout $2; }
get dorianbrown/rank_bm25 47aa3ddf8dc1ebeb7ef4e65f2b4536af44594099
get karpathy/micrograd    7bc720e951fe422b8f8814aa5aa1b64121d26b4c
get pallets/itsdangerous  672971d66a2ef9f85151e53283113f33d642dabd
get jd/tenacity           72a0d432ffbd14ef7f5d8d41798a3c296db53cfd
get tkem/cachetools       e1d6511a04d61a819c61691965b5bbdc7511418c
cd .. && pip install pytest numpy freezegun tornado typeguard pytest-asyncio
eval/run_all.sh corpus          # about 6 minutes on 2 cores
python -m pytest                # UDA's own tests
```

## Read next

- [docs/MODEL.md](docs/MODEL.md): what understanding debt means here, how it is scored, and what would prove the model wrong
- [docs/RESEARCH_REPORT.md](docs/RESEARCH_REPORT.md): results, failures, limitations, roadmap
- [docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md): the human study that has not been run
- [docs/audits/](docs/audits/): audits of five public projects and one upstream patch
- [docs/EXECUTIVE_SUMMARY_ZH.md](docs/EXECUTIVE_SUMMARY_ZH.md): 中文摘要

MIT licence. The audited projects are not redistributed; short code excerpts in the audits remain under their own licences.
