# The understanding-debt model

## Definition

A person has understanding debt on a decision when three things hold:

1. the decision is **consequential**: a wrong belief about it could cause a wrong result;
2. the artifact gives **little protection**: tests would not notice it changing, or nothing says why it was made;
3. the person has **not demonstrated** that they can predict, check, trace, debug or source it.

The first two are properties of the artifact and can be measured without the person. The third needs evidence from the person. UDA keeps them apart throughout.

| Quantity | Comes from | Says |
|--|--|--|
| Artifact risk | Code, documents, executed changes | How consequential and how unprotected a decision is |
| Understanding evidence | Recorded attempts | What the person has shown so far |
| Debt priority | Artifact risk × evidence gap | What to look at first |

With no recorded attempts, priority equals artifact risk and every view is labelled *provisional*. Code written by an AI gets no penalty.

## Five dimensions and what counts as evidence

| Dimension | Observable evidence | Exercise | Checked by |
|--|--|--|--|
| Architectural | Says which entry points depend on the decision | Trace the reach | Calls found in the source plus calls seen during tests |
| Causal | Predicts what changes, before seeing it | Predict the effect; remove a check | Traced results on both versions |
| Verification | Writes a test that tells right from wrong | Write the missing test; tell two versions apart | Running the test on both versions |
| Operational | Finds or repairs a fault from its symptoms | Blind debugging | Location, or the full test suite on the repaired copy |
| Epistemic | Separates a stated reason from an unexplained choice | Find the reason; explain | Index of comments, docstrings and documents |

Reading an explanation counts for nothing. Writing one counts for little (at most 0.15 of 1), and can never reach *demonstrated* alone. Any wording is accepted: only the named dependent function is checked.

## Measuring protection

For each decision UDA makes one or two edits in a copy and compares outcomes and traced values with an unchanged run.

| Status | Meaning | Gap |
|--|--|--|
| Silent | Traced results changed, every test passed | 1.0 |
| Not reached | No test runs the decision | 0.9 |
| No effect | Tests run it, but nothing changed. Either no test covers a differing case, or none exists | 0.8 |
| Unknown | Not measured | 0.6 |
| Detected | A passing test now fails | 0.15 |

The least protected edit sets the status. Values that differ between two unchanged runs, such as clock readings, are ignored.

## Artifact risk

    impact   = 0.65 × consequence + 0.35 × reach
    exposure = 0.55 × verification gap + 0.30 × rationale gap + 0.15 × obscurity
    risk     = impact × exposure          high ≥ 0.45, moderate ≥ 0.25

*Consequence* is a prior for the kind of decision (`uda explain-model` lists all of them). *Reach* is the square root of the number of public entry points that can reach it, relative to the most reached decision. *Obscurity* is branching, held to a small weight because complexity is not debt.

These weights are judgements, not measurements. UDA therefore varies each by a factor between ½ and 2 and reports the 5th to 95th percentile of the rank. Scores are ordinal and comparable only within one audit.

## Understanding evidence

    weight = strength × (1 − chance of guessing) × hint factor × fraction right

- Hint factors are 1, 0.75, 0.4, and 0 once the answer has been shown. Seeing an answer stops counting after a day.
- Correct after at least a day, or on new code with the same concept: × 1.25.
- Repeating an exercise adds nothing unless a day has passed.
- A wrong answer caps the dimension at 0.25. A wrong answer at 70% confidence or more is flagged as a misconception and comes back sooner.
- "Not sure" is recorded as uncertain, not wrong. "Skip" leaves no mark on the state.
- Evidence halves every 90 days, and halves again when the enclosing code changes (comments do not count).
- Re-tests fall due after 1, 7, 30 and 90 days.
- Success on the same concept elsewhere lowers a gap by at most 0.2 and is shown as borrowed.

A dimension is *demonstrated* at 0.45. In practice that is one unaided correct answer to a hard-to-guess question. It is a bookkeeping threshold, not a validated standard.

## Choosing the next action

    value = priority × expected gain in coverage × modifiers

Modifiers favour exercises checked by running code, concepts that recur, decisions that others depend on, overdue re-tests and past misconceptions. Repeating a type in one session halves its value. The plan comes from a beam search over sets that fit the time, with at most one exercise per decision. The expected success rate (0.6) and the minutes per exercise are assumptions.

## What would prove this wrong

| Claim | Fails if |
|--|--|
| "Silent" and "no effect" mark real gaps | Most sampled cases turn out to be equivalent changes (24 of 26 were real gaps here) |
| Priority finds decisions experts care about | Experts' choices are ranked no better than chance (weak on the held-out projects; see the report) |
| Risk points at code that will need fixing | It does no better than function length. **This failed**: 0.58 against 0.69, and 0.49 among functions of similar length |
| Evidence reflects ability | People marked *demonstrated* do no better on new, delayed tasks than people marked *not assessed* |
| Prediction beats reading | Arm C does no better than arms A and B in the study protocol |
| Evidence should halve when code changes | Performance does not drop after a change, or drops to zero |

The last three are untested. Risk is meant to express consequence rather than the likelihood of a bug, but nothing yet shows that its order is useful. Use the list of gaps, not its order.
