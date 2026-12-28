# Ministral Phase 6.1 · How closely does our training data match logistics work?

19 December 2026 · Research and data audit · [30 public questions with evidence](../local-ai/conversations/phase-6-1/cases.md) · [Reproducible counts](../local-ai/conversations/phase-6-1/metrics.json) · [Worked cases](../local-ai/conversations/phase-6-1/field-checks.md)

**Keep the beginner explanations. Change how we teach decisions.** The training pool explains common concepts such as held stock, goods in transit and refunds. It rarely makes the assistant combine quantities, deadlines, references and conflicting evidence. That combination is central to the work in the records reviewed here.

- **3 of 30 public questions had a direct match (10%).** Another 21 had a useful but incomplete match (70%). Six lacked a step specific to the problem (20%). For example, our examples teach splitting shipments. They leave out what to do when the warehouse cannot accept a partial release.
- **All five inventory states** in one retailer platform's [introductory guide](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states) have a conceptual counterpart in our data. No conversation reconciles all five using figures.
- **0 of 2,150 conversations outside arithmetic** contain a digit in a user turn. The 350 arithmetic conversations all do. The 48-conversation clarification experiment had 102 user messages and zero digits. The next experiment should include missing, revised and contradictory numbers inside actual decisions.

These measures answer different questions. The 10% is coverage of selected problem cases. It cannot estimate the percentage of all logistics work we cover or the model's accuracy. We have no representative sample of LogisticsNerd user traffic in this comparison. The [Coach prompt](../local-ai/conversations/coach.txt) targets beginners and gives the assistant no record access or authority to act. A useful answer may simply ask for one missing fact.

## 1. Which questions can the current pool answer?

I compared one decision per public discussion with the full [Phase 5 pool](../local-ai/conversations/phase-5/expansion/README.md). Direct requires a single dialogue teaching the relevant decision under its key constraint. Partial requires a useful subdecision. Missing means there is no actionable guidance specific to that constraint. The [case table](../local-ai/conversations/phase-6-1/cases.md) links every question to the closest Phase 5 IDs, including borderline calls.

| Selected questions | Direct | Partial | Missing | Typical gap |
|---|---:|---:|---:|---|
| Receiving | 0 | 5 | 1 | What remains due after rejection or return |
| Inventory | 0 | 3 | 3 | Lot continuity, expiry, posting date and stock value |
| Fulfilment | 0 | 5 | 1 | Whether a split is possible for each site, date or partner |
| Exceptions | 3 | 3 | 0 | Handoff state, proof requirements and who can resolve it |
| Setup and cost | 0 | 5 | 1 | Shared components, packaging and the actual pricing rule |
| **Total** | **3** | **21** | **6** | **24 have at least one useful step** |

The [wrong-door delivery](https://community.shopify.com/t/package-delivered-to-wrong-address-and-state/251108), [damaged shipping label](https://community.shopify.com/t/can-i-reprint-damaged-shipping-labels-from-past-orders/121889) and [return versus refund](https://community.shopify.com/t/return-and-refund-are-they-separate-processes-or-how-to-they-work/176362) cases align well. The [reserved stock case](https://discuss.frappe.io/t/insufficient-stock-error-message-due-to-reserved-qty/96866) shows why a partial match can still mislead. The poster saw sufficient stock and suspected reservations. Their follow-up identified production dated later than delivery. Coach should check availability at the relevant time before suggesting anyone release a hold.

**Sampling limit.** English-language ERPNext, Odoo and Shopify forums overrepresent problems and experienced users. The five equal groups are a diagnostic choice. Search results, thread summaries and a single review introduce selection and judgement error. Some issues exceed Coach's intended scope. The desired behaviour there is to identify the missing evidence or direct the user to the right owner. No points depend on knowing another product's buttons. Changing three labels changes the direct share by ten percentage points.

### A check against everyday tasks

[Shopify's inventory reference](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states) defines five states. All five ideas occur in Phase 5. Physical stock appears in `beginner-hold-01`, saleable stock in `beginner-stall-01`, committed stock in `recovery-stockout-01`, unavailable goods in `beginner-damaged-01` and incoming supply in `incoming`. These are conceptual matches. Shopify's field names and accounting choices do not automatically apply to LogisticsNerd.

The reference illustrates a store holding 20 units, with 10 committed and six unavailable. Four are saleable. Our examples separately explain the concepts and calculate balances. A useful new case should also ask whether a reported damage count is **already included** in unavailable stock. Subtracting it twice changes the answer.

### A check against consumer experience

[Ofcom's January and July 2025 UK survey, Q4, page 8](https://www.ofcom.org.uk/siteassets/resources/documents/postal-services/monitoring-reports/2024-25/measuring-user-experience-of-parcel-delivery-to-residential-addresses-2025.pdf?v=406643#page=8) asked 2,738 respondents who had experienced a delivery issue in the previous six months about contacting a delivery company. The percentages below are respondent shares. Issues can overlap. They are neither shipment failure rates nor a distribution of support tickets.

| Contact reasons in the survey | Evidence in Phase 5 | Next decision to teach |
|---|---|---|
| Delay 18%, non-delivery 16% | `beginner-carrier-01`, `mismatch`, `education-service-01` | Check promise, latest event and whether every parcel is affected. |
| Inappropriate location 16%, nominated safe place ignored 9% | `recovery-conflict-01` covers a different door | Compare agreed instructions with actual evidence, including the correct address but wrong location. |
| Damage 12% | `recovery-damaged-01`, `emptybox` | Separate packaging damage from item damage and preserve evidence. |
| Inadequate knock or ring 9%, no in-person attempt 9%, too little time to answer 7% | No specific dialogue found | Keep the recipient's account and attempted-delivery scan separate. Check the available next steps. |
| Incorrect or insufficient tracking 7%, cannot rearrange 5% | `gone`, `unsupported-live-01` cover part of tracking | Distinguish a bad reference, an unscanned handoff and an unavailable redelivery option. |

The survey gives a reason to include ordinary missed deliveries alongside complex posting errors. It covers residential recipients in the UK. It tells us little about the volume of purchasing or warehouse questions from our own users.

## 2. What is actually in our training data?

The [audit](../../../scripts/ministral_phase61_audit.py) checks both file manifests against the [saved training runs](../local-ai/conversations/phase-6/large/results.json). It reads conversation IDs from recorded steps. The 48 clarification cases are a subset of the 640. The five 128-conversation experiments used separate adapters.

| Material | Conversations | User / assistant pairs | Distinct masked openings | Distinct masked user sequences | Distinct masked replies |
|---|---:|---:|---:|---:|---:|
| Seed | 200 | 510 | 200 | 200 | 510 |
| Expansion | 2,300 | 6,436 | 440 | 1,480 | 741 |
| Entire pool | 2,500 | 6,946 | 640 | 1,680 | 1,251 |
| Five scale runs combined | 640 | 1,745 | 436 | 544 | 1,049 |
| Clarification reference | 48 | 102 | 46 | 48 | 96 |

**Repetition.** All 6,946 replies differ literally. Replacing the 556 known vocabulary entries with a common marker, replacing digit strings with another marker, folding case and ignoring punctuation leaves 1,251 reply forms. Of 6,946 replies, 6,423 (92.5%) share a form with another answer. The expansion has many variations on the same reply even where follow-up paths differ. Masking can merge meaningful differences and miss paraphrases. This measure describes wording. It cannot count independent reasoning skills.

**Numerical context.** Only 549 of 6,946 user turns contain digits, all in arithmetic. None contains an ISO calendar date or a clock written like `14:30`. Written numbers, weekdays and relative dates do occur. The [expansion check](../../../scripts/ministral_phase5_expansion.py) rejects digits outside arithmetic in both roles. That guard made numerical verification manageable and excluded realistic order references, timestamps and quantities from recovery, clarification and memory. Keep the existing pool pinned and build an additional validator for the new data.

**What this says about Phase 6.** The small clarification run already had 96 masked reply forms across 102 answers. Repetition across the entire expansion cannot by itself explain those misses. In the [larger trials](ministral-phase-6-large-2026-12-18.md), the lowest-loss setting still asked about responsibility when the missing fact was the recipient. The new test should verify which fact the question resolves, allow different wording and include cases with enough information to answer immediately. Stock scored 6/16 and the best reviewed runs reached 8/16 with regressions. These 16 reused checks cannot establish a causal link between corpus structure and accuracy.

## 3. What real records change about the training examples

### Brazilian marketplace orders and customer feedback

I analysed the original [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), covering 2016–2018. It contains anonymised commercial records across multiple marketplaces. I grouped item rows by order and joined reviews to a single order row, avoiding multiplication by the number of items. These are calculations on the archived data.

| Observation | Count and denominator | What to teach |
|---|---:|---|
| Delivered status | 96,478 / 99,441 orders | Preserve open and cancelled cases. Other statuses include 1,107 shipped, 625 cancelled and 609 unavailable. A snapshot cannot tell us the eventual outcome. |
| Multiple item rows | 9,803 / 98,666 orders with items (9.94%) | An order can contain repeated units. The archive has 112,650 item rows. |
| Multiple product IDs | 3,236 / 98,666 (3.28%) | Of the multi-row orders, 6,567 repeat a single product. Ask which line or how many units are missing. |
| Multiple sellers | 1,278 / 98,666 (1.30%) | Ask for the parcel-to-item mapping. Seller count does not identify parcel count. |
| Late by calendar day | 6,534 / 96,470 dated deliveries (6.77%) | The median among late deliveries is seven calendar days after estimate. Eight delivered orders lack a usable date pair. |
| Same day, later clock time than estimate | 1,292 / 96,470 | A raw timestamp comparison would flag 7,826 (8.11%). Confirm whether the commitment is a day or an exact cutoff. |
| Handoff inconsistent or absent | 23 handoffs after delivery and one absent among 96,470 | Flag suspect event order before calculating transit. Do not silently turn negative durations into zero. |

I treated the estimated date as inclusive through that calendar day, matching the [parcel demo convention](../../parcel-demo.md). The source does not establish a contractual deadline for every shipment. I compared recorded calendar dates without inferring time zones. The delivery-date comparison does not require a valid carrier handoff. Transit calculations would.

**Customer impact.** Among review rows linked to late deliveries, 4,000 of 6,409 (62.4%) scored one or two stars. For deliveries by the estimated day, 8,346 of 89,944 (9.3%) did. The remaining 2,871 review rows fall outside the dated-delivery comparison. Counts refer to review rows because orders and reviews need not map one to one. [Olist describes survey timing](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/) at receipt or when the estimated date is reached. Some feedback can predate eventual delivery. This is an association, and other problems can affect the score.

**What people mentioned.** Across 40,950 nonblank Portuguese review messages, a narrow word search found non-receipt phrases in 3,179, incomplete or missing-item terms in 579, delay terms in 431 and damage terms in 358. The [patterns](../../../scripts/ministral_phase61_audit.py) use lowercase text with accents removed and count a message once per group. Groups overlap. A match can be negated, miss a synonym or refer to an earlier event. These are clues for scenario design. Reviews do not establish verified failures, support-question frequencies or how English users phrase requests. No customer text is reproduced.

**Why start from the archive.** The [local parcel demo](../../parcel-demo.md) retains 6,718 completed single-item orders on six routes, with 423 late deliveries. It shifts dates, assigns fictional names and carriers, and simulates warehouse receipts. It is useful for testing computations. It removes many partial-order cases by design and supplies no empirical evidence about warehouse operations or carrier quality.

### UK retailer with many wholesale buyers

I separately analysed D. Chen's [Online Retail (2015), UCI Machine Learning Repository](https://doi.org/10.24432/C5BW33). The [data description](https://archive.ics.uci.edu/dataset/352/online+retail) covers one UK retailer from 1 December 2010 to 9 December 2011 and defines invoices beginning with C as cancellations. I read the invoice number, stock code and quantity from the workbook.

| Observation | Calculation | Implication |
|---|---|---|
| Invoice structure | 541,909 rows across 25,900 distinct invoice numbers | A transaction row, an invoice, an order and a shipment are different units of analysis. |
| Cancellations | 3,836 / 25,900 invoice numbers (14.81%) start with C | This is a share of document identifiers. The data alone does not show the fraction of original orders cancelled, goods returned or refunds completed. |
| Negative quantities | 1,336 rows have a negative quantity without a C prefix | Check the document and reason before inferring a return, cancellation or stock adjustment. |
| Multiple stock codes | 18,338 / 20,728 invoices with positive non-C rows (88.47%) include multiple codes. Median 15 codes. | Select the right line and its unit before reporting an outcome. The calculation uses all 531,285 positive non-C rows. Codes can include service or adjustment entries. |

The large contrast with Olist reflects different organisations, dates, customer mixes and record definitions. A stock code on an invoice cannot be treated as a product in a marketplace order. Neither dataset is a current global distribution. Use both small and many-line cases without averaging their rates or copying them into training quotas.

## 4. Evidence beyond parcel retail

The sources below report other operations or define procedures. I used their published descriptions, without treating them as additional transaction files analysed locally. They help decide which facts a user would actually need to provide.

| Source | What it establishes | Training implication |
|---|---|---|
| [BPI Challenge procurement log](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/) | A multinational's 76,349 purchasing documents span 251,734 line items and 1,595,923 events. Invoicing can precede or follow receipt. Some lines use two-way matching or consignment. Receipts can repeat. | Extend `beginner-invoice-01`. Identify the line and applicable matching rule. Never infer a physical receipt from billing or insist every service needs a goods receipt. |
| [ERPNext receiving documentation](https://docs.frappe.io/erpnext/purchase-receipt) and [GS1 logistics labels, §9.5](https://ref.gs1.org/guidelines/logistic-label/1.3.0/#page=38) | Receiving can reconcile a unit identifier against a dispatch notice, convert purchase units and separate accepted and rejected quantities. | Extend `workflow-portions-01` with ordered, counted, accepted, rejected and held amounts. Ask for the pack conversion and keep the inspection result separate from location. |
| [GS1 EPCIS event guidance](https://ref.gs1.org/guidelines/epcis-cbv/#page=15), [pack changes](https://ref.gs1.org/standards/gtin-management/#page=16) and [Odoo lot tracking](https://www.odoo.com/documentation/master/applications/inventory_and_mrp/inventory/product_management/product_tracking/lots.html) | An event identifies objects, time and offset, location and process context. A changed pack quantity can require a new higher-level GTIN. Lot selection depends on the removal rule. | Ask for the pack version, lot, applicable expiry rule and effective timestamp. A product code alone cannot reconstruct these. |
| [Footwear warehouse study, 2025](https://doi.org/10.1016/j.dib.2025.111837) | A real warehouse management system links product positions, aisles, waves of picking work and routes. | Extend `education-rotation-01` with source bin, destination, wave and unconfirmed putaway. Ask whether a scan reflects a move or new receipt. |
| [Amazon last-mile routes, table 2](https://cdn.amazon.science/1f/02/349d1f594f8d8f97b21ebc02c7b2/2021-amazon-last-mile-routing-research-challenge-data-set.pdf#page=4) | The 6,112 training routes averaged 148 stops, 238.5 packages and 18.6 packages with time windows. Travel and service time were separate. | Extend `education-service-01` with multiple parcels at one stop and a time window for only some parcels. |
| [US DOT Inspector General on truck detention](https://www.oig.dot.gov/sites/default/files/library-items/40_FMCSA%20Driver%20Detention%20Final%20Report_R.pdf#page=9) and [DCSA ocean event model](https://reference.dcsa.org/files/content/standards/guidelines/information-model-3-2/dcsa-information-model-3-2.pdf#page=22) | Waiting and loading may be treated differently under a contract. Booking, vehicle movement and container movement describe different events. | Include dock arrival versus service start, allowance terms, and a booking confirmed before any movement. Ask for evidence before attributing a charge or delay. |
| [UPS tracking](https://www.ups.com/us/en/support/tracking-support/where-is-my-package/understanding-tracking-status), [UPS damage claims](https://www.ups.com/us/en/support/file-a-claim), [FedEx delivery evidence](https://www.fedex.com/en-pt/customer-support/faq/receiving/tracking-questions/fedex-proof-of-delivery.html) and [Shopify refunds](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders) | Label creation, possession, delivery evidence, item condition, refund and restocking can each differ. Carrier and platform procedures vary. | Preserve `tracking`, `prints`, `mismatch` and `education-returns-01`. Add missing proof, disputed scan and refund-without-receipt cases. Never manufacture a signature, eligibility, deadline or successful action. |

These sources describe specific systems. The assistant should explain the underlying decision and ask for the applicable rule. Third-party examples cannot establish an available LogisticsNerd action.


## 5. Recommended Phase 6.1 experiment

**Start with one controlled comparison at 48 conversations.** Use the previous clarification reference as the size and settings baseline. The proposal below targets the observed gaps. I chose these proportions for testing. Actual traffic proportions remain unknown. No new weights or training examples were created by this audit.

1. **Build 16 distinct decisions.** Include four on receiving and replacements, four on inventory and lot movements, three on fulfilment and packing, three on delivery exceptions, one on refund versus return and one on a freight timing or charging rule. Use evidence from the [case review](../local-ai/conversations/phase-6-1/cases.md) and procedures above. Keep the beginner's wording and include ordinary successful orders.
2. **Write three versions of each.** In one, an essential fact is missing. In another, enough information is supplied. In the third, a correction changes the next step. Vary phrasing independently, including terse notes and self-corrections. A question should target the one fact that changes the answer. Check that the complete case gets a direct answer.
3. **Ground each case.** Record the source and permitted use, operational rule, actor, order and line, quantities and units, locations, event times, known facts, uncertainty, correction and expected decision. Mark each field as observed, derived, supplied by a procedure or invented for illustration. Preserve dependencies between those fields. Keep this metadata out of the conversation. Test quantities and chronology independently. Allow contradictory user inputs where the expected response flags the conflict.
4. **Collect an independent check before fitting.** Aim for 60 fresh cases from consenting operators or appropriately cleared support records, covering beginners as well as exceptions. Keep a record of the original mix before adding difficult examples. Remove personal details, order numbers and confidential values. Separate organisations, source incidents, related questions and template families across training and evaluation. Reserve the original final archive. Public threads and the worked cases here have informed the design and are unsuitable as a blind test.
5. **Compare behaviour at equal exposure.** Evaluate stock, the existing 48-case reference and the new 48-case run at a matching budget. Log assistant tokens, turns and training time as well as steps. Check intermediate checkpoints on a separate development set. Score correct next decision, unnecessary questions, unit and date errors, use of corrections, unsupported actions and regressions on beginner explanations. Ask an independent reviewer to score without seeing model names. Keep the existing [safety and regression rules](../local-ai/conversations/phase-6/protocol.md). Recheck promising results across seeds before combining categories.

A real-world coverage estimate needs a defined audience and sampling frame. Sample consecutive eligible questions over a specified interval, keep repeated contacts linked to the same incident, report coverage by workflow and experience level, and independently double-code a subset. Report decision coverage separately from the model's answers. Until that exists, the strongest claim is a measured gap on this selected sample.

## Reproduction and reuse

Run from the repository root with Python 3.11 or newer. The first command requires only this repository. For the full comparison use the original [Olist ZIP](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and the [UCI ZIP](https://archive.ics.uci.edu/static/public/352/online+retail.zip). The default local paths are shown below. The script verifies SHA-256 hashes, checks manual case IDs and writes aggregate JSON to standard output. Changed source versions require a separate review.

```sh
python3 scripts/ministral_phase61_audit.py --local-only
python3 scripts/ministral_phase61_audit.py \
  --olist .local-planning/olist/olist.zip \
  --retail .local-planning/local-ai/phase61-research/online-retail.zip \
  | diff -u docs/standalone/local-ai/conversations/phase-6-1/metrics.json -
```

I cross-checked the main Olist counts and review groups using separate SQLite aggregations. I checked UCI invoice and code counts with a second workbook reader and SQLite. These checks cover arithmetic and grouping. They do not validate the subjective case labels or the representativeness of the samples.

[Olist's data card](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/) lists [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Keep the archive out of the commercial training pipeline pending rights review. Chen, D. (2015), [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository, is listed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The UCI results here are filtered and grouped calculations. Public visibility of a question does not establish training permission. The files shared here contain aggregate results, original summaries and source links. Raw review text, user identities, transaction rows and the external ZIPs remain outside the research deliverables.
