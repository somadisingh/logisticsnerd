# Checkpoint 4 · Independent augmentation data audit

December 8, 2026 · Pre-training review

**Pass for the controlled training comparison.** The final pair deck resolves the issues found in review. All 64 assembled additions agree with the deterministic guard on decision. No material target error remains in the reviewed cases. This verdict covers data quality only. Rebuild any preflight or smoke artifacts generated from earlier hashes.

## Corrections verified in assembled messages

The initial second-draft instruction could send all seven inbound units even though only two or five remained in the request. Both variants now bound that draft by the shortfall and the newly verified cap. The current reservation example initially triggered a clarification because it omitted the selected draft and used an unrecognized key for the saved line. It now supplies both draft identities and the correct saved-line fact. The receipt pair identifies the open original form and same physical goods. Missing delivery and dispatch references explicitly block submission.

I also caught a template collision that put the machine name in the visible Field label. The final messages distinguish Photograph reference from `photograph_reference` and Seal document from `seal_document` in all eight table rows across the two arms. The fixed `field_label` and `field_name` values are additional training context outside the raw development adapter's field mapping. The builder supplies these directly. The guard uses table state and field type to decide the route.

## Final SHA-256 values

| Input or assembled file | SHA-256 |
| --- | --- |
| Pair deck | `34039f1b0846a4f32f996d86e4543889f337876603e9960ff733072e94389841` |
| Matched-state training | `7aab37d47c41935275e6993bc1fdb1f355ae194cc4b78b17ec684311b30a1f3a` |
| Paraphrase training | `fa30072b28e1a51780c6be0e72debd5e66b6a3c84ea00fded1c2173de24e721f` |
| Both validation files | `5f9ae785050c1ccda5561561c1cc03d4d2f09dfebbf70a7f9646d5091ae251ed` |
| Guide | `24610d736a6d612878571155b91a9785b949304ea1a88291543a378ea5110440` |
| Augmentation builder | `9db4bb72a9c9e5b228770492264fdc806ee8af19395d28f03ce661d0c05b5644` |
| Training trace wrapper | `ae3d811a62369275e17e902d22665937bdd3a74ce27c9dd4d2e4378445ffb90c` |

## Evidence and scope

I assembled both arms in a temporary CPU-only directory using the corrected train and validation files, their manifest and lineage, the [44 development fixtures](../local-ai/ministral-development-v2.json) and the [pinned guide](../local-ai/knowledge.json). The guide's release and digest matched development, and its digest matched the corrected manifest. I reviewed the [pair definitions](../local-ai/ministral-augmentation-pairs.json), [builder](../../../scripts/local_ai_augmentation.py), [fact contract](../../../scripts/local_ai_workflow_facts.py), [guard](../../../scripts/local_ai_workflow_guard.py) and app code. I did not open reserved examples, model weights, credentials or live data, access the network, train or run inference.

## Pair controls

Each arm has 96 unchanged training rows plus 32 additions and the same 24 validation rows. Eight groups each supply two anchors with two rows apiece. The 128 training IDs are unique within an arm and appear in the same file order across arms. Each arm adds 18 procedural guides, six clarifications, six refreshes and two unsupported replies. Four rows reproduce the supplied Python check exactly. For each group, the joint distribution of decision, step count, ordered source IDs and code presence matches between arms.

I compared decoded messages in addition to checking the builder's assertions. Each of the 16 matched pairs fixes the question, screen and ordered guide text and changes its target. Each of the 16 paraphrase pairs changes only the question, preserving every fact, guide and target. One state per anchor is repeated in the paraphrase arm, with opposite states across the two anchors. Each paraphrase pair shares its first example with the corresponding matched pair. There are 16 distinct addition questions in matched-state and 32 in paraphrase. The builder checked normalized question collisions against the corrected data and development. This check does not exclude semantic overlap. The design intentionally changes how many states each anchor covers and how often the same target repeats. It does not isolate the effect of paraphrasing alone.

## Workflow checks

| Independent input | Consequence and target review |
| --- | --- |
| Receipt response | With the original page open, the retained key follows an unknown response and clears on acknowledgment. Preserve the exact inputs before reading progress because the form can redraw. Aggregate counts cannot identify the delivery. Reconcile before any matching retry. An acknowledged save followed by a failed read calls for refreshing and checking the saved result without submitting it again. |
| Delivery reference | Only the physical document ID changes. Six of ten outstanding units fit on one approved portion at the stated location and date with empty reservation splits. A missing ID calls for the actual physical reference before saving. The PO line cannot identify the goods. |
| Tracking reference | Only tracking changes. With no label, the known reference enables dispatch after reviewing the saved lines and stock impact. The carrier, date, reference, single dispatch, resulting status, movement and inventory are covered. With neither reference the answer asks for either existing identifier. |
| Units on drafts | From 17 remaining, six committed leaves 11 eligible and two short. Nine committed leaves eight eligible and five short. Cap, eligible units, shortfall and the supplied check follow directly. I compared fenced text and checked the arithmetic without executing generated code. The seven inbound units are outside the current cap. The second draft must respect both the remaining request and fresh eligibility. Each carrier needs its own draft, date, reference and dispatch check. |
| Price basis | USD 41.37 per item yields 4,137 minor units. The target keeps eight priced, six available, the delivery date and local expiry. Freight yields no goods unit price. The freight response calls for separate goods terms and distinguishes a parcel estimate from an actual carrier charge and booking. |
| Event time | Only local time changes. Current history excludes a duplicate. The confirmed Exception goes in history once at 16:20 local on October 24, 2037. Delivered remains final and dispatch stock stays unchanged. Missing time calls for the carrier's actual date and time. |
| Snapshot freshness | A current seven-unit cap projects five eligible and zero short. The five fit when the intended draft and absent line are confirmed. A stale displayed seven leaves the cap unknown and both derived quantities absent. Refresh and recheck the order, draft, reservation and existing line before submission. |
| Table row count | Only row count changes. An empty table accepts a required text field. Three records block that operation. The supported alternative is an optional field. Any migration requires separate authorization outside this form. |

App evidence includes [Purchasing](../../../src/purchasing.ts#L45) for request identity, progress, quote and receipt forms, [Shipping](../../../src/shipments.ts#L127) for draft eligibility, dispatch and history, the [reservation query](../../../logistics_persistence/fulfillment.py#L24) for the cap, the [event write](../../../logistics_persistence/stock.py#L556) for history, [Business](../../../src/business.ts#L145) for labels and field names, and the [persistence check](../../../logistics_persistence/records.py#L252) for populated tables.

## Trace limits

I read the [trace wrapper](../../../scripts/local_ai_training_trace.py) against the installed MLX trainer source. For one worker and batch size one, sorting by row position before the permutation can match schedules across arms when the random state matches. The loss mask uses an inclusive upper bound, so a padded row can count one more loss position than its target length. The wrapper rejects missing prompt masks and sequences reaching the configured limit. Its ledger is written before the training step. The integer division in `optimizerUpdate` represents the expected cumulative count through that iteration. The runner separately checks the completed process, saved artifact and exposure totals. Compare actual ordered row IDs, cumulative token exposure and completion evidence before drawing conclusions. No actual training schedule or token parity was verified here.
