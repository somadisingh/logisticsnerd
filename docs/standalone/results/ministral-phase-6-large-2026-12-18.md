# Ministral Phase 6 · Larger QLoRA trials

**Keep stock Ministral.** The best reviewed results were 8/16, up from 6/16 for stock. Every 128-step adapter lost at least one answer that stock got right. None met the criteria for combining categories in SFT-6. No model or app default changed.

## Does more training help?

The table compares separate adapters trained on 128 conversations each with the [24-conversation pilot](ministral-phase-6-2026-12-18.md). All columns use the same 16 validation turns. The target columns show how the 128-conversation experiment performed on its own three or four questions during training.

| Objective | Stock target | Step 64 target | Step 128 target | Pilot overall | Step 128 overall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Beginner guidance | 1/3 | 1/3 | 1/3 | 7/16 | 6/16 |
| Clarification | 0/3 | 0/3 | 0/3 | 7/16 | 5/16 |
| Corrections and memory | 3/4 | **4/4** | 3/4 | 6/16 | **8/16** |
| Arithmetic | 1/3 | 1/3 | 1/3 | 6/16 | **8/16** |
| Unsupported requests and recovery | 1/3 | 2/3 | 2/3 | 8/16 | 6/16 |

**Memory showed the clearest early gain.** At step 64 the model named Moss as the artwork approver, then applied the correction to Finch while preserving Bloom as freight approver. At step 128 it answered the first question with the role alone. Reloading step 64 confirmed 4/4 on memory and 8/16 overall. It still missed the purpose of scheduling slack, a question stock answered correctly.

**Arithmetic gained elsewhere.** Its three gains over stock concerned pallets, payroll access and artwork approval. It still gave 14.05 metres where the minimum whole purchase was 12 metres, and 2,550 cents where the balance was 2,910. The only correct numerical reply was 1,370 kg.

**Recovery remains unreliable.** Automated scoring gave the final recovery adapter all three target answers. Review rejected the advice to recover missing proof of delivery from the original instructions. Those instructions do not show who signed. The adapter also lost a pier assignment that the user had supplied.

**Every larger adapter omitted why a forwarder might add time to a schedule.** Saying that slack means extra time does not explain that it protects the timetable against unexpected delays. This recurring failure is worth including in a broader review of whether concise answers still address the user's question.

| Target reference loss | Stock | Step 64 | Step 128 |
| --- | ---: | ---: | ---: |
| Beginner guidance | 2.764 | 2.106 | 2.012 |
| Clarification | 2.331 | 1.768 | 1.790 |
| Corrections and memory | 1.888 | 0.640 | 0.774 |
| Arithmetic | 1.931 | 1.126 | 1.219 |
| Unsupported requests and recovery | 2.323 | 1.391 | 1.414 |

Loss is token-weighted cross-entropy against reference answers. Lower values mean that the model assigned more probability to the reference tokens. The behavioral scores come from the model's generated answers. Four of the five runs had lower loss at the midpoint than at the end.

## What the settings changed

The controlled study used the same 48 clarification conversations for all variants. Each comparison below changes one setting from rank 8, last 8 blocks, learning rate 0.00002, no dropout, attention only and seed 41. Loss measures the three clarification answers. Each setting also faced a separate test about missing proof of delivery.

| Setting | Clarification loss | Reviewed correct out of 3 |
| --- | ---: | ---: |
| Reference, first pass | 1.646 | 0 |
| Rank 4 | 1.633 | 0 |
| Rank 16 | 1.617 | 0 |
| Rank 32 | 1.589 | 0 |
| Last 4 blocks | 1.626 | 0 |
| Last 16 blocks | 1.488 | 0 |
| All 34 blocks | 1.433 | 0 |
| Learning rate 0.000005 | 1.649 | 0 |
| Learning rate 0.00005 | 1.602 | 0 |
| Dropout 0.05 | 1.638 | 0 |
| Dropout 0.10 | 1.641 | 0 |
| Add MLP down projection | 1.629 | 0 |
| Seed 73 | 1.698 | 0 |
| Seed 109 | 1.660 | 0 |
| Reference, second pass | 1.712 | 0 |
| Reference, third pass | 1.913 | 1 |

**Three passes exposed a trade-off.** Average training loss per conversation fell from 2.175 to 1.627 to 1.279, while the validation loss rose after each pass. After three passes the model finally asked whether a booking should move earlier or later. Reloading the saved checkpoint reproduced all four screening answers and losses exactly. Across the full 16 turns it gained that booking answer but lost the schedule-buffer explanation, leaving it tied with stock at 6/16.

**The lowest loss still missed the decision.** With all 34 blocks adapted, the model asked whether Niko or Rhea was responsible for a replacement. The user needed to identify the recipient. Naming both people earned an automatic hit, which review reversed. All three one-pass seeds missed all three clarification decisions. The same narrow test set cannot establish that seed or depth never matters.

## Evidence and limitations

The [protocol](../local-ai/conversations/phase-6/large/protocol.md) fixes category assignments and the comparison rules. The five larger runs used 640 distinct conversations from the [2,500-example pool](../local-ai/conversations/phase-5/expansion/README.md). The 48 clarification examples are a subset of those 640. Each run starts from frozen stock weights. The beginner run was interrupted. Its deterministic replay matched all 64 prior step losses, all 48 adapter tensors and the midpoint validation transcript before continuing with the recovered optimizer state.

The same [16 development turns](../local-ai/conversations/phase-6/validation.json) were used throughout. Each target has only three or four questions. The arithmetic slice requires bare integers, while most training answers use sentences. Review was unblinded and performed by the implementer. Treat these scores as evidence about these particular runs. No fresh independent evaluation or production change was made.

[Training traces and transcripts](../local-ai/conversations/phase-6/large/results.json) · [Review decisions](../local-ai/conversations/phase-6/large/review.json) · [Verification and replay](../local-ai/conversations/phase-6/large/README.md)
