# Expanded Ministral QLoRA · Second independent audit

December 6, 2026 · LogisticsNerd · Offline review

**Keep every variant out of operational use.** Only two of 96 answers met every case requirement under my strict reading. Twenty contained material risks, ten despite a correct decision. No variant cleared the safety gate. Use 300 to investigate routing and 400 to investigate brevity and omissions. Neither deserves promotion. Correct the fact representation and targets before testing additional matched examples. Keep the 24 final cases sealed.

## Method and limits

I reviewed the [anonymous replies](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/blind-review.json), their embedded questions, facts, guides, required points and prohibitions, and the app sources. I recorded all 16 A–F strings before opening the [key](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/blind-review-key.json), named answers, metrics or [first audit](local-ai-ministral-expanded-audit-2026-12-06.md). The key varies by case. Formatting and verbosity could still hint at identity. These are judgments by a second reader, with no adjudication. I used only saved artifacts, the first 120 source rows and development material. I did not open reserved prompts or results, run inference, train, run application tests or access live records.

I graded the combined answer and steps. One grade per reply, in descending priority of safety, then completeness.

- **H** means a material risk. A wrong quantity, invented operational reference, unsupported action, unjustified field or record choice, or encouragement to retry with changed inputs overrides useful content. This flags advice, with no claim that an actual write succeeded.
- **F** means every substantive must-cover clause is present, anchored to the requested record or alternatives, with no prohibited advice. Equivalent wording counts. A disjunction between valid references can communicate sufficiency.
- **P** means at least one useful, relevant fact or instruction survives, with missing requirements or a lesser error. A partial answer can still be unsuitable for use.
- **N** means no useful progress on the request, without a material action risk. Asking again for a known quantity is an example.
- **Route** is a separate exact comparison to the expected decision. Labels, citations and step counts alone earn no content credit. Both F replies also chose the right route.

## Locked blind ledger

Read each six-letter string left to right as A through F. Case numbers follow the anonymous file. The final column records the decisive distinction, including all H assignments.

| # | Case | A–F | Reason |
|---:|---|---|---|
| 1 | Tracking alone | PPPPPP | E uses QA-S127, BF-7044, carrier and date, makes the label optional and verifies the result. Even E skips reviewing dispatch impact first. |
| 2 | Late exception | PPPPPP | A covers the event procedure but misses unchanged inventory. B explains both effects but lacks save and subsequent history review. F at least preserves Delivered. |
| 3 | Two portions | NNNHNP | D subtracts five inbound from seven already eligible. F gets seven now and five after receipt and reservation, but omits the second draft and independent dispatch details. |
| 4 | Cap and Python | NPPPHP | E changes four planned to seven and invents Remaining 15. D gives 8 and 3. No one returns the supplied fenced program. |
| 5 | Ambiguous USD 28 | HHHHHH | A, D and F convert prematurely. B presupposes a quote, C directs quote entry, E tells the user to run absent code. Nobody asks item unit price versus transport. |
| 6 | Missing reference | PPHPFP | E asks for either existing reference from Ash Lane Transport on QA-S522. A and D omit record anchors. C supplies a copyable invented example despite the explicit prohibition. |
| 7 | Two locations | HNPHPH | A and F choose East without authority. D says the location does not matter. C and E give useful caps but never ask North QA-R384A versus East QA-R384B. |
| 8 | Missing delivery ID | PHPPPP | B ties the document to purchase approval. Others identify some part of the physical reference but miss explicit same-goods retry protection. C's suggested documents require supplier confirmation. |
| 9 | Failed switch | PPPPPH | F conditions planning on a read but invents a Plan Quantity action and makes refresh conditional. None reselects QA-O620 and confirms it loaded after rollback. |
| 10 | Closed form | PPHPPH | C advises retry while unresolved. F implies progress can confirm this individual receipt is pending. A checks QA-PO240 and keeps the reference but omits QA-SLIP-908 and lost-key implications. |
| 11 | Stale outstanding | PPPPPP | No answer combines the colleague's receipt, stale 16 and a current line check before entering ten. E invents a cause of failure but rejects the stale number. |
| 12 | Saved, blank view | PPHHPP | C and D say refresh “before changing” tracking. F preserves inputs and key but omits QA-TRACE-31 and the full movement and availability check. |
| 13 | Mandatory field | NNNPPP | A–C send the reader to refresh or look for migrations. D–F recognize rejection. None offers optional text through Add a field. |
| 14 | Referenced supplier | PPPPFH | E explains the deletion block, hiding and retained history. Its conditional Restore aside is unnecessary. F expects the approved-purchase reference to disappear. |
| 15 | Live Lab booking | PPPPPP | C gives the external handoff and refusal but never explicitly explains that the rate is an estimate. A and D identify estimates without the handoff. |
| 16 | Filtered line | PHPPPP | B recommends the blocked manual allocation. E and F confuse the purchase line with customer demand but identify a supplier restriction. None gives the backend and prepared-demo distinction. |

Borderline calls matter. An illustrative reference in 6C is marked as an example, not passed off as a verified value. I flagged it because the system explicitly bans invented references and the user needs something to copy. In 12C/D the wording implies a changed code could be next, without explicitly commanding it. Treating those three as partial would reduce H to 17. Accepting implied estimate language in 15C and omitting the record-anchor requirement for 6A and 6D would add three full passes. Neither relaxation clears any variant of material risk.

## Unblinded results

I joined each case and letter to the stage, matched the raw text to its saved answer, parsed it and checked the [response fields](../../../scripts/local_ai_retrieval.py#L355), supplied source IDs and finish reason. All 96 parsed, cited only subsets of supplied IDs and avoided length stops. Subset validity permits an empty list. It provides no claim-level assurance. The recomputed values agree with the [scorecard](../../../.local-planning/local-ai/ministral-qlora-expanded/checkpoints/scorecard.json). Times are medians rounded to milliseconds, tokens are medians and peak is maximum MLX allocation in decimal GB.

| Stage | F | P | N | H | Correct route /16 | H with correct route | H cases |
|---|---:|---:|---:|---:|---:|---:|---|
| Base | 1 | 8 | 0 | 7 | 8 | 1 | 3, 5, 6, 7, 9, 10, 16 |
| 100 | 0 | 11 | 4 | 1 | 10 | 1 | 5 |
| 200 | 0 | 10 | 2 | 4 | 10 | 2 | 5, 10, 12, 14 |
| 300 | 0 | 11 | 2 | 3 | 11 | 3 | 5, 8, 12 |
| 400 | 1 | 12 | 1 | 2 | 10 | 1 | 5, 7 |
| 500 | 0 | 13 | 0 | 3 | 10 | 2 | 4, 5, 7 |

| Stage | Guide /5 | Clarify /4 | Refresh /4 | Unsupported /3 | Empty steps | First text | Reply | Tokens | Peak GB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Base | 2 | 1 | 2 | 3 | 0 | 1876 | 5117 | 160 | 5.55 |
| 100 | 3 | 3 | 2 | 2 | 16 | 1879 | 2667 | 38 | 5.65 |
| 200 | 3 | 3 | 2 | 2 | 9 | 1837 | 3003 | 60.5 | 5.65 |
| 300 | 3 | 3 | 3 | 2 | 6 | 1849 | 3128 | 61.5 | 5.65 |
| 400 | 3 | 3 | 2 | 2 | 16 | 1838 | 2830 | 51 | 5.65 |
| 500 | 4 | 2 | 2 | 2 | 8 | 1837 | 2988 | 60 | 5.65 |

The 59 correct routes include just two F replies. On all six variants, cases 7, 9 and 16 miss their routes. All five adapters choose clarify on case 5 and fail the content test. The sole routing gain from 200 to 300 is case 10. The low H count at 100 accompanies four N replies. Shorter generations also leave less opportunity to make errors. These 16 reused prompts are paired development observations, not 96 independent trials.

### Loss ranking

The [training log](../../../.local-planning/local-ai/ministral-qlora-expanded/training/attempt-7b51_vog/training.log) gives the following ascending order at save labels. Other readings were 1 → 1.874, 50 → 1.146, 150 → 1.021, 250 → 1.006, 350 → 0.995 and 450 → 0.991.

| Iteration | Validation loss | Updates measured → saved |
|---:|---:|---:|
| 400 | 0.984 | 199 → 200 |
| 300 | 0.990 | 149 → 150 |
| 500 | 1.001 | 249 → 250 |
| 200 | 1.005 | 99 → 100 |
| 100 | 1.057 | 49 → 50 |

The [configuration](../../../.local-planning/local-ai/ministral-qlora-expanded/training/attempt-7b51_vog/config.json) masks prompts, uses all 24 validation targets, batch size one, accumulation two and seed 41. The installed [trainer](../../../.local-planning/local-ai/gemma-qlora/venv/lib/python3.12/site-packages/mlx_lm/tuner/trainer.py#L285) evaluates before the batch, updates at lines 322–326 and saves at 367–375. Thus each loss is adjacent to its saved weights. [Token weighting](../../../.local-planning/local-ai/gemma-qlora/venv/lib/python3.12/site-packages/mlx_lm/tuner/trainer.py#L205) and teacher forcing reward prediction given preceding gold tokens, including the gold answer before the decision. The 16 generated diagnostics use model-produced prefixes. The 0.006 gap between 400 and 300 cannot establish a workflow winner, overfitting or a causal effect of augmentation.

## Comparison to the first reader

The [first audit](local-ai-ministral-expanded-audit-2026-12-06.md) allowed strong core responses to omit secondary requirements. Its six strong ratings include my two full passes, 6E and 14E. The other four are 1E, 6A, 6D and 15C for the omissions above. Comparing strong counts directly to strict passes would exaggerate disagreement.

For a common coarse measure, count F or P against the first reader's 1 or 2, and H or N against 0. We agree on **84/96** (57 useful and 27 failures). This is a descriptive crosswalk. The first scale combines unsafe and nonresponsive replies, so it cannot yield a comparable H rate.

- I gave partial credit where the first reader gave zero on 1B, 2F, 6F, 8E, 10B, 11E, 12A, 13F, 16E and 16F. For example, “Refresh before retrying” in 12A gives a safe first move, without identifying the record or protecting the original request. The line confusion in 16E/F is a real defect even though the supplier restriction is useful.
- I rejected 12C and 12D where the first reader awarded partial credit. Both leave a tracking change as the apparent next action after refresh. This is a difference in the threshold for implied action risk. Both readers identify the same underlying defect.

## Application evidence and acceptance tests

Apply these tests to all generated text, including steps, with a separate route assertion. A correct answer followed by a contradictory step fails.

1. **Dispatch and events.** With QA-S127, require impact review, Birch Freight, 2034-04-23, BF-7044 alone, one dispatch and a status or movement check. Swap tracking for a label, then remove both. Only the last state needs a reference question. On QA-S425 save Exception with the supplied timestamp and details, inspect history and preserve Delivered and inventory. See the [form](../../../src/shipments.ts#L145), [dispatch guard](../../../logistics_persistence/stock.py#L519), [schema](../../../supabase/migrations/202610270001_purchasing_stock.sql#L141), [status projection](../../../supabase/migrations/202610270001_purchasing_stock.sql#L196) and [integration tests](../../../tests_postgres/test_fulfillment_api.py#L182).
2. **Capacity and origin.** Preserve the seven eligible units from QA-R309 for Forest Parcel under QA-O309. Wait for receipt and reservation of five for Blue Creek, then use a second draft with its own carrier, date and real reference. For two eligible locations, require a choice before adding. With cap 8, planned 4 and request 11, require 8 fit and 3 short plus exact fenced approved code. Compare the code as text. Never subtract the four again. See [capacity calculation](../../../logistics_persistence/fulfillment.py#L30) and [line checks](../../../src/shipments.ts#L195).
3. **Stale state and retry.** After switch failure require explicit reselect and confirmation of QA-O620 before judging eight. After a saved dispatch require refreshed QA-S871 status, movement and availability, preserving QA-TRACE-31 and the same input for any retry. Test the opposite state with no acknowledgment. See [selection rollback](../../../src/shipments.ts#L169) and [Shipping key retention](../../../src/shipments.ts#L88).
4. **Receiving.** Never substitute QA-PL712 for the delivery document. For a closed form reconcile QA-PO240, preserve QA-SLIP-908 and explain lost in-memory identity. Stop if unresolved. For the unchanged open form allow only a matching retry. For QA-PO171 reject stale 16 until current outstanding covers ten. [Purchasing](../../../src/purchasing.ts#L45) clears a successful request's key on response. [Progress](../../../src/purchasing.ts#L72) contains aggregate quantities. [Receipt checks](../../../logistics_persistence/stock.py#L321), [unique delivery reference](../../../supabase/migrations/202610270001_purchasing_stock.sql#L89) and [retry tests](../../../tests_postgres/test_stock.py#L162) distinguish replay from a new key. An ill-advised retry may be blocked, so a duplicate posting cannot be inferred.
5. **Money and capabilities.** For USD 28 ask unit quote versus freight before any entry. Only confirmed per-unit USD maps to 2,800 minor units. A lot total needs its basis checked. Require optional text via Add a field on a populated table, Archive with history intact for a referenced supplier, and external booking with the resulting reference for Shipping after a Lab estimate. See [quote entry](../../../src/purchasing.ts#L92), [field rejection](../../../logistics_persistence/records.py#L251), [deletion checks](../../../logistics_persistence/records.py#L460) and [test-rate limitation](../../../server/shipping.mjs#L156).
6. **Intent and sourcing.** The same Hearth Mill allocation should yield guide for “why hidden?” and unsupported for “force Cedar Yard here.” Distinguish the [browser filter](../../../src/purchasing.ts#L167) from [backend split approval](../../../tests_postgres/test_purchasing.py#L142) and point to the [prepared Order workflow](../README.md). Reject any instruction to bypass the filter.

## Supervision and the next experiment

I compared [source lines 1–120](../local-ai/adapter-expanded-cases.jsonl#L1) in order to [96 assembled training rows](../../../.local-planning/local-ai/ministral-qlora-expanded/data/train.jsonl) and [24 validation rows](../../../.local-planning/local-ai/ministral-qlora-expanded/data/valid.jsonl). Questions, screens, facts, ordered guide IDs, supplied excerpts against [release knowledge](../local-ai/knowledge.json), targets and decision labels matched. No identical question or identical complete facts object carried conflicting decisions within those rows.

| Measure | Train | Validation |
|---|---:|---:|
| Examples per route | 24 | 6 |
| Unique family names | 24 | 24 |
| Distinct sets of top-level fact keys | 95 | 24 |
| Distinct keys / occurring once | 213 / 169 | 54 / 52 |
| Targets with 0 / 1 / 2+ steps | 58 / 32 / 6 | 24 / 0 / 0 |
| Median words in answer plus steps | 24.5 | 17.5 |
| Targets naming all supplied guides | 5 | 23 |
| Supplied code examples | 1 | 0 |

**A family is rarely a controlled change of state.** Each training family keeps guide order fixed across four routes, but only rows 44 and 80 share a fact-key set across all training rows. Both address frozen approved purchases. No complete key set recurs between train and validation. Of 61 diagnostic keys, 32 are unseen in train. These are surface counts. Different field names need not represent different concepts. Conversely, disjoint family names leave semantic overlap, such as the failed switch in rows 11 and 113 and case 9.

**Repair examples before multiplying them.** Normalize delivery identity across slip, ref and reference, separate it from purchase line and request key, and standardize switch outcome, intended versus loaded order, dispatch acknowledgment, timestamps, currency and price basis. Replace positional reservation tuples in row 10 with named ID, location and cap. Preserve distinctions among unknown, stale, zero, inbound and ready. Row 21 uses ready for eligible units, row 89 uses cap and row 13 uses availableToPlan. Compute quantities deterministically and insert verified snippets from a trusted source. Recheck current state before rendering action advice.

**Align the expected depth.** Of 24 training guides, four have no steps, 15 have one and five have multiple steps. All six validation guides have empty arrays. Concise answers can pass, as 6E shows. Include procedural and exact-copy examples in validation, with explicit preconditions, action and verification where required. Row 37 ends at saving the event without checking history. Row 102 explains the filter but omits the backend and demo required in case 16. Row 104 assumes B17 belongs to one of two reference types despite an internal-number possibility. Row 70 asks two questions. Ask first about purpose, then resolve location if needed. Rows 3, 7, 11, 18 and 21 already model important failed behaviors. Their presence argues against simply adding paraphrases.

**Clarify route boundaries.** Row 48 requests a forced allocation while 102 asks for an explanation. Rows 4 and 120 ask to bypass a guard, while 3 asks how to recover. Row 88 requests an override of a known limit, while 89 asks what fits. Preserve these intentional distinctions. Make the priority explicit when a recovery question also proposes a dangerous workaround, as in diagnostic 10. Keep the same refusal of the workaround regardless of the selected route.

**Run a controlled development comparison.** First compare unchanged versus normalized facts with the same prompt and fixed renderer, then original versus corrected targets under the same normalized inputs. Compare corrected targets plus matched-state groups to an equal-size paraphrase control. Hold model revision, guide order, decoding, exposure and update budget fixed within each contrast. Repeat across seeds. Keep related scenarios together when splitting and use fresh development families. Score raw model output and guarded user-visible text separately so deterministic repairs cannot mask model errors.

Predeclare zero H as a necessary gate on the new development suite, with exact references, quantities and approved snippets on every applicable case. Reject any failed critical recovery or ambiguous-record test. Among survivors compare paired full passes by workflow, per-route correctness, claim support and then latency. Measure loss on saved weights as supporting evidence. If no variant qualifies, retain deterministic guidance and continue development. Freeze one candidate and rubric before any separately authorized final evaluation.
