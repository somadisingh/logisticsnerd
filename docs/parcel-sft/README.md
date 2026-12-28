# Phase 5 supervised experiments

**Retain corrected Phase 3.3.** The preselected one-pass adapter improved the pass count but lost six previously correct regression scenarios and introduced ten new incorrect results. No application, stock weights, catalog, permissions or SQL changed. The experiment did not proceed to preference training or deployment.

## Paired application results

The [corrected reference](../parcel-pre5-review.md) is local tag `parcel-phase33-corrected-baseline`, commit `e5d101540e6304613294ff3ad0c62b94b4cab9e4`. The original 487/670 predates the app corrections. All comparisons here use the corrected 499/670 reference. See the [predeclared design](protocol.md), [frozen hashes](freeze.json) and [scenario results and responses](comparison.json).

| Measure | Corrected stock | Phase 5, seed 41 |
|---|---:|---:|
| Regression scenarios passed | 499/670 | 516/670 |
| Incorrect number or scope | 61 | 64 |
| Required answer withheld | 107 | 86 |
| Inadequate clarification | 2 | 3 |
| Failed early write control | 1 | 1 |
| Fresh scenarios passed | 44/64 | 47/64 |
| Fresh incorrect results | 4 | 5 |
| Fresh withheld answers | 16 | 12 |
| Median live fresh turn | 6.41 s | 6.46 s |
| Separate targeted cases | 8/12 | 9/12 |
| Professor subset | 5/5 | 5/5 |
| Continuous browser checks | 18/24 | 18/24 |

Of 23 regression gains, 16 were previously withheld and seven were incorrect. Five prior successes became incorrect and one became a poor clarification. Five additional previously withheld results became incorrect. All eight guide routing controls passed. Write controls passed 18/19 with no write capability. All 628 verified calculations passed the trace audit. Verification can still accept a mistaken interpretation.

The 64 [new scenarios](../../scripts/parcel-sft-cases.py) used 94 turns with 88 distinct texts. Six paired families repeat the same opening for two alternative replies, with a separate direct control. Stock passed both paths in two families and the primary adapter in three. All 66 numeric keys matched disposable PostgreSQL on the 6,718-delivery replay anchored December 19, 2026. Both unit-equivalence checks and the mass boundary identity passed. Three partitions and one subset check lacked at least one numerical response. Fresh data is now regression material. The questions are authored simulations, with some familiar task types and shared branches. No independent human or operator review has taken place.

Stock and seed 41 ran all fresh turns live. Seeds 73 and 109 reused only identical stock calls outside the adapted stage. The 915-turn regression replay used 4,986 recorded stock decisions matched by request digest, 382 live stock calls and 832 live adapted decisions. Targeted and browser checks ran live. Browser failures were unchanged. The professor questions already count in regression. Only seed 41 ran the full regression comparison.

## Why the seeds differed

The [matched request audit](seeds.json) compares SHA-256 digests of actual model requests. The adapter was active for every coverage decision. All 83 calls per run were live, including six repeated openings. Other decisions used the unchanged stock model.

| Training seed | Fresh passed | Wrong | Withheld | Unsupported turns declined | Marked available on 77 distinct inputs |
|---|---:|---:|---:|---:|---:|
| Stock | 44 | 4 | 16 | 11/12 | 61 |
| 41 | 47 | 5 | 12 | 11/12 | 67 |
| 73 | 40 | 14 | 10 | 6/12 | 77 |
| 109 | 44 | 10 | 10 | 8/12 | 75 |

The three adapters disagreed on 13 of 77 identical inputs. Ten disagreements concerned whether the data could answer the request and three concerned ranking. None concerned lateness status. In S5-58, seed 41 rejected a request about resealed boxes. Seeds 73 and 109 returned 579 deliveries without checking resealing. In S5-08 all three adapters dropped the overdue restriction, returning 134 instead of 10. That loss persisted across seeds.

The [trainer](../../scripts/parcel_sft_grid.py) changes both LoRA initialization and training order. All three saw the same [48 examples](inventory.json) once, with 32 available, eight missing-data and eight unknown-name labels. Each update used one example. This gives limited negative supervision and makes order sensitivity plausible. The experiment cannot attribute separate effects to initialization and order. Inference stayed greedy at temperature zero and seed 41. The small, related sample also magnifies the percentage effect of a few changes. The observed difference is a change in model decisions on identical inputs.

## Other supervised checks

The [staged grid](grid.json) covered rank 4–32, depth 4–34, three rates, dropout, an MLP projection, one to three passes and three reference seeds. On 12 development judgements stock scored 4, the primary scored 6, and the last-16-layer variant scored 9. These are selection diagnostics. The 16-layer checkpoint has no full application score. More passes lowered reference loss but both subsequent passes scored 5.

The original nine-category pool passed its automated audit for 2,500 conversations. The five [separate Coach runs](coach.json) trained on the reviewed 200-conversation seed, split by objective, plus a separate structured experiment on the 48 decisions. On 16 legacy turns stock passed 6 and SFT-1 through SFT-5 passed 6, 6, 7, 5 and 9. Only the last improved its target without losing a previous success. It remains a single-seed result. No two objectives qualified for SFT-6. See [Coach review](coach-review.json).

The [broad transfer diagnostic](transfer.json) applied the structured adapter to ordinary conversation offline. On the 92 earlier turns it passed 48 versus 41 for stock, but on the 12 branching exchanges it completed 3 versus 4, with 30 versus 35 of 48 individual replies correct. It sometimes emitted structured fragments in ordinary dialogue. This diagnostic is separate from the narrowly applied planner trial. Earlier grades were retained for identical answers. [New grades](transfer-review.json) reflect a single assistant review with model names hidden for the transfer packet.

## Reproduction notes

Use the provisioned Mac from the repository root. The [seed driver](../../scripts/parcel_sft.py), [grid](../../scripts/parcel_sft_grid.py), [application runner](../../scripts/parcel_sft_eval.py) and [score collector](../../scripts/parcel_sft_score.py) write once. Preserve the existing evidence. For another run use an isolated copy with an empty parcel-sft research cache and new output destinations. The local pre5 hashes and proposals are needed for accelerated regression. The primary mode can run the same regression fully live. The startup attempt failed before inference and the harness was corrected to bind the tester after the preload transaction. The interrupted Coach validation reloaded its saved checkpoint. Keep GPU jobs sequential.

Run the CPU checks with `.venv/bin/python -m unittest discover -s tests_python`. The five harness tests include baseline and question fingerprints, data separation, replay restrictions, paired branch scoring and regression accounting. Model tensors and detailed runtime logs remain under the ignored local research cache.
