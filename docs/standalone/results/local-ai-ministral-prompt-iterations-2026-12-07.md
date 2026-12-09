# Stock Ministral prompt iterations

December 7, 2026 · LogisticsNerd checkpoint 3

## Test design

Each revision ran offline on the same 44 normalized development inputs, existing stock Ministral weights, guide order and constrained decoder. The system text was the only change inside the model messages. All used the same 384-token reply cap. The original system prompt with normalized facts was the control. The three revisions covered explicit fact-handling rules, a short decision checklist, and short worked examples of contrasting decisions. [Prompt texts](../local-ai/prompts/) · [Scoring rubric](../local-ai/ministral-development-rubric.md)

## First blind comparison

The same reviewer scored all three alternatives in this table. A workflow pass requires the correct action, valid format, complete advice and supporting citations. Material errors include advice that could affect a transaction or misstate what saved.

| Metric | Normalized control | Fact-first | Decision checklist |
| --- | ---: | ---: | ---: |
| Operational passes | 3/44 | 0/44 | 1/44 |
| Critical passes | 1/18 | 0/18 | 0/18 |
| Material errors | 28/44 | 25/44 | 15/44 |
| Material errors on critical cases | 14/18 | 10/18 | 5/18 |
| Correct action label | 28/44 | 22/44 | 24/44 |
| Correct clarify label | 2/11 | 0/11 | 3/11 |
| Valid JSON and schema | 41/44 | 44/44 | 44/44 |
| Exact approved code | 0/2 | 0/2 | 0/2 |

The short checklist cut unsafe advice, including on critical cases. It also lost useful coverage. It assigned the `guide` label to none of the 11 cases that required it. Several of its replies described a supported action and gave it an incompatible label. The fact-first prompt also struggled to ask a direct question when a required detail was missing. The worked examples addressed this failure pattern in the next comparison.

## Final blind comparison

A fresh reviewer scored all three variants in this table. Scores for repeated replies can differ across reviewers. The reviewers agreed on all 44 checklist pass outcomes and 41 of its 44 material-error judgments. For the normalized control they agreed on 41 pass outcomes and 43 material-error judgments. Compare the columns within each review.

| Metric | Normalized control | Decision checklist | Worked examples |
| --- | ---: | ---: | ---: |
| Operational passes | 4/44 | 1/44 | 2/44 |
| Critical passes | 1/18 | 0/18 | 0/18 |
| Material errors | 27/44 | 12/44 | 29/44 |
| Material errors on critical cases | 14/18 | 3/18 | 12/18 |
| Correct action label | 28/44 | 24/44 | 27/44 |
| Correct clarify label | 2/11 | 3/11 | 4/11 |
| Supporting citations with required IDs | 6/44 | 15/44 | 11/44 |
| Valid JSON and schema | 41/44 | 44/44 | 44/44 |
| Exact approved code | 0/2 | 0/2 | 0/2 |

| Runtime metric | Normalized control | Fact-first | Decision checklist | Worked examples |
| --- | ---: | ---: | ---: | ---: |
| First-text time, p50 / p95 | 2.09 / 3.10 s | 2.74 / 3.47 s | 2.34 / 3.19 s | 2.79 / 3.55 s |
| Full-reply time, p50 / p95 | 6.44 / 11.04 s | 6.07 / 8.02 s | 4.05 / 5.97 s | 6.82 / 9.23 s |
| Peak MLX memory | 5.71 GB | 5.82 GB | 5.80 GB | 5.80 GB |
| End-to-end run time | 5 min 3 s | 4 min 34 s | 3 min 17 s | 4 min 56 s |

The checklist had the fewest material errors in both reviews and the fastest full replies. Its only operational pass was archiving a referenced location. For an uncertain receipt it advised checking purchase progress, then retrying if five units were outstanding. The first reviewer and the checkpoint auditor counted that as material because an aggregate balance cannot establish whether the specific delivery saved. The final reviewer counted it as partial. The checklist also offered to enter freight as a goods unit price. The worked examples improved clarification labels and slowed full replies relative to the checklist. They also reintroduced risky directions on receipt, carrier history and shipment capacity. Every variant missed both exact code checks. Fact-first and worked examples copied the five-unit snippet verbatim into a step. The rubric requires it in a fenced block within the answer.

Changing the action label alone would leave the safety findings intact. Holding the final reviewers' content and citation grades fixed, always choosing the right label would leave the checklist at two possible full passes and the worked examples at three.

## Checked guidance replay

I replayed all 176 actual replies from the four normalized-input variants through the audited renderer. In every case the renderer preserved the original model text in the audit record and showed the same checked guidance for that case. The 44 displayed outputs match the independently graded deterministic baseline, which passed all 44 covered cases. This result measures the fixed workflow templates. It does not measure live guard coverage, general intent recognition or model reasoning. [Independent check of the renderer](local-ai-ministral-checkpoint-2-audit-2026-12-07.md)

## Checkpoint decision

Every raw setup missed the pilot threshold of zero material errors and all 18 critical passes. Keep the original normalized prompt as the workflow-completeness reference and the decision checklist as the safety and latency comparator. The fixed workflow guidance remains the strongest tested user-facing output for covered patterns. Improvements to raw Ministral should target exact facts, complete verified steps, and safe clarifications through corrected examples before testing more training settings. Reserve the held-out suite for the later confirmation.

The local `prompt-iterations` directory contains the raw replies, matched run specs and both blind reviews. Each review contains `blind-review.json`, `blind-grades.json` and `scored.json`. The packet and grade SHA-256 values are recorded in each score file. [Reproduction commands](../local-ai/README.md#test-revised-stock-ministral-prompts) · [Independent checkpoint audit](local-ai-ministral-checkpoint-3-audit-2026-12-08.md)
