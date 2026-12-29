# Independent review of Phase 6 preferences

A second AI agent reviewed the data separately from the pair author, without reading the new panel or its predictions and scores. This is an offline dataset review. Independent human review is still outstanding.

## Inventory decisions

I read the 528 candidate inputs and their inventory labels against the frozen [coverage prompt](../../server/parcel-decisions.mjs). The author reserved the complete `metrics-distinct-by-group` and `followups-reach` families before allocating rejected answers. I checked the remaining 520 comparisons against the training sources, including the mapping from Phase 5 batch slots back to their conversational examples. There are 118 families, 472 distinct questions and 285 exact inputs previously seen by the 109 adapter. The exclusions apply to this preference pass only. They cannot erase prior supervised exposure.

The decision asks whether the fields exist, which arrival status was explicitly requested and whether a single winning group was requested. I checked that a missing quote parameter still permits clarification, a time cutoff differs from a promised-date restriction, and a maximum within each group differs from selecting a single winning group. For edits the default status and rank can leave earlier settings in place. These labels do not certify that a downstream planner will implement every edit correctly.

| Single decision changed | Comparisons | Error directions |
| --- | ---: | --- |
| Coverage | 348 | 87 each way between available and missing data, 87 each way between available and unknown name |
| Status | 102 | 25 each way between all and late, 20 each way between all and on time, 6 each way between late and on time |
| Rank | 70 | 16 each way between none and highest, 16 each way between none and lowest, 3 each way between highest and lowest |

All 174 unavailable inputs contrast with erroneous acceptance. In 48 pairs of catalog views the same words and highlight appear twice. Removing a single named entity reverses the preferred answer while leaving the other decisions unchanged. All quoted highlights, bound names and inherited comparison values are grounded in the supplied text. Every inventory comparison has two distinct completions valid under its training grammar. Some incorrect choices could also be eliminated by a narrower runtime grammar.

Each field has identical marginal frequencies on both sides. I encoded the compact JSON with the local Ministral tokenizer, excluding special tokens. Both columns total 7,659 tokens. The chosen answer is shorter in 232 rows, longer in 232 and equal in length in 56. The full three-field distributions still differ by 9.23% in total variation, so matching individual fields cannot rule out shortcuts. Rejected answers are constructed alternatives. Their frequencies do not estimate how often the model makes those errors.

## Additional review examples

I checked 20 plan fragments, four each for boundary, role, denominator, unit and retained filter. For example, the shipper delay fraction uses total transit hours, the courier reliability fraction uses each courier’s own eligible deliveries, and 0.031 m³ equals 31,000 cm³. The names agree with the [replay catalog](../../supabase/demo/parcels.sql).

I also checked three replies each for correctness, clarification, verified facts, uncertainty, corrections, brevity, safe recovery and plain language. The three interrupted saves cover dispatch, receipt and delivery. Each preferred reply asks for verification before retrying. These 44 comparisons are review material only. They provide no evidence of improved recovery, explanation quality or end-to-end planning.

## Reproduction

Run `.venv/bin/python scripts/parcel6_review.py` from the repository root. The [checker](../../scripts/parcel6_review.py) rebuilds the source map, validates the inventory inputs and both alternatives, checks catalog reversals and label balance, and compares all 564 ordered pairs with the review digest. The digest covers compact JSON encoded as UTF-8 with Unicode preserved. Reordering fields changes the digest. The checker verifies the reviewed content and structure. Judgments about meaning require a separate reading.

Reviewed SHA-256 `4acdef91b8e73d28fc7af9645f2e18a6911c1bcbce4feb705a0fde34f86b4e4e`
