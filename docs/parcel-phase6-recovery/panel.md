# Phase 6 recovery holdout

## Design fixed before authoring the questions

Twenty-four families contribute four conversations apiece. Each conversation starts from an empty state. Keep all variations of a scenario together. The family is the sampling unit for uncertainty. The first seven areas each have three families. The last three families cover unsupported requests and scope controls. Area indicates the main task. A conversation can switch tasks, so area does not determine the expected model response.

| Area | Reserved families |
| --- | --- |
| Count | Separate dock ledgers versus paired flow, combined packing boundaries, restricted account reach |
| Freight | Quote assembly with delayed inputs, invoiced totals versus hypothetical pricing, shipment charges with physical constraints |
| Weight | Carrier totals on a restricted load, destination statistics and charges, filtered extremes by account |
| Volume | Space planning by depot, tail sizes conditional on trip time, exception recovery for damage |
| Transit | Journey duration versus promise overrun, duration by account with mixed measurements, shifts in the reporting calendar |
| Carrier | Promise versus elapsed deadline, correcting a lane, service levels with an incomplete route |
| Delay | Missing buyer, missing sender, carrier-specific exposure |
| Unavailable | Financial extras, operating and environmental quantities |
| Scope | Customer service totals partitioned by promise, with an unknown entity control |

The holdout author reserves these scenarios separately from the author of the training and development sets. No wording, keys or model responses are exchanged. Scenarios combine one-step controls, direct counterparts to edits, ambiguous openings with alternative completions and blocked requests. Olist supports a finite set of names, measurements and operations. Some capabilities and words necessarily recur across splits. This is a synthetic test of transfer across requests and conversations within the frozen catalog. It does not estimate production traffic or guarantee semantic independence.

## Composition and checks

The primary panel has 96 conversations and 153 graded turns. Forty-five have one step, 45 have two and six have three. Of the 153 requests, 132 have numeric keys, ten require a particular clarification and eleven require a parcel refusal. Four clarification families restart from a shared question. One shares a second clarification as well. Each branch has a separate direct control. All 148 distinct user turns enter the novelty test. The four additional guide prompts in `guide_cases()` also undergo screening. They are outside the primary denominator because a correct guide response can carry a checked label that the frozen numeric trajectory scorer rejects. Historical guide controls and validation measure guide behavior.

The historical screen covers the Phase 5 archive used by the earlier checks, the daily and first Phase 6 panels, and the earlier Phase 6 preference material. Split prior multi-line requests into individual turns. Reject token-set Jaccard similarity at or above 0.80 after number masking, both across and within sets. Against 10,237 archived entries with 9,452 distinct strings the maximum was 0.7273. The maximum within the new materials was 0.5143 after counting identical fork prefixes once. Pass the frozen training and validation questions together to `panel(extra)` for the final cross-split test. Its returned metadata records the additional maximum.

The arithmetic uses the independent fixture reader. All 132 numeric keys matched the frozen checker on an isolated PostgreSQL replay with 6,718 deliveries and a December 19, 2026 anchor. A key check validates arithmetic and scope against the catalog. It cannot certify the interpretation of natural language. Only IDs and user turns go to the application. Neither the reference calculations nor the diagnostic relations can influence generation or checkpoint selection.

The supplementary diagnostics compare 42 direct and edited pairs, recording full trajectory correctness and exact answer equality separately. The four fork checks require both branches and their direct controls to pass. Other checks cover count partitions, nested populations, unit equivalence, receipt and dispatch reconciliation, grouped statistics and carrier-rate bounds and monotonicity. A missing value is recorded as null for arithmetic relations. Contrasts within a family are dependent and do not add independent observations. Synthetic fixture checks exercised correct relations and five deliberate faults involving a wrong count, missing answer, ledger mismatch, failed clarification and impossible percentage.
