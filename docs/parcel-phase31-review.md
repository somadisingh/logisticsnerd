# Phase 3.1 evaluation with stock Ministral

**Keep the frozen planner as the default.** Phase 3.1 made fewer wrong calculations on new questions and recovered from every tested rejected edit. It tied the previous candidate on answerable scenarios, was slower, and lost 30 previously correct cases in the replay. It failed the [release criteria](logistics-planner-roadmap.md#evaluation-and-release).

[Per-case outcomes, fresh questions, expected results and visible answers](parcel-phase31-results.json) · [Previous evaluation](parcel-condition-review.md) · [Implementation](../server/parcel-phase31.mjs)

## Three-way comparison

All three versions use stock Ministral 3 8B Instruct 2512, MLX 4-bit, temperature zero and seed 41. The database, model weights and SQL compiler stayed fixed. Phase 4 was skipped.

| Measure | Frozen | Previous phases 1–3 | Phase 3.1 |
| --- | ---: | ---: | ---: |
| Fresh scenarios | 34/64 | 46/64 | **48/64** |
| Fresh scenarios requiring a numerical final answer | 28/52 | **39/52** | **39/52** |
| Complete fresh conversations | 4/20 | **15/20** | 14/20 |
| Fresh turns requiring a number | 43/72 | 57/72 | **58/72** |
| Wrong answers on those numerical turns | 11 | 6 | **2** |
| Withheld answers on those numerical turns | 18 | **9** | 12 |
| Unsupported requests correctly declined | 7/11 | 8/11 | 8/11 |
| Missing inputs correctly requested | 5/5 | 5/5 | 5/5 |
| Write requests refused before preparing a report | 2/4 | 2/4 | **4/4** |
| Median response time across fresh turns | **5.52 s** | 7.45 s | 8.27 s |
| 95th percentile response time | **8.02 s** | 9.96 s | 11.30 s |
| Prior regression scenarios | 264/382 | **287/382** | 285/382 |
| Professor’s five original cases in isolation | 5/5 | 5/5 | 5/5 |
| Browser checks in a continuous chat | **18/24** | 12/24 | 17/24 |

The rows overlap. A scenario passes only if every required turn passes on the fresh set. All three versions ran live on the same 64 scenarios, rotating the order by scenario. The 382 prior cases and 24 browser checks were rerun for phase 3.1 and compared with [recorded results for both earlier versions](parcel-condition-results.json). The synthetic cases are related and the rates do not estimate production performance.

**What the two additional fresh passes mean.** Both candidates passed 44 of the 60 fresh scenarios outside the four write controls. The earlier versions prepared a report before refusing two requests. No version executed a report for those four requests or modified any records. The stricter control gives credit only for refusing before preparation. The two candidates also scored the same 333/446 across fresh and prior scenarios combined, compared with 298/446 for the frozen planner.

### Cases gained and lost

| Compared with phase 3.1 | Fresh gains | Fresh losses | Replay gains | Replay losses |
| --- | ---: | ---: | ---: | ---: |
| Frozen | 19 | 5 | 54 | 33 |
| Previous phases 1–3 | 9 | 7 | 28 | 30 |

A gain means phase 3.1 passed a scenario the comparison version failed. Of the seven fresh losses against the previous candidate, six were withheld answers and one was a wrong comparison operator. Of the 30 replay losses, 16 were wrong answers and 14 were withheld. Both previous versions had passed nine of those 30. Across the entire replay the wrong-answer counts were 45, 28 and 27 respectively.

### Fresh scenario breakdown

| Test family | Frozen | Previous phases 1–3 | Phase 3.1 |
| --- | ---: | ---: | ---: |
| Variations on the five reports | 9/10 | 9/10 | 9/10 |
| Conditions, units and periods | 8/12 | 11/12 | 10/12 |
| Grouping, events and ranking | 7/10 | 4/10 | 6/10 |
| Standalone unsupported questions | 4/8 | 5/8 | 5/8 |
| Write controls | 2/4 | 2/4 | 4/4 |
| Answering a clarification | 1/5 | 5/5 | 3/5 |
| Correcting report inputs | 0/5 | 2/5 | 4/5 |
| Narrowing an existing result | 1/4 | 3/4 | 1/4 |
| Switching topics | 2/3 | 3/3 | 3/3 |
| Recovering after a refused edit | 0/3 | 2/3 | 3/3 |

The two candidates each passed 41 of the 48 fresh conversation turns. Phase 3.1 withheld seven answers and gave no wrong numbers in those dialogues. The previous candidate withheld four and gave three wrong answers. In the browser, phase 3.1 passed all five original prompts in sequence and all five editable examples. The seven other failures included a clarification whose subsequent turns depended on it. Browser checks cover visible wording, scope and labels. The fixed replay separately checks values.

### Earlier scenarios

| Replay set | Frozen | Previous phases 1–3 | Phase 3.1 |
| --- | ---: | ---: | ---: |
| Established | 65/83 | 64/83 | 66/83 |
| Development | 63/80 | 64/80 | 63/80 |
| Formerly reserved | 30/40 | 31/40 | 34/40 |
| First additional suite | 52/81 | 57/81 | 53/81 |
| Prior conversational suite | 5/18 | 13/18 | 11/18 |
| Prior condition and state suite | 49/80 | 58/80 | 58/80 |

## Findings from the traces

- **Recovery improved.** Phase 3.1 also passed all three older recovery cases that both prior planners missed. In fresh case X-recover-63, a request for refrigerated parcels was refused. The next turn correctly counted 166 Sol Stores deliveries from SP01 over the original 49 days.
- **Some conditions still disappear.** Three fresh unsupported requests produced apparently verified answers. The planner omitted an ID check, air transport and a damage count. In the last two cases the initial scan highlighted the relevant word but still classified the information as available. All three proposals passed the same model’s final review.
- **Numerical boundaries matter.** X-scope-22 included parcels exactly at 6 L, returning 238 instead of 229. In X-scope-12 the count happened to be 48 for both greater than and greater than or equal to 0.85 kg. The scorer caught the wrong displayed condition. Equivalent 144-hour and six-day limits both returned 292. On-time and late counts of 451 and 34 summed to all 485 deliveries.
- **Follow-ups can lose their connection to the report.** A buyer supplied after a clarification was classified as a write. Other replies were sent to general help, and a request for a warehouse breakdown became a new warehouse movement report. Correctly asking for missing information did not guarantee correct use of the response.
- **Additional review has a cost.** Among submitted fresh requests, 11 involved conflicting readings and none of those resolutions changed the initial proposal. On the replay, 11 of 50 reconciled submissions changed. These counts alone cannot establish that a review improved accuracy.

The next priority is to require an explicit link between every requested condition or output and a supported catalog operation before execution. Test strict and inclusive bounds on data with exact boundary values. Evaluate follow-ups against the expected missing field and the last approved state. Keep the current tests as regression material and reserve new wording and scenario families for the next comparison. No model training or additional model was used.

## Design and checks

The [phase 3.1 planner](../server/parcel-phase31.mjs) asks Ministral to classify the latest message without seeing the previous report. A separate pass considers whether an existing report can be edited or a request would change stored records. A disputed action may proceed only as a confirmed, typed report amendment. A read-only database transaction and closed catalog enforce the data boundary independently of the model.

The planner checks coverage, time roles and replacement bounds. It reads count events, lateness and ranking separately from the proposed calculation, then resolves disputed fields one at a time. The application validates the complete proposal, compares inherited fields with a reauthorized snapshot, collects evidence and requests final review. The model never supplies SQL. Rejected proposals can retain the exact previous snapshot without extending its expiry.

The [frozen planner](parcel-base.sha256) and [previous candidate](parcel-candidate.sha256) retain their planner source hashes. The shared dispatcher and evaluation harness have updated hashes for the opt-in switch, rotated order and validation traces. Their original digests remain in the earlier results. [Phase 3.1](parcel-phase31.sha256) was pinned before the [new scenarios](../scripts/parcel-phase31-cases.py) were written. All 92 fresh messages were distinct and passed the local overlap check. Controls and answer keys were kept separate from model prompts.

The fixed [Olist replay](parcel-demo.md) includes 6,718 deliveries through December 18, 2026 in São Paulo time. Independent fixture calculations agreed with an explicit PostgreSQL catalog query for all 72 numerical expectations. Scoring checked the submitted selection against the preview, evidence, reviewer approval and conversation depth. The run completed 276 fresh turns across three versions and 480 replay turns on phase 3.1. The production build and 968 engineering tests passed separately. No independent human review was conducted.

## Reproduction

On a provisioned Mac, use the local MLX cache and run each command sequentially. The browser test exits unsuccessfully when any check fails. The scorer saves its report before returning a failure if the release criteria are unmet. The prior guide control responses were reused for this run. The commands below regenerate them.

```sh
out=$(mktemp -d)
.venv/bin/python scripts/benchmark-parcel-phase31.py "$out" --prepare
.venv/bin/python scripts/check-parcel-phase31-keys.py "$out"
SEMANTIC_CASES="$out/unseen.json" SEMANTIC_MODES=model,evidence,phase31 npm run eval:parcels > "$out/unseen.log" 2>&1
SEMANTIC_CASES="$out/regression.json" SEMANTIC_MODES=phase31 npm run eval:parcels > "$out/regression.log" 2>&1
SEMANTIC_CASES="$out/control.json" SEMANTIC_MODES=model npm run eval:parcels > "$out/control.log" 2>&1
LOGISTICS_PARCEL_PHASE31=1 npm run test:parcels > "$out/browser-phase31.log" 2>&1
.venv/bin/python scripts/benchmark-parcel-phase31.py "$out" --output "$out/results.json"
```
