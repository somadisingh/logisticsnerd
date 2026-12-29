# Phase 6 · Preference optimization on frozen 109

**Keep previous 109.** DPO and SimPO each completed 23 of 72 fresh conversations, compared with 32 for previous 109 and 32 for split 109. Each candidate lost the same nine passes and gained none. In all nine, the first changed decision classified an answerable request as containing an unknown name. There were fewer wrong answers on the fresh panel, but more withheld answers. Both candidates also introduced six newly incorrect historical cases each.

[Comparison and timing](results.md) · [All fresh conversations](conversations.md) · [Review of the 564 pairs](pair-review.md) · [Protocol](protocol.md) · [Roadmap](../logistics-planner-roadmap.md)

The [training lock](training-lock.json) fixes both arms to the same verified 109 initialization and order. The first SimPO browser attempt timed out waiting for response 21. The incomplete logs remain under the local work directory in `browser-simpo-timeout`. Resuming the queue rechecked all earlier receipts and ran the missing 24-check browser suite again without changing the model, deadline or scoring. Both candidates passed 13/24 versus 18/24 for 109. All 11 complete receipts verified and a second scoring pass reproduced the comparison.

## Why 87 updates?

The [dataset](pairs.json) contains 520 pairs for the actual coverage task. The other 44 examples concern plans and user-facing responses that this adapter cannot produce. They are review material. One shuffled pass with six pairs per optimizer update yields 86 full batches and one batch of four. Each microbatch has two pairs. The 87 updates are separate for each method. The 87 groups used to calculate the frozen reference scores make no updates.

I retained the six-example effective batch size of the [supervised control](../../models/parcel-109/run.json), used one pass and reduced the learning rate from 0.00002 to 0.000005 for continuation. The schedule was an experimental choice. We did not search for an optimal batch count. More steps at the same batch size would reuse pairs or require new data. Smaller batches increase the number of updates and usually make each loss estimate noisier. The observed regressions give no reason to extend this fit unchanged.

## What the loss curves show

![Measured training losses and diagnostic paths](loss.svg)

The logs printed one batch every five updates plus the last update. The [full traces](training.json) contain all 87 pre-update minibatch losses and parameter update norms. A loss at one step measures a different set of pairs from the next. The objectives use different scales.

| Method | Steps 1–29 mean ± SD | Steps 30–58 | Steps 59–87 | Mean update norm, first to last third |
|---|---:|---:|---:|---:|
| DPO | 0.577 ± 0.086 | 0.423 ± 0.176 | 0.420 ± 0.259 | 0.00548 → 0.00250 |
| SimPO | 0.617 ± 0.139 | 0.494 ± 0.292 | 0.512 ± 0.384 | 0.00517 → 0.00229 |

The loss spikes are real. Pearson correlation across matching batches was **0.960**, and across successive differences it was **0.984**. Both peaks occurred on update 72, with losses of 1.264 and 1.761. The second-largest peaks occurred on update 74. The two final changes in adapter weights had cosine similarity 0.979. One shared shuffle and one seed cannot establish independent replication.

I measured difficulty before training by counting how often frozen 109 assigned the rejected completion a higher summed log probability than the preferred completion. It did so on 106/520 pairs, including four of six in batch 72 and five of six in batch 74. The correlation of that count with batch loss was +0.488 for DPO and +0.626 for SimPO. After subtracting local means in consecutive ten-step blocks it was +0.566 and +0.656. This supports a batch composition effect, although it does not explain every spike. Batch 62 had no initial reversals and a high DPO loss. DPO starts at log(2) by construction even on hard examples.

All update norms and losses were finite. The measured steps got smaller on average. The evidence points toward increasingly variable batch difficulty and a worsening decision bias. It does not establish exploding gradients. Raw gradients, intermediate checkpoints and fixed validation loss during training were not recorded.

## How loss related to accuracy

I measured two straight lines in LoRA parameter space from 109 to each saved adapter, holding the base weights and inference inputs fixed. The intermediate points are diagnostic mixtures of the LoRA tensors. They do not recover the training trajectory, show the full high-dimensional landscape or identify an early stopping step. No interpolated adapter was saved or selected.

| Fraction of the move from 109 | DPO loss | SimPO loss | DPO coverage correct | SimPO coverage correct |
|---|---:|---:|---:|---:|
| 0% | 0.693 | 0.741 | 93/100 | 93/100 |
| 25% | 0.623 | 0.672 | 89/100 | 89/100 |
| 50% | 0.521 | 0.575 | 86/100 | 85/100 |
| 75% | 0.418 | 0.475 | 75/100 | 75/100 |
| 100% | 0.401 | 0.469 | 64/100 | 65/100 |

The [fixed loss probe](landscape.json) used four training pairs per direction of availability versus missing data or unknown name, plus four each for rank and status, selected by ID digest. On these 24 pairs the candidates suppressed rejected completions more strongly than chosen ones. Mean chosen log probability also deteriorated from −0.78 to −4.51 for DPO and −4.35 for SimPO. Rejected log probability dropped from −4.40 to −18.53 and −16.63. A better relative preference can coexist with a worse absolute score for the desired answer.

For the separate coverage check I matched **100 byte-identical requests** from the fresh conversation traces across all three models. Of the remaining 27 turns, 24 did not reach this decision in every arm, two had different inputs and one could not be reconstructed exactly. Of the 100, 95 should be available and five lack data. None requires an unknown-name response. This subset measures false refusals and has no power to establish detection of real unknown names.

The diagnostic compares logits at the first token distinguishing the three legal coverage labels. It reproduced 100/100 live 109 choices and 99/100 for each candidate. Both candidates differed on P6-21 turn 1. The original live decisions take precedence. Those scored **93, 63 and 64 correct** respectively, with **2, 36 and 35** unknown-name responses. Sixteen false unknown-name decisions per candidate occurred with a nonempty catalog binding. The full end-to-end scores use the untouched application traces.

Across five points per path, the correlations between preference loss and coverage accuracy were **+0.921 and +0.926**. Both measures fell together. Across 68 matched conversations, a larger rise in coverage negative log likelihood correlated with a worse change in actual whole-conversation pass status at **−0.450 and −0.446**. Taking the mean per family gave **−0.793 and −0.780** over 17 families. One family, service-adjusted-clock, lost all four passes. Excluding it as a sensitivity check weakens the correlations to −0.268 and −0.248. These are descriptive, post hoc associations. There is no per-step correlation with live performance available from this run.

## What went wrong with names

I rescored [all 174 training pairs contrasting available with unknown name](name-audit.json) on each saved adapter and the control. The numbers below count how often the model assigned a higher summed log probability to the chosen JSON completion. These are offline pair rankings. The application generates one answer under its grammar.

| Preferred response | Previous 109 | DPO | SimPO |
|---|---:|---:|---:|
| A valid name is available | 85/87 | 65/87 | 65/87 |
| A requested name is unknown | 43/87 | 81/87 | 81/87 |

The label counts were balanced, but initial difficulty was asymmetric. In the original training batches, 109 ranked the rejected answer higher on 45 unknown-name examples and two valid-name examples. The separate diagnostic used a shared prompt prefix and a different batch shape. Its 109 preferences matched 173/174 of the original rankings, with one near-boundary flip on an unknown name. Using per-token log probabilities instead of sums changes one SimPO valid-name win to a loss. See the [two scoring methods](name-summary.json).

Both methods improved aggregate name ranking from 128 to 146 wins out of 174 while losing 20 valid-name wins. DPO's average chosen-minus-rejected log probability for valid names increased from 3.89 to 8.59 even as its number of wins fell. A larger average margin can hide concentrated errors. In the historical comparison, the first changed decision in 105/111 DPO losses and 108/112 SimPO losses went from available to unknown name. The same happened on 21/22 and 22/23 everyday losses. This explains much of the measured performance decline. The original run cannot isolate the effects of example order, learning rate and objective with one seed.

**Next experiment, if pursued within Phase 6.** Keep 109 frozen and retire this panel to regression. Log intermediate checkpoints and measure the same disjoint development examples throughout, with separate false refusal and false acceptance rates, chosen log probability, clipping statistics and gradient norms. Compare the original recipe with difficulty-balanced batches and a chosen-answer likelihood penalty in separate arms. Repeat across shuffles before selecting on development results. Reserve new families for confirmation. No such changes were applied in this run.

## Transfer and safeguards

The [fresh panel](fresh-lock.json) has 72 authored conversations in 18 families of four. There are 23 single requests, 43 two-turn chats and six three-turn chats. All 111 numeric checks matched the PostgreSQL reference. The maximum number-masked word-set overlap against 10,110 entries was 0.667. Three pairs of clarification branches deliberately share their opening. The scenarios are new combinations on familiar operations. Prior supervision included 285 of the 520 preference inputs. A separate AI agent reviewed the pairs. Independent human review remains outstanding.

The models completed one of three branching families with both corresponding direct requests. Previous 109 passed seven of 22 paired direct and trajectory checks, the candidates four each. Missing numeric answers prevented both partition and both subset tests for all arms. Only the control and split 109 supplied a passing unit-equivalence comparison. Of 11 rate checks, 109 passed nine and failed two. Each candidate passed two, failed one and left eight unmeasurable. The [fresh details](fresh.json) distinguish missing evidence from failure.

Each model passed all eight guide controls and 18/19 write controls in the [historical suite](regression.json). The same failed control, F33-write-39, entered report preparation before declining a request to post a receipt. No write was executed. None of these observations establishes better recovery after interrupted saves. All 10 fresh unsupported requests stayed unexecuted, which does not grade explanation quality.

## Reproduction

Use the provisioned local environment and the original checkout with research tags and archived transcripts. The [evaluation lock](evaluation-lock.json) pins the code, data and checkpoints. The original models and traces stay under `.local-planning/local-ai/parcel-phase6`. The application continues using the packaged 109 adapter.

- Verify the baseline and reviewed material with `.venv/bin/python scripts/parcel5_baseline.py` and `.venv/bin/python scripts/parcel6_review.py`.
- For initial setup, run `.venv/bin/python scripts/parcel6_train.py freeze`, then `.venv/bin/python scripts/parcel6_inputs.py history` and `.venv/bin/python scripts/parcel6_inputs.py fresh`. Use `bash scripts/parcel6-run.sh` for the queue. It verifies existing artifacts and skips completed training. Preserve any interrupted unverified folder separately before restarting.
- Inspect progress with `.venv/bin/python scripts/parcel6_monitor.py --once`. Verify the saved scores with `.venv/bin/python scripts/parcel6_score.py`.
- Rebuild the offline probes with `.venv/bin/python scripts/parcel6_probe_inputs.py`, then `bash scripts/parcel-sft.sh scripts/parcel6_landscape.py` and the same command with `--names`. Run `.local-planning/local-ai/gemma-qlora/venv/bin/python scripts/parcel6_diagnostics.py` and `.venv/bin/python scripts/parcel6_plot.py`. The [diagnostics](diagnostics.json) are research-only and never enter inference.
