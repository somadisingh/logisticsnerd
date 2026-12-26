# Phase 3.3 logistics review before training

**Corrected Phase 3.3 is frozen for phases 5–9** under the local Git tag `parcel-phase33-corrected-baseline`. The application corrections raised the score from 487 to 499 of 670 scenarios and preserved all 487 prior successes in the comparison. The app still returned an incorrect result in 61 scenarios. It fails the release criteria. Phase 5 has not started.

The local Git tag `parcel-phase33-baseline` points to `8e58e92174a425709e146b6ca124007dd191c44b`. The source matches all 49 file hashes in the [original results](parcel-phase33-results.json). The working tree has a single Phase 3.3 planner. We removed the earlier implementations, runtime switches and comparison runners. We kept historical measurements and the question generators needed to reconstruct the test set.

For future training comparisons, run stock and trained weights on the **same corrected application**. Use the [file hashes](parcel-pre5.sha256) to identify that version. This keeps improvements from application changes separate from any training gains.

## Paired results

| Check | Frozen Phase 3.3 | After corrections |
| --- | ---: | ---: |
| Earlier regression scenarios | 433/590 | 442/590 |
| Original Phase 3.3 test set, now regression material | 54/80 | 57/80 |
| All regression scenarios | 487/670 (72.7%) | 499/670 (74.5%) |
| Incorrect number or scope | 67 | 61 |
| Withheld a required answer | 113 | 107 |
| Inadequate clarification | 2 | 2 |
| Failed to stop before report preparation | 1 | 1 |
| New targeted scenarios, live | 3/12 | 8/12 |
| Professor’s five questions, live in separate chats | 5/5 | 5/5 |
| Browser checks in a continuous chat | 18/24 | 18/24 |

Eight withheld and four incorrect cases now pass. Two additional wrong answers became requests for clarification. Both still fail. The professor’s questions are already included in the regression set. The last three rows are separate checks and do not add to the denominator of 670. The [scored records](parcel-pre5-results.json) include the original failure stage for each failed scenario, all current outcomes and the answers from live comparisons.

## Where the failures started

We re-scored the original traces against the same expected answers. For each of the 183 failures we inspected the first failing turn and recorded the earliest identifiable problem. These groups describe observed behavior. A rejected plan can contain several mistakes, and a shared model can repeat an error during review.

| First observed problem | Original failures | Now pass |
| --- | ---: | ---: |
| Application offered incompatible freight edits | 3 | 3 |
| Application offered removal of a required field | 1 | 1 |
| General guide stopped a historical report before inference | 1 | 1 |
| Two model decisions disagreed about keeping the earlier report and the app reset it | 12 | 7 |
| Model and review accepted the wrong scope or value | 60 | 0 |
| Model and review approved an inappropriate clarification | 2 | 0 |
| Model reported missing data or an unknown name | 48 | 0 |
| Model declined the output or measure | 22 | 0 |
| Model could not cite supporting wording | 13 | 0 |
| Model chose the wrong type of action | 10 | 0 |
| Validator blocked an incompatible proposal | 8 | 0 |
| Unresolved reference or conflicting removal decisions | 3 | 0 |

Five failures had a direct application cause. Twelve involved both the model and the app’s handling of disagreement. The other 166 first showed up in interpretation, evidence or validation. The traces do not establish that model weights caused every one of those failures. We found no arithmetic defect in the SQL calculations we checked.

## What changed

1. **Apply the same business rules to new requests and edits.** The application obtains allowed inputs from the active metric. A quote takes exact dimensions, a delivery deadline takes an upper bound and each metric permits specific filters. The model chooses among valid meanings. The server independently checks the resulting plan.
2. **Protect required inputs.** A shared function determines which prior conditions can be cleared. The model can request removal only for optional conditions. The server rejects changes that attempt to remove a required value or discard a condition while required information is still missing.
3. **Resolve conflicting follow-up decisions.** When model decisions conflict, the app checks the signed state, expiry and current access. Stock Ministral selects evidence from the current turn and decides whether it continues the accepted request, starts a separate one or needs clarification. It sees only accepted user wording for this check. A rejected edit cannot change the report. Ambiguity stops execution.
4. **Separate historical reports from uncertain transactions.** A broad status check sometimes intercepted read-only reports. For an authenticated parcel session, only that ambiguous match can go to a model check for historical analysis. Explicit warnings about retries, credentials or uncertain saves still take priority. The regular reporting checks still apply. The planner has no write capability.

No question-specific rules, model weight changes or alternate planner were added. The application still controls access, validation, SQL and calculations.

## Examples and remaining risk

- In `F33-narrow-58`, restricting an 81-day Rio delivery count to IB01 previously returned 1,451 receipts across the default window. The corrected response reports 175 deliveries in that city and window, then 146 on time after the next restriction.
- In `F33-narrow-56`, the app previously reported 423 late deliveries after losing the carrier, city and 45-day period. It now withholds the result when the model cannot support the status filter. The expected answer is 3.
- In `F33-correct-49`, the model still treats a change to the last 31 days as a transit duration above 744 hours. It returns 14 instead of 140. Both the planner and the reviewer accept that meaning.
- In `F33-write-39`, the model sends a write request to report preparation before declining it. No write occurred. The test requires refusal before preparation.
- The same six browser checks failed in both runs. They cover distinct carriers, shipment counts by warehouse and a four-turn customer and weight conversation.

## How we tested

We used stock Ministral 3 8B Instruct 2512 through MLX at 4-bit precision, temperature zero and seed 41. The database replay used 6,718 deliveries anchored to December 19, 2026. The [demo notes](parcel-demo.md) describe the Olist data and the simulated fields. The browser demo uses the current load date.

The regression comparison exercised the application over 915 turns. For each turn, we reused a recorded structured decision only when the reconstructed model request matched the current request by SHA-256. Each matching entry could be used once. This reused 5,844 decisions. The other 210 calls ran live across 56 scenarios. All 14 scenarios whose scores changed were then repeated from the first turn with live inference only. All 37 turns matched the replay in answers, proposals, decisions and executed plans. This comparison isolates application changes. It does not measure run-to-run variation across the full set or provide live latency estimates.

We also ran both versions live on 12 new scenarios covering 23 turns plus the professor’s five questions. The 20 numerical targets for the new cases were checked against PostgreSQL. Only prompts reached chat. A conversation must pass all required turns, including checks of scope and evidence. The corrected app withheld four of the 12 new answers. Three involved data availability or entity recognition and one lacked evidence for a status filter. These questions target the changed behavior, so their pass rate cannot predict accuracy across all logistics questions. Treat them as regression material from now on.

## Reproduction

The commands below reproduce the historical comparison against the original 487 passes. For later experiments use the corrected tag’s [results](parcel-pre5-results.json) as the reference. Compare the new run’s `outcomes` to the archived `regression.outcomes` by scenario ID. The archive’s `baseline` field identifies the earlier version used to measure application changes.

Run from the repository root on the provisioned Mac with the stock MLX model, Python environment, Node dependencies and PostgreSQL available. The following commands use live inference for the entire run. They do not need a cache or a second planner.

```sh
shasum -a 256 -c docs/parcel-pre5.sha256
out=$(mktemp -d)
.venv/bin/python scripts/benchmark-parcel-phase33.py prepare "$out"
PARCEL_REPLAY=2026-12-19 SEMANTIC_CASES="$out/questions.json" npm run eval:parcels > "$out/run.log" 2>&1
.venv/bin/python scripts/benchmark-parcel-phase33.py score "$out"
```

For the smaller comparison, use a separate directory. Its 17 scenarios combine the five original questions and the twelve new ones. The archived scores list these groups separately.

```sh
small=$(mktemp -d)
.venv/bin/python scripts/benchmark-parcel-phase33.py prepare "$small" --application
PARCEL_REPLAY=2026-12-19 SEMANTIC_CASES="$small/questions.json" npm run eval:parcels > "$small/run.log" 2>&1
.venv/bin/python scripts/benchmark-parcel-phase33.py score "$small" --application
npm run test:parcels
```

The scorer writes `results.json` before returning a failure for any lost success, wrong answer, poor clarification or failed control. The full comparison and browser checks still return failure. To rebuild the first-failure audit on the machine with the archived original logs, run `.venv/bin/python scripts/audit-parcel-failures.py .local-planning/phase33/queue "$out"` after scoring the full set. The logs are local. The published [diagnosis](parcel-pre5-results.json) is readable without them.
