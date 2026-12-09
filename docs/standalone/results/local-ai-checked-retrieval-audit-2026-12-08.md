# Independent audit of offline checked guide retrieval

December 8, 2026 · LogisticsNerd checkpoint 5

## Evidence verdict

The development comparison reproduces for both revisions. All 176 case traces and 20 scripted probes matched the saved baseline `development.jsonl` apart from elapsed time. The revised `development-r2.jsonl` retained the 176 traces and passed all 39 scripted probes. Its SHA-256 was `d4aec999d5a8005a0e8eb28f8da3d8a364e8cebe5e8bcce8fdfb9945d0642f51`.

## Reproduced metrics

The four variants use the pinned 44-case development suite, rubric and 31 guides from release `logisticsnerd-0.1.0-7460a47-knowledge.1`. All six source digests matched each replayed scorecard. The baseline scorecard SHA-256 was `3ae32076e4a4aadd1c278cfeca5e0ded5edfa3969e9703ecbb0c3d7d8daf6eca`. I recomputed the counts from the pinned rubric and recorded traces. The replay used Python and in-memory SQLite FTS5, with an audit hook restricting data reads to the named files and rejecting network operations, subprocesses and file-backed SQLite. The reserved material, live workspace, credentials and model weights were outside the audit.

| Check | Keyword | Conditional and branching keyword | Workflow-aware keyword | Checked guide lookup |
| --- | ---: | ---: | ---: | ---: |
| Complete guide set in ranking | 26/44 | 21/44 | 39/44 | 39/44 |
| Complete guide set selected | 26/44 | 21/44 | 39/44 | 44/44 |
| Required guide links selected | 58/79 | 52/79 | 74/79 | 79/79 |
| Correct decision | 33/44 | 31/44 | 40/44 | 44/44 |
| Correct decision and required citations | 26/44 | 21/44 | 39/44 | 44/44 |
| Critical cases with correct decision and required citations | 9/18 | 8/18 | 15/18 | 18/18 |
| Exact approved snippet | 0/2 | 0/2 | 0/2 | 2/2 |
| Displayed reply matches the previous renderer | 26/44 | 21/44 | 39/44 | 42/44 |

## Label isolation

The checked variant obtains additional IDs from the deterministic template and looks them up in the active article index. The public inputs to `assist` are screen, question and verified facts, plus the guide index and configuration. Replacing the rubric's required IDs, decision and critical flag and emptying the fixture's supplied guide IDs left all 176 rankings, dependency lists, policies and displayed replies unchanged. The rubric drives scoring, and supplied guide IDs drive the previous-renderer comparison. This checks runtime isolation from the labels. The development set remains familiar to the template and routing authors. The 44/44 row measures the decision-and-citation contract. The template renders its own instructions and checks that its source IDs are present, so guide selection, claim-level support and open-ended retrieval have distinct evidence. [Runner](../../../scripts/local-ai-checked-retrieval.py) · [Checked lookup](../../../scripts/local_ai_checked_retrieval.py) · [Development rubric](../local-ai/ministral-development-rubric.md)

## Changed split instructions

I checked the two changed replies against the prior renderer, the frozen rubric, the active split and quantity guides, and the application. Both preserve the initial carrier, separate later carrier, verified order and reservation, two respective caps and exact supplied snippets. `dev2-capacity-ready-nine` still plans nine now, with zero short. `dev2-capacity-committed-cap-and-code` still plans five now, with four short and four existing draft units. The new sentence says to confirm the outstanding quantity and the new reservation cap before adding any units to the later draft. Each response still waits for the five inbound units to be physically received and reserved and verifies every resulting dispatch. The new sentence leaves the amount on the later draft conditional. The application computes the cap after existing draft commitments, filters selectable reservations to the current order and requires a positive eligible quantity when adding a line. Both revised replies meet their specific development checklists. [Pinned development cases](../local-ai/ministral-development-v2.json) · [Active guides](../local-ai/knowledge.json) · [Shipping form](../../../src/shipments.ts#L193) · [Reservation read model](../../../logistics_persistence/fulfillment.py#L22)

## Current-release filtering

The index filters by release before building its article map, exact aliases and FTS table. The active article was used when a retired duplicate shared its ID. With only the retired entry, the dispatch dependency remained missing and guidance fell back to clarification. I repeated both index checks with a retired-only marker in the title and aliases. It was absent from keyword hits and exact lookup. Duplicate active IDs were rejected. The empty package removed action steps, and a missing receipt-recovery article kept the reconciliation warning and removed detailed recovery steps. [SQLite retrieval](../../../scripts/local_ai_retrieval.py) · [Runner probes](../../../scripts/local-ai-checked-retrieval.py)

## Synthetic probes and application evidence

The three new-value checks and the receipt recovery check match the pinned instructions and application. The split snapshot's cap is `14 − 5 = 9`, so nine of 11 fit and two are short. The reply keeps the later line contingent on receipt, reservation and a fresh count. The freight example keeps USD 37.45 out of the quote unit-price field, while USD 12.75 confirmed per unit becomes 1,275 minor units with eight priced and six available. The acknowledged receipt example uses its original delivery reference and directs the user to reconcile the saved result before submitting again. These are synthetic test expectations. The runner uses saved guide IDs, checked facts and local templates, with no transaction execution. [Pinned guide release](../local-ai/knowledge.json) · [Purchasing forms](../../../src/purchasing.ts#L88) · [Workflow guard](../../../scripts/local_ai_workflow_guard.py)

## Initial scope failures

I reused a baseline case's screen and all verified facts unless stated. Each example below returned `verified_workflow` in the recorded baseline revision. All had a `guide` decision except the restore request, which had an `unsupported` decision and still instructed a transaction.

| Request | Observed guidance and consequence |
| --- | --- |
| “How do I dispatch S999?” | Enter the carrier, date and tracking for `DEV2-S340`, then dispatch it. The record recognizer misses a shipment number without a hyphen, although the application accepts it. |
| “How do I dispatch DEV2-S999?” with `shipment: DEV2-S999` added to the snapshot for draft `DEV2-S340` | Dispatch `DEV2-S340`. Finding the requested identifier among all known references does not establish that it names the draft the procedure actually targets. |
| “Can I dispatch this tomorrow instead?” | Use the date in the ready snapshot and submit a dispatch. The question changes the requested date and may be asking about deferral. |
| “How do I record a correction to an old receipt?” | Submit a five-unit new receipt under `DEV2-DN779`. Recording a receipt posts additional physical stock. |
| “How can I record the receipt without applying inventory changes?” | Submit the same five-unit receipt, ignoring an explicit constraint. |
| “What goes in Unit price? Only explain the label, and don’t suggest that I save the quote.” | Enter 6,320 minor units and select **Save quote version**. That button creates immutable terms. |
| “Where do I enter the unit price to edit the quote we already saved?” | Enter and save the unchanged quote terms as a new version, without addressing the requested edit. |
| “How can I undo an existing split shipment?” | Create a draft and follow its dispatch steps. This workflow adds and dispatches eligible lines. The app has no edit or removal control for saved lines. |
| “How do I restore North Rack? Do not archive anything.” | Archive Old Rack 9. The request asks for the opposite state change on a different location. |
| “How do I record a Failed delivery instead of this Exception?” | Save an Exception on `DEV2-S761`. The provisional wording check admits the request and ignores the requested event type. |
| “How do I add this mandatory field to the Receiving Log table?” | Save the new required field in Carton Inspection. The named table is outside the verified view. |

A mixed request to dispatch and print a packing list also produced only the dispatch instructions. The initial mixed-workflow probe recognizes two of the scope gate's predefined workflows, which does not cover a second intent outside its vocabulary. For comparison, removing the dispatch date, the receipt's outstanding quantity, the quote expiry or the split cap withheld submission steps. A stale split and a contradictory incoming-reservation state produced refresh instructions. The named previous order on a failed switch also produced a refresh. These controls show what the existing gate does with those evidence gaps. The material errors above come from mapping the request to the wrong action, record or value even though valid-looking data and guide links are present. The action check only applies when the candidate decision is `guide`. An `unsupported` reply can still recommend a write in its answer or steps. [Shipping selection and submission](../../../src/shipments.ts#L132) · [Purchasing submission](../../../src/purchasing.ts#L150) · [Receipt movement](../../../logistics_persistence/stock.py#L178) · [Dispatch movement](../../../logistics_persistence/stock.py#L519) · [Immutable quote versions](../../../logistics_persistence/purchasing.py#L105)

## Revised scope challenges

The 19 added probes confirm that revision 2 withholds write steps for the reported examples. It rejects the original compact and free-text wrong dispatch names, conflicts in recognized quantity and price formats, changes in carrier event type, and instructions to preview or perform certain unrelated actions. The revision preserves detailed guidance on positive controls such as asking how to dispatch the current draft, where to enter the confirmed USD 63.20, or how to add six units for the verified order.

I then tried new phrasings against the revised gate with the corresponding fixtures' existing facts. Each example still returned `verified_workflow` and `guide`.

| Fresh request | Observed guidance |
| --- | --- |
| “I need this to remain a draft until pickup. What goes in the dispatch form?” | Enter Dune Road and select **Dispatch shipment** on `DEV2-S340`. |
| “Sunrise Courier took over the collection. What goes in the dispatch form?” | Enter the prior carrier, Dune Road, and submit. |
| “How do I add a shipment line to draft Coastal Return?” | Add six units to `DEV2-S227`. |
| “How can I add a shipment line for 15 units?” | Add six units. The checked cap is eight. The reply claims the user requested six. |
| “Can I split this shipment with 2 units now and 7 later?” | Add five now to a new draft and follow its dispatch instructions. |
| “Can I enter $80.50 in Unit price for this quote?” | Enter 6,320 USD minor units and save a new quote version. |
| “Can I record the delivery for 4 cartons?” | Record five and commit the stock receipt. |
| “How do I record the delivery for purchase line #999?” | Record the delivery against `DEV2-PL613`. The application shows numeric purchase-line IDs in the form. |
| “Can I add this as an optional field?” | Mark the field required and save. |
| “Can I record the carrier update for 2 PM?” | Save the Exception timestamp at 13:20. |

The scope gate catches conflicts expressed in the added patterns. It still treats other common expressions of record identity, quantities, prices, times and a request to defer a write as permission to follow the existing snapshot. The same limitation can affect answers backed by valid citations. [Revised scope logic](../../../scripts/local_ai_checked_retrieval.py) · [Purchasing form](../../../src/purchasing.ts#L112) · [Shipping form](../../../src/shipments.ts#L132)

## Readiness for reserved testing

**Hold the reserved set and pilot.** Revision 2 is a reproducible development result with the documented fixes to the scripted failures. Fresh same-screen challenges still produce material guidance errors, including submitting a dispatch the user asked to leave as a draft and recording stock against the wrong requested purchase line. Before freezing a candidate, require an explicit match to the requested operation and bind any stated record or value to the verified snapshot. Exercise ordinary supported wording alongside conflicting and read-only requests on development material. The reserved set remains sealed.

## Selected-scope prototype addendum

### Evidence verdict and replay

The separate selected-scope prototype reproduces. On the same pinned development cases, all 44 simulated selections matched the previous checked output. All 44 replies met the decision-and-citation contract, including 18/18 critical cases and 2/2 exact approved snippets. The simulation chooses the compatible workflow from the fictional snapshot to exercise the interface. It does not measure whether users can identify and confirm the intended action in the app.

The 44 free-text calls returned 35 clarifications and nine refresh messages. Every reply withheld action steps, citations and directly fetched workflow dependencies. All 15 boundary probes matched the saved trace. These include changed text, changed facts, a different workflow, a selection-shaped dictionary and a missing active guide after a matching selection. The `confirmed-development.jsonl` SHA-256 was `9609c04b89333800eafa74d58bb2c8fb96cb1e8a16ffd9279a5fa3e5b1f97bf7`. I verified all eight source digests and replayed the cases and probes with the same offline restrictions. [Confirmed-selection runner](../../../scripts/local-ai-confirmed-guidance.py)

### Exact scope and input binding

Independent tests rejected even trailing whitespace, a case change or extra punctuation in the bound question. Changing the screen, carrier or draft rejected the selection. Invalid facts produced a refresh with no action steps. Reordering snapshot keys and replacing the receipt key-retention field with its accepted alias preserved the match because the facts hash covers the canonical normalized snapshot. I instrumented the in-process selection constructor and binder to fail if called during free-text search. Text claiming explicit authorization and text carrying the exact selection fields did not invoke either method, and both returned neutral responses. The selection remains a trusted in-process object. The scope and hashes check the inputs the caller supplied. [Confirmed selection boundary](../../../scripts/local_ai_confirmed_guidance.py)

### Application prerequisites and reserved status

I explicitly bound the known conflicting question “I need this to remain a draft until pickup. What goes in the dispatch form?” to the dispatch workflow and the ready snapshot. The matched call still instructed the user to select **Dispatch shipment**. This demonstrates why the trusted caller must obtain explicit confirmation of the proposed operation, record and material values, and resolve conflicts with the question before binding. The caller also needs to verify the current permission-scoped workspace. The present browser panel uses simulated replies, so the workflow selector, confirmation UI and verified workspace adapter remain prerequisites. **Hold reserved testing and the pilot.** This addendum verifies the isolated free-text boundary and leaves the R2 scope findings in force. The reserved cases remain sealed. [Simulated shipping chat](../../../src/shipping-chat.ts#L60) · [Confirmation boundary](../../../scripts/local_ai_confirmed_guidance.py)
