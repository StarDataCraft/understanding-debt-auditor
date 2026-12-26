# Understanding Debt Auditor (UDA)

[中文](README.zh.md) | [Deutsch](README.de.md) | **English** | [Read this as a web page](https://stardatacraft.github.io/understanding-debt-auditor/docs/) | [Try it yourself](https://stardatacraft.github.io/understanding-debt-auditor/docs/play/)

## The code works. Does anyone still understand it?

- **Why.** AI writes code faster than people can read it. It works, so it gets used, and nobody can say for sure why it works or where it would break.
- **What.** Understanding Debt Auditor (UDA) is a free tool that finds the decisions in a program that no test protects, and asks you about them.
- **Result.** In four well-known open-source projects, UDA changed 139 decisions one at a time. For 64 of them, the projects’ own tests noticed nothing.
- **Limits.** UDA shows where the gaps are, but can’t tell which one matters most. Whether it helps people understand their code has not been tested.

## Found in a real, new project

![Two versions of evenhand compare the same two commands. The original reports +19.2%, the version with one character changed reports +218.9%. Both pass all 48 tests.](docs/img/field-test.png)

UDA was run on evenhand, a new tool that measures which of two commands is faster. Its tests check the statistics carefully. The number that people read is not tested at all. UDA also got something wrong: at first it said that no test used one of the files, which was false for all 29 decisions it listed there. [What it found, and what it got wrong](docs/FIELD_TEST.md)

## Why this project exists

Suppose an AI agent writes a feature for you. It runs, the tests are green, and you accept it. Three months later a result looks wrong. You open the code and find that you can’t explain it, although it is yours.

Working this way leaves a gap between what you own and what you could explain, check or repair. We call it **understanding debt**. Like money owed, it costs nothing at first and falls due at a bad moment.

The worry is not only theoretical. In [a randomised trial by Anthropic](https://arxiv.org/abs/2601.20245), developers learned a new programming library. Those who had AI help scored 50% on a quiz afterwards, and those without it scored 67%. How they used the AI mattered: people who kept asking it questions held on to more.

Reading every line is no answer, because there is too much of it. So the question behind this project is: **which few places does a person really have to understand?**

## The idea: change something and see who notices

Programs come with tests, small checks that run automatically. If you break something and a test fails, the test is protecting you. If you break something and every test still passes, only a person who understands that place can catch the mistake. Those are the places to look for.

Here is a real example from itsdangerous, a Python library that signs tokens, such as the ones in password-reset links. `age` is how many seconds ago a token was signed. UDA added a single character:

```diff
- if age < 0:
+ if age <= 0:
```

**The library has 297 tests. How many do you think failed?**

<details>
<summary>Show the answer</summary>

None. All 297 still passed. Yet a token with a time limit would now be refused if it is checked within the second it was signed. If an AI had written the line this way, the tests would not have told you. The real library is correct. The change was made in a copy.

</details>

## What was done

1. **Write down what matters.** For five open-source projects, the 10 to 12 most important decisions in each were listed before the tool existed. That way the tool could be checked against something it had not influenced.
2. **Build the tool.** UDA reads a project, picks out decisions such as limits, defaults and checks, changes them one at a time in a copy, and runs the tests after each change.
3. **Run it on real projects.** It was run on all five. The counts below use the four whose own tests could be run.
4. **Check the tool’s claims.** For 26 places that UDA reported as unprotected, each claim was examined. For 24, a new test was written that passes on the original and fails on the change.
5. **Put it where decisions are made.** UDA can now ask its question on GitHub, under a proposed change, before anyone accepts it.

## What came out

### 1. Tests miss a lot, even in good projects

Of 139 changed decisions, 64 went unnoticed. Each mark is one decision.

![Tests missed a change to 64 of 139 decisions across four projects: rank_bm25 27 of 28, tenacity 16 of 40, itsdangerous 11 of 31, cachetools 10 of 40.](docs/img/result.png)

### 2. The gaps are real

Of the 26 that were examined, 24 were proved by a test. The other two changes make no difference to the result.

### 3. UDA finds the important decisions, but ranks them poorly

It found 75% to 100% of the decisions listed beforehand. In the two projects held back for testing, its first top ten held only 17% and 25% of them. Random order gives 10% to 12%.

### 4. Its risk score does not show where bugs will appear

In ten old snapshots of five projects, functions were ranked by UDA’s risk score and compared with later bug fixes. On a scale where 0.5 is guessing and 1 is perfect, UDA reached 0.58. Simply picking the longest functions reached 0.69. Among functions of similar length, UDA did no better than guessing. The score used here came from reading the code, without running tests.

### 5. Nobody knows yet whether it helps people

No one has taken part in a study. A plan for one is written.

## Conclusion

**Passing tests do not show that anyone understands the code.** They show only that nothing they check has broken.

UDA can already show you, with evidence, where your tests would stay silent. Use it as a list of places to look at before you accept AI-written code, but ignore the order of that list.

Don’t use it to grade people or to predict bugs. It can’t do either. The same AI model also wrote the tool, the lists and the checks, so an independent review is still needed.

<!-- The text above comes from site/content.py. Edit it there and run: python site/build.py -->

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
python eval/field_test/check.py EVENHAND PYTHON # the field test in docs/FIELD_TEST.md
python eval/defect_history_recheck.py FULL_CLONES...
python -m pytest                # UDA's own tests
```

## Read next

- [docs/MODEL.md](docs/MODEL.md): what understanding debt means here, how it is scored, and what would prove the model wrong
- [docs/RESEARCH_REPORT.md](docs/RESEARCH_REPORT.md): results, failures, limitations, roadmap
- [docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md): the human study that has not been run
- [docs/audits/](docs/audits/): audits of five public projects and one upstream patch
- [docs/EXECUTIVE_SUMMARY_ZH.md](docs/EXECUTIVE_SUMMARY_ZH.md): 中文摘要

MIT licence. The audited projects are not redistributed; short code excerpts in the audits remain under their own licences.
