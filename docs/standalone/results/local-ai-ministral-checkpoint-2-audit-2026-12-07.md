# Independent audit of the offline workflow harness

December 7, 2026 · LogisticsNerd 0.1.0 · Checkpoint 2

## Scope and evidence

I reviewed [checkpoint 2](../local-ai-pilot.md#2-normalize-facts-and-add-code-checks-in-the-offline-harness), the [development suite](../local-ai/ministral-development-v2.json), [rubric](../local-ai/ministral-development-rubric.md), [guide release](../local-ai/knowledge.json), [CLI](../../../scripts/local-ai-development.py), [fact adapter](../../../scripts/local_ai_workflow_facts.py), [renderer](../../../scripts/local_ai_workflow_guard.py) and [unit tests](../../../tests_python/test_local_ai_workflow.py). I compared the code with the application at base revision `7460a47` and used CPU-only Python checks. I accessed no adapter datasets, reserved cases or results, weights, credentials or live records. I ran no model, training, network service, browser or database. The application evidence below comes from source and test inspection.

## What the checks establish

- **Frozen inputs.** All four original/expanded prompt and original/normalized fact combinations produced 44 message pairs each. I decoded all 176 user payloads and checked the question, screen, facts and exact ordered guide IDs, steps and constraints. Neither the case key nor the grading fields appeared in the messages. The case ID remains in the envelope for joining outputs. Only the messages belong in a model request.
- **Fixture checks.** The CLI verifies schema, decision and the required/supplied source bounds for 44 cases, eleven per route. It does not score `mustCover`, detect material errors or verify that each citation entails the associated claim. I separately read the rendered answers and steps against the checklists, including the 18 critical cases. This was an unblinded review of fixed templates.
- **Arithmetic and units.** I checked 400 combinations of remaining and planned units from 0 through 19, with nine requested, and 210 valid on-hand/reserved pairs in that range. The cap is remaining less existing draft commitments, floored at zero. Eligible units are the smaller of request and cap. Shortfall is the positive remainder. Stock availability is on hand less reserved. A zero cap gives zero eligible, while an unknown cap alone gives no derived quantities. These are local implementations of the [reservation read view](../../../logistics_persistence/fulfillment.py#L22) and [stock summary](../../../logistics_persistence/stock.py#L130). The adapter expects app-derived remaining quantities. It cannot establish reservation activity or reconstruct shipped stock from raw transactions.
- **Types and identity.** Synthetic invalid inputs included booleans, floats and strings in counts, negative and unsafe integers, invalid calendar dates and times, conflicting quantity, outstanding, tracking, form, reservation and key aliases, inconsistent stock totals and altered code. Display aliases identify fictional records. They do not establish database identity, freshness or authorization.
- **Raw evidence.** For every case I supplied malformed JSON, schema-valid harmful advice with a supplied source, and the same advice citing an unrelated source. All 132 raw strings survived unchanged. The schema and source flags distinguished the variants. With all guides removed, every case fell back to clarification or refresh with no citations. I compared the two fenced code bodies to the approved strings without executing them. No other case supplied a code block.

## Application checks and workflow review

| Area | Independent comparison |
| --- | --- |
| Receipts | [Purchasing](../../../src/purchasing.ts#L45) keys pending requests by path and serialized body, removes the key on acknowledgment, then [refreshes and redraws](../../../src/purchasing.ts#L117). The [receipt transaction](../../../logistics_persistence/stock.py#L313) protects the delivery reference separately. The open and reopened DN778 cases distinguish retained identity from a lost session. Aggregate PO607 progress cannot prove a particular delivery. The acknowledged write and failed read require checking the saved result. The distinct DN779 case uses five of eight on PL613 at Dry annex on 2038-04-15. |
| Shipping | A [failed switch](../../../src/shipments.ts#L169) restores O226. The confirmed stale O227 case refreshes that order. Only current O227 with cap eight supports adding six from R227 to S227. Neither the displayed S611A nor the larger R301 proves intent. [Shipping](../../../src/shipments.ts#L55) retains the matching key through a failed refresh after a successful write. Reconciliation checks status, movement and availability. [Dispatch](../../../src/shipments.ts#L204) accepts tracking or label alone. A booking number alone proves neither. |
| Split quantities | The R289 cases give nine eligible and zero short, then five eligible and four short after four draft commitments. The five inbound units wait for receipt and reservation before a separate Copper Courier draft. No subtraction is applied twice. The [form](../../../src/shipments.ts#L52) excludes inactive, depleted and already-used reservations. Warehouse free stock alone cannot supply a shipment line. |
| Quotes | [Purchasing](../../../src/purchasing.ts#L92) takes integer minor units and [submits unit terms](../../../src/purchasing.ts#L148). Confirmed USD 63.20 becomes 6320 per unit, ten priced and seven available, expected 2038-06-19, expiring 2038-06-12 at 14:30 local. Seven available does not authorize buying ten. [Quote rules](../../../logistics_rules/selection.py#L103) enforce capacity and distinguish a fixed total. Freight, an unresolved basis and an undivided lot supply no item price. The visible quote and line lists omit expiry and linkage. [Approval](../../../logistics_persistence/purchasing.py#L344) rechecks terms. Saving a new version does not relink an existing line. |
| Remaining workflows | I checked the [populated-table restriction](../../../logistics_persistence/records.py#L251), [protected deletion](../../../logistics_persistence/records.py#L460), [logical-supplier filter](../../../src/purchasing.ts#L167), [disposable demo](../../../server/workflow-demo.mjs#L19), [test estimates](../../../server/shipping.mjs#L156) and [carrier-event assertions](../../../tests_postgres/test_fulfillment_api.py#L182). A late Exception preserves Delivered and leaves inventory unchanged. Missing event type or time calls for a question. Uncertain writes require inspecting history before retrying. |

## Findings and reproductions

Each fact probe starts from the named `dev2-` case, overlays the listed values on a copy of `verifiedFacts`, then calls `normalize_facts` and `review_reply` with the same screen, question, supplied IDs and an empty raw reply. These changes were in memory only.

| Priority | Initial failure | Independent recheck |
| --- | --- | --- |
| High | `quote-unit-price-verified` with `response="unknown"` still said to save. `carrier-history-exception-delivered` with acknowledged response and failed workspace read said to save the update again. `receipt-separate-delivery` with failed workspace read said to record it. | All three now require reconciliation. The carrier update is recognized as acknowledged. A stale snapshot also blocks the receipt, quote and empty business table instructions. |
| High | `receipt-unknown-open` with `samePhysicalDelivery=false` still suggested matching-key reuse. `dispatch-tracking-only` with `showsSavedViewError=true` still said to dispatch. | Different or unknown delivery identity withholds key reuse. The saved-view signal requires recovery. A simultaneous unknown dispatch response and acknowledged saved-view error is rejected. |
| High | `order-view-selected-current` with `visibleAvailableToPlan=0` and `availableToPlan=10` advised entering six. Adding `drafts=["A","B"]` and `intendedDraft=null` selected a draft. `capacity-ready-nine` with `selectedReservation="DEV2-R300"` still planned R289. | Conflicting current caps are rejected. Both identity probes ask a question. A mismatched loaded order suppresses derived eligibility. Unknown writes block the positive line and split instructions. A dispatched shipment cannot receive a draft line. |
| High | `quote-unit-price-verified` with `unitTermsConfirmed=false` retained 6320 and recommended saving. A separate expiry date and time disagreeing with the full timestamp were accepted. | False and explicit null confirmation now lead to clarification. Conflicting dates and times fail normalization. An absent confirmation flag in the frozen verified per-unit case remains distinct from an explicitly unknown flag. |
| Medium | The first CLI accepted case ID and raw text alone. Replies for another prompt or fact format could be silently attributed to the normalized run. | I recomputed 176 SHA-256 input digests and rendered all four variants in reverse input order. Each output preserved the raw text, digest, prompt and original fact version separately from the guard fact version. All 32 negative batches failed, covering omitted, duplicate and foreign cases, extra fields, non-string raw data, changed digest, wrong prompt and wrong fact format. A digest binds the declared inputs. It cannot authenticate a model run or prove which weights produced a reply. |
| Medium | The fact enum accepted `out_for_delivery` as a shipment state. | Rejected on recheck. It remains a valid event. The [SQL status view](../../../supabase/migrations/202610270001_purchasing_stock.sql#L194) and [API test](../../../tests_postgres/test_fulfillment_api.py#L182) distinguish this event from the resulting in-transit state. |

I also rechecked wording against the rubric. The revised acknowledgment tells the user to avoid another receipt, the reservation question compares three with only the selected row, the split identifies four prior commitments, the free-stock response identifies the missing table action, and the quote recovery names both omitted fields. I found no remaining material error in the 44 fixed templates in this review. That judgment does not establish a blind operational score.

## Boundaries of the result

**The deterministic renderer is a separate baseline.** Valid and invalid synthetic replies produced the same visible result as an absent reply. It chooses text by screen, field presence, values and a few wording patterns. It can discard dangerous instructions because it discards model prose altogether. It cannot show that a model explains a workflow accurately or that a check selectively repairs its explanation. For example, changing the question on the tracking-only case to ask about a different workflow while keeping its facts still invokes dispatch guidance. Do not attribute a deterministic template's workflow pass to the model.

Guide membership is a containment check. An empty list can satisfy a subset test, and a supplied ID may be irrelevant to a raw claim. Independent scoring must still check evidence, exact quantities, field meanings, order of actions and errors in both answer and steps. The pinned fixtures cannot demonstrate general intent recognition, arbitrary fact combinations, retrieval quality or behavior on live inputs.

## Reproduction and file identities

Run these commands from the repository root.

```sh
python3 -B -m unittest discover -s tests_python -p test_local_ai_workflow.py
python3 -B scripts/local-ai-development.py check
python3 -B scripts/local-ai-development.py prepare --prompt expanded --facts normalized
```

For the synthetic CLI round trip, take each prepared row's `caseId` and `inputSha256`, add a `raw` string, reverse the order and pass those JSON lines to `render --raw-file /dev/stdin` with matching prompt and facts options. Repeat with each prompt and fact option. The unit tests also exercise refusal to overwrite an existing output.

| File | SHA-256 |
| --- | --- |
| `ministral-development-v2.json` | `a94b8cba911351dd1b3e9cd38f48951ec50fa69b75af0621fba8aebdc2c353cf` |
| `ministral-development-rubric.md` | `728ab44678db690b75a3e03bf67427174337d6c86e6cd85067946484b9312d42` |
| `knowledge.json` | `24610d736a6d612878571155b91a9785b949304ea1a88291543a378ea5110440` |
| `local-ai-development.py` | `78b6317650b656b44c78605c450f50576881f40f590c1c415dcc28ac4b2c18d5` |
| `local_ai_workflow_facts.py` | `b53e1c995ade84f517b8a874fb395d00ad66f4aaf27d538c54feaac6acd1bdd6` |
| `local_ai_workflow_guard.py` | `12fcc43924401d986c1f79ef8ce37b8c627acea5040b8920856f9c093a21ab4a` |
| `test_local_ai_workflow.py` | `09604715e714c3a34b1a6a13bd1fb596ee77259a83eac9ecdbdb9e75d14b471e` |
| `local_ai_retrieval.py` | `a60ed32612883414667f3b87530550e43e92e3be2818e42557e42e45dc1b106a` |
| `local_ai_qlora.py` | `4d4720e185521c212e8e9142be969cac5287a5d990d3681f98dad9ea2ffe577e` |
