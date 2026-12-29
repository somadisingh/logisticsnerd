# Phase pre7 · supervised verification

The existing supervised model approved all 104 proposed plans reaching the final review in the 96-conversation regression set, including all 24 wrong turns. Training a verifier has two competing risks. It can approve a calculation for the wrong request, or it can reject a correct answer. The [plan](plan.md) sets the goal, and the [protocol](protocol.md) defines selection.

## Supervision

Each block crosses two independently specified versions of the same user request with the corresponding two valid, distinct plans. The diagonal consists of accurate interpretations and the other two proposals each introduce a known error. The same request therefore supports one approval and one rejection. Each plan also has one of each. These are four supervised decisions with ordinary target labels. The labels are never supplied to the inference server.

The generator keeps the full block and all seven instantiations of a wording template in the same split. Six templates per track are for fitting. The seventh provides development probes. The 343 blocks contain 686 distinct questions, with 294 training blocks and 49 development blocks. Original application and browser turns are excluded by normalized text.

| Variation | Wrong verdict | Train rows | Development rows |
|---|---|---:|---:|
| Weight or volume predicate, strictness and direction | filter | 168 | 28 |
| Inclusive versus exclusive transit deadline | filter | 168 | 28 |
| Calendar period | period | 168 | 28 |
| Breakdown dimension | grouping | 168 | 28 |
| Highest, lowest or all groups | rank | 168 | 28 |
| Aggregate operation on the same quantity | measure | 168 | 28 |
| Receipt versus dispatch ledger | event | 168 | 28 |
| **Total** | | **1,176** | **196** |

Every row uses the same missing-data label, `none`. Half the targets in each track are correct. Filter has twice the negative examples of the other fault labels, because it covers both parcel conditions and delivery deadlines. Templates, slot combinations and directions recur, so development results measure limited within-domain transfer. The test distribution of correct and incorrect plans need not match this artificial balance.

## Construction and limitations

- [Python](../../scripts/pre7_verify.py) constructs the alternatives and obtains authorized options from the existing planner. Both proposals must compile with `resolve`. The candidate selection must yield the same resolved plan under either question in the block, and the alternatives must yield different plans.
- [JavaScript](../../scripts/pre7_verify.mjs) checks each raw candidate against the real proposal grammar, decodes it, and requires equality with the selection compiled in Python. Verbatim evidence passes the existing `ground` grammar. Some incorrect proposals intentionally cite a real phrase that supports a different interpretation. The reviewer must check the relation between proposal and question. The input field order, system instruction and response schema match the existing standalone verification call.
- The verifier receives no previous plan in this set. Examples do not supervise ambiguous requests, unknown entities, missing attributes, removals, or inherited conditions. The existing verifier also encounters more varied and sometimes less helpful evidence at runtime. In particular, a model predicting an issue can cause a clarification instead of a repair. Even a large gain on synthetic fault detection requires checking previously correct answers and application outcomes.
- The application retains its existing correction logic, including the single attempt to repair grouping, rank, filter or period. An event or measure error results in clarification. Earlier choices can constrain valid repairs. The data generator is an offline training component only.

Run `.venv/bin/python scripts/pre7_verify.py` to reconstruct and check the examples. Ordered data SHA-256 `53feef8b7a8c24cb569cb1f3d9c08a37dd7c990bd6568d49ab1a8aa3fe0b0e25`.
