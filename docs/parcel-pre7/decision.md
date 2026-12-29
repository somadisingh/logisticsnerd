# Pre7 supervised extension review

**Keep the learned context reviewer as a research candidate. Close this run and move on to Phase 7 with frozen 109 and the previous supervised model preserved as controls.** The reviewer added two completions and avoided two other wrong answers over supervision. Both wins involve the same customer and delay calculation. Pre7 passed the [exploratory criterion](plan.md) on the targeted panels. There is too little evidence to promote it or to justify extending this training run.

## What the comparison measures

Frozen 109 has the existing coverage adapter. The previous supervised model adds the Phase 6 output selector. Pre7 retains both and adds one learned decision when the application needs to resolve whether a question continues an earlier report, starts a new one or is ambiguous. The planning, duration and verification updates failed their own admission checks. They contributed **nothing** to the application scores.

The [scope refinement](protocol.md) retained all existing conversations in which the previous supervised model reached the admitted task. Selection used recorded calls, regardless of success. Each model was scored on the same 47 complete conversations and 98 turns. A pass requires every turn to pass. A correct refusal of an unsupported request can pass. An incomplete response to an answerable request does not.

| Source | Frozen 109 | Previous supervised | Pre7 | Pre7 change vs either |
|---|---:|---:|---:|---:|
| [Recent](fresh.json) · 14 of 96 | 4 | 4 | 5 | +1 |
| [Prior](prior.json) · 17 of 72 | 5 | 5 | 5 | 0 |
| [Everyday](everyday.json) · 16 of 72 | 10 | 10 | 11 | +1 |
| **Complete chats** | **19/47 (40.4%)** | **19/47 (40.4%)** | **21/47 (44.7%)** | **+4.3 pp** |
| Incorrect chats | 11 | 14 | 11 | 0 vs 109, −3 vs supervised |
| Withheld chats | 17 | 14 | 15 | −2 vs 109, +1 vs supervised |
| Correct turns | 64/98 | 65/98 | 67/98 | +3 vs 109, +2 vs supervised |
| Correct openings | 40/47 | 41/47 | 41/47 | +1 vs 109, 0 vs supervised |
| Correct follow-ups | 24/51 | 24/51 | 26/51 | +2 |
| Wrong follow-ups | 8/51 | 8/51 | 5/51 | −3 |
| Withheld follow-ups | 19/51 | 19/51 | 20/51 | +1 |

The [older full panels](../parcel-phase6-recovery/results.md) favored supervised over 109 on completions, 51 vs 46 of 96, 33 vs 32 of 72 prior, 47 vs 45 of 72 everyday and 538 vs 526 of 670 historical. Those results still stand. On the narrower context subset the two controls completed exactly the same chats. The older supervised model gained one correct opening here but the subsequent conversation still failed. It also turned three withheld openings into errors. There is no full-panel Pre7 measurement. Comparing its 44.7% here with 53.1% on all 96 would mix different populations.

## What actually improved

On the supervised path, 24 of 48 reviews predicted independent and 24 predicted continuation. Pre7 predicted 12 independent, 35 continuation and one ambiguous. All 12 switches went away from independent. Seven changed the answer text. Four changed the turn grade and the whole conversation grade. No previously correct chat or turn was lost against either comparator.

| Case | Change from supervised | What happened |
|---|---|---|
| R6-073 | Withheld → pass | The customer name arrived on the second turn. Pre7 retained Pico Express and the 99-day window, then applied Sol Stores. It returned 3,752.55 hours late out of 38,267.67 transit hours, or 9.81%. |
| DS-23 | Wrong → pass | Adding Luna Freight preserved Sol Stores and last month. The earlier answer counted 2,292 deliveries across the carrier. Pre7 returned 235.45 hours late out of 11,167.82, or 2.11%. |
| P6-06 | Wrong → withheld | The earlier answer lost Rio de Janeiro and the 17-day window when asked for tied buyers with the most distinct senders. Pre7 asked what should change. The requested ranking remains unresolved. |
| DS-11 | Wrong → withheld | The earlier answer gave 123 late deliveries instead of five after losing Azul Market and last month. Pre7 declined to answer when it could not verify the filters. The conversation remains incomplete. |

The two wins exercise opposite orders of adding a filter. In one, the carrier is known and the customer arrives later. In the other, the customer is known and the carrier arrives later. This supports a specific improvement in retaining the existing report while narrowing it. Both are Sol Stores delay reports. Removing these two cases leaves **19/45 for all three**. P6-53, a related Verde Shop request, already passed. R6-049 still used the wrong dates for Atlas Supply. The evidence cannot distinguish a broad capability from a narrow improvement.

Of the other eight changed decisions, five turns stayed withheld, two retained correct handling of unsupported requests, and R6-001 stayed wrong. That last case illustrates a limitation of changing only the context decision. Supervised used dispatches but lost the dates. Pre7 kept the dates but used receipts. The existing refinement operation cannot switch the underlying operation. Recognizing a continuation does not establish which fields to replace.

### Why equal wrong counts against 109 can mislead

Pre7 removed three wrong answers relative to 109 through one correction and two abstentions. It inherited three different errors from the Phase 6 supervised selector on R6-041, P6-43 and P6-68. Frozen 109 withheld these openings. The supervised models returned an unsolicited ranking for a global maximum or a maximum required for every group. On R6-041 the numeric maximum happened to match, but the answer imposed a warehouse ranking. The locked scorer counts the scope error. **Pre7 introduced zero new wrong answers against supervised and three against 109.** The stricter deadline audit left the recent result at 4, 4 and 5.

### Where the remaining 26 failures occur

Six conversations already went wrong on the opening. Twenty opened correctly and failed later. Pre7 retained a complete conversation in 21 of 41 cases with a correct opening. There were 25 failed follow-up turns across the full sample, including later turns in conversations already lost.

| Remaining incorrect answer pattern | Cases |
|---|---|
| Ranking replaces a requested statistic or hides groups | R6-034, R6-041, P6-43, P6-68 |
| Wrong date window or duration interpretation | R6-049, P6-28 |
| Wrong operation, calculation or grouping | R6-001, R6-051, P6-45, P6-49 |
| Exclusive rather than inclusive lower bound | R6-039 |

Among the 20 withheld follow-up turns, five ended with missing-data or unknown-name coverage, five with unsupported rank or status, four with no clear evidence for an edit, three with unavailable output and one each with an unsupported measure, unclear scope or ambiguous relation. These are the last recorded decisions. Earlier mistakes can cause them. Only one ended directly at an ambiguous context decision, so adding more context training alone has a weak case.

## How much confidence to place in the gains

The predeclared review called for a positive recent result and corroboration on another panel. Recent and everyday each improved by one. Prior was flat on completion, with one fewer wrong answer. The [paired panel results](results.md) show only one contributing family on each improved panel.

Pooling after the run gives +4.26 percentage points against each control. A 20,000-draw bootstrap resampling whole families gives a descriptive 95% interval of 0 to +11.1 points. The two-sided family sign-flip p-value is 0.50. Only two of 37 panel-specific families contributed a nonzero difference. They share a use case, so the family count may overstate independent replication. With no observed losses, resampling these data cannot generate a negative change. The lower endpoint does not rule out future regressions.

Earlier results informed which tasks to train. The application conversations were already known, with no new blind panel or human validation. The earlier 670 and browser suites were outside the final scope. These results support a targeted regression finding. They cannot establish performance on unseen conversations or across the product.

## What training accomplished

Four independent projections used 6,016 training decisions, 1,114 grouped development examples, two rates, three shuffle seeds and eight passes per fit. The run recorded 6,096 optimizer updates and 96 saved checkpoints. The table compares each original task with its selected three-seed weight average. Development scoring checks every scored decision under correct earlier fields. The decoder column uses complete constrained generation on 24 of those same development inputs per task. These samples are diagnostic and were used for admission.

| Decision | Grouped development | Full decoder | Decision for the application |
|---|---:|---:|---|
| [Context](relation-fit.json) | 144 → 240 of 270 | 9 → 20 | Admitted. All six families improved. |
| [Planning](plan-fit.json) | 229 → 288 of 354 | 13 → 17 | Excluded. Too many unsupported requests attempted. |
| [Verification](verify-fit.json) | 98 → 170 of 196 | 12 → 19 | Excluded. Rejected valid plans. |
| [Duration](duration-fit.json) | 294 → 294 of 294 | 24 → 24 | Excluded. No measured headroom. |

**Context.** Of 90 examples per class, correct continuation decisions rose from 55 to 83, independent from 89 to 90 and ambiguous from zero to 67. Ambiguity accounted for 67 of 96 additional correct decisions. The application predicted ambiguity only once in 48 calls. These are predictions, not independently labeled classes. The large development gain and the small completion gain measure different things. The selected seeds scored 243, 242 and 237. All improved consistently, and the averaged model preserved all 90 independent examples in development. The application switches all went in one direction, so future testing should specifically challenge false carryover when users start new reports.

**Planning.** This has the largest remaining opportunity on supported requests. Of 295 supported development examples, exact plans rose from 206 to 268. Erroneous refusals fell from 66 to 19 and other wrong plans fell from 23 to eight. But on the 59 unsupported requests the model tried to compute a result 39 times, up from 36. The increase of 5.085 percentage points narrowly exceeded the five-point allowance. One fewer would have passed that check. The absolute error rate of 66.1% is the larger concern. Live errors remained five of seven. Across 59 development families, 33 improved, eight worsened and 18 tied. At the selected setting the three shuffles made 31, 41 and 42 unsupported attempts. Choosing the best-looking seed afterward would undermine the test. The strongest next question is whether matched supported and unsupported variants can reduce those attempts while preserving the supported gains.

**Verification.** The original verifier accepted every development proposal. Pre7 detected 89 of 98 faulty plans and correctly handled both versions of 72 of 98 paired questions, up from zero pairs. It also rejected 17 of 98 valid plans, leaving 82.7% accepted against a 95% minimum. All 17 false alarms claimed a filter problem. Thirteen came from 14 valid deadline plans, and four from 14 valid bound plans. It caught all 14 faulty deadline plans but also flagged 13 valid ones, so this family provides little evidence of useful discrimination. The decoder rejected three of 12 valid plans. There is clear learning in other families, including perfect separation for grouping and ledger examples. A future verifier experiment should isolate equivalent and genuinely different filter conditions and require high acceptance of valid plans.

**Duration.** Both models got all 294 development records and all 24 decoder cases right. P6-28 still misread a reporting window as a transit limit. A saturated isolated test cannot show whether different upstream inputs or another decision caused that application failure.

### Optimization and selection

All four selected rates were 0.001. Duration selected pass two and the others pass eight. The following are means across the three individual fits at 0.001. The admitted weights were averaged separately, so the table can differ from the selected model scores.

| Task | Mean exact count at passes 1 / 2 / 4 / 8 | Development negative log likelihood at the same passes | Guard errors at pass 8 |
|---|---|---|---:|
| Context | 211.3 / 222.0 / 227.0 / 240.7 | 1.184 / 1.060 / 1.302 / 0.855 | 0.3 |
| Planning | 247.0 / 248.0 / 235.0 / 279.3 | 0.347 / 0.269 / 0.314 / 0.320 | 38.0 |
| Verification | 144.3 / 163.3 / 160.7 / 166.7 | 0.513 / 0.379 / 0.361 / 0.296 | 18.0 |

Context training loss fell from 1.177 to 0.302, with a temporary rise in development loss at pass four despite higher accuracy. Planning showed the clearest trade-off. At pass eight the lower rate of 0.0003 had lower development loss (0.246 vs 0.320) and fewer unsupported attempts (18.7 vs 38.0 on average), but fewer exact decisions (237.0 vs 279.3). The protocol selected accuracy before checking safeguards. Verification loss fell substantially, but even the best of its three selected seeds rejected 15 valid proposals. A lower average loss cannot certify these specific behaviors. Only the admitted averaged context model ran on conversations, so there is no checkpoint-by-checkpoint correlation with conversation performance to estimate.

## Decision and reproducibility

Preserve Pre7 as a candidate for disputed follow-ups. Keep previous supervised as the working comparison for incremental research and frozen 109 as the long-term control. Proceed to Phase 7 without promoting Pre7. If this decision is revisited, the most informative replication would vary customer, metric and filter order and pair each true continuation with a similar-looking topic reset. Keep the evaluation separate from training and track new wrong answers alongside completion. No new examples or model runs were added for this analysis.

The [paired changes](changes.md), [sealed scores](results.json) and [post-run diagnostics](analysis.json) provide the underlying records. The application executed all 48 adapted reviews live, with a median of 526 ms. Of 815 structured calls, 730 unchanged calls used recorded outputs. SQL and middleware ran again. End-to-end latency cannot be compared using these timings.

The [diagnostic script](../../scripts/pre7_analysis.py) checks the run manifest, recorded calls, selected weight averages and development counts, then computes pooled comparisons and error breakdowns from local run files. In the provisioned repository environment, reproduce the checks with

```sh
.venv/bin/python scripts/pre7_score.py
.venv/bin/python -m unittest discover -s tests_python -p test_pre7.py
.local-planning/local-ai/gemma-qlora/venv/bin/python scripts/pre7_analysis.py | cmp - docs/parcel-pre7/analysis.json
```
