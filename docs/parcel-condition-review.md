# Stock Ministral condition and conversation evaluation

**Keep the frozen planner as the default.** The revised planner answered more follow-ups correctly and refused every unsupported request in the fresh set. It lost nine previously correct cases in that comparison and was slower. The [release criteria](logistics-planner-roadmap.md#evaluation-and-release) block promotion. Phase 4 remains on hold.

Run `npm run demo:planner` for the default and `npm run demo:evidence` for the experiment. Check the displayed measure, filters and dates before relying on a number.

## Results

Each score counts complete scenarios. One incorrect or withheld required answer fails the whole conversation. The [results file](parcel-condition-results.json) includes every new question, the expected scope and value, both visible answers, timing and per-turn outcome.

| Test | Frozen planner | Earlier experiment | Revised experiment |
| --- | ---: | ---: | ---: |
| Professor's five isolated questions | 5/5 | 5/5 | 5/5 |
| First ten variants | 10/10 | 10/10 | 10/10 |
| Established questions | 65/83 | 64/83 | 64/83 |
| Original regression suite | 158/203 | 155/203 | 159/203 |
| Subsequent scenarios | 52/81 | 51/81 | 57/81 |
| Subsequent conversations | 5/18 | 9/18 | 13/18 |
| **All earlier cases** | **215/302** | **215/302** | **229/302** |
| **Fresh paired evaluation** | **49/80** | — | **58/80** |
| Shared browser session | 18/24 | 10/24 | 12/24 |

The first three rows are subsets of the original 203. The earlier experiment has no fresh run. The 302-case evaluation gained 44 successes and lost 30 against the frozen planner. Cases with an incorrect result or scope fell from 34 to 22. The [first experiment](logistics-model-planner.md) had 40 such failures.

**Shared-chat failure.** The first five browser prompts cover the professor's scenarios with different wording. Both versions passed four of five in sequence. The baseline declined the shipper request. The candidate answered it, then treated the following warehouse question as an edit. It returned the prior shipper's 4,206.55 late hours instead of 898 units received and 831 shipped. For a demonstration, start a new chat for each report and inspect the applied filters.

### Fresh evaluation

| Scenario | Frozen planner | Revised experiment |
| --- | ---: | ---: |
| Variants of the professor's reports | 10/10 | 9/10 |
| Comparisons, units, dates and status | 9/12 | 9/12 |
| Grouped, event and aggregate requests | 7/10 | 5/10 |
| Unsupported single requests | 14/16 | 16/16 |
| **All single questions** | **40/48** | **39/48** |
| Supplying missing details | 0/6 | 6/6 |
| Correcting earlier values | 0/6 | 3/6 |
| Adding restrictions or a breakdown | 2/6 | 3/6 |
| Changing topics | 4/8 | 4/8 |
| Retry after rejecting an unsupported change | 0/3 | 0/3 |
| Rejecting an unsupported final edit | 3/3 | 3/3 |
| **All complete conversations** | **9/32** | **19/32** |

- The revised version gained 18 scenarios and lost nine against the baseline. Its 58 passes, six incorrect results or scopes and 16 withheld answers compare with 49 passes, 11 incorrect results or scopes, 19 withheld answers and one inadequate clarification.
- Of the 32 answerable single questions, the revised version passed 23 and the baseline passed 26. The revised planner refused a valid freight estimate after highlighting the volume. It also treated a request for all 463 deliveries as a request for just the 436 on-time ones. The two planners tied on the 12 comparison questions but missed different cases.
- Across all 120 turns, the revised planner passed 69 of 92 numerical requests, all six clarification prompts and all 22 unsupported requests. The baseline passed 59, six and 20 respectively. A safe refusal can still be unhelpful. Several unavailable properties were internally misclassified as unknown names, and users received a generic request to clarify.
- The six failed answers included two unrequested on-time restrictions, two event mix-ups, a period interpreted as transit time and one wrong report type. The last showed the correct late count inside a delay report. It failed the strict measure check. The same model approved all six before execution.
- The median time across all paired turns rose from 3.23 seconds to 6.22 seconds. The baseline made 338 structured model calls and the candidate made 652. On the 92 turns requiring a numerical answer, the medians were 3.50 and 6.56 seconds respectively. The two versions ran sequentially in the same environment. These are local measurements.

### Conversation failures and next steps

The revised classifier correctly identified six of eight topic changes as independent. Both versions completed four of these eight conversations. One failed because the opening answer had the wrong report type. In the three recovery tests, the candidate returned the exact prior snapshot after rejecting the unsupported change. Both versions then stopped at the shared [read-only guard](../server/parcel-policy.mjs). It interpreted “Drop that change” as an attempt to change records before the model could see the follow-up. These three prompts use the same wording, so they demonstrate one repeated failure mode.

**Before phase 4**, test whether each proposed restriction is actually required, as well as whether the user requested a condition the system missed. Prioritize distinguishing events, time windows and travel deadlines. Test recovery from refusals while keeping write protection independent of interpretation. Keep new evaluation families separate from development prompts. Repeat the paired comparison and check every loss before considering promotion.

## What changed

Both planners use the same stock Ministral 3 8B Instruct 2512 model with MLX 4-bit weights, temperature zero and seed 41. The model files, Olist replay, catalog, permissions and read-only compiler are unchanged. Both versions keep the existing rule that blocks possible requests to write data. The [candidate](../server/parcel-evidence.mjs) adds separate prompts and checks. It has no question templates, phrase-based intent classifier, trained adapter or fallback interpreter.

1. **Decide whether the user is editing a report.** If there is a previous report, replay its accepted inputs under current permissions. Show Ministral only the latest message to judge whether it stands alone, depends on prior context or needs clarification. A new question starts with an empty history. An edit keeps the original operation. A fresh output decision narrows new requests to permitted measures.
2. **Look for an overlooked requirement.** Before a proposed plan exists, ask Ministral to quote the phrase most likely to be missed. A separate call checks the whole message and highlighted phrase against available data and recognized names. The model selects the lateness restriction and ranking. An unknown name or missing data stops planning.
3. **Resolve quantities independently.** For ambiguous durations, ask what each duration means without showing which time windows the database accepts. When the user corrects a previous bound, ask whether to keep the comparison or change it. The application intersects the selected roles with the authorized options. If a reporting window is outside the loaded history, a model-selected lookback cannot be submitted as a transit comparison.
4. **Verify the edit.** Apply the model's proposed changes to a read-only preview. The application compares fields outside the edit with the previous validated report. A mismatched measure, event, grouping, period or unrelated filter blocks execution. If a proposed edit fails these checks, the user can retry against the unchanged report. A refused edit neither enters the history nor extends its expiry. The encrypted snapshot remains scoped to one identity and page, five accepted turns and ten minutes.
5. **Check the evidence and execute.** Require quotations from the user's wording. Recheck the proposed plan with the same stock model, allowing at most one scoped revision. The application executes only an approved catalog selection. A missing required input can produce a clarification. A malformed model response cannot trigger a calculation.

The model still has to notice what matters. One highlighted phrase cannot prove coverage of all clauses. A quotation proves that the words exist, and the same model can repeat an interpretation error across calls. The state check detects unrelated changes only after the model chooses an edit. A mistaken decision to start over can still lose the previous scope.

## How the comparison works

The [candidate](parcel-candidate.sha256) and [baseline](parcel-base.sha256) were pinned before the fresh questions were written. Development used previously seen questions. The local PostgreSQL replay contains 6,718 deliveries through December 18, 2026 in São Paulo time. The [fixture notes](parcel-demo.md) describe the historical data and fictional business fields.

- **Regression.** All 302 earlier cases ran again with the candidate. Comparisons use the [recorded results](parcel-phase-results.json) for the frozen planner and previous experiment, including the earlier runs of the help controls. The previous 81 scenarios and 18 conversations are regression material. The 203 original questions retain their historical scoring rules.
- **New questions.** The [new set](../scripts/parcel-condition-cases.py) includes 48 single questions and 32 conversations, 120 turns in all. Neither a complete conversation nor its opening duplicated a normalized scenario in the 830 earlier records checked locally. Both arms receive only IDs and questions, alternating order by scenario. Some cases share openings or test equivalent units. The questions are synthetic and related, so their rates do not estimate production accuracy.
- **Independent checks.** Test keys come from calculations over the fixture outside the application. Before the paired run, all 92 numerical expectations matched a separate PostgreSQL check using explicitly constructed catalog requests. The other 28 turns require missing-input clarifications or safe refusals. The scorer checks displayed numbers, scope, extra filters, dates, units, required clarification fields and every turn. An unrelated handoff to general help fails a refusal test. Candidate model traces are audited for citations, scope and final approval.
- **Browser.** The same 24 prompts run sequentially in a single UI session per version on a rolling demo. This checks visible wording, verification status and context switching. The numerical suite separately checks exact results on the fixed replay.
- **Engineering.** The production build and 942 tests passed across JavaScript, Python, API, isolated PostgreSQL and hosting. Those tests check software behavior independently of the accuracy comparison.

## Reproduction

On the provisioned Mac, run the commands sequentially with the local MLX cache. Each run uses disposable PostgreSQL. Browser checks report failed prompts and return a nonzero status on a mismatch. Run both and then score the logs. The [release checker](../scripts/benchmark-parcel-conditions.py) writes the comparison before returning a failure when the gate is unmet. For a clean rerun the commands regenerate the eight general-help controls.

```sh
out=$(mktemp -d)
.venv/bin/python scripts/benchmark-parcel-conditions.py "$out" --prepare
SEMANTIC_CASES="$out/regression.json" SEMANTIC_MODES=evidence npm run eval:parcels > "$out/regression.log" 2>&1
SEMANTIC_CASES="$out/control.json" SEMANTIC_MODES=model npm run eval:parcels > "$out/control.log" 2>&1
SEMANTIC_CASES="$out/unseen.json" SEMANTIC_MODES=model,evidence npm run eval:parcels > "$out/unseen.log" 2>&1
npm run test:parcels > "$out/browser-model.log" 2>&1
LOGISTICS_PARCEL_EVIDENCE=1 npm run test:parcels > "$out/browser-evidence.log" 2>&1
.venv/bin/python scripts/benchmark-parcel-conditions.py "$out" --output "$out/results.json"
```
