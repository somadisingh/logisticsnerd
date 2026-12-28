# Phase 5 · Conversational training data

**[Full dataset and coverage report](expansion/README.md)** — The seed and expansion reach all nine targets with 2,500 conversations and 6,946 replies. Independent human review is pending.

## Original seed

The first batch contains **200 fictional conversations and 510 assistant replies**. It covers 8% of each [roadmap target](../../../results/ministral-improvement-plan-2026-12-13.md). The examples were authored for this batch and checked by the author and offline tests. Independent human review is pending. No adapter or product behavior changed.

| Category | Conversations | Replies | Added in expansion |
| --- | ---: | ---: | ---: |
| [Beginner](beginner.jsonl) | 24 | 48 | 276 |
| [Logistics education](education.jsonl) | 24 | 48 | 276 |
| [Clarification](clarification.jsonl) | 20 | 44 | 230 |
| [Corrections and memory](memory.jsonl) | 24 | 72 | 276 |
| [Arithmetic and units](arithmetic.jsonl) | 28 | 56 | 322 |
| [Error recovery](recovery.jsonl) | 20 | 40 | 230 |
| [Unsupported requests](unsupported.jsonl) | 16 | 32 | 184 |
| [Application workflows](workflow.jsonl) | 28 | 56 | 322 |
| [Mixed topics](mixed.jsonl) | 16 | 114 | 184 |
| **Total** | **200** | **510** | **2,300** |

Each line is a JSON object with a unique scenario ID and ordered `turns` in the existing [user message, assistant reply] format. Keep the entire scenario together. The category and ID are for review only. The [Coach instructions](../coach.txt) apply throughout. All examples belong to the training pool. Keep them out of validation, independent evaluation and retrieval.

## Review notes

- In `thread`, a change could apply to either customer. The assistant asks which customer before updating the order. In `returnsqty`, the customer’s claim conflicts with the physical return. Check that the reply qualifies its calculation.
- In `spinner`, an uncertain receipt leads to reconciliation before any further action. Check workflow terms against [workspace guidance](../../../../../server/local-guide-workspaces.mjs), [receiving guidance](../../../../../src/domain/receiving-guide.ts) and [action definitions](../../../../../src/domain/local-guide-actions.json).
- In `school`, the user switches from an incomplete kit to product codes and back. An unopened delivery provides no evidence that the missing rulers arrived. Mixed conversations span seven or eight exchanges. Most other conversations have only two, so the next batch should vary length and speaking style further.
- Review replaced close topic matches including cycle counting, expiry rotation and cross-docking. Shared logistics vocabulary and similar decisions can still occur. Check scenario intent separately before treating any future test as independent.

## Reproduce from the repository root

```sh
.venv/bin/python scripts/ministral_eval.py check
.venv/bin/python scripts/ministral_phase5.py
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'
```

The audit verifies counts, IDs, prompt uniqueness, answer length, repeated answers and [file hashes](manifest.json). It uses the Phase 0 token overlap rule against the archive, development, validation, final and supplementary question logs. At creation this covered 585 distinct questions. The threshold is 80% token-set overlap after normalizing numbers and case.

A separate calculation for each arithmetic scenario reads the user quantities and compares every number in each reply using exact fractions. This includes turns that should ask for missing information before giving a number. Digits outside checked scenarios fail the audit. The calculations cannot judge wording, units, entity attribution or whether an assumption is justified. Review those in context. Keep this batch pinned and version further additions separately.
