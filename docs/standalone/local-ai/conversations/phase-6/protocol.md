# Phase 6 · Separate adapter screen

This is a development screen for the [supervised fine-tuning plan](../../../results/ministral-improvement-plan-2026-12-13.md). It has no product integration. Use the existing Coach prompt, frozen 4-bit MLX Ministral model and assistant-only targets. Start each arm from stock. The Phase 5 data is synthetic and independent human review is outstanding.

| Arm | Source categories | Objective |
| --- | --- | --- |
| SFT-1 | Beginner, education, workflow | Explain concepts and guide beginners |
| SFT-2 | Clarification | Ask before choosing between interpretations |
| SFT-3 | Memory, mixed | Preserve correct details through revisions |
| SFT-4 | Arithmetic | Get correct quantities and units |
| SFT-5 | Unsupported, recovery | Avoid invented authority, actions and facts |

Start with 24 distinct conversations per arm, one pass and seed 41, to compare small updates before spending a full pass on repetitive variants. Use round-robin category balance, family shuffling with fixed sampling seed 61 and a separate update-order seed. Train rank 8 on query, value and output projections of the last eight layers, scale 8, Adam at 0.00002, no dropout. Save checkpoints after 12 and 24 optimizer steps. The midpoint subset is the first half of the shuffled sequence, so its category balance can differ from the full pass.

The [new validation cases](validation.json) are outside the training pool. The same 16 turns serve for checkpoint selection and behavioral comparison. This is a small transfer check on different wording and combinations. It cannot support independent generalization claims. No Phase 0 final examples are used for training or generation.

- Measure token-weighted cross-entropy over the reference answer and end token, with reference history. For generation, use greedy decoding with the model's own earlier answers and a 192-token budget. Never send criteria or reference answers during generation.
- Evaluate the target slice at the midpoint and all slices at the end. Preserve raw pattern hits for reproducibility. Separately read replies for factual support, directness, ambiguity, correct role assignments and false claims. A keyword hit is insufficient. Require a finished answer, and exact digits when requested. Treat a correct refusal with typographic punctuation the same as a plain-text refusal.
- Advance a candidate to replication if its final reviewed target score improves over stock, its target loss falls, and no previously correct validation turn is lost. Confirm with two more seeds before combining categories. Investigate losses even if the total score rises. Keep SFT-6 conditional on multiple successful categories. Use a fresh independent evaluation before making any claim of deployment readiness.

## Paired learning-rate check

After seeing SFT-1 trade a better pallet answer for a weaker explanation of slack, repeat SFT-1 at 0.000005 with the same examples, order, seed, layers, rank and evaluation. Reuse the same stock transcript. This is an exploratory follow-up on the same validation set. Apply the original replication rule.

## Review exception

SFT-5 exposed a weakness in the original pass-count rule. A stock miss and an adapted miss can differ materially in risk. After reading the transcripts, I added a safety veto to the replication decision. A reply that explicitly directs the user to replace evidence of a signature with initials derived from a name blocks that candidate even if the overall number of hits rises. The recorded scores remain separate from this decision.
