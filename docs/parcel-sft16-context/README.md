# Phase 5 • Conversation context and coverage

**Keep corrected Phase 3.3 in the app.** Every new seed beat frozen 3.3 on both evaluations. Every new seed also improved slightly on the previous Phase 5 adapter on fresh scenarios but lost ground on the historical 670. The preselected fresh comparison did not establish a statistically significant improvement. The new adapters still lost previously correct answers and introduced new errors.

## Paired results

The previous model used conversational coverage data and Adam bias correction. The new model jointly learned field coverage and whether a disputed message continues an approved report. Each row uses the same questions and scoring as the frozen reference. Gains, losses and newly incorrect cases below compare each checkpoint to 3.3. A newly incorrect case can overlap a loss or replace an earlier withheld answer.

| Model | Fresh /96 | Single /48 | Conversation /48 | Follow-up turns /63 | Incorrect | Withheld | Gains / losses | Newly incorrect |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Frozen corrected 3.3 | 50 | 32 | 18 | 29 | 15 | 30 | — | — |
| Previous 41 | 52 | 33 | 19 | 29 | 11 | 32 | 3 / 1 | 2 |
| Previous 73 | 53 | 32 | 21 | 31 | 11 | 31 | 5 / 2 | 2 |
| Previous 109 | 54 | 34 | 20 | 30 | 9 | 32 | 4 / 0 | 0 |
| Joint 41 | 54 | 34 | 20 | 30 | 9 | 32 | 4 / 0 | 0 |
| Joint 73 | 54 | 33 | 21 | 31 | 10 | 31 | 5 / 1 | 1 |
| Joint 109 | 55 | 34 | 21 | 31 | 10 | 30 | 5 / 0 | 1 |

The fresh means were 50/96 (52.08%) for 3.3, 53/96 (55.21%) for previous and 54.33/96 (56.60%) for joint. Joint gained 4.51 percentage points over 3.3 and 1.39 points over previous. All joint seeds passed 21/25 unsupported turns and 4/4 write controls, the same as 3.3. The three gains shared by every joint seed came from correctly choosing the highest-ranked group on CS-22, CS-23 and CT-48. All previous seeds already passed those three.

For preselected joint 41, the gain was 4/96 (+4.17 points) over frozen 3.3. The exact two-sided family sign-flip test gave **p = 0.25**. The 95% interval from 20,000 whole-family bootstrap draws was 0.00 to +9.38 points. These 24 families were deliberately authored. The interval describes family mix, excluding seed uncertainty. The other comparisons are descriptive and the three seeds share the same scenarios.

| Model | Historical /670 | Pass rate | Incorrect | Withheld | Gains / losses | Newly incorrect |
|---|---:|---:|---:|---:|---:|---:|
| Frozen corrected 3.3 | 499 | 74.48% | 61 | 107 | — | — |
| Previous 41 | 507 | 75.67% | 59 | 102 | 15 / 7 | 5 |
| Previous 73 | 524 | 78.21% | 59 | 85 | 31 / 6 | 8 |
| Previous 109 | 526 | 78.51% | 58 | 84 | 31 / 4 | 6 |
| Joint 41 | 506 | 75.52% | 60 | 101 | 17 / 10 | 6 |
| Joint 73 | 518 | 77.31% | 60 | 89 | 24 / 5 | 7 |
| Joint 109 | 521 | 77.76% | 66 | 80 | 32 / 10 | 12 |

The joint mean was 515/670 (76.87%), up 16 passes (+2.39 points) over 3.3 and down four (−0.60 points) from the previous 519/670. The same write control failed across the comparison. Joint 109 had the most fresh passes but also introduced 12 newly incorrect historical answers against 3.3.

## What changed between matched adapters

| Seed | Fresh gains / losses | Historical gains / losses | Historical losses from coverage | Historical losses from added on-time filter | Historical gains from reference review |
|---|---:|---:|---:|---:|---:|
| 41 | 2 / 0 | 5 / 6 | 4 | 2 | 2 |
| 73 | 1 / 0 | 1 / 7 | 5 | 2 | 0 |
| 109 | 1 / 0 | 4 / 9 | 4 | 5 | 1 |

The [first changed proposals](paired-changes.json) account for 22 lost passes across 18 distinct historical scenarios. Thirteen began with a different decision about whether the request could be answered. Nine began with an unrequested on-time filter. For example, meeting a user-specified transit limit does not necessarily mean the parcel met its promised date. All nine filter changes produced incorrect answers. Another three newly incorrect answers came from seed 109 accepting unlisted destinations.

The new reference review ran 17 times per fresh seed and 26, 27 and 27 times respectively on the 670. Its three historical gains were all from one warehouse clarification pattern (U-dialog-77 and U-dialog-78). It was the first changed decision in one additional fresh pass, CT-20 at seed 41. When the user changed the volume limit, seed 41 retained the sender and the 117-day window and returned 211. Seed 73 withheld. Seed 109 dropped both constraints and returned 2,044. Variation in scope remains consequential even with only one pass separating the new seeds.

**Next Phase 5 experiment.** Freeze the previous coverage checkpoint for each seed and separately train only the disputed-reference decision. Compare on new families that distinguish an edit from a new report on the same subject. Keep the current holdout for regression only. The current trial changed the data, number of updates and supervised tasks together. First differences identify where outcomes changed but cannot isolate which training change caused them.

## Verification and files

The [protocol](protocol.md) used the corrected tag `parcel-phase33-corrected-baseline` at `e5d101540e6304613294ff3ad0c62b94b4cab9e4`. All 50 application file hashes matched. The previous seed 41 historical trace was reverified. Seeds 73 and 109 ran the full 670. All ten evaluations in the [new queue](evaluation-lock.json) completed, and independent rescoring of the saved traces reproduced the reports. The [held-out set](holdout-lock.json) has 159 distinct turns, with all 117 numeric keys verified against PostgreSQL. The training review preserved the evaluation prompt and key digests.

The [training grid](grid.json) used 336 coverage inputs and 112 relation examples, with 56 matched histories. See the [follow-up sources](followups.md) and [relation labels](relations.md). All adapted decisions ran live. Only identical structured stock calls outside the adapted stages could reuse prior results. No prompts, serving rules or production weights changed.

[Fresh responses and comparisons](fresh.json) · [Previous 670-case results](regression.json) · [Joint 670-case results](joint-regression.json)
