# Checkpoint 4 · Independent corrected-supervision data audit

8 December 2026 · Initial dataset review and [final data addendum](#final-data-addendum)

**Initial attempt only. Keep the checkpoint open.** The saved examples reconcile with the source, corrections and guide bundle. The main remaining risks are uneven field normalization, instructions that require information outside the supplied guides, and thin coverage of recovery and code. No model performance, release or final-set decision follows from this review. Generation, blind scoring and independent results review remain separate.

## Split and lineage

I read exactly the first 120 raw lines with binary `islice` before parsing or hashing. I compared each allowed row with its lineage and saved messages, checked the [corrections](../local-ai/ministral-supervision-corrections.json) and [guide bundle](../local-ai/knowledge.json), and inspected the [builder](../../../scripts/local_ai_supervision.py#L103) and [runner](../../../scripts/ministral-corrected-adapter.py#L119). I did not inspect any later rows, evaluation replies, model assets or live data, or run training or inference.

| Independent check | Training | Validation |
| --- | ---: | ---: |
| Rows | 96 | 24 |
| Each of guide, clarify, refresh, unsupported | 24 | 6 |
| Distinct family labels | 24 | 24 |
| Actual target changes | 25 | 11 |
| Question changes | 1 | 1 |
| Exact fenced Python targets | 2 | 1 |
| Saved maximum full / supervised tokens | 976 / 153 | 687 / 108 |

- The source prefix SHA-256 was `24b9ad9c6a913958afbadd39e4127a1f78ff520440f80d942a7e80ac877594fc`. Its digest and those of the builder, corrections, knowledge and both message files match the dataset manifest. The token report embeds that same manifest and reports 96 and 24 validated examples and 44 development prompts. Token counts are recorded evidence. I did not rerun tokenization.
- All 120 IDs, questions after lowercase alphanumeric normalization, and complete targets were unique. The family labels are disjoint. All 25 guides supplied in validation also occur in training. Related scenarios recur across splits. Validation measures fit to edited examples in familiar workflows. The runner copies these 24 validation examples to the loss evaluator's file named `test.jsonl`.
- All lineage fields matched actual edits and row order. Each message had the expected roles and a common system prompt. Questions and targets matched the original plus explicit edits. Every original typed scalar value survived in the corresponding facts, counting repetitions. This checks preservation, with field meaning reviewed separately below. All 30 clarifications ask one question and have empty steps. Eleven of 24 training refresh targets also have empty steps, so structured recovery steps are inconsistently demonstrated.

## Development separation

The builder compares normalized questions against development and screens facts for the development ID prefix. I found no `DEV2-` marker anywhere in the saved messages. Its target construction uses source targets and explicit patches. The [runner](../../../scripts/ministral-corrected-adapter.py#L30) also loads completed stock replies when preparing inputs, but the builder only receives the suite and articles. I found no path copying those replies into targets in the reviewed code.

I did not independently open development fixtures or compare their answers. Exact question checks cannot rule out paraphrases, shared checklists or editorial influence from earlier diagnostics. Validation was itself revised, including a newly introduced four-unit request at zero cap. Treat improvements as development evidence for the combined changes. A loss comparison with earlier, differently edited validation sets cannot isolate their effect.

## Receipt and dispatch recovery

- **Receiving.** DR-134 loses the in-memory key after closing. DC-914 preserves exact inputs before checking progress, requires receipt-specific reconciliation and conditions any matching retry on the original session and key. Acknowledged SL-821 stays unsubmitted. DR-208 and V-SL1 retain their physical identity. [Purchasing](../../../src/purchasing.ts#L45) drops a successful request key before the [workspace read](../../../src/purchasing.ts#L117). Reading progress can rebuild the form. [Progress](../../../src/purchasing.ts#L72) shows aggregate quantities and cannot identify an individual delivery. The [backend](../../../logistics_persistence/stock.py#L282) checks delivery identity separately. DC-801 correctly posts nine physical units once, reserves four and three within limits, and leaves two free.
- **Shipping.** SH-120 preserves LBL-120 after acknowledged dispatch and failed detail loading. It calls for verification of status, movements and availability, allowing only unchanged retry with the original retained key if needed. [Shipping](../../../src/shipments.ts#L86) clears completed keys after a successful refresh. SD-529 and SH-152 check the saved line or event before further action. Both failed switches correctly preserve the [previous selection](../../../src/shipments.ts#L169). Neither old six nor old seven becomes a cap for the intended order.
- **Operational limits.** The receiving UI exposes no direct key inspection or receipt lookup in the reviewed controls. The target's request to confirm a retained key or exact receipt may require authorized help. The guide's open-form retry advice omits the successful-response key deletion and form redraw. SH-74 correctly accepts a label alone, but its second step can read as putting all three values in Label reference. Future wording should explicitly put Harbor Express in Carrier, 2036-04-12 in Dispatch date and LBL-905 in Label reference, leaving Tracking reference empty. These are [separate controls](../../../src/shipments.ts#L150).

## Quotes, quantities and code

- Fieldwell correctly maps confirmed USD 3.46 per jar to 346 minor units, 12 priced and eight available. The [form](../../../src/purchasing.ts#L92) prefills priced quantity and tells users to use it exactly. The [unit rule](../../../logistics_rules/selection.py#L103) limits purchases by both capacity and priced quantity, so 12 cannot be bought on those terms. Q-514's nine priced and 12 available permit at most nine. Fixed totals require the exact priced quantity within capacity. GBP 37.50 and EUR 91 prompt clarification without inventing a conversion. Local expiry and expected delivery remain separate. The visible quote and purchase-line lists omit expiry and line-to-quote linkage respectively.
- All five numeric cap/request pairs give the correct eligible and shortfall values. The three approved blocks match their supplied snippets exactly, including fences and line breaks. I checked the formula as text and independently calculated the results. Cap/request pairs 6/9, 7/7 and 0/4 give 6/3, 7/0 and 0/4 respectively. No second deduction of draft commitments occurs. The [reservation calculation](../../../logistics_persistence/fulfillment.py#L30) and [line checks](../../../src/shipments.ts#L191) support this treatment. OR-43 keeps ten eligible separate from four inbound. Warehouse free stock of 27 remains separate from the order cap of four.
- Only one original snippet survives directly from source. Two were added with explicit code requests. The zero-cap example is in validation only. These three instances cannot establish robust code copying, refusal of unverified code or reliable arithmetic without supplied derived values.

## Remaining source and normalization gaps

Every cited ID belongs to the corresponding supplied guides, and all supplied IDs, steps and constraints match the knowledge bundle. Citation membership alone overstates support. Fieldwell's supplied guides omit the purchase-line rule. The quote list's missing expiry, progress redraw and failed-switch rollback require app evidence beyond the excerpts. V-DL9 correctly explains the browser filter but still leaves implicit the backend's ability to represent split sourcing. The [allocation UI](../../../src/purchasing.ts#L95) and supplied allocation guide make that distinction explicit.

The [receipt classifier](../../../scripts/local_ai_supervision.py#L43) relies on words in example IDs. Validation V-DOC8 retains `reference` and `units` instead of `physical_delivery_ref` and `received_units`. V-SL1 retains `original_reference`. Q-514 keeps `valid_until`, and V-011's reservations remain positional pairs. The location-choice training example does use named reservation, location and cap fields. The values are present, but these inconsistent representations limit claims of uniform normalization. For a later revision, use explicit workflow schemas, add the missing guide evidence and test field assignments separately from routing. Keep this attempt separate from any corrected rerun.


## Specific remedies for a subsequent run

The initial message file SHA-256 values were `2faf8136c86b6eab72e02485b8b9af3fcdcf18fdae5e8e2f82df5165c34bda25` for training and `f5c79bf61897e6721fcdd7416aaecd9318eb963100c9a376dfd0c14adf4d47fd` for validation. Distinguish any superseding files by digest. For a matched experiment, keep the stock development inputs frozen. If the release guides must stay fixed, provide app-verified state in the relevant supervision facts or narrow claims to what the supplied material establishes. Treat any future change to development guides as a separate comparison.

| Cases | Evidence missing or ambiguous in the supplied text | Recommended correction |
| --- | --- | --- |
| DR-134, DC-914, SL-821 | `receiving.retry` describes open-page retention without distinguishing acknowledgment. `purchasing.progress` describes totals without explaining form replacement or receipt identity. | Separate uncertain response from acknowledged success. Preserve original inputs before reading progress. Explain that a successful POST clears the Purchasing key even if the workspace read fails. Escalate unresolved identity to an authorized record check. Avoid directing users to inspect an invisible key. |
| SH-120, SD-529 | `shipping.refresh-retry` permits matching retry but omits the precise lifetime of a completed key. | State that Shipping retains completed keys through read failure and clears them after successful refresh. Check status or saved line first. Avoid generalizing Purchasing key behavior to Shipping. |
| OR-84, V-O81 | `shipping.refresh-retry` warns about stale data without specifying restoration of the prior selection. | Retain the existing verified loaded and intended order fields. Tie restoration claims to that evidence and require successful reselection. No new inference from a generic refresh error is needed. |
| Fieldwell, Q-514 | `purchasing.quote` covers entry only. Fieldwell lacks `purchasing.draft-and-line`. Q-514 omits price basis. | Supply and cite the draft-and-line guide for downstream quantity advice or limit Fieldwell to quote entry. For Q-514, preserve the nine-unit prefill and check terms before any change. |
| V-3, PX-538, PX-660, acknowledged quote save | The supplied guides omit which fields the [lists](../../../src/purchasing.ts#L93) display. | Supply verified visibility facts or ask for confirmed expiry and linkage without promising an on-screen check. Use the actual heading “Available quote versions.” |
| V-DL9, DL-810 | `purchasing.allocate` explicitly supports a distinction implied only by the targets. | State that the browser filters demand linked to another supplier, the backend can represent split sourcing, and the demo changes no live allocations. |
| SH-74, OR-43 | `shipping.dispatch` already names separate fields. The [draft form](../../../src/shipments.ts#L130) takes a shipment number, with carrier entered at dispatch. | Map each SH-74 value to its own control. Describe separate numbered drafts intended for each carrier, then record each carrier at dispatch. |


## Final data addendum

**The revised dataset passes the change review for the matched development experiment.** This finding supersedes the initial data findings for the rows below. It leaves generation, blind scoring and independent results review open. The first attempt is preserved under `.local-planning/local-ai/ministral-supervision-preaudit-j93rir5l/interrupted-run/`. The revised files are under `.local-planning/local-ai/ministral-corrected-supervision/`.

I compared the two message files and lineage records across attempts and reviewed only the changed examples against the updated builder, correction patches and guide text. The bounded 120-line source digest and knowledge digest are unchanged. Both attempts' message digests match their manifests. The new builder and corrections match the revised manifest, which matches the saved preflight. No questions, system prompts, split assignments, families, decisions or code flags changed. The sole lineage change records the new DL-810 target repair.

| Revised data | Training | Validation |
| --- | ---: | ---: |
| Messages changed since initial attempt | 8 of 96 | 4 of 24 |
| Targets changed since initial attempt | 8 | 2 |
| Total target repairs against original source | 26 | 11 |
| Preflight maximum full / supervised tokens | 990 / 161 | 687 / 108 |
| Total supervised tokens | 6,938 | 1,512 |

The preflight still reports 44 development prompts with a maximum of 1,082 tokens. Revised training SHA-256 is `32d03e6a48c9a97b43191f9e7eda1b518df3af38fb081e41f118b35030eb8867` and validation SHA-256 is `5f9ae785050c1ccda5561561c1cc03d4d2f09dfebbf70a7f9646d5091ae251ed`.

- SH-74 assigns carrier, dispatch date and label to the correct fields and leaves tracking empty. OR-43 correctly assigns carriers at dispatch and defers the second draft until receipt, reservation and eligibility checks.
- Fieldwell now supplies and cites the exact purchase-line guide. V-3, PX-538, PX-660 and the acknowledged validation quote save no longer assert which columns are absent. They direct verification of actual terms or linkage as appropriate.
- V-DOC8 and V-SL1 now use `physical_delivery_ref`. V-DOC8 also has `received_units` equal to three. DC-914 directs preservation of form values before reading progress. DL-810 and V-DL9 explicitly distinguish browser filtering from backend split sourcing.
- **Residual limits.** OR-43 leaves adding the four eligible units to the second draft implicit. The draft must contain a saved line before dispatch. DC-914 still asks for confirmation of a retained key with no direct inspection control. Treat unresolved receipt identity or retry eligibility as a reason to stop and obtain authorized verification. V-3 should preserve inputs before refreshing because Purchasing redraws its form. The ID-based receipt classifier, uneven normalization elsewhere, shared guides and limited code coverage still constrain generalization. The recheck did not independently inspect development cases or generated outputs.
