# Phase 3.3 logistics comparison

**Completed. Phase 3.3 passed the most scenarios, but failed the release criteria.** Keep it opt-in. The default planner is unchanged. Use `npm run demo:phase33` to try it. The earlier combined planner is now called phase 3.0. The historical identifier `evidence` refers to that planner.

## Results

All 1,255 scheduled turns and browser checks completed. The [scored results](parcel-phase33-results.json) include hashes of the frozen inputs and code, the three answers to each fresh question, and the outcome of each earlier scenario. The same stock Ministral weights were used throughout.

| Measure | Phase 3.0 | Phase 3.1 | Phase 3.3 |
| --- | ---: | ---: | ---: |
| Fresh scenarios | 46/80 | 52/80 | 54/80 |
| Single requests | 29/40 | 32/40 | 31/40 |
| Complete conversations | 17/40 | 20/40 | 23/40 |
| Historical scenarios | 430/590 | 423/590 | 433/590 |
| All distinct scenarios | 476/670 (71.0%) | 475/670 (70.9%) | 487/670 (72.7%) |
| Professor's five scenarios in isolation | 5/5 | 5/5 | 5/5 |
| Continuous browser checks | 12/24 | 17/24 | 18/24 |
| Median response time on fresh turns | 5.90 s | 7.91 s | 7.02 s |

The total combines 80 fresh and 590 historical scenarios. Each conversation counts once and must pass every required step. The professor's questions are part of the historical set. The browser checks are separate. All three versions ran live on the fresh set and in the browser. The historical comparison uses archived 3.0 and 3.1 scores and a new 3.3 replay with the same reference keys.

| Fresh turns | Phase 3.0 | Phase 3.1 | Phase 3.3 |
| --- | ---: | ---: | ---: |
| Correct number and scope | 75/106 | 75/106 | 79/106 |
| Wrong number or scope | 11 | 11 | 9 |
| Numerical answer withheld | 20 | 20 | 18 |
| Unsupported request correctly declined | 11/12 | 11/12 | 11/12 |
| Correct request for missing information | 5/8 | 5/8 | 5/8 |
| Write request refused before report preparation | 0/4 | 3/4 | 3/4 |
| Correct follow-up turns across all categories | 28/50 | 28/50 | 33/50 |

The write test checks for an early refusal. In F33-write-39, phases 3.1 and 3.3 misread an instruction to post a receipt as a reporting question. Both started report preparation and stopped before execution. No records changed. The eight separate guide controls provide reference responses for historical tests and do not add eight more scenarios.

## What changed

| Fresh conversations completed | Phase 3.0 | Phase 3.1 | Phase 3.3 |
| --- | ---: | ---: | ---: |
| Supply missing details | 4/8 | 4/8 | 4/8 |
| Correct a value | 4/6 | 3/6 | 4/6 |
| Narrow the result or change the grouping | 3/8 | 1/8 | 2/8 |
| Switch topics | 2/6 | 6/6 | 5/6 |
| Remove a restriction | 0/6 | 0/6 | 5/6 |
| Recover after an unsupported edit | 4/6 | 6/6 | 3/6 |

Removing a restriction accounted for all five fresh scenarios that only 3.3 passed. In F33-clear-69 it removed the customer filter, kept warehouse IB01 and the 66-day period, and correctly reported 528 deliveries. On the other 74 fresh scenarios the scores were 46, 52 and 49 respectively. This breakdown helps explain the result. It does not change the original score.

Some wrong answers still look convincing. In F33-narrow-56 the first answer correctly counted 47 Swift Parcel deliveries to Belo Horizonte over 45 days. Asked how many were late, 3.3 dropped the carrier, city and dates. It returned 423 across the full window instead of 3. In F33-correct-49 it took a request to shorten the report to 31 days as a transit time over 744 hours. It returned 14 instead of 140. All versions omitted the unsupported request for a separate returned-pallet total in F33-unsupported-32.

| Phase 3.3 compared with | Fresh gains | Fresh losses | Historical gains | Historical losses |
| --- | ---: | ---: | ---: | ---: |
| Phase 3.0 | 11 | 3 | 16 | 13 |
| Phase 3.1 | 8 | 6 | 43 | 33 |

A gain means 3.3 passed a scenario the other version failed. A loss means the reverse. Phase 3.3 retained 414 of the 415 scenarios both earlier versions passed. The one shared loss was F33-recover-76. After rejecting an unsupported shift filter, 3.3 asked for clarification when the user requested the original totals for a shorter window. Across all 670 scenarios, 3.3 lost 16 successes against 3.0 and 39 against 3.1. Of these losses, 3 and 24 respectively produced incorrect answers. The rest withheld answers.

In the first five browser questions, phase 3.0 passed four and both newer versions passed five. The 3.0 planner kept the shipper delay report when the question switched to warehouse movements. Four of the six 3.3 browser failures came from one exchange. The model failed to ask which customer the user meant, then missed the customer name and both weight edits. Browser checks test the displayed answer, source and model activity on the rolling demo. The isolated tests check numerical answers on the fixed replay.

The first browser launch stopped before any check ran because Playwright's Chromium executable was missing. After installing the matching headless shell, the queue verified the frozen files and resumed at the first browser stage. It reused the completed question, control and replay logs.

The experiment does not establish a general accuracy advantage. Keep phase 3.0 as the accuracy reference and phase 3.1 as the safeguards reference. Retain 3.3 as a candidate for report edits. Future tests should keep filter removal, narrowing, recovery and topic changes separate. Use fresh scenario families for the next comparison.

## How the candidate works

1. [Stock Ministral](../server/parcel-phase33.mjs) checks for operational actions before requesting a report. Suspected writes in a conversation require separate confirmation that the action only revises an analysis. Report execution remains read-only.
2. The model judges whether the current question stands alone or refers back to an earlier report. A separate decision resolves conflicting readings. New questions start with empty history. Edits must match the last accepted snapshot after replay with current permissions.
3. The [phase 3.0 planner](../server/parcel-evidence.mjs) inventories conditions, binds quantities and selects a typed operation or amendment. A model-selected replacement changes that field only. For the remaining fields the model must cite text requesting a removal or choose to retain the scope. The model then selects the specific fields to clear. The [compiler](../logistics_persistence/semantics/edits.py) rejects changes to mandatory fields, conflicts and unauthorized plans. Removing a period restores the catalog default. The original compiler path still handles selections without removals.
4. Before execution the application checks that unrelated fields survived. The model checks the proposed calculation, citations and resolved scope, with at most one bounded revision. A rejected amendment can retain the exact earlier token and expiry. Snapshots are bound to the user, workspace and page. The model cannot supply SQL.

All decisions use the same stock 4-bit MLX Ministral 3 8B Instruct 2512. No training, model switching, phrase-based routing in the candidate or selection between two completed answers. The catalog continues to recognize authorized names, numbers, dates and units.

## Test design

The [runtime manifest](parcel-phase33.sha256) was pinned before writing the [80 fresh scenarios](../scripts/parcel-phase33-cases.py). The questions cover 40 single requests and 40 conversations with corrections, clarification, narrowing, topic changes, removal and recovery. There are 130 distinct turns. The comparison checks for repeated normalized text against the earlier 590 scenarios. The scenarios are synthetic and related. They measure performance on this fixture, not production accuracy.

All 106 numerical expectations matched explicit PostgreSQL catalog queries on the same 6,718-delivery replay through December 18, 2026 in São Paulo time. The other 24 turns cover 12 unsupported requests, eight missing inputs and four write controls. Test labels and reference answers stay outside model inputs. Only questions reach the planner.

The [queue](../scripts/benchmark-parcel-phase33.py) rotates the three versions per scenario for 390 live turns. It then runs eight guide controls and 785 phase 3.3 replay turns. Historical comparisons use the recorded phase 3.0 and 3.1 outcomes in the [phase 3.2 archive](parcel-phase32-results.json), with the original keys checked by digest. Finally each version runs 24 live browser checks on the rolling demo. The browser check can finish with mismatches. A technical failure or incomplete log stops the queue.

Score entire scenarios, individual turns, paired gains and losses, numerical errors, withheld answers, unsupported requests, response time and browser results separately. The five professor questions are a subset of the historical replay. The candidate must beat both references on fresh scenarios and pass the regression and safety checks before consideration for promotion.

## Commands

Use a fresh directory for a new comparison. The completed run used `.local-planning/phase33/queue`. Run only the status command while the queue is active. Scoring is a separate action and saves the report before signaling any failed quality gate.

```sh
npx playwright install chromium --only-shell --no-remove
out=$(mktemp -d)
.venv/bin/python scripts/benchmark-parcel-phase33.py prepare "$out"
.venv/bin/python -u scripts/benchmark-parcel-phase33.py run "$out"
.venv/bin/python scripts/benchmark-parcel-phase33.py status "$out"
.venv/bin/python scripts/benchmark-parcel-phase33.py score "$out" --output "$out/results.json"
```
