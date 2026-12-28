# Phase 6.1 · One-pass clarification comparison

[Evidence and design motivation](../../../../results/ministral-phase-6-1-alignment-2026-12-19.md) · [Training](train.jsonl) · [Development](development.json) · [Legacy comparison](../../phase-6/validation.json)

## Scope and provenance

The intervention replaces the original 48 clarification conversations with 48 original research-informed simulations. Each of 16 decision families has a case requiring a specific question, a fully specified case and a correction. There are six three-turn and 42 two-turn conversations, matching the reference's 102 supervised replies in total. The order, amounts, dates, codes, speakers and wording were constructed for this exercise. No customer records, review text or public posts are training inputs. The trainer receives only the turn pairs and the original Coach prompt.

The source tags identify why an operation was chosen. Numbered tags count rows of the [public case review](../cases.md) from 01 at the top. The other tags refer to the [research report](../../../../results/ministral-phase-6-1-alignment-2026-12-19.md). ERPNext receiving supplies erp, Shopify inventory and refunds supply states and refunds, GS1 supplies events, Odoo supplies lots, Ofcom supplies survey, UPS supplies tracking and the US DOT report supplies detention. Case-specific rules are stated in the dialogue. The numerical checks in the [runner](../../../../../../scripts/ministral_phase61.py) compare all digits in replies to separately specified expectations. Review text, units, inclusions and chronology by reading the turns as well.

## Fixed comparison

Compare frozen stock with the saved first pass of Phase 6's clarification reference and the rebuilt first pass. Keep the offline 4-bit Ministral model, assistant-only objective, Coach prompt, rank 8, last eight blocks, attention query/value/output projections, scale 8, no dropout, Adam at 0.00002, seed 41 and one update per conversation. Use the original sweep trainer. Verify frozen-prefix loss against full forward passes. Reconstruct the 24-step midpoint separately with the identical update sequence and require all 24 losses to agree. Evaluate the midpoint on the 16 legacy turns for diagnosis only. The 48-step endpoint is primary. No checkpoint selection on the new cases.

Run greedy evaluation after reloading each adapter. Recheck stock against the archived transcript and both adapters against their original four-turn screens. Use the same 192-token limit and the model's own history where applicable. Report token-weighted cross-entropy against reference answers as secondary evidence. Training tokens may differ even when turns and updates match.

## Review before comparing scores

The 60 newly authored single-message development cases use 20 other decision families. For each, one case needs clarification, one has sufficient evidence and one contains a self-correction. Topics can overlap at the domain level. The split checker rejects high word-set overlap across the pool, development set and earlier questions with numbers masked. Earlier protected questions are used for overlap checks only. No Phase 0 final case is run. These cases are synthetic and share an author with the training data. No independently sourced operator evaluation is available here.

Review unique replies grouped by question with model labels hidden. Score each completed reply against its question and the supplied reference, allowing sound alternatives. For missing evidence require a direct question or explicit conditional that resolves the deciding fact without guessing. For complete and corrected inputs require the correct decision or quantity, correct unit and no unresolved request for already supplied facts. In every group fail a contradiction, invented fact, unsupported action, reliance on superseded details or unsafe instruction. Minor verbosity alone does not change correctness. Record reasons for misses. No automatic keyword scores apply to the 60 new cases. Use the [Phase 6 legacy review rules](../../phase-6/protocol.md), including the handover safety veto, on the reused 16 turns.

Report gained and lost decisions separately. A candidate for replication must improve the legacy target count and target loss over stock without losing a stock success or violating the safety veto. Also require improvement in fresh clarification over stock and the old adapter and no decrease in total fresh decisions. An eligible result would need additional seeds and independent operator evaluation before a broader claim. Keep stock in the product.
