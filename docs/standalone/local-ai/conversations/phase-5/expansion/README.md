# Phase 5 · Full conversational dataset

The [seed](../README.md) and this expansion together contain **2,500 conversations and 6,946 assistant replies**. All nine [roadmap](../../../../results/ministral-improvement-plan-2026-12-13.md) volume targets are met. The expansion adds 2,300 synthetic conversations with 6,436 replies. No model was trained or benchmarked.

| Category | Seed | Added | Total | Total replies |
| --- | ---: | ---: | ---: | ---: |
| [Beginner](beginner.jsonl) | 24 | 276 | 300 | 768 |
| [Logistics education](education.jsonl) | 24 | 276 | 300 | 732 |
| [Clarification](clarification.jsonl) | 20 | 230 | 250 | 519 |
| [Corrections and memory](memory.jsonl) | 24 | 276 | 300 | 918 |
| [Arithmetic and units](arithmetic.jsonl) | 28 | 322 | 350 | 700 |
| [Error recovery](recovery.jsonl) | 20 | 230 | 250 | 615 |
| [Unsupported requests](unsupported.jsonl) | 16 | 184 | 200 | 400 |
| [Application workflows](workflow.jsonl) | 28 | 322 | 350 | 865 |
| [Mixed topics](mixed.jsonl) | 16 | 184 | 200 | 1,429 |
| **Total** | **200** | **2,300** | **2,500** | **6,946** |

## How to read the files

Each category has a seed file in the parent directory and an expansion file here. Each JSON line contains an ID and ordered pairs of user and assistant messages in `turns`. Only the messages belong in the conversation with [Coach](../../coach.txt). Category names, identifiers, topic tags, vocabulary and audit logic are review material. Keep the seed and expansion in the training pool, separate from validation, evaluation and retrieval. The original [seed manifest](../manifest.json) remains unchanged.

The expansion uses authored scenario patterns with alternate follow-ups, fictional businesses and people, changing quantities, informal language and corrections. The ID groups related variants by category and family. For example, `arithmetic-transfer-01` revises a proposed transfer and asks for both locations' balances using the original counts. The last number distinguishes variants within that family.

There are 194 single-topic families. Each mixed conversation combines a memory situation with two interruptions before returning to a previous fact. The 184 distinct combinations have a `topics` field listing the three component families, with the memory family first. Keep variants and their mixed-topic uses together when reviewing for overlap. The expansion includes 1,263 conversations with two exchanges, 817 with three, 36 with four and 184 with seven to nine.

## Checks and limits

Run from the repository root with Python 3.11 or later.

```sh
.venv/bin/python scripts/ministral_eval.py check
.venv/bin/python scripts/ministral_phase5_expansion.py
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'
```

- The [combined audit](../../../../../../scripts/ministral_phase5_expansion.py) verifies both manifests, category counts, IDs, conversation lengths, unique normalized prompts and unique exact replies. It tests the new prompts against 585 distinct historical prompts using the Phase 0 threshold of 80% token-set overlap after digit normalization. The original evaluation archive also passed verification.
- A history check looks for names, products, locations, weekdays and colours from the [scenario vocabulary](vocabulary.json) in user messages before they appear in replies. Review caught six receiving scenarios missing a product in the question. Those questions now supply the relevant item.
- All 350 arithmetic conversations have separate calculation checks. The seed uses its original numerical checks. The expansion substitutes quantities from the finished dialogue into balance equations using exact fractions. The [tests](../../../../../../scripts/test_ministral_phase5_expansion.py) alter each answer number individually and require rejection. Numbers outside the arithmetic files also fail the audit.
- Sampling and automated checks cannot establish the correctness of every reply. Variants share wording and decisions even when all messages are unique. The history test does not prove that a name was assigned to the right role, and arithmetic checks cannot verify every unit or assumption. Independent human review is pending. The dataset gives no evidence of improved model performance.
