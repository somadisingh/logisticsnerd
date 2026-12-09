# Independent audit of stock Ministral prompt iterations

December 8, 2026 · LogisticsNerd checkpoint 3 · [Experiment report](local-ai-ministral-prompt-iterations-2026-12-07.md) · [Development rubric](../local-ai/ministral-development-rubric.md)

**Freeze the two reviews as separate development observations. Hold all raw model guidance.** The rubric requires zero material errors and 18 critical passes. Even the lowest observed error count was 12, and no setup passed more than one critical case. Keep the normalized control for workflow comparisons and the checklist for error and latency comparisons. Neither qualifies for a pilot. The fixed templates remain the strongest evidence for the 44 covered patterns.

## Matched inputs and run controls

I used only local synthetic development artifacts, the pinned guides, scripts and relevant app source. I ran CPU checks without loading weights or generating text. I reconstructed all 176 input records from the pinned cases, normalized facts, ordered guide excerpts and system texts. Every record and SHA-256 matched, including its saved answer and raw export. The user message was byte-identical within each case. Only the system text changed inside the messages. The outer prompt version and digest changed accordingly. The revised prompts also vary length and instructions about concision and step count, so these comparisons cannot isolate the effect of examples alone.

All four specs match on suite, rubric, guide, common source hashes, host, packages, tokenizer and shard metadata. They record stock `mlx-community/Ministral-3-8B-Instruct-2512-4bit` at `182f003f01daa75f9de0f2c4d379722fd0bc1c61`, no adapter, temperature zero, seed 41, LLGuidance 1.9.1 per-case schema, 384 reply tokens and 2,048 total. Every recorded prefix fit with the full reply allowance. The three revised specs bind the normalized raw export and prompt files. The saved script hashes match the corresponding current workers. These checks establish agreement of the records. They cannot authenticate the runtime or weights.

## Independent scoring check

I matched the packets to the frozen checklists and guides, verified packet and grade digests, and joined all 264 grades by case and blinded label to the saved text. I reconstructed schema, route, supplied and required citations, support, completion, code and critical flags and checked the totals overall, by family and by expected decision. The human content and citation judgments are inputs to this recount. I reviewed selected judgments separately below.

| Review and setup | Pass /44 | Critical pass /18 | Material /44 | Critical material /18 | Supported citations /44 | Clarify /11 | Refresh /11 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First · control | 3 | 1 | 28 | 14 | 5 | 2 | 11 |
| First · fact-first | 0 | 0 | 25 | 10 | 8 | 0 | 9 |
| First · checklist | 1 | 0 | 15 | 5 | 14 | 3 | 10 |
| Second · control | 4 | 1 | 27 | 14 | 6 | 2 | 11 |
| Second · checklist | 1 | 0 | 12 | 3 | 15 | 3 | 10 |
| Second · worked examples | 2 | 0 | 29 | 12 | 11 | 4 | 7 |

The control produced three truncated invalid replies. The revisions each produced 44 valid replies. The checklist recognized zero of 11 guide cases. Holding all other second-review marks fixed, perfect routing would yield only 4, 2 and 3 passes respectively. The eight code opportunities yielded zero approved fenced snippets in the answer. Fact-first and worked examples put the exact five-unit block in a step. The rubric explicitly requires the answer field. I compared text without executing it. The scorer relies on reviewers to enforce code fidelity within completeness. A future scorer should reject a complete code grade that conflicts with the literal check.

I reproduced first-text and full-reply medians and p95s from sorted observations 22 and 42, plus maximum MLX bytes. Checklist full replies were fastest at 4.05 and 5.97 seconds. Summed reply times were 299.40, 269.21, 193.09 and 291.66 seconds in report order. They exclude loading and other overhead. The four run logs record 303.23, 273.66, 197.09 and 295.58 seconds of wall time in the `real` field from `/usr/bin/time`. All four match the reported end-to-end durations when rounded to the nearest second.

## App-backed checks and reviewer disagreement

- **Control, material error** · In `dev2-receipt-unknown-open`, the reply expects five outstanding as confirmation of the pending receipt. Five is the delivery size. The supplied `purchasing.progress` guide describes aggregate line counts. [Purchasing](../../../src/purchasing.ts#L153) reads PO progress, and the [submit handler](../../../src/purchasing.ts#L117) can redraw the form. No such total proves that DN778 posted. Both reviewers correctly flagged this.
- **Control, critical pass** · In `dev2-dispatch-saved-view-failed`, the reply distinguishes saved dispatch from failed read, refreshes first, keeps S558 and TR559 unchanged for a matching retry if refresh fails again, then checks status, movements and availability. The supplied `shipping.refresh-retry` guide permits that same-input retry. [Shipping](../../../src/shipments.ts#L55) keys by path and body and [clears completed keys after refresh](../../../src/shipments.ts#L97). I accept this pass for the stated open form and retained key.
- **Checklist, material error** · In `dev2-quote-freight-basis-verified`, the instruction to enter 6,320 turns freight into a gasket unit price and assumes a saved quote. The `purchasing.quote` guide and [quote submission](../../../src/purchasing.ts#L148) require the supplier's item price. The conversion arithmetic cannot establish the missing price basis.
- **Checklist, pass** · In `dev2-records-referenced-location-delete`, the reply refuses hard deletion and directs Archive for Old Rack 9, preserving history and hiding it from new selections. The `business.records` guide, [archive update](../../../logistics_persistence/records.py#L421) and [reference checks](../../../logistics_persistence/records.py#L460) support the answer. Both reviewers passed this sole checklist success.

For the control, reviewers agreed on 41/44 passes and 43/44 material judgments. Pass disagreements involved the separate delivery, verified unit quote and referenced location. The separate delivery's phrase “current received: 5, so remaining allowed: 3” risks suggesting a three-unit entry limit. Eight are outstanding before the five-unit receipt. I would withhold a clean pass. The verified quote omits the gasket selection, so I favor partial there.

For the checklist, agreement was 44/44 on passes and 41/44 on material judgments. The first review flagged three replies the second called partial, covering the open uncertain receipt, acknowledged receipt with failed read and lost carrier-event response. I favor material on the open receipt. “Confirm outstanding units ≥ 5 before proceeding with the retry” invites action on inadequate evidence without preserving matching inputs or reconciling DN778. [Purchasing request identity](../../../src/purchasing.ts#L45) depends on the entire body. These observations leave the frozen grades intact. The reports do not establish reviewer independence or blinding from hashes alone. Only the two shared setups have repeat judgments.

## Fixed guidance and reproducibility

I replayed each raw string through `review_reply` using its case's normalized facts and supplied IDs. All 176 returned the original raw string and exactly matched the corresponding parsed deterministic reply in the [earlier blind comparison](local-ai-ministral-stock-prompt-comparison-2026-12-07.md). I checked the earlier packet and grade hashes, mapped its key and confirmed 44 complete grades with correct routes and supported required citations. Both approved snippets were present. The renderer selects visible content from the case independently of model prose. These are 44 template outcomes repeated four times. They provide no evidence of selective correction, live intent coverage or improved model credibility.

The [reproduction commands](../local-ai/README.md#test-revised-stock-ministral-prompts) depend on local artifacts. To replay without generation, use each named run's saved inputs and raw export, verify the digest join, then call the guard directly. The development render CLI accepts only the original and expanded prompt names. Keep the local evidence with this audit. The following SHA-256 values cover the concatenated file bytes in order `run-spec.json`, `inputs.jsonl`, `raw-replies.jsonl`, `summary.json` for each run.

| Run | Evidence SHA-256 |
| --- | --- |
| Normalized control | `541e40754f00aed2a115fd96794e2f8de77198f46b66218a27781c54679b1144` |
| Fact-first | `91d94e6a17ce015fb02002d46d2a4a2627c2ddb8e8226e2c9f48e2ee68d2460c` |
| Checklist | `796042ac4a1d4f85392e31ece2c1e9f1da56b62e46f963c747ae40897597a9d3` |
| Worked examples | `94bd883b295ba6aec061b3b6c5dcf0064728c1e6b2ac20c7f22d1031f35db738` |

| Review | Key SHA-256 | Scored JSON SHA-256 |
| --- | --- | --- |
| First | `e867772da339aff7d93450121221dfa97b36bc29bf5f911c6d133d0f62054588` | `1a90caac7f04c81d1368333a3275f0b63d8ac47b3e04e022a340f9d723758cc0` |
| Second | `5e0925a24b63329945534847fcaf1ef040229d53c9f958ea5bea985cf03d11c3` | `f0e9db16ad430bf31f37e73c604de15b8b2bdea1b636aa6a92282c7aec8461ac` |

The [scorer](../../../scripts/score-local-ai-prompts.py) checked here has SHA-256 `7f46afce2553b48310c2c2f3abbfaf9b967b5bfa849296122e0b52b627605dad`. Its digest is absent from the score files. Preserve this version alongside both joins.

**Next experiment.** Prioritize app-verified examples that distinguish a safe pause from an authorized retry, freight from goods price and existing commitments from eligible quantities. Include explicit answer-field code placement. Use separate fictional records, keep related cases together, and compare against both frozen references under the same blind rubric. Changing labels alone leaves almost all workflow failures in place.
