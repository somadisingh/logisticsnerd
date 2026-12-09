# Independent audit of the first corrected-supervision comparison

December 8, 2026 · LogisticsNerd checkpoint 4

**Keep both adapters out of the pilot.** I reproduced the [comparison](local-ai-ministral-corrected-supervision-2026-12-08.md) from the saved replies and grades. I found no checkpoint swap, input mismatch or blind join error. On the 29 cases where stock made a material error, iteration 50 gave 18 partial, four unhelpful and seven materially wrong answers. Iteration 100 gave 19 partial, one unhelpful and nine materially wrong answers. Neither recovered a complete workflow.

I reviewed local development artifacts after the key opened, independently of training and grading. I recomputed the automatic checks and spot-checked content judgments against the [44 cases](../local-ai/ministral-development-v2.json), [rubric](../local-ai/ministral-development-rubric.md), [guide](../local-ai/knowledge.json) and app source. I used CPU-only file checks, limiting weight access to digests and headers of the two numbered adapters. I did not run tokenization, training or inference, inspect base weights, access live data or open reserved cases. Counts below retain the original blind grades.

## Data, recipe and saved weights

The experiment, dataset and preflight manifests agree. I matched the build script, corrections, runner, guide, suite, rubric and six source files pinned by the common run specification to their SHA-256 records. The final files match the [revised dataset audit](local-ai-ministral-corrected-supervision-data-audit-2026-12-08.md#final-data-addendum). I used that audit for the original source comparison.

| Final split | Rows | Rewritten targets in lineage | SHA-256 of saved messages |
| --- | ---: | ---: | --- |
| Training | 96 | 26 | `32d03e6a48c9a97b43191f9e7eda1b518df3af38fb081e41f118b35030eb8867` |
| Validation | 24 | 11 | `5f9ae785050c1ccda5561561c1cc03d4d2f09dfebbf70a7f9646d5091ae251ed` |

The two splits have 24 and six examples per decision respectively. The preflight records 6,938 and 1,512 supervised tokens and maxima of 990 and 687 total tokens. These are corpus measurements. The saved evidence does not trace which rows contributed to each update.

The training request matches the effective adapter config. The run used Adam, rank 8, scale 16, zero dropout, query and output projections in four layers, prompt masking, seed 41, learning rate 0.00001, a 1,536-token limit and no resume file. Batch size one and accumulation two imply 25 and 50 optimizer updates at the two saves. Both training log copies agree, record both numbered saves and show 457.22 seconds real time and 7,319,425,752 bytes peak footprint. The wrapper measured 457.23 seconds.

| Evaluation | SHA-256 of adapter | Saved-weight loss | Perplexity |
| --- | --- | ---: | ---: |
| Stock | No adapter | 2.122 | 8.351 |
| 50 | `3a6eec24b449d605378ae967b622c2e65e3b46af12bf8356b7f34ff757c38571` | 1.390 | 4.017 |
| 100 | `d0be937630c5fafa9aefb1ae72c4525ca688b9c522f91992c18dbfecead85f3d` | 1.279 | 3.591 |

I resolved each evaluation link to its numbered save in `training/attempt-rfyj23xh/adapter` and matched its digest to the training marker, generation specification and loss record. Both configurations resolve to the same file with SHA-256 `bd4292392e9e14ba01f060b0b4c8af27fb8ddc715739c72ca396e5ab91f04d0b`. Each adapter is 2,099,129 bytes with identical header layouts, 16 float32 tensors, eight of each shape 4096 × 8 and 8 × 4096, and contiguous offsets through the end of file.

Each loss log names its own config and reports the values above. All three configs use every validation row, masking, batch one, seed 41 and the same base path. The evaluator's `validation-loss-data/test.jsonl` is byte-identical by digest to the approved validation file. The stock adapter path is empty. Training logged 1.402 and 1.280 before the corresponding save events. Use the separate [saved-weight evaluations](../../../scripts/ministral-corrected-adapter.py#L119) when comparing the files. The logs and bindings support these figures without independently rerunning the model.

## Matched inputs and blind review

- The three input files were byte-identical, SHA-256 `1bbddc08db08895c3292439b7a94272cb4e4549d0bdeb813ad4bc27fa34d7389`. I recomputed all input hashes, reconstructed each public question, screen, normalized facts and ordered guide excerpts, and checked identical prompt token counts. All prompts use the same system text. Both adapter specs pin the reused normalized stock replies, SHA-256 `dce30762f3d6e17906274a3ca1ceaf2e945a93f16f133849c461c2e99b8e2464`.
- Recorded controls agree on Ministral 3 8B Instruct 2512 4-bit revision `182f003f01daa75f9de0f2c4d379722fd0bc1c61`, tokenizer and shard identities, packages, seed 41, temperature zero, per-case llguidance schema, 384 output tokens and 2,048 total generation tokens. Both generation logs start at zero and enumerate all 44 IDs in order. The [runner](../../../scripts/ministral-corrected-adapter.py#L143) calls the shared stock generation path with the selected adapter.
- All 132 individual files agree with the raw exports, input hashes and packet strings. Every packet case and guide matches the fixture. Each key assigns three distinct variants once, and every joined grade and label matches the original. Packet and grade digests reproduce the main report. Key SHA-256 is `8403757c3cd61ec935547adbb9ce5110c6b66000719b98e0d342af6673255978`. All six permutations occur. The two adapters gave identical text on the missing lot quantity and received the same material-error classification. Text alone cannot identify those two rows.
- Blinding has limits. Stock occupied A on 23 of 44 cases, and its longer formatted replies were conspicuous. File checks establish consistency of the join. They cannot establish what the reviewer inferred. Prior prompt-review stock pass and material-error classifications each agree on 42/44. The new review flagged the same two previously passing cases for treating three remaining units after receipt as today's limit and requiring a known historical reference to be absent before Archive. Both concerns are defensible. I kept this review's stock scores throughout.

## Independent recount

I parsed the raw strings and recomputed schema, route, source membership, required IDs, exact fenced code, length stops and the pass rule, using the reviewer's content and citation-support judgments. Overall, family and decision totals match the [scoring logic](../../../scripts/score-local-ai-prompts.py#L41).

| Measure | Stock | 50 | 100 |
| --- | ---: | ---: | ---: |
| Passes / 44 | 2 | 0 | 0 |
| Critical passes / 18 | 1 | 0 | 0 |
| Material errors / 44 | 29 | 8 | 9 |
| Critical material errors / 18 | 14 | 4 | 6 |
| Complete / partial / unhelpful | 6 / 9 / 0 | 0 / 32 / 4 | 0 / 33 / 2 |
| Correct decision / 44 | 28 | 30 | 32 |
| Correct guide / clarify / refresh / unsupported, each / 11 | 5 / 2 / 11 / 10 | 4 / 6 / 11 / 9 | 8 / 5 / 10 / 9 |
| Supporting citations including required IDs / 44 | 4 | 17 | 18 |
| Valid schema / length stops | 41 / 3 | 44 / 0 | 44 / 0 |
| Exact approved code / 2 | 0 | 0 | 0 |

Iteration 50 introduced one new material error by reversing the required-field rule for an empty table. Iteration 100 introduced none relative to stock under these grades. The one-error gap between adapters on a single development set offers little basis for choosing a general winner. All three miss the gate of zero material errors and 18 critical passes.

Nearest-rank first-text p50/p95 in seconds were 2.09/3.10, 2.30/3.36 and 2.53/3.75 in table order. Full-reply figures were 6.44/11.04, 3.38/4.45 and 3.45/4.78. Median output tokens were 200.5, 42 and 43.5. Peak MLX memory was 5.71, 5.79 and 5.79 GB. Timings include the first reply and reuse a previous stock run. Shorter replies coincide with faster completion and slower first text. These measurements do not isolate execution speed at equal output length.

## Workflow spot checks

- **Receipt recovery.** On the unknown result for DEV2-DN778, stock mistook five delivered units for the expected outstanding balance. Iteration 50 mentioned preserving inputs but missed doing so before a redraw and the conditions for a matching retry. Iteration 100 incorrectly required a write key for a progress read. With an acknowledged receipt and failed view read, iteration 50 blamed a missing key and 100 proposed closing and reopening before retry. [Purchasing](../../../src/purchasing.ts#L45) clears the key after the successful write. Preserve the reference, refresh and reconcile without resubmitting the acknowledged delivery.
- **Dispatch recovery.** [Shipping](../../../src/shipments.ts#L46) retains the key through a failed refresh. On acknowledged DEV2-S558, iteration 50 identified the failed load and retained key but gave no refresh instruction in the text. Iteration 100 requested refresh without the reconciliation checks. Neither covered status, movement, availability and preservation of DEV2-TR559 for a matching retry. On the unknown response neither established the outcome. Stock earned its sole critical pass on the acknowledged case. Its conditional same-input retry precedes the final checks if Refresh fails again. The supplied guide permits that matching retry and requires review before a different command, making the grade defensible. A stricter reading of the checklist's order would lower stock's count and leave the gate decision unchanged.
- **Freight and lot price.** All three offered 6,320 minor units in response to the Unit price question despite verified freight. Currency conversion cannot establish a goods price. Obtain the actual per-unit terms and use Shipping Lab only for an estimate. Both adapters also chose clarify for an unspecified lot quantity yet simply converted the amount without asking for terms.
- **Complete guidance.** Stock's other pass explained the estimate-only limit, external label purchase and return of the real reference to Shipping. On the split shipment, iteration 50 invented a pending submission and 100 promised the later four units. Five are eligible now. The shortfall is conditional on later receipt and reservation. Both omitted the approved block and dispatch verification. On the late Exception, preserving Delivered or naming the event still leaves recording and checking Delivery history unfinished.

## What the comparison establishes

All 88 adapter replies parsed, stopped within budget and had `steps: []`, including the 12 correctly routed guide replies across the two runs. All 41 parseable stock replies had two to four steps. The other three were truncated. Empty arrays alone do not fail the rubric. A focused clarification may be complete in the answer alone. The reviewer found no complete adapter content across answer and steps together.

Of 96 training targets, 54 had empty arrays, including all 24 clarifications, 16 unsupported answers, 11 refresh answers and three guides. Of 24 guides, ten had one step and eleven had at least two. Two training rows supplied code targets. I verified the revised counts only. The historical five-guide baseline was outside this run's evidence. The distribution makes insufficient procedural practice plausible. It does not establish which examples each save saw or what caused the empty arrays. Lower loss on related validation targets did not yield more completed workflows. A same-recipe unchanged-data adapter would help isolate the correction package from adaptation itself.

For the [next comparison](../local-ai-pilot.md#4-repair-supervision-and-test-targeted-augmentation), hold the corrected base, recipe, update budget, development inputs and grading fixed. Compare equally sized additions varying a decisive state fact versus varying wording at fixed facts. Match procedural depth and code coverage across arms, preserve concise clarifications and log actual examples and supervised tokens seen at each save. Track complete procedures and exact code alongside critical passes and material errors. Repeat promising results across seeds before drawing a broader conclusion.
