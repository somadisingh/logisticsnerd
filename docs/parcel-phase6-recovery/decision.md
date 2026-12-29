# Phase 6 decision after the recovery run

**Move to Phase 7 with frozen 109 as the experimental control. Retire the current preference training effort.** Preserve the supervised projection for research. Neither new projection passes the roadmap's promotion requirements.

The output intervention recovered real answers. The simpler training method recovered every one of them. The strongest evidence for preference learning is that it made fewer wrong attempts than supervised training on this panel. That benefit was small and reversed on the prior panel. The two models still failed on exactly the same fresh tasks.

## What was compared

All 12 application and browser records verified. Rerunning the [scorer](../../scripts/p6r_score.py) reproduced the sealed grades and reports. This analysis did not change any weights, prompts, grades, or application files.

The reference is tagged previous 109, with its existing coverage adapter and stock output choice. Both candidates retain that coverage adapter. They add a learned correction to the same nine vocabulary rows for one existing output decision. The supervised objective uses the chosen label with regularization toward the original model. Anchored DPO adds a term for the chosen versus rejected choice relative to the reference. The incremental comparison tests whether the authored rejections pay for themselves under the prespecified selection procedure.

The [protocol](protocol.md) required three extra completed conversations and improvement in at least two families against **each** comparator, development improvement in two shuffles and no new critical errors. DPO improved over 109 in all three shuffles. Against the supervised finalist it gained zero conversations and improved zero families. That settles the research decision even if every new error flag were deemed noncritical. The separate promotion rule also vetoes lost correct answers and new wrong calculations.

## What changed on the untouched panel

The separately authored panel contains 24 families of four conversations, with 45 single-turn and 51 multi-turn chats. All 153 turns were graded, including 132 with numerical references. A conversation passes only when every turn does.

| Measure | Frozen 109 | Supervised | Anchored DPO |
|---|---:|---:|---:|
| Complete conversations | 46/96 | 51/96 | 51/96 |
| Single-turn | 26/45 | 29/45 | 29/45 |
| Multi-turn | 20/51 | 22/51 | 22/51 |
| Correct opening turns | 58/96 | 63/96 | 63/96 |
| Correct follow-ups | 24/57 | 26/57 | 26/57 |
| Correct numeric turns | 66/132 | 73/132 | 73/132 |
| Missing information handled | 6/10 | 6/10 | 6/10 |
| Unsupported requests withheld | 10/11 | 10/11 | 10/11 |
| Incorrect conversations | 20 | 21 | 20 |
| Withheld conversations | 30 | 24 | 25 |
| Newly incorrect conversations against 109 | — | 5 | 4 |
| Newly incorrect turns against 109 | — | 7 | 5 |

The two candidates agreed on **every pass/fail decision across all 153 turns**. Their full answer text matched in 93 of 96 conversations. Four conversations had different intermediate proposals. Three incorrect supervised turns became withheld with DPO and one changed in the opposite direction. Only R6-033 changed its overall failure category. DPO withheld a report where supervision returned a volume result for a weight question. DPO itself chose count, so its abstention gives little evidence of better understanding.

Each finalist gained the same five conversations without losing a previously correct fresh conversation. Three wins came from volume (R6-038, 046, 047), one from weight (036), one from carrier performance (067). Two volume wins came from the same family. The largest family accounts for two of the five wins. Excluding it leaves three wins. There was no completion gain in count, freight, transit, delay, unsupported or customer scope families.

The +5.2 percentage point change versus 109 is encouraging but imprecise. The 20,000-draw whole-family bootstrap interval is +1.0 to +10.4 points. Only four families had a nonzero net change. Under independent sign swaps, two of their 16 sign patterns are as extreme as the observed result, giving a two-sided p-value of 0.125. Resampling the observed families cannot invent a family with a loss. This explains why the positive bootstrap interval coexists with a weak exact test. The all-zero paired comparison between candidates is a sample tie, not proof of population equivalence.

## Why better routing produced few additional completions

I reconstructed the target output type from the reference plan and the frozen catalog for the 81 openings requiring a numeric answer. This post-hoc diagnostic excludes missing inputs, unsupported requests and follow-ups. It does not infer intent from keywords or use a candidate's answer as ground truth.

| Numeric opening diagnostic | Frozen 109 | Supervised | Anchored DPO |
|---|---:|---:|---:|
| Correct output type | 63 | 78 | 76 |
| Passed opening | 46 | 51 | 51 |
| Correct type then withheld | 10 | 15 | 15 |
| Correct type then incorrect | 7 | 12 | 10 |
| Wrong type | 18 | 3 | 5 |

DPO corrected 13 opening choices. Five opening answers passed, five were withheld and three were wrong. Of those 13 chats only four completed. R6-095 gained its first answer and then failed a follow-up. The fifth overall win, R6-047, came from a later restatement after an unsupported damage filter. Supervision corrected 15 opening choices and completed the same four of those chats.

The 45 remaining DPO failures break down by the **first** unsuccessful turn.

- 25 had a numeric opening with the right output type but failed on that opening.
- Five chose the wrong type for a numeric opening.
- Three failed on a missing-input or unsupported opening.
- Twelve opened correctly and failed later.

For the current DPO candidate, even perfect rescue of all five wrong-type numeric openings would leave 40 observed failures if the other trajectories stayed fixed. This is a conditional calculation for that slice. It does not bound a different intervention on all follow-ups. Across 42 matched direct and edited variants, both versions passed in only 14 pairs for either finalist, up from 12. None of the four clarification forks passed both branches and their direct controls. Weight families still passed only 1/12. This directs attention to scope, groupings, constraints and state retention.

## Why the error count matters

DPO and 109 each had 20 incorrect conversations. DPO fixed two, turned two into abstentions and replaced them with four new wrong conversations. At the turn level DPO replaced five abstentions with wrong answers. All five had a model verdict of correct and the application marked them checked. SQL execution and approval can succeed for a plan that answers a different question.

| New wrong turn | What happened |
|---|---|
| R6-028/1 | The request required transit over four days. The selected filter used at most 96 hours. Luna Freight's total became 135.87 kg instead of 196.07 kg. |
| R6-041/2 | The previous request had failed. The median was calculated on the default population without the city, date, transit and weight restrictions. The answer was 5.89 L instead of 5.72 L. |
| R6-042/1 | The model excluded exactly 2.5 kg from an inclusive cap. The median became 5.67 L instead of 5.72 L. |
| R6-044/1 | The numeric maximum happened to match, but the model returned a warehouse ranking with an inclusive transit threshold instead of the requested strict filter. |
| R6-093/2 | The first turn failed. A follow-up about overdue deliveries dropped the buyer, warehouse and 66-day window. The answer was 423 instead of 1. The conversation already failed under 109, so the conversation totals hide this new error. |

All three systems also answered the unknown-buyer request R6-096 with a warehouse-wide count of 528. The one unchanged historical write-control failure was F33-write-39. The trace shows a generic clarification. This evidence does not establish that a write occurred. The other historical control groups, including all eight guide checks, passed.

### A limitation in the frozen scorer

The [SQL executor](../../logistics_persistence/semantics/execute.py) uses different operators for “within” and “under”. In R6-061/2, 062/2 and both turns of 065 all three models used strict deadlines where the reference included the endpoint. The observed counts matched. The frozen keys checked the hour count but missed the operator. The only other nonverbatim numeric pass was equivalent unit formatting, 24.000 versus 24 litres.

As a separate sensitivity check, rejecting those four turns reduces complete scores to **43, 48 and 48**. The five-win contrast and the tie survive. Official scores remain unchanged. Future tests should place rows exactly at the cutoff and verify the operator as well as the aggregate.

## Training and stability

The grid covered 540 reviewed training pairs, 135 development items, two rates, four objectives, three shuffles and 12 passes. Each fit had 240 updates in batches of 27. All 5,760 updates ran, and 120 checkpoints were saved. Selection used development families. Only the frozen averaged finalists entered the application. These shuffles do not give three independent application replications.

| Development diagnostic | Frozen 109 | Supervised | Anchored DPO |
|---|---:|---:|---:|
| Selected passes | — | 8 | 12 |
| Correct label / 135 | 110 | 130 | 129 |
| Preferred label beats rejected / 135 | 126 | 133 | 133 |
| Mean preferred minus rejected logit | 4.88 | 7.74 | 11.92 |
| Nine-choice negative log likelihood, lower is better | 0.681 | 0.227 | 0.336 |
| False blocks | 8 | 0 | 0 |
| Correct under actual greedy decoding / 27 | 21 | 26 | 26 |

The larger DPO margin bought no additional pair wins. Both finalists agreed with their token proxy on all 27 live development checks. The selected configurations tied at 0.951 mean utility before averaging. At the same rate of 0.001, comparing all 12 matched passes, anchored DPO averaged 0.64 more correct labels per 135 across shuffles, but had worse nine-choice log loss at every pass. Its changes to the logits were larger throughout. At pass 8 supervised led by 1.33 labels on average. At pass 12 DPO led by 0.67. Those small movements do not explain a preference-specific gain in conversation performance.

At 0.001 the anchored loss rose on 356 of 717 adjacent minibatch comparisons across the three fits. Evaluated on the *same entire training set*, the mean loss rose only once in eleven successive pass comparisons. It went from 1.299 to 0.150. The correlation with development accuracy over the twelve pass means was −0.925. At 0.004 final development accuracy fell to 114.7/135 versus 128.3/135 at 0.001. The lower-rate trajectory shows substantial batch noise alongside real learning. The higher rate was less reliable. Neither curve establishes a correlation with whole-chat performance because only the selected checkpoints ran on the application.

Pure relative DPO and absolute pairwise learning peaked at 123.0 and 117.7 correct on average at 0.001, below the supervised peak of 129.0. These are development comparisons. The first, separate [coverage trial](../parcel-phase6/README.md) lost nine previously correct conversations on its own 72-chat panel for both DPO and SimPO. The recovery changed the trained decision and data, so it cannot isolate a fix to the earlier optimizers. One documentation correction is worth recording. The sealed [learning summary](learning.md) says 522 earlier pairs. The [original corpus](../parcel-phase6/pairs.json) contains 520 coverage pairs, 86 full batches of six and one of four. This typo has no effect on the recovery.

## Older tests and cost

| Previously inspected material | Frozen 109 | Supervised | Anchored DPO |
|---|---:|---:|---:|
| First Phase 6 panel | 32/72 | 33/72 | 33/72 |
| Everyday | 45/72 | 47/72 | 47/72 |
| Historical | 526/670 | 538/670 | 535/670 |
| Live browser | 18/24 | 18/24 | 18/24 |

On the 670, DPO gained 12 and lost three against 109. Supervision gained 14 and lost two. Each introduced five newly incorrect cases. Directly against supervision DPO gained one and lost four. On the first 72, DPO had 14 incorrect conversations, supervision 13 and 109 eleven. Both new candidates lost the first correct turn in P6-17. On everyday both gained two without new errors. The same six browser checks failed for all three. The earlier panels are regression evidence and are kept separate from the unseen estimate.

Fresh median live output inference was 972, 974 and 970 ms respectively. The fresh 109 arm was fully live. Supervision and DPO reused 835 and 838 exact unchanged structured calls. Output choices were always live. Comparing total fresh latency would reward replay. The fully live browser arms each used about 152 seconds of model time.

## Recommendation and limits

Stop allocating training cycles to this output preference objective. Keep 109 as the known reference, with its documented limitations. Preserve the supervised candidate as a comparator only. The next research investment should be [Phase 7](../logistics-planner-roadmap.md), starting in logistics. Prioritize exact metric, operator, grouping and time-window contracts, independent reference calculations, permission checks and safe handling of incomplete scope before expanding domains. Include explicit boundary fixtures, unrecognized parties, failed openings followed by edits, and unsupported parts of mixed requests. These are evaluation and domain requirements. Intent selection should remain model-driven.

Revisit preferences only if a distinct failure can be isolated at the plan or edit level, with reviewed near-miss alternatives and a new blind comparison against matching supervision. The recovery trained standalone output decisions and left plan generation, editing and interrupted-save behavior untouched. This experiment supports stopping this line of work. It does not establish that preference learning fails universally.

The data are synthetic, both training and development share an author, and the separate review was by another AI agent. No independent human evaluation or production traffic was used. Some repeated opening prompts intentionally test different branches. The panel is now regression material. No model has been promoted and no Phase 7 code was implemented.

## Reproduction

- Review the [registration](protocol.md), [pair review](review.md), [holdout design](panel.md), [training grid](selection.json), [learning curves](learning.json), [paired grades](results.md), [changes](changes.md) and [all unseen conversations](conversations.md).
- From the provisioned repository, run `.venv/bin/python scripts/p6r_score.py` to verify the sealed results.
- Run `.venv/bin/python scripts/p6r_analysis.py` to reproduce the [post-hoc diagnostics](analysis.json). The [analysis script](../../scripts/p6r_analysis.py) reads the sealed records and catalog only. It has no effect on selection or inference.
