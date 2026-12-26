# Understanding Debt Auditor (UDA)

![One character changed and all 297 tests still passed. Across four projects, tests missed a change to 64 of 139 decisions.](docs/img/result.png)

UDA finds the decisions in a codebase that nobody can yet vouch for, and helps you close the gap with exercises of 3 to 12 minutes.

It changes one decision at a time in an isolated copy, reruns the project's tests, and sees who notices. When a change alters results and every test still passes, only a person who understands that decision stands between it and a wrong answer. Those decisions go to the top of the queue.

UDA needs no model, API key or network access to run. It says nothing about what you understand until you have recorded evidence.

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

## One question where you work

You do not have to open a report. After you or an AI assistant has changed something:

```bash
uda ask --python path/to/project/venv/bin/python     # uncommitted work, otherwise the last commit
uda ask --since main                                 # everything since a branch or revision
```

UDA tests the change in a sandbox and asks you to predict one result. It takes several times as long as your test suite: about half a minute on tenacity. New files count once Git tracks them (`git add`).

`uda mcp` lets an assistant that supports the Model Context Protocol pass you the question itself. In Claude Code:

```bash
claude mcp add uda -- uda mcp --python path/to/project/venv/bin/python
```

Then ask it to check, with uda, that you understand the change. The assistant is not sent the answer until you have replied. An assistant that can read files could still find it, or answer in your place, so this helps honest use and is not an exam. It was tested with the official MCP client library, not yet inside Claude Code.

The idea in eight pages, question first: [English](docs/booklet/predict_first.en.pdf), [中文](docs/booklet/predict_first.zh.pdf).

## What it reads

| Artifact | Support |
|--|--|
| Python source | Decisions extracted, changed and tested |
| Unified diffs | Decisions on added lines, including every branch condition; lists changed functions it could not read |
| Jupyter notebooks | Decisions extracted, with cell and line; not executed |
| Markdown, reST, LaTeX | Claims, stated assumptions, and whether a reference or example is attached. Recomputes "from A to B, a C% change", compares claims with tables in the same document, and compares stated defaults with the code |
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
python eval/check_findings.py corpus            # the two examples in the booklet
python eval/defect_history.py FULL_CLONES...    # needs clones with their whole history
python -m pytest                # UDA's own tests
```

## Read next

- [docs/MODEL.md](docs/MODEL.md): what understanding debt means here, how it is scored, and what would prove the model wrong
- [docs/RESEARCH_REPORT.md](docs/RESEARCH_REPORT.md): results, failures, limitations, roadmap
- [docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md): the human study that has not been run
- [docs/audits/](docs/audits/): audits of five public projects and one upstream patch
- [docs/EXECUTIVE_SUMMARY_ZH.md](docs/EXECUTIVE_SUMMARY_ZH.md): 中文摘要

MIT licence. The audited projects are not redistributed; short code excerpts in the audits remain under their own licences.
