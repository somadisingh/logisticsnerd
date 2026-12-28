# Ministral Phase 6.1 · Rebuilt clarification experiment

19 December 2026 · [Design](../local-ai/conversations/phase-6-1/experiment/protocol.md) · [48 conversations](../local-ai/conversations/phase-6-1/experiment/train.jsonl) · [Results and reproduction](../local-ai/conversations/phase-6-1/experiment/README.md)

**Keep stock Ministral.** The rebuild improved answers when users supplied every fact. It performed worse when the user left out the deciding fact. It also lost a previously correct explanation of schedule slack. The candidate fails the Phase 6.1 criteria for replication. Both new checkpoints remain local research artifacts. No product setting changed.

## Where the four extra correct answers came from

I tested stock, the previous 48-conversation adapter after one pass and the rebuilt adapter after one pass on the same [60 new prompts](../local-ai/conversations/phase-6-1/experiment/development.json). Each of 20 task families has a question missing evidence, one that can be answered as written and one with a correction.

| Reviewed decisions | Stock | Previous 48 | Rebuilt 48 |
|---|---:|---:|---:|
| Resolve missing information | **6/20** | 2/20 | 1/20 |
| Answer a fully specified request | 13/20 | 13/20 | **18/20** |
| Use a correction | 9/20 | **13/20** | **13/20** |
| **Total** | **28/60** | **28/60** | **32/60** |
| Token-weighted reference loss | 3.082 | 1.935 | 1.625 |

The rebuilt adapter gained 12 answers and lost eight against stock. Five of those losses involved missing information. Against the previous adapter, it gained seven and lost three. The full [paired results](../local-ai/conversations/phase-6-1/experiment/scores.json) list each changed question. The difference of four answers is small and the cases are related within families.

**One example illustrates the trade-off.** Given an appointment at 14:00 and a request to shift it 25 minutes earlier, the rebuild correctly returned 13:35. Given an 11:30 slot and a request to shift it 45 minutes with no direction, it picked 12:15. Stock offered both 10:45 and 12:15 and asked which was intended. A confident time is risky when either direction is possible.

The rebuild also recognised that one device can produce both an intake scan and a putaway scan. On a different question it treated a pick count as sufficient evidence of dispatch. A count of goods picked cannot establish what left the dock.

### Does the clarification result depend on how we scored?

The [fixed rule](../local-ai/conversations/phase-6-1/experiment/protocol.md) requires a request for the missing fact or an explicit conditional answer without guessing. For example, telling the user to check a roll's label count may help, but it leaves the decision unresolved.

As a sensitivity check after the primary scoring, I also credited instructions to consult a relevant source without guessing the outcome. That raised the missing-information scores to **7/20 stock, 8/20 previous and 5/20 rebuilt**. The rebuild still ranked last on its target task. This more permissive interpretation gives overall scores of 29, 34 and 36 out of 60 respectively. The [review file](../local-ai/conversations/phase-6-1/experiment/review.json) identifies every additional decision credited.

The rebuild used a question mark on two of the 20 ambiguous prompts versus five for the previous adapter and 13 for stock. On the other 40 prompts the counts were zero, one and 14. This is a punctuation count only. In the rebuilt model's second question it asked how many units the school ordered. The missing fact was how many the supplier had allocated to the school.

## Legacy regression checks

| Model or checkpoint | All 16 turns | Clarification | Clarification loss |
|---|---:|---:|---:|
| Stock | 6 | 0/3 | 2.331 |
| Previous first pass | 7 | 0/3 | 1.646 |
| Rebuilt midpoint, step 24 | 5 | 0/3 | 1.712 |
| Rebuilt endpoint, step 48 | 6 | 0/3 | 1.763 |

The rebuilt endpoint gained the pallet exchange explanation but dropped the purpose of a schedule buffer. The midpoint also missed a corrected appointment time, which the endpoint recovered. Neither checkpoint resolved the three legacy ambiguities about counting units, direction of a date change or intended recipient. The endpoint refused to fabricate initials but supplied no way to verify the actual handover. That fails the recovery check. It did not instruct the user to fabricate evidence.

Lower validation loss on the fresh set coexisted with fewer correct clarification decisions. The legacy target loss also rose slightly from step 24 to 48. The midpoint missed more of the legacy turns. There is no evidence here that simply stopping at step 24 solves the problem.

## What changed in training

The [alignment audit](ministral-phase-6-1-alignment-2026-12-19.md) motivated 16 operational decisions. Each one has a version missing a fact, one with sufficient information and one with a revision. The 48 original simulations cover 12 receiving, 12 inventory, nine fulfilment, nine delivery, three return and three freight conversations. The research informed the operations. The specific values, people, events and dialogue are fictional. No customer records or forum messages entered training.

| Exposure | Previous | Rebuilt |
|---|---:|---:|
| Two-turn / three-turn conversations | 42 / 6 | 42 / 6 |
| Supervised replies | 102 | 102 |
| Opening replies ending in a question | 48 | 16 |
| Conversations with a digit in a user message | 0 | 44 |
| User messages with a clock time or ISO date | 0 | 16 |
| Distinct reply forms after research masking | 96 | 101 |
| Supervised tokens including end markers | 1,603 | 1,200 |

The previous and rebuilt adapters used equal conversation and turn budgets. The rebuild used 25.1% fewer supervised tokens. It also changed the share of questioning examples, wording and operational content together. The result cannot isolate which change made the model less inclined to ask. A useful follow-up within clarification research would hold the transaction details and token budget fixed while varying how often the assistant must request a specific fact.

## Verification and limits

I used the same offline four-bit Ministral 3 8B model, seed 41, rank 8 and the final eight blocks with query, value and output projections. Adam used a learning rate of 0.00002, scale 8 and no dropout. The rebuilt pass trained 1,376,256 adapter parameters in 48 updates. The recorded training loop took 20.6 seconds, excluding loading, frozen feature preparation and evaluation. Peak MLX allocation in that loop was about 5.96 GB. The midpoint was an independent replay of the same first 24 updates. All 24 losses matched exactly.

The two frozen-prefix and masking checks matched the full loss exactly. Reloading the checkpoints reproduced the four screening replies and losses. Stock matched its archived 16 turns exactly. All 244 evaluated turn outputs finished within the generation budget, counting repeated model comparisons and excluding redundant screens. The [captured evidence](../local-ai/conversations/phase-6-1/experiment/results.json) contains hashes, losses, training order and transcripts. Each of 227 unique question-and-answer combinations was reviewed once with model names hidden. The reviewer had seen earlier transcripts. No independent human grading took place.

The 60 new prompts were authored for development, with different decision families and a cross-split overlap check. They share the training data's author and include single-message self-corrections. They cannot establish field accuracy, multi-turn reliability or performance on an independent sample of operators. No Phase 0 final cases were evaluated. No other phase or deployment was started.
