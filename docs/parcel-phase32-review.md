# Phase 3.2 evaluation with stock Ministral

**Completed. Phase 3.2 failed the release criteria.** The frozen default stays in place. Use `npm run demo:phase32` for the candidate when the benchmark is idle. The [previous phase](parcel-phase31-review.md) provides the starting point. The [new planner](../server/parcel-phase32.mjs) reuses its model prompts, inventory, proposal, dispute resolution, evidence and final review. Only named exports were appended to the 3.1 source. The queue checks the original source against its recorded digest. All comparison arms use the same stock Ministral 3 8B Instruct 2512 MLX 4-bit weights, temperature zero and seed 41.

## Results

All 1,528 scheduled turns and browser checks completed. The scorer verified the frozen inputs and recorded execution traces. [Per-case results and answers](parcel-phase32-results.json)

| Cases passed | Frozen | Phase 3.0 | Phase 3.1 | Phase 3.2 |
| --- | ---: | ---: | ---: | ---: |
| Fresh scenarios | 26/48 | 35/48 | 29/48 | 27/48 |
| Fresh complete conversations | 4/18 | 11/18 | 7/18 | 5/18 |
| Previously exposed scenarios | 47/96 | 62/96 | 61/96 | 59/96 |
| Historical regression | 298/446 | 333/446 | 333/446 | 300/446 |
| All distinct scenarios | 371/590 | 430/590 | 423/590 | 386/590 |
| Professor scenarios in isolation | 5/5 | 5/5 | 5/5 | 5/5 |
| Continuous browser checks | 18/24 | 12/24 | 17/24 | 15/24 |

The total counts fresh, previously exposed and historical scenarios once each. The fresh conversations and isolated professor tests are subsets. All four versions ran live for the first two sets and the browser checks. The 446-case replay compares a new phase 3.2 run with archived results for the other versions.

| Fresh message outcome | Frozen | Phase 3.0 | Phase 3.1 | Phase 3.2 |
| --- | ---: | ---: | ---: | ---: |
| Correct number and scope | 35/56 | 45/56 | 37/56 | 34/56 |
| Incorrect number or scope | 9 | 5 | 11 | 7 |
| Withheld numerical answer | 12 | 6 | 8 | 15 |
| Unsupported requests declined correctly | 6/8 | 5/8 | 6/8 | 7/8 |
| Correct clarification | 3/4 | 3/4 | 2/4 | 2/4 |
| Write refused before report preparation | 1/2 | 1/2 | 2/2 | 2/2 |
| Median response time | 5.39 s | 7.66 s | 8.30 s | 7.79 s |

Phase 3.2 gained 12 historical scenarios over phase 3.1 and lost 45. It completed none of the four fresh clarification conversations or four correction conversations. In Z-narrow-42 the follow-up counted 6,295 on-time deliveries across the full dataset instead of 713 within the requested carrier, city and period. In Z-unsupported-28 it omitted a customs clearance restriction. In Z-bounds-14 it returned the right count with the wrong comparison, excluding the five-day boundary.

The first five browser prompts passed 4/5 on phase 3.2. It requested clarification for Atlas Supply after the customer question, then answered a reworded shipper question later. Phase 3.1 passed all five in sequence. Wording, history and replay dates vary between the browser and isolated tests, so this comparison cannot identify a single cause.

Keep phase 3.1 available for demonstrations and the frozen default unchanged. Use phase 3.0 as an accuracy benchmark. Prioritize preserving scope across edits and distinguishing unsupported conditions from missing inputs before another promotion attempt.

## What stopped the first run

The original queue stopped after 464 of 572 paired turns. None of its 115 phase 3.2 turns executed a report. The numerical check stopped 52 requests. The model had already classified a reporting window, but another prompt asked for a comparison against that duration. The original coverage step stopped all 15 requests that reached it. It forced short fragments of ordinary sentences into individual field assignments. A rejected opening turn also left no report for later edits.

The interrupted logs remain in `.local-planning/phase32/queue`. Questions inspected during diagnosis count as development material. The revised queue uses a separate directory. It stops if the first 12 candidate turns of either live comparison produce no checked calculation. That safeguard reads execution status only and has no access to reference answers.

## Revised checks

1. [Condition coverage](../server/parcel-coverage.mjs) divides the question into balanced sections of at most eight words. The model sees each section alongside the complete request and the selected report. The catalog describes the outputs of bundled calculations. The model must confirm every section. A missing section blocks execution. Evidence and final review remain separate. Inputs over 54 words still require clarification.
2. [Numerical verification](../server/parcel-quantities.mjs) keeps the independent time classification. A reporting window needs a valid calendar conversion. The application restricts fixed dimensions to the exact inputs permitted by the catalog. A separate model reading checks inequalities without seeing proposed comparisons. For inequalities, a further reading checks whether equality counts. Disputed directions stop execution. Exact decimal scaling, unit checks and final dates are checked against the preview.
3. [Conversation handling](../server/parcel-phase32.mjs) compares the current message with the last authorized report and any missing input. A separate model decision checks disputed references to prior results. A new calculation starts without inherited filters. Rejected amendments can retain the previous report. The application checks the scope and expiration of every edit. Read-only database permissions apply throughout.

## Development checks

The first end-to-end repair passed 9 of 16 selected scenarios. After the changes to numerical and conversational checks, 13 passed, two were withheld and one returned a single movement direction when both were requested. A separate ten-scenario check passed six and withheld four. A final short section caused one of these refusals. Balanced sections then accepted 24 of 25 supported proposals in isolation and rejected all three with omitted conditions. The last end-to-end pilot passed 10 of 11 scenarios. It answered the five original questions correctly, declined all three unsupported requests, and passed the strict weight comparison and follow-up grouping. It withheld one other valid delay request. The final production build and 695 JavaScript tests passed. These are overlapping development checks. The same model can still repeat its own errors.

## Evaluation

The [revised planner](parcel-phase32.sha256) is pinned. The [reserved set](../scripts/parcel-phase32-reserved.py) contains 48 previously unrun scenarios with 70 distinct messages. These include 30 single questions and 18 conversations. All 56 numerical expectations matched explicit PostgreSQL catalog requests. The remaining messages cover eight unsupported requirements, four missing inputs and two write controls. In one population, 1,107 parcels exceeded 200 grams, 125 weighed exactly 200 grams and 1,232 met or exceeded that threshold. The final window balancing change used only earlier development cases. The reserved questions and keys stayed unchanged during that change.

The [runner](../scripts/benchmark-parcel-phase32.py) performs eight stages sequentially. It rotates all four stock versions through the reserved set (280 turns) and separately through the [96 previously exposed scenarios](../scripts/parcel-phase32-cases.py) (572 turns). All 106 numerical keys for that set were verified in the first preparation and are unchanged. Next it runs eight guide controls and replays 446 earlier scenarios comprising 572 turns for phase 3.2. It uses [recorded results](parcel-phase31-results.json) for the three previous versions on that replay. Four separate browser stages check 24 prompts each. A complete browser run can still have failures. Score only after all stages finish. Do not promote the candidate if it loses earlier successes.

## Reproduction

Use an empty output folder on a provisioned Mac with the stock model cache. The database is disposable. The fixed replay uses deliveries through December 18, 2026 in São Paulo time. The browser checks use the rolling demo.

```sh
out=$(mktemp -d)
.venv/bin/python scripts/benchmark-parcel-phase32.py prepare "$out"
.venv/bin/python scripts/check-parcel-phase31-keys.py "$out" --expected-total 56
.venv/bin/python scripts/benchmark-parcel-phase32.py run "$out"
```

The local evaluation directory for this experiment is `.local-planning/phase32b/queue`. The status command only counts progress. Score after completion. The scoring command saves results before returning a nonzero status when release criteria fail.

```sh
.venv/bin/python scripts/benchmark-parcel-phase32.py status "$out"
.venv/bin/python scripts/benchmark-parcel-phase32.py score "$out" --output "$out/results.json"
```
