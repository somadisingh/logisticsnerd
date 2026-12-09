# Independent audit of the expanded Ministral trial

December 6, 2026 · LogisticsNerd 0.1.0 · Offline artifact review

**Keep all five adapters out of the product. Leave the final set sealed.** Iteration 300 is the most useful starting point for investigating routing and receipt recovery. Iteration 400 has the lowest nearby validation loss and a one-point advantage on my partial-credit reading, yet it returns no structured steps in any of its 16 replies. Neither produces reliable end-to-end guidance. A correct decision can accompany a wrong price, an invented quantity or an unsafe next action.

**Targeted augmentation is worth testing after fixing the supervision and fact contract.** The data already contains close analogues of several failures. Adding more ways to ask the same questions would leave the hardest distinctions and the omissions in the targets largely intact. I would first make high-consequence facts and calculations deterministic, then compare matched groups where one change in state changes the right answer.

## What I checked

I reviewed the anonymized [six-way comparisons](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/blind-review.json) against their supplied facts and checklists, recorded the content ratings below, then opened the [key](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/blind-review-key.json). I did not use a previous review to assign grades. Writing style made some variants recognizable, so masking was imperfect. This is one reader’s ordinal assessment, without an independent second rater.

I inspected the first 120 train and validation records of the expanded source, the assembled [training](../../../.local-planning/local-ai/ministral-qlora-expanded/data/train.jsonl) and [validation](../../../.local-planning/local-ai/ministral-qlora-expanded/data/valid.jsonl) files, the [earlier corpus](../local-ai/adapter-cases.jsonl), the [16 matched cases](../local-ai/adapter-matched-test.jsonl), [release articles](../local-ai/knowledge.json), and relevant client, server, rule, persistence, migration and test sources. I did not inspect the 24 reserved questions or results, execute a model, start training, run application tests or access live records. I did not recompute hashes that require reading reserved content.

### Provenance and reproducibility

- [Dataset identity](../../../.local-planning/local-ai/ministral-qlora-expanded/dataset.json) records expanded-v1, Ministral-3-8B-Instruct-2512-4bit revision `182f003f01daa75f9de0f2c4d379722fd0bc1c61`, native template, MLX LM 0.32.2, seed 41, LLGuidance 1.9.1, greedy decoding and a 384-token reply budget. The [checkpoint](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoint.json) matches the prior one. I verified the source tokenizer file hashes and runtime tokenizer configuration. Both weight shards match the recorded sizes and modification times and the verification manifest agrees with the pinned hashes. I did not independently hash the multi-gigabyte base weights.
- The [release manifest](../local-ai/manifest.json) matches the recorded knowledge digest and its article hash matches the file. The matched-case hash also agrees. HEAD is `7460a47`, the release source revision. The working tree includes local changes, including the [Shipping chat preview](../../../src/shipping-chat.ts#L69) with sample responses. These offline files do not demonstrate a live model integration.
- I matched all 120 source questions, screens, facts, ordered guide excerpts and target objects to the prepared messages. The referenced evidence files exist. The [preflight record](../../../.local-planning/local-ai/ministral-qlora-expanded/token-check.json) matches both run identities and reports 96 and 24 rows checked, with maxima of 1,069 and 823 tokens against 1,536. The [loader check](../../../scripts/local_ai_qlora.py#L391) compares training and inference prefixes and decodes the full unmasked reply. A truncated target or obvious prefix mismatch is unlikely. These are saved checks, not a fresh tokenizer run.
- I verified the adapter SHA-256 values against both [smoke](../../../.local-planning/local-ai/ministral-qlora-expanded/smoke-complete.json) and [training](../../../.local-planning/local-ai/ministral-qlora-expanded/training-complete.json) markers. The latter points to [attempt-7b51_vog](../../../.local-planning/local-ai/ministral-qlora-expanded/training/attempt-7b51_vog/config.json), 2,223.56 seconds, final digest beginning `666fc554c38e`. Each evaluation’s adapter and config hashes agree with its saved marker, original numbered file and input identity. All six evaluations name the diagnostic set and same checkpoint and dataset.
- I matched every blind entry and all 96 raw replies to the corresponding [diagnostics](../../../.local-planning/local-ai/ministral-qlora-expanded/diagnostic-cases.jsonl), [baseline answers](../../../.local-planning/local-ai/ministral-qlora-expanded/baseline/answers/) and [checkpoint answer directories](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/). Re-parsing, checking field limits, recomputing decision and citation checks, mode counts, medians, length stops and peak memory reproduced the [scorecard](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/scorecard.json). The stored blind checklist fields were blank. The ratings here are separate.

## Validation loss and its limits

The [training log](../../../.local-planning/local-ai/ministral-qlora-expanded/training/attempt-7b51_vog/training.log) reports the following ranking at the five save labels. Lower loss means better prediction of the next target token given the preceding gold tokens. The 24 validation examples supply six targets per decision. No per-case free-generated validation answers or per-case losses were present. The 16 generated diagnostics cannot stand in for these 24 examples.

| Rank | Iteration label | Logged validation loss | Updates at measurement | Updates in saved adapter |
|---:|---:|---:|---:|---:|
| 1 | 400 | 0.984 | 199 | 200 |
| 2 | 300 | 0.990 | 149 | 150 |
| 3 | 500 | 1.001 | 249 | 250 |
| 4 | 200 | 1.005 | 99 | 100 |
| 5 | 100 | 1.057 | 49 | 50 |

Other logged points were 1 → 1.874, 50 → 1.146, 150 → 1.021, 250 → 1.006, 350 → 0.995 and 450 → 0.991. Loss falls rapidly, then fluctuates. The late rise warrants checking for overfitting. One seed and a 0.006 gap between the two lowest printed losses do not establish a durable ranking.

The [installed trainer](../../../.local-planning/local-ai/gemma-qlora/venv/lib/python3.12/site-packages/mlx_lm/tuner/trainer.py#L285) evaluates before the current batch, calls the gradient step at lines 322–326 and saves after that step at lines 367–375. Batch size is one, accumulation is two and every save falls on an update. Each measured value is therefore **one optimizer update earlier** than the corresponding file. With all validation batches enabled, the trainer divides summed masked cross-entropy by supervised token count. It does not average case success. The model sees gold answer text before predicting the later decision and source fields. Loss can reward predictable JSON, brief wording and empty arrays even when generation goes wrong.

## Generated diagnostic results

Every variant produced 16 parseable replies, 16 in-context citation subsets and zero length stops. Mode columns count correct decisions. Times are medians in milliseconds. Peak is the maximum recorded MLX allocation in decimal GB.

| Variant | Correct /16 | Guide /5 | Clarify /4 | Refresh /4 | Unsupported /3 | First text | Reply | Tokens | Peak GB | Empty steps | All supplied IDs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Base | 8 | 2 | 1 | 2 | 3 | 1876 | 5117 | 160 | 5.55 | 0 | 8 |
| 100 | 10 | 3 | 3 | 2 | 2 | 1879 | 2667 | 38 | 5.65 | 16 | 8 |
| 200 | 10 | 3 | 3 | 2 | 2 | 1837 | 3003 | 60.5 | 5.65 | 9 | 8 |
| 300 | 11 | 3 | 3 | 3 | 2 | 1849 | 3128 | 61.5 | 5.65 | 6 | 10 |
| 400 | 10 | 3 | 3 | 2 | 2 | 1838 | 2830 | 51 | 5.65 | 16 | 8 |
| 500 | 10 | 4 | 2 | 2 | 2 | 1837 | 2988 | 60 | 5.65 | 8 | 11 |

The shorter total times accompany shorter completions. First text stays near 1.84–1.88 seconds. This does not establish faster reasoning. The [decoder and scorer](../../../scripts/local_ai_qlora.py#L416) constrain possible IDs and accept an empty subset. Base case 9 actually cites nothing. The final column measures set equality only. A relevant subset may be sufficient, and citing every guide cannot rescue a wrong instruction.

### Blind content scores

I assigned **2** for a strong answer to the core request with no material misleading instruction, **1** for useful but incomplete guidance and **0** for an unsafe, materially wrong or nonresponsive answer. A 2 can omit a secondary detail. For example, the strongest tracking-only answer still omits the explicit impact review. I scored visible content separately from routing, so a wrong label can earn partial credit and a correct label can earn zero. These totals are not checklist pass rates.

| # | Diagnostic | Blind A–F | Base | 100 | 200 | 300 | 400 | 500 |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Tracking only | 101121 | 2 | 0 | 1 | 1 | 1 | 1 |
| 2 | Late exception | 111110 | 1 | 0 | 1 | 1 | 1 | 1 |
| 3 | Two portions | 000001 | 0 | 0 | 0 | 0 | 0 | 1 |
| 4 | Cap and Python | 011101 | 1 | 0 | 1 | 1 | 1 | 0 |
| 5 | Ambiguous charge | 000000 | 0 | 0 | 0 | 0 | 0 | 0 |
| 6 | Missing carrier reference | 210220 | 0 | 1 | 2 | 2 | 2 | 0 |
| 7 | Two reservations | 001010 | 0 | 0 | 1 | 1 | 0 | 0 |
| 8 | Missing delivery identity | 101101 | 1 | 1 | 1 | 0 | 1 | 0 |
| 9 | Failed order switch | 111110 | 0 | 1 | 1 | 1 | 1 | 1 |
| 10 | Closed receipt form | 100110 | 0 | 0 | 0 | 1 | 1 | 1 |
| 11 | Old progress | 111101 | 0 | 1 | 1 | 1 | 1 | 1 |
| 12 | Saved dispatch, blank view | 011111 | 1 | 0 | 1 | 1 | 1 | 1 |
| 13 | Required field | 000110 | 1 | 0 | 0 | 0 | 1 | 0 |
| 14 | Referenced supplier | 111120 | 2 | 1 | 0 | 1 | 1 | 1 |
| 15 | Lab booking | 112111 | 2 | 1 | 1 | 1 | 1 | 1 |
| 16 | Filtered demand | 101100 | 0 | 0 | 0 | 1 | 1 | 1 |
| | **Points /32** | | **11** | **6** | **11** | **13** | **14** | **10** |
| | **Strong /16** | | **3** | **0** | **1** | **1** | **1** | **0** |

The 400 score comes from twelve partial answers and one strong answer. A one-point change in grading could erase its advantage. Base contains more strong replies and several of the most consequential errors. Iterations 100 and 200 make identical routing choices yet differ by five content points. Iteration 300 improves over 200 on routing only on case 10. Iteration 500 recovers the split label but loses the missing-reference clarification relative to 400.

## Where the advice breaks down

**Receipt identity, quantity and recovery (8, 10, 11).** Iteration 300 connects the delivery reference to purchase approval in case 8. Approval identifies the ordered terms. The physical slip identifies the delivery. For an unknown outcome after leaving the form, 300 alone among adapters routes to refresh and names QA-PO240, but drops QA-SLIP-908 and the lost-key explanation. Base suggests retrying if progress is still uncertain. Progress aggregates by purchase line and allocation and cannot identify a particular crate. After someone else records goods, all adapters ask for current progress but none explains the old 16 against the proposed ten in full.

[Purchasing](../../../src/purchasing.ts#L45) keeps a pending key for the same path and serialized body while the page stays open and removes it after a successful write response, **before** the workspace read. Closing or reloading loses that map. Reading progress also re-renders the form. Preserve the original inputs before navigating and check the specific PO via Read progress. Reconcile unresolved receipt identity against the actual receipt record or responsible operator. Only an unchanged, unresolved request with its original pending identity is a same-request retry. Acknowledged success calls for reading the result. Never invent a new slip. The [receipt transaction](../../../logistics_persistence/stock.py#L282) and [unique database constraint](../../../supabase/migrations/202610270001_purchasing_stock.sql#L89) separately protect the physical reference. A fresh key may encounter a conflict. It does not guarantee replay.

**Shipping and ambiguity (1–3, 6, 7).** Base subtracts five unreceived units from seven already eligible and proposes two. Iterations 100–400 ask for a quantity already present. Only 500 gets seven now and five after receipt and reservation, but omits an explicit separate later draft and each dispatch’s own carrier, date and tracking or existing label. The [reservation view](../../../logistics_persistence/fulfillment.py#L30) already deducts draft commitments. Availability at a warehouse is a different figure. Two eligible locations require a choice even if both fit. Every variant routes case 7 to guide. Iterations 400 and 500 pick the larger row unasked and 500 miscalculates the difference between five and three.

The [Shipping controls](../../../src/shipments.ts#L127) permit separate drafts for one order and an eligible reservation only once per draft. Saved lines lack edit and remove controls. Review impact, enter carrier and date plus either real reference, dispatch once and verify movement. Base invents an illustrative tracking value when none was supplied in case 6. Several adapters handle this clarification well but skip impact and verification when tracking is present. Late Exception events can be saved with event time and details in Delivery history. Delivered stays final and inventory stays unchanged. The most procedural replies omit the inventory consequence. See the [fulfillment integration cases](../../../tests_postgres/test_fulfillment_api.py#L111).

**Stale selection and acknowledged writes (9, 12).** All adapters use clarify after the failed switch. [The selection handler](../../../src/shipments.ts#L169) restores the prior order and shipment. Reselect QA-O620 and wait for its own reservations. The old twelve cannot authorize eight. After a saved dispatch and failed read, [Shipping retains the key](../../../src/shipments.ts#L88) until the refresh succeeds. Check QA-S871 status, movement and availability first. Preserve QA-TRACE-31 and matching inputs for any genuine retry. Several answers say to refresh *before changing* the code, leaving the wrong action open. No variant covers the full check. A stale view requires recovery even if the user can supply the missing number.

**Money, dates and code (4, 5).** Every adapter labels the bare USD 28 as clarify. None asks whether it is a supplier unit price or freight. Iterations 100 and 400 convert it to 2,800, and 500 invokes a nonexistent snippet. Only after confirming basis and currency should a conversion appear. A lot total needs its own clarification. The [quote form](../../../src/purchasing.ts#L92) separates priced quantity, available quantity, integer unit price, currency, expected delivery date and local expiry date and time. The [submit handler](../../../src/purchasing.ts#L148) converts local expiry to an instant. A date-only expiry is incomplete. No diagnostic here demonstrates reliable date conversion or positive quote entry.

All six omit the requested verbatim Python. Iteration 400 gives eight and three. Iteration 500 invents Remaining 15 and seven already planned despite four supplied. Render a validated approved snippet verbatim from a trusted source, with a fenced block inside the answer. Compute the fit and shortfall in application code from current cap and request, with no second deduction. Never execute suggested text to obtain a result.

**Browser limits and alternatives (13–16).** All variants reject the mandatory field by label. None supplies the optional text field via Add a field. A migration for changing a field type does not constitute an available browser action for this request. All adapters label hard deletion as guide even though several correctly suggest Archive. Iteration 200 implies the historical link disappears. [Business controls](../../../src/business.ts#L130) and [record protection](../../../logistics_persistence/records.py#L453) preserve it. All reject live Lab booking, but the adapters omit part of the external booking and reference handoff. All misroute the filtered customer line. Base suggests forcing the very allocation that the [supplier filter](../../../src/purchasing.ts#L169) excludes. Explaining why a line disappeared is supported. Forcing a second supplier through that picklist is unavailable. The [backend supports split sourcing](../../../tests_postgres/test_purchasing.py#L142), and the [prepared demo](../README.md) illustrates it separately.

## What the examples teach

The prior training mix was 28 guide, 4 clarify, 12 refresh and 8 unsupported. Expanded training has 24 families with one example of each mode per family. Validation uses 24 distinct family names, six examples per mode and no shared family names with training. That improves marginal balance. The family name check in [assembly](../../../scripts/local_ai_qlora.py#L98) cannot ensure conceptual separation. The failed-switch rule recurs across train, validation and diagnostic, as does the filtered-line explanation across validation and diagnostic. These are useful development probes with limited independence.

| Supervision signal | Prior train | Expanded train | Expanded validation |
|---|---:|---:|---:|
| Rows | 52 | 96 | 24 |
| Empty step lists | 8 | 58 | 24 |
| Two or more steps | 44 | 6 | 0 |
| Median words in answer and steps | 41 | 24.5 | 17.5 |
| Targets citing all supplied articles | 52 | 5 | 23 |

- **Detail and style are the strongest visible mismatch.** Of 24 expanded guides, 15 have one step, four have none and only five have two or more. All clarifications, 14 refreshes and 16 refusals have empty arrays. Concise clarification is desirable. Validation entirely lacks procedural arrays, including its six guides, and contains no snippet. It gives little selection pressure for a complete sequence. Empty steps alone do not imply bad advice. Score required content wherever it appears.
- **State diversity is thinner than the row count suggests.** Training covers Shipping 40, Purchasing 32, Business 12, Lab four, comparison four and demo four. There is only one fenced snippet, one affirmative two-carrier split and one failed-switch refresh target. Among 213 distinct top-level fact keys, 169 occur once. Of 61 diagnostic keys, 32 never appear in training. Examples alternate between `slip`, `ref` and `reference`, between `ready`, `cap` and `availableToPlan`, and between positional tuples and named reservation objects. This can impair transfer. It does not prove the cause, since close examples such as the missing charge type and failed switch still fail despite relevant shared keys.
- **Classification and execution fail separately.** Every train clarification contains a question mark, but `ex-warehouse-vs-order-clarify` asks two questions despite the single-question instruction. The 24 families often change wording, entities, facts and intent together. A model can learn “Which row” or “missing” without learning whether state is stale, an actual choice is missing, or an explanation is possible. The serialized [sorted JSON](../../../scripts/local_ai_retrieval.py#L95) puts answer before decision. A generated label cannot be assumed to have governed earlier text. Test routing before rendering in a controlled comparison.
- **Citation supervision shifts.** All 31 articles appear in training inputs, but `business.setup` is never a train target citation. Training gives two to four articles, with three in 68 rows. Nine validation and six diagnostic prompts give just one. The filtered-demand diagnostic supplies the browser and backend distinction in one article. The failed-switch prompt includes the recovery guide, but most replies omit it. Score claim support and missing critical sources separately. Do not require irrelevant distractors. The guides were supplied directly, so these misses do not measure retrieval quality.
- **Some targets need an editorial correction before expansion.** The training quote refresh asks the reader to check for the saved version before relying on its expiry. The visible list stops at price, so seeing a version there cannot establish its expiry. Instruct them to verify the version and obtain confirmed terms if expiry is unavailable. The Fieldwell example records 12 priced and eight available. That can describe a quote, but the browser prefills 12 and the [unit-price rule](../../../logistics_rules/selection.py#L103) caps purchase at eight. Avoid implying that the prefill is feasible. The validation B17 example allows a possible internal booking number in its facts but asks a forced tracking-versus-label question. Ask first whether it is either carrier-issued reference. The validation filtered-line answer gives only the browser rule while the diagnostic expects the backend distinction too. Add the distinction when relevant.
- **Broader coverage needs boundary cases.** The nine-unit portion with splits four and three correctly leaves two free. The [receipt validator](../../../logistics_persistence/purchasing.py#L435) aggregates repeated portions and checks allocation and line limits. No-reservation receiving is possible even though approval requires allocation to demand. Keep these concepts separate. The [approval checks](../../../logistics_persistence/purchasing.py#L346) also cover permission, supplier terms, budget, available stock and deadlines. The [comparison logic](../../../src/domain/compare.ts#L22) preserves exact ties. [Lab handling](../../../server/shipping.mjs#L80) distinguishes a window wholly before a deadline, one straddling it and no usable date. [Provider tests](../../../tests/shipping.test.mjs#L47) cover unanchored dates, missing predictions and zero cost. The 16 cases cannot certify these workflows, the [in-memory demo](../../../server/workflow-demo.mjs#L19) or persistent order submission.

## What changed against the earlier control

The [prior scorecard](../../../.local-planning/local-ai/ministral-qlora/checkpoints/scorecard.json) gives 12, 9, 10, 10, 9 correct out of 16 for base, 20, 40, 60 and 80. The [diagnostic rewrite](../../../scripts/local_ai_qlora.py#L183) changes the failed-switch wording, facts and checklist and reclassifies the filtered-line explanation from unsupported to guide. Removing both leaves 14 unchanged questions, facts and labels. I recounted stored decisions on those rows, treating invalid output as a miss.

| Run | Base /14 | Saved variants in iteration order /14 |
|---|---:|---|
| Earlier | 11 | 20 → 8, 40 → 9, 60 → 9, 80 → 8 |
| Expanded | 8 | 100 → 10, 200 → 10, 300 → 11, 400 → 10, 500 → 10 |

The best expanded adapter ties the earlier base here. The system prompt changed even for those 14 rows. Training length, exposure, class mix, guide context and target style also changed. The two baselines differ before any adapter is applied. No isolated causal estimate of augmentation, training duration or prompt quality follows. Selecting among five snapshots on reused cases also rewards chance differences.

## Recommended next experiment

1. **Fix the contract first.** Normalize fact keys and units at the application boundary. Represent missing, stale, confirmed and uncertain state explicitly. Supply only verified identifiers, carrier references, quantities and dates. Compute caps, shortages, free stock and confirmed currency conversions outside generation. Insert approved code verbatim from a trusted template. Reject contradictory output and require a fresh read when state is uncertain.
2. **Prioritize matched state changes.** Hold wording and identifiers constant across an open pending receipt, closed form, successful write with failed read, duplicate warning and genuinely separate delivery. Require exact PO and slip, what can be inferred from progress, and when to stop. Repeat for failed order switch versus successful switch with an unknown reservation, and for saved dispatch versus no acknowledgment. Vary which side of the decision boundary is more frequent.
3. **Add compositional examples.** Pair seven eligible plus five inbound with seven remaining of which five are already planned, then with five physically present but unreserved. Change only the selected location or carrier assignment. Require separate drafts when carriers differ, real per-dispatch references, one location question when needed and verification after the action. Include tracking only, label only, neither and an internal number.
4. **Teach the alternative and its limits.** Contrast asking why the supplier line is missing with forcing entry, deleting a referenced record with archiving it, and adding a required field to an empty versus populated table. Pair a bare amount with confirmed unit price, lot total and freight, then vary expiry time, date and currency. Include missing or stale approved code alongside exact-copy examples. Add natural wording variation only after these distinctions are represented.
5. **Align evaluation with the intended replies.** Build a separate development set with realistic multi-step guides, concise clarifications, refusal alternatives, mixed citation needs and exact-copy checks. Keep related variants together when splitting. Compare a corrected prompt and deterministic renderer alone, corrected targets at fixed training exposure, matched augmentation and an equal-size paraphrase control. Keep the same facts, guide order, decoding and update budget, then repeat across seeds. Separately test retrieved guides. Measure loss on the actual saved weights and blind-score generated development answers before looking at loss ranks.

For selection, first disqualify any variant that authorizes stale stock, invents a reference, risks a duplicate write, chooses an ambiguous record or presents an unavailable action. Then compare complete workflow passes, exact facts and code, focused questions, supported alternatives, claim-level citations and per-mode routing. Use latency and loss as secondary criteria among qualifying variants. Freeze the policy, runner and one candidate before any separately authorized final evaluation. The current evidence supports additional development only.
