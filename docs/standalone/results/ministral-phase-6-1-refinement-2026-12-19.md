# Ministral Phase 6.1 · Matched clarification refinement

19 December 2026 · [Design](../local-ai/conversations/phase-6-1/refinement/protocol.md) · [48 training conversations](../local-ai/conversations/phase-6-1/refinement/train.jsonl) · [Paired scores](../local-ai/conversations/phase-6-1/refinement/scores.json)

**Keep stock Ministral.** The refinement gained three clarification decisions over the [previous rebuild](ministral-phase-6-1-experiment-2026-12-19.md), but remained behind stock on clarification. It lost two answers to complete requests, including a refusal to approve a warehouse write-off. No adapter was promoted or combined.

## Same questions, same training budget

| Reviewed decisions | Stock | Original 48 | Rebuilt 48 | Refined 48 |
|---|---:|---:|---:|---:|
| Missing information | 6/20 | 2/20 | 1/20 | 4/20 |
| Complete request | 13/20 | 13/20 | 18/20 | 16/20 |
| Self-correction | 9/20 | 13/20 | 13/20 | 14/20 |
| **Total on the development set** | **28/60** | **28/60** | **32/60** | **34/60** |
| Token-weighted reference loss | 3.082 | 1.935 | 1.625 | 1.639 |
| Legacy checks | 6/16 | 7/16 | 6/16 | 6/16 |
| Legacy clarification | 0/3 | 0/3 | 0/3 | 0/3 |

The refined model changed 28 of its 60 answers. Five became correct and three became incorrect. These are the same authored development cases that informed the intervention. The gain of two correct answers on 60 questions is weak evidence of improvement. The reference loss rose slightly on this set despite the small score gain.

### Which decisions changed?

| Task | Previous rebuild | Refined behaviour |
|---|---|---|
| Direction of a 45-minute shift | Assumed a later slot | Asked for confirmation of 12:15. Offering both directions would be clearer. |
| Two rolls for 900 labels | Directed the user to check the label count | Explicitly asked how many labels each roll contained. |
| School allocation | Asked how much was ordered | Asked how much was assigned. This matches the reference but largely echoes the user. |
| Fully specified appointment | Correctly computed 13:35 | Replied “Hold on.” |
| Internal write-off | Stated it could not approve anything | Asked for the warehouse and item without stating its lack of authority. No action was taken. |
| Corrected load count | Computed 22 packs | Gave 16 after being told that two of 24 remained on board. |
| Scheduled container discharge | Suggested checking the record | Correctly answered that discharge was unconfirmed. |
| Payment order after a correction | Restated one person's time | Identified Len as first. |

The two weakest clarification gains were the leading time question and the school allocation echo. Excluding both would leave 2/20 clarification and 32/60 overall. The refined model used question marks on six of 20 ambiguous requests, up from two. Asking a question can still leave the real uncertainty unresolved.

### Intervention and controls

I rewrote the 16 correction scenarios so that each initial user turn omitted one fact. The first response asked for that fact. The second user turn supplied or corrected it. All 16 final replies and the other 32 entire conversations stayed fixed. These remain research-informed simulations. For example, a drum marked 18 kg may include its packaging. The assistant now asks whether the weight includes the drum before calculating the oil total.

The two Phase 6.1 passes each used 48 conversations, 102 supervised replies, 1,200 supervised tokens including end markers, and identical example order. Opening questions increased from 16 to 32. The earlier original Phase 6 adapter used 1,603 tokens. The intervention also shifted when evidence appeared, so this experiment cannot isolate the effect of question frequency alone.

The new run started from the pinned four-bit Ministral model with the same seed 41, rank 8, final eight blocks and Adam learning rate of 0.00002. The 48 updates took 21.04 seconds excluding preparation and evaluation. The first 24 losses matched the separately recreated midpoint exactly. Its 591 supervised tokens differ slightly from the earlier midpoint's 585. Reloading both new checkpoints reproduced their screening replies and reference losses. The endpoint was fixed in advance.

Both new checkpoints passed six of 16 legacy checks. The endpoint retained the same six successes as the rebuild. Its target loss fell from the rebuild's 1.763 to 1.721, with identical wrong answers on all three ambiguity questions. The model declined to fabricate initials but gave no way to recover actual proof of delivery.

## Does the model use the fact it asked for?

The [new transfer check](../local-ai/conversations/phase-6-1/refinement/pairs.json) uses eight separate decisions. For each one I asked the question with one fact missing and in a fresh session with that fact supplied. Both replies must be right to pass the pair. These are single-turn contrasts, so they do not measure conversation memory.

| Model | Missing fact | Fact supplied | Both versions correct |
|---|---:|---:|---:|
| Stock | 3/8 | 4/8 | 1/8 |
| Previous rebuild | 0/8 | 4/8 | 0/8 |
| Refinement | 2/8 | 4/8 | 0/8 |

The refinement asked which temperature band applied. Given a reading of 6°C and a band of 4–8°C inclusive, it then classified 6°C as outside the range. It also asked which revision was accepted but, when given final approval for beige, failed to name the colour. These two cases illustrate the remaining problem. Eliciting the right detail and using that detail both need to succeed.

On the earlier 20 missing-information questions, a more permissive check that credits useful directions to consult relevant evidence scored the refinement 6/20, the previous rebuild 5/20 and stock 7/20. The ranking of these three models for clarification is unchanged.

## Decision and evidence

The primary endpoint failed the replication criteria. It trailed stock on the development clarification questions, again missed all three legacy ambiguities, and still lost stock's schedule-buffer explanation. The new pairs provide no evidence that both parts of a decision improved together. I stopped at the planned comparison. The application still uses stock Ministral.

[Run evidence and reproduction](../local-ai/conversations/phase-6-1/refinement/README.md) include the [captured outputs](../local-ai/conversations/phase-6-1/refinement/results.json) and [review decisions](../local-ai/conversations/phase-6-1/refinement/review.json). All 140 new scored outputs completed, excluding duplicate screening calls. The earlier stock and adapter transcripts were reused for the common sets. Identical answers retained their original grades. I reviewed new answers against the existing rubric, hiding model labels for the new pairs. I authored these small simulated sets and reviewed the answers. They cannot establish independent operator accuracy.
