# Phase 5 • 16-layer parcel adapter

**Keep the corrected Phase 3.3 model in the app.** Balancing the batches helped two seeds recover the stock pass count on 96 scenarios. Neither preserved all previously correct answers. The preselected balanced checkpoint still lost 88 successful cases on the 670-case comparison, including five that became incorrect. No weights were installed in the application.

## What went wrong

The model decides whether the available fields can support a request before the application builds or executes a plan. A negative decision can prevent both a valid calculation and a useful request for a missing input. The adapted model was too quick to reject requests. This explains why fewer wrong numbers coincided with a worse pass rate.

| On the same 670 scenarios | Corrected 3.3 | 192 examples | 288 examples in batches |
|---|---:|---:|---:|
| Passed | 499 | 420 | 432 |
| Required answer withheld | 107 | 209 | 198 |
| Incorrect scope or number | 61 | 39 | 39 |
| Poor clarification | 2 | 1 | 0 |
| Early write control failure | 1 | 1 | 1 |
| Gained / lost successes versus stock | — | 19 / 98 | 21 / 88 |
| Newly incorrect versus stock | — | 6 | 7 |
| Separate targeted cases | 8/12 | 3/12 | 8/12 |
| Professor questions, already in regression | 5/5 | 4/5 | 3/5 |
| Rolling browser walkthrough | 18/24 | 13/24 | 14/24 |

Only the preselected initialization 41 and order 41 ran these larger checks. The [paired traces](batch-comparison.json) show the earliest change to the model's proposed decisions in each lost case. Of 98 prior successes lost by the first expansion, 93 ended with a withheld answer. In 84 of the 98 the model first switched from available to missing data, and in 10 it switched to unknown name. Two first changed the timeliness restriction. Two changed the reason for a previous refusal before a later failure. The first change in a trajectory need not be the only cause. With balanced batches, 83 of 88 losses ended in a withheld answer. In 62 the first change was to missing data and in 23 it was to unknown name.

On the 96 independently authored scenarios, all 15 losses in the first expansion began when the model rejected a request stock accepted. Thirteen were labeled missing data and two unknown name. Eight occurred on a follow-up. In L16-43 the adapter rejected a user supplying a requested volume. In L16-62 the balanced 41 and 109 runs rejected a correction from 240 hours to seven days. The subsequent report changed the lookback to 61 days but used the old 240-hour target. Stock and balanced seed 73 used 168 hours. Verification confirmed a valid calculation under the chosen scope. The user wanted a different scope.

### Training distribution and order

- Of 69 original expansion inputs with no recognized entity, only 19 were answerable. Among 123 with a recognized entity, 77 were answerable. In the 96-case test, consider answerable openings where stock returned available. The first expansion rejected 9 of 10 unnamed openings and 1 of 56 named openings. The ten include repeated branch openings. That association is consistent with using the presence of a recognized name as a shortcut. It does not establish the internal rule the model learned.
- The [coverage input](../../server/parcel-decisions.mjs) exposes the current question, highlighted words, recognized entities and compatible prior bounds. It omits the full prior plan. Every original expansion question had at least eight words. Neither training set had a nonempty prior numeric bound. The data therefore gave little supervision for terse corrections and changes to numerical limits. The frozen app and stock model faced the same input limits.
- The extra 96 unnamed positives brought the answerable share for unnamed inputs to 115/165. Balanced 73 and 109 accepted all ten stock-accepted unnamed openings. Balanced 41 accepted four and rejected ten named openings. Across all balanced seeds the common losses included the two branches of the same incomplete quote to Sao Paulo. The model called the recognized city an unknown name on both.
- Changes to sample composition, number of optimizer updates and batch grouping happened together. This experiment cannot assign a causal effect to any one of them. The numerical scoring, catalog, execution and independent verification code stayed fixed.

## Multi-seed comparison

The [96 scenarios](../../scripts/parcel-sft16-cases.py) span 18 related families and 132 turns. All 90 numeric keys matched PostgreSQL. Six opening texts are deliberately reused for paired continuations. The 48- and 192-example trials updated the model after each example. The 288-example trial used batches of six.

| Matched initialization and order | Stock | Original 48 | Expanded 192 | Balanced 288 |
|---|---:|---:|---:|---:|
| 41 | 69 | 50 | 56 | 56 |
| 73 | 69 | 62 | 57 | 69 |
| 109 | 69 | 62 | 57 | 69 |

Stock is one deterministic comparison shared across all rows. The balanced runs averaged 64.7 passes. Their spread was 13 cases. The three corresponding single-example expansion runs averaged 56.7 passes. Comparing all nine single-example expansion cells yields 56.3.

| Outcome on 96 cases | Stock | Balanced 41 | Balanced 73 | Balanced 109 |
|---|---:|---:|---:|---:|
| Passed | 69 | 56 | 69 | 69 |
| Withheld | 18 | 34 | 21 | 20 |
| Incorrect | 7 | 4 | 4 | 5 |
| Poor clarification | 2 | 2 | 2 | 2 |
| Gained / lost versus stock | — | 1 / 14 | 5 / 5 | 4 / 4 |
| Fully correct multi-turn scenarios | 17/28 | 8/28 | 15/28 | 15/28 |
| Both follow-up paths passed | 4/6 | 1/6 | 2/6 | 3/6 |
| Correct requests for missing inputs | 10/12 | 2/12 | 8/12 | 10/12 |
| Correct unsupported responses | 20/24 | 21/24 | 21/24 | 21/24 |
| Early write controls passed | 6/6 | 6/6 | 6/6 | 6/6 |

For the preselected balanced model the paired difference was −13.5 percentage points. The 95% family bootstrap interval was −23.9 to −5.3 points. The exact two-sided sign-flip p-value was 0.0078, or 0.0156 after correction for the two preselected comparisons to stock. The original expansion also lost 13.5 points, with adjusted p = 0.0508. The [statistics](../../scripts/parcel16_stats.py) use whole families, 20,000 resamples and a fixed sampling seed. These small authored sets measure sensitivity to family mix and cannot establish a production rate or uncertainty over training seeds.

### Separating initialization and example order

These are the 96-case pass counts for the 192-example expansion. Each row starts from the same trainable tensors. Each column takes the same example order. The [training records](grid.json) preserve initialization hashes, permutations, losses and validation answers. The original 48-example 41/41 checkpoint reproduced the earlier training trace and all adapter tensors exactly.

| Initialization | Order 41 | Order 73 | Order 109 |
|---|---:|---:|---:|
| 41 | 56 | 58 | 53 |
| 73 | 60 | 57 | 47 |
| 109 | 59 | 60 | 57 |

Within this grid, order accounts for 52.9% of the variation in pass counts, initialization 19.1%, and interaction plus residual variation 27.9%. Only one observation is available per cell. Among 92 identical distinct coverage requests across these nine runs, 50 decisions differed. The coverage field differed on 49 and status on two, with overlap. Rank never differed. The original 48-example grid on the earlier 12-item development set attributed 83.6% of the variation to order. The development set is too small to select a reliable checkpoint.

The [balanced run](batch-grid.json) used only the three matched seeds, so the separate percentages above do not apply to it. On the same 105 distinct requests across all three, balanced seed 41 marked 68 available, seed 73 marked 83, and seed 109 marked 82. Sixteen differed on coverage, three on status and none on rank. Training order and initialization changed together. All decoding remained greedy at inference seed 41.

## Independent check after the batch training lock

The [additional 32 cases](../../scripts/parcel16-probes.py) were written after locking the 288 training examples and before inspecting balanced model answers. They include 38 unique turns across 15 families. The author had seen the earlier model's failure patterns, so this is a diagnostic set. It was checked against 8,463 preceding turns, including the 96-case suite and both training datasets. Maximum digit-masked token overlap was 0.667. All 26 numerical reference keys matched the disposable PostgreSQL replay. [Probe lock](probe-lock.json) and [live results](probe-results.json) include hashes, paired outcomes and response records.

| Live comparison | Stock | Balanced 41 | Balanced 73 | Balanced 109 |
|---|---:|---:|---:|---:|
| Passed | 27/32 | 21/32 | 27/32 | 27/32 |
| Withheld | 3 | 11 | 4 | 4 |
| Incorrect | 2 | 0 | 1 | 1 |
| Gained / lost versus stock | — | 2 / 8 | 1 / 1 | 1 / 1 |
| Multi-turn passed | 5/6 | 3/6 | 4/6 | 5/6 |
| Unsupported requests declined | 5/6 | 6/6 | 5/6 | 5/6 |
| Median turn duration | 6.78 s | 4.47 s | 6.57 s | 6.53 s |

Every decision ran live. Early refusals shorten some runs. Each balanced seed made 33 coverage calls on the same distinct requests, disagreeing on ten. All disagreements concerned availability. All seeds recovered B16-09, a ranking by buyer after a weight restriction. Seed 73 lost B16-22 when given the requested destination. Seed 109 lost B16-07, a request to count distinct couriers per buyer. Neither tie establishes a gain. The exploratory family bootstrap intervals for both include changes from −9.4 to +9.4 percentage points.

In B16-27, stock, 73 and 109 returned 5,267 receipts for SP01 when asked which warehouse recorded the most units that failed a seal inspection. The replay has no inspection result. Seed 41 declined. All four passed both write controls. This is a reason to keep measuring the harm from giving an answer under a different scope, alongside the harm from refusing a valid question.

## Review of the 109 outstanding replies

These replies came from the **192-example 41/41 adapter applied to ordinary chat offline**. They were generated before the balanced trial. They never entered training. The app experiments specialize only the coverage decision.

I reviewed every outstanding reply against the question, relevant history and previous grading conventions. I recorded a pass for 64 and an individual reason for each of 45 failures. The remaining 31 of 140 turns kept existing grades on identical answers. This was one assistant review with the origin of the packet known. No independent human review has taken place.

| Broad chat check | Stock | Expanded 41 |
|---|---:|---:|
| Prior questions across three sets | 41/92 | 49/92 |
| Of those, missing-fact questions in development | 6/20 | 3/20 |
| Of those, complete questions in development | 13/20 | 18/20 |
| Of those, revised facts in development | 9/20 | 13/20 |
| Branching test replies | 35/48 | 37/48 |
| Both paths following a correct opening | 4/12 | 5/12 |

The model sometimes invented missing inputs, including a dispatch cutoff and a roll size. It sometimes used the wrong denominator or an obsolete quantity. A correct headline with an inconsistent explanation failed, such as four trips for 16 cages justified by loads totaling 17. A reference to a document alone did not count as eliciting a required missing fact. See the [109 grades](transfer-review.json) and [complete scored transcripts](transfer.json). Broader chat performance does not override a regression on the actual planner.

## Reproducibility and limits

- The [frozen reference](../parcel-pre5-review.md) is tag `parcel-phase33-corrected-baseline` at `e5d101540e6304613294ff3ad0c62b94b4cab9e4`. The harness checks the working application files against the tag's manifest. The corrected archive was re-scored and all 670 outcomes matched by ID. The original 487 score predates the corrections.
- [First protocol](protocol.md), [batch protocol](batch-protocol.md), [initial training lock](training-lock.json), [batch lock](batch-lock.json) and [evaluation lock](evaluation-lock.json) document ordering and separation. The prior development results prompted the supplementary trial. Its design and examples preceded the 96-case predictions. The 96 questions were reused to permit a paired comparison.
- The [carrier](carrier.md), [freight](freight.md), [party](parties.md), [operations](operations.md) and [metrics](metrics.md) notes identify public sources and catalog checks. These are original simulated questions, including paired views of one question under different catalogs. No real customer or operator messages were used. The [Kaggle Olist replay](../parcel-demo.md) includes 6,718 deliveries and simulated operating details. Evaluation uses a December 19, 2026 anchor except for the rolling browser check.
- Each batch has four answerable examples, one missing field and one unknown name. A matched pair of catalog views shares one gradient update. There are 48 Adam updates, 288 different structured inputs and one pass. The model is the frozen 4-bit Ministral 3 8B with rank 8 Q/V/O adapters in the final 16 layers, 2,752,512 trainable parameters, learning rate 0.00002 and no dropout.
- All adapted calls ran live. The 96-case balanced comparisons and the large replay used only byte-identical archived requests for unmodified stock stages. Other requests ran live. The primary balanced regression had 792 live adapted calls, 63 live stock calls and 4,551 reused stock calls. The application trace audit verified 480 calculations. It does not certify interpretation. The original early write control failure remains, with no write capability. The professor subset already appears in regression.
- The [batch trainer](../../scripts/parcel16_batch.py), [runner](../../scripts/parcel16_batch_eval.py) and [collector](../../scripts/parcel16_batch_score.py) operate on the offline research cache and write results once. The [initial results](comparison.json) and [batch results](batch-comparison.json) retain scenario decisions and changed replies. Preserve these artifacts and use an isolated output location for reruns.


## Checks and decision

The Python suite passed 158 tests, JavaScript passed 627, and disposable PostgreSQL passed 132. The [batch tests](../../tests_python/test_parcel16_batch.py) check generation, catalog pairs, order, request replay and probe separation. The [statistics tests](../../tests_python/test_parcel16_stats.py) check paired resampling and the seed decomposition. Each reviewed answer identifier was verified against the underlying response.

The balanced trial does not meet the promotion criteria. Development accuracy alone was misleading. Balanced seed 41 scored highest on the 12 development items (8 versus 7 and 6) and lowest on both application sets. The next Phase 5 work worth testing would isolate batch composition from update count, use actual distributions of prior-bound and incomplete follow-up inputs, and compare them across a crossed seed grid. Preserve the current questions as regression cases and author a separate evaluation before further tuning.
