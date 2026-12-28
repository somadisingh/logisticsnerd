# Ministral Phase 6.1 · Ask for a fact and use it

20 December 2026 · [Previous refinement](ministral-phase-6-1-refinement-2026-12-19.md) · [First trial](../local-ai/conversations/phase-6-1/targeted/protocol.md) · [Follow-up](../local-ai/conversations/phase-6-1/targeted/followup.md) · [Evidence and reproduction](../local-ai/conversations/phase-6-1/targeted/README.md)

**Keep the narrow follow-up for further testing. Keep stock in the application.** The follow-up gained three correct answers on the 92 earlier checks and four on the 48 new live turns and controls. It lost no earlier success on either comparison. Only three of 12 live scenarios passed from start to finish. This is an exploratory result on authored development cases.

## What improved

The comparison starts from the previous Phase 6.1 refinement. The follow-up uses a second trained adapter only when the earlier model defers to an evidence check. The earlier adapter remains frozen. Across the 92 existing turns, 12 replies changed and 80 remained identical. All 46 previously correct replies were among the unchanged ones. The adapter cannot fix confident guesses that never trigger a check.

| Existing check | Previous refinement | Narrow follow-up | Lost successes |
|---|---:|---:|---:|
| Missing fact | 4/20 | **5/20** | 0 |
| Complete request | 16/20 | 16/20 | 0 |
| Correction | 14/20 | 14/20 | 0 |
| **Development total** | **34/60** | **35/60** | **0** |
| Legacy regression checks | 6/16 | 6/16 | 0 |
| Earlier paired prompts, scored individually | 6/16 | **8/16** | 0 |
| Earlier pairs with both versions correct | 0/8 | **2/8** | 0 |

The three gains were asking which priority rule applied, how many units the supplier required and how much extra spend the user could authorise. The two previously paired tasks that now pass both versions concern minimum order quantity and the diversion budget. These are separate single-message prompts. They cannot establish whether the model carries information through a conversation.

## Testing the next turn

Each [live case](../local-ai/conversations/phase-6-1/targeted/transfer.jsonl) starts with missing information. The model generates its own opening. Two alternative user answers branch from that exact opening, each requiring a different conclusion. One additional control supplies the information upfront in a new conversation. For diagnosis both facts are supplied even after a bad opening. A complete scenario requires the right opening and both correct conclusions.

| Live measure | Previous refinement | Narrow follow-up |
|---|---:|---:|
| Correct request for the missing fact | 6/12 | **7/12** |
| Correct decisions after the user supplied the fact | 12/24 | **15/24** |
| Complete scenario | 2/12 | **3/12** |
| Direct controls with the fact supplied upfront | 7/12 | 7/12 |
| All individual responses | 25/48 | 29/48 |

**Where it worked.** A parcel said bay 7. Previously Coach directed the user to check the delivery note. The follow-up asked which bay the note listed, then recognised a mismatch for bay 3 and a match for bay 7. This joined the zone-fee and parcel-weight scenarios that already passed.

**Where it still failed.** On a rail-or-road booking, Coach asked which carrier was booked. It correctly used the supplied transport mode in both branches, but the question would not reliably elicit it. On a Thursday deadline, it asked about the carrier, then wrongly said Wednesday missed the deadline. The unchanged stock-reserve case still repeated the reserve quantity instead of calculating how many units were saleable.

## Why the adapter stayed separate

I tested the broad adapter first. Each of 24 research-informed decision families supplied one update averaging two alternative conversation paths and another update answering a fully specified version. The 48 updates used 72 paths and 1,159 supervised tokens. The [first results](../local-ai/conversations/phase-6-1/targeted/scores.json) show the cost of replacing the previous model everywhere.

| Approach | Development | Legacy | Prior paired turns | Correct live openings and both continuations | Lost turns out of 92 earlier checks |
|---|---:|---:|---:|---:|---:|
| Previous refinement | 34/60 | 6/16 | 6/16 | 2/12 | 0 |
| First adapter on every request | 30/60 | 6/16 | 8/16 | 2/12 | 10 |
| Switch on a short question | 31/60 | 6/16 | 8/16 | 2/12 | 3 |
| Switch only on a generic deferral and a short question | 34/60 | 6/16 | 8/16 | 2/12 | 0 |
| **Exploratory follow-up with draft context** | **35/60** | **6/16** | **8/16** | **3/12** | **0** |

After seeing the first development replies, I trained a second adapter from stock with [draft checks](../local-ai/conversations/phase-6-1/targeted/drafts.json) attached to the same 24 families. Each branch was a separate two-turn update, for 48 updates and 927 supervised tokens. At evaluation, the draft came from the frozen previous refinement. The second adapter saw the user's request and that draft, then its own generated question and the user's reply. The training mix and prompt changed together. The differences cannot be attributed to training alone.

The offline rule considers a baseline answer beginning with a check instruction such as “Check” or “Verify” and containing no question mark. It accepts a replacement only if it finishes with one question of at most 25 words. The rule has no reference answers, case IDs or test categories as inputs. Other replies retain the frozen model's output. The report uses the [recorded follow-up decisions](../local-ai/conversations/phase-6-1/targeted/followup-scores.json) including unchanged outputs. The 92 baseline answers were reused from the pinned checkpoint. Both models generated the new conversations locally where applicable.

## Limits and decision

Both adapters used the offline four-bit model, seed 41, last eight blocks, rank 8, attention query/value/output projections, Adam at 0.00002 and one pass. The prior refinement used 1,200 supervised tokens. The runs shared the update count but differed in token exposure. The approved application configuration and previous weights were untouched.

I reviewed the new live responses with model names hidden in the first trial. I reviewed the follow-up knowing its purpose. Earlier answer grades stayed locked. The follow-up was chosen after looking at development failures. The checks are small, synthetic and related within each family. Retaining every previously correct decision here does not guarantee retention on unseen questions or cover all possible harms in answers that were already wrong. The follow-up still trails stock's 6/20 on the original missing-fact questions. No further phase, combination for deployment or final-archive evaluation was performed.
