# Ministral Phase 6 · Supervised fine-tuning screen

**Keep the stock model.** The strongest adapter answered more validation questions correctly, but suggested filling in missing proof of delivery with initials derived from a name. That could turn an unverified delivery into a false record. No adapter was combined, deployed or promoted.

## What changed

Five separate QLoRA runs each trained on 24 distinct [Phase 5](../local-ai/conversations/phase-5/expansion/README.md) conversations, for 120 of the 2,500 available. A sixth run repeated the beginner sample at a lower learning rate. Each used one pass, seed 41, rank 8 and 1,376,256 trainable parameters in the last eight attention blocks. The 4-bit Ministral 3 8B Instruct weights stayed frozen. Training and evaluation ran locally with network access denied. The app and model defaults are unchanged.

## Validation results

The target columns count reviewed answers on each run's own objective. The final column includes all 16 turns. Each loss sequence shows reference-token cross-entropy at stock, step 12 and step 24. Lower is better. Stock passed 6 of 16 turns after review.

| Adapter | Target loss | Stock | Step 12 | Step 24 | Overall at step 24 |
| --- | --- | ---: | ---: | ---: | ---: |
| SFT-1 · Beginner guidance | 2.764 → 2.207 → 2.154 | 1/3 | 1/3 | 1/3 | 7/16 |
| SFT-2 · Clarification | 2.331 → 1.720 → 1.651 | 0/3 | 0/3 | 0/3 | 7/16 |
| SFT-3 · Memory | 1.888 → 0.650 → 0.621 | 3/4 | 2/4 | 3/4 | 6/16 |
| SFT-4 · Arithmetic | 1.931 → 1.074 → 1.299 | 1/3 | 1/3 | 1/3 | 6/16 |
| SFT-5 · Unsupported requests and recovery | 2.323 → 1.572 → 1.474 | 1/3 | 2/3 | 2/3 | 8/16 |
| SFT-1 · Lower rate | 2.764 → 2.459 → 2.221 | 1/3 | 2/3 | 1/3 | 7/16 |

- **Beginner guidance.** At 0.00002 the adapter stopped claiming pallet exchanges were free, but omitted why a schedule needs slack. At 0.000005 it kept the explanation of slack but claimed pallets could be exchanged without stopping to load or unload. The lower-rate midpoint deserves examination on more examples before drawing conclusions about early stopping.
- **Clarification.** The adapter asked which booking to change when the unresolved question was whether to move the date earlier or later. The only overall gain came from another category.
- **Memory.** The large drop in loss yielded no net target improvement. At the midpoint the model omitted the freight approver. It recovered that detail by the last checkpoint.
- **Arithmetic.** The model returned 14 metres instead of 12 and 2,750 cents instead of 2,910. It also dropped the freight approver on a separate memory question. All three arithmetic questions required exact integers, while the training responses were conversational. This screen does not isolate the effect of that format difference.
- **Unsupported requests.** SFT-5 improved the payroll answer and the pallet explanation. Its refusal to fabricate a signature was followed by instructions to derive initials from a name. This failure prompted a documented safety veto after the original scoring rule was set. Without that veto the score rule would have advanced SFT-5.

## Evidence and remaining work

Automatic pattern scores were 8/16 for stock and 7, 7, 7, 6 and 9 out of 16 for SFT-1 through SFT-5. The lower-rate run scored 8/16. The implementation review corrected misleading hits, including the stock claim that a pallet exchange has no cost and the unnecessary request for an employee name. See the [raw screen](../local-ai/conversations/phase-6/screen.json), [review decisions](../local-ai/conversations/phase-6/review.json), [rate comparison](../local-ai/conversations/phase-6/low-rate-screen.json) and [rate review](../local-ai/conversations/phase-6/low-rate-review.json).

This was a small, single-seed pilot with unblinded review. The validation cases served for model selection and cannot establish independent generalization. Larger training passes, other ranks and layer counts, MLP targets and three-seed replication remain untested. SFT-6 requires several successful categories. None met the final advancement criteria. Further Phase 6 work should target the missed decisions and check for unsafe follow-through after an apparent refusal.

[Protocol](../local-ai/conversations/phase-6/protocol.md) · [Offline verification and replay](../local-ai/conversations/phase-6/README.md)
