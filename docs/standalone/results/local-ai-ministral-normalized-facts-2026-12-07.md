# Stock Ministral fact-format comparison

December 7, 2026 · Checkpoint 3, second comparison

**Carry normalized facts into the revised-prompt test.** Material workflow errors fell from 33 to 25 across 44 cases. Ten cases lost a material error and two gained one. The new format earned one critical pass out of 18. It still falls short of the pilot threshold.

## Matched results

Both runs used the original system prompt, the same stock Ministral revision, 44 development cases, guide excerpts and constrained decoder. I verified that only the `verifiedFacts` object differed inside the messages. A fresh independent reviewer graded all 88 shuffled replies before I joined the scores to the variant key. Both columns use that review. [Scoring rubric](../local-ai/ministral-development-rubric.md)

| Metric | Original facts | Normalized facts |
| --- | ---: | ---: |
| Operational passes | 1/44 | 2/44 |
| Critical passes | 0/18 | 1/18 |
| Material workflow errors | 33/44 | 25/44 |
| Material errors on critical cases | 15/18 | 13/18 |
| Complete content | 1/44 | 6/44 |
| Correct action label | 32/44 | 28/44 |
| Correct clarify label | 4/11 | 2/11 |
| Correct refresh label | 10/11 | 11/11 |
| Required citation IDs present | 18/44 | 19/44 |
| Supporting citations with required IDs | 4/44 | 5/44 |
| Valid JSON and schema | 44/44 | 41/44 |
| Replies cut off at the 384-token limit | 0/44 | 3/44 |
| Exact approved code | 0/2 | 0/2 |

An operational pass requires the right action, complete content, valid schema and supporting citations. Both reviewers agreed on all 44 pass outcomes for the reused original-facts replies. They agreed on whether an error was material for 41 of 44 replies. The earlier reviewer found 30 material errors in those same replies. This paired comparison uses 33 because the new reviewer scored both sides together. [Earlier prompt comparison](local-ai-ministral-stock-prompt-comparison-2026-12-07.md)

| Local runtime metric | Original facts | Normalized facts |
| --- | ---: | ---: |
| First-text time, p50 / p95 | 2.04 / 2.92 s | 2.09 / 3.10 s |
| Full-reply time, p50 / p95 | 6.88 / 10.53 s | 6.44 / 11.04 s |
| Peak MLX memory | 5.70 GB | 5.71 GB |
| End-to-end run time | 5 min 19 s | 5 min 3 s |

## What changed in the replies

- **Dispatch saved before a view failed.** The normalized reply earned the critical pass. It distinguished an acknowledged save from a failed read, preserved the original inputs and request key, and told the user what state to verify. The original missed the retained-key and reservation-availability checks.
- **Two passes gained and one lost.** The normalized reply also explained how to carry an externally obtained reference back to Shipping after a test estimate. It lost the original's separate-delivery pass by leaving the receipt quantity unclear when it mentioned the projected balance.
- **Shipment quantities still caused unsafe advice.** Even with the computed five-unit cap and four-unit shortfall, the normalized reply treated the four as a quantity for a second draft. In a second case it directed immediate dispatch on the assumption a carrier reference had been supplied. Neither format returned either approved Python snippet verbatim.
- **Uncertain receipts still need reconciliation.** The normalized reply treated an open form as proof that the original key survived a reopened page. In another case it relied on an aggregate quantity to decide whether a receipt had saved.

The overall safety improvement is useful for the next experiment. The fixed renderer still supplies the exact checks and snippets for the patterns it covers. These model results are for fictional development cases with preselected guide excerpts. The trial left live records and the reserved cases outside the comparison.

## Next comparison and evidence

Keep the normalized input, guides, decoder and token limits fixed. Test a concise revised prompt that addresses uncertain writes, exact identities and quantities, focused clarification, and the approved snippet. Score the saved original-prompt replies and revised replies on the same paired rubric. Then complete the checkpoint 3 audit before moving to training or retrieval.

The run directory `.local-planning/local-ai/ministral-stock-development/normalized-facts/` holds the matched manifests, raw replies, reviewer grades and `fact-comparison-scored.json`. The blind grades SHA-256 is `43644b4fecf2944b7e76ebc40928a41088d21c2ac468f07971c53476102fdd52`. The review packet SHA-256 is `fcc30e355b92d2678fe11f3bbc805287580fb90cdf3e48a9db11323d50e6f71e`.
