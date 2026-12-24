# Study protocol (not yet run)

No participants have been recruited and no human data exist. Ethics approval is needed before starting.

## Part 1: do UDA's labels mean anything?

Twenty developers each work through one unfamiliar project in UDA. Seven days later they attempt unaided tasks on decisions UDA marked *demonstrated* and decisions it marked *not assessed*, matched for artifact risk. Graders do not see the labels.

**Fails if** the difference in success is below 10 percentage points. Part 2 should not start in that case.

## Part 2: does UDA beat reading?

| Arm | Activity, 45 minutes |
|--|--|
| A. Documentation | Read the project's documentation and source |
| B. AI explanation | Read and question an AI-generated explanation of the same decisions |
| C. UDA | Prediction, debugging and verification exercises |

- **Design.** Within-person. Each participant meets all three arms on three different projects, in a balanced Latin square of arms and projects, a week apart.
- **Sample.** 40 people. For a paired effect of 0.5, two comparisons (C–A and C–B) at α = 0.025 each and 80% power need about (2.24 + 0.84)² / 0.5² ≈ 38, plus a small correction. Recruit 48 to allow for dropout.
- **Fixed in advance.** The decisions covered are the same in every arm, and are chosen by maintainers rather than by UDA.

| Outcome | Task | When |
|--|--|--|
| Prediction (primary) | Results of changes not used in training | 7 days |
| Debugging | Locate an injected fault, 15-minute limit | 7 days |
| Modification | Add a small feature, checked by hidden tests | 7 days |
| Transfer | Same concepts in a project nobody has seen | 7 days |
| Immediate prediction | As primary | Same day |
| Illusion | Self-rated understanding minus actual score | Both |
| Time | Active minutes | Throughout |

**Analysis.** Mixed-effects logistic model with arm, project and order as fixed effects, and person and item as random effects. Report effects with 95% intervals, including null results.

**Threats.** Arm C practises the format of the primary task. The debugging, modification and transfer tasks do not share that format, so C must also do at least as well there before any claim of better understanding. Tests must be written by someone who has not seen UDA's exercises.

**UDA fails if** C does not beat B on delayed prediction, or beats it only on tasks that look like its own exercises.
