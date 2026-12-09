# Ministral corrected-supervision experiment

December 8, 2026 · LogisticsNerd checkpoint 4, first comparison

**Both adapters made fewer material errors than stock and completed zero workflows.** Iteration 50 made the fewest material errors. Keep the adapters as diagnostic evidence. Both missed the pilot gate. The next dataset comparison should prioritize complete verified instructions and the exact code block.

## Training data and controls

The corrected corpus has 96 training rows and 24 validation rows. Each split retains the four balanced decisions and its original scenario families. The revision rewrites 26 training targets and 11 validation targets, standardizes high-consequence fact names, and adds a requested Python check to one training case and one validation case. Edits emphasize safe receipt reconciliation, separate dispatch fields, the difference between freight and a unit quote, and complete prerequisite, action and verification steps. The builder checks the audited train and validation prefix of the source before parsing it. The reserved cases remain sealed. [Corrected targets](../local-ai/ministral-supervision-corrections.json) · [Independent dataset audit](local-ai-ministral-corrected-supervision-data-audit-2026-12-08.md)

The final preflight verified all 120 prompt masks and 44 development prompts. The training targets contain 6,938 supervised tokens and the validation targets contain 1,512, counting the tokenizer suffix. Maximum sequence lengths were 990 and 687, within the 1,536-token training limit. The smoke test trained two iterations. An initial longer attempt ended early after the data audit identified improvements to aliases and target wording. Its artifacts were preserved. The final trial started from the stock weights with the revised data.

Training keeps the previous model revision, optimizer, rank 8, learning rate `1e-5`, seed 41, four tuned layers, and accumulation of two microbatches per update. A 100-iteration trial gives 50 optimizer updates and saves at iterations 50 and 100. The two saved checkpoints and stock use exactly the same 44 normalized development messages and decoder for comparison. Loss is measured separately on the 24 validation targets at the actual saved weights. The comparison tests the corrected supervision package against stock. A same-recipe adapter trained on unchanged targets would be needed to isolate the effect of the target edits from the effect of adaptation. [Run guide](../local-ai/README.md#compare-the-corrected-supervision-ministral-adapter)

## Saved-weight validation loss

| Measure | Stock | Iteration 50 | Iteration 100 |
| --- | ---: | ---: | ---: |
| Validation loss | 2.122 | 1.390 | 1.279 |
| Validation perplexity | 8.351 | 4.017 | 3.591 |

The loss tests loaded each saved weight file in isolation and used the same 24 targets. Loss measures how closely the model predicts those target tokens when given the preceding text. The scored workflow replies measure how it answers by itself.

The final training process took 457.23 seconds and reported a peak memory footprint of 7.32 GB. Each saved adapter uses 2,099,129 bytes. Both weight files passed the tensor-layout and digest checks and have different SHA-256 values.

## Reply length and local runtime

| Measure | Stock | Iteration 50 | Iteration 100 |
| --- | ---: | ---: | ---: |
| First-text time, p50 / p95 | 2.09 / 3.10 s | 2.30 / 3.36 s | 2.53 / 3.75 s |
| Full-reply time, p50 / p95 | 6.44 / 11.04 s | 3.38 / 4.45 s | 3.45 / 4.78 s |
| Median output tokens | 200.5 | 42 | 43.5 |
| Peak MLX memory | 5.71 GB | 5.79 GB | 5.79 GB |

All 44 replies from each adapter left the `steps` array empty. The corrected data increased training guide targets with at least two steps from five to eleven out of 24. It still had 54 empty step lists in 96 training targets, including legitimately concise clarifications. The adapters' brevity partly explains their faster full replies. First text arrived later for both adapters.

## Blind workflow results

One independent reviewer scored all 132 replies before the labels were revealed. A workflow pass requires a correct decision, valid JSON, complete content and supporting citations. The reviewer agreed with the most recent prompt review on 42 of 44 pass outcomes and 42 of 44 material-error classifications for the reused stock replies. Use the stock column from this review for the matched comparison. [Rubric](../local-ai/ministral-development-rubric.md)

| Measure | Stock | Iteration 50 | Iteration 100 |
| --- | ---: | ---: | ---: |
| Operational passes | 2/44 | 0/44 | 0/44 |
| Critical passes | 1/18 | 0/18 | 0/18 |
| Material workflow errors | 29/44 | 8/44 | 9/44 |
| Material errors on critical cases | 14/18 | 4/18 | 6/18 |
| Complete content | 6/44 | 0/44 | 0/44 |
| Correct action label | 28/44 | 30/44 | 32/44 |
| Correct clarify label | 2/11 | 6/11 | 5/11 |
| Correct guide label | 5/11 | 4/11 | 8/11 |
| Supporting citations with required IDs | 4/44 | 17/44 | 18/44 |
| Valid JSON and schema | 41/44 | 44/44 | 44/44 |
| Exact approved code in the answer | 0/2 | 0/2 | 0/2 |

Iteration 50 removed 22 material errors and introduced one relative to the same stock cases. Iteration 100 removed 20 and introduced zero under these grades. The later snapshot chose the correct action more often and made more material errors on critical cases. Its lower validation loss did not translate into better workflow completion.

- **Acknowledged dispatch and failed read.** Stock told the user to refresh, preserve the original inputs for any matching retry and verify status, movement and availability. The independent auditor flagged its retry-before-final-checks ordering as borderline. Iteration 50 recognized the save and retained key, with no action to recover the view. Iteration 100 asked for a refresh and omitted what to verify.
- **Freight in the quote form.** All three treated the verified freight amount as a goods unit price. This suggests that a matched set of training examples should vary the price basis while holding the amount and request wording steady.
- **Shipment split and code.** Iteration 50 invented an unfinished submission in a planning question. Iteration 100 treated the four-unit shortfall as a confirmed later shipment. Both omitted the supplied Python block.
- **Late carrier event.** Stock incorrectly blocked the event because the shipment was Delivered. Iteration 50 identified the event type and left out the steps to record it and verify that stock stays unchanged. Iteration 100 preserved Delivered and omitted the history workflow.

## Decision and evidence

Neither snapshot met the gate of zero material errors and 18 critical passes. Keep stock as the complete-workflow reference and iteration 50 as a comparison for reducing unsafe advice. Continue with the matched-state versus paraphrase data comparison in checkpoint 4. Hold the optimizer recipe fixed and give supported procedural cases complete, ordered prerequisites, actions and verification. Keep the short clarification examples and add sufficient cases that require the full delivery, dispatch or quote workflow. Keep normalized inputs and measure both safety and completion under the same rubric. The fixed templates remain the strongest tested guidance for the 44 covered patterns. [Pilot plan](../local-ai-pilot.md#4-repair-supervision-and-test-targeted-augmentation)

The run directory `.local-planning/local-ai/ministral-corrected-supervision/` contains dataset and run manifests, adapter digests, saved replies, loss logs, and `review/scored.json`. The blind grades SHA-256 is `ee2aeaff9f13881149bea2c8923df353e964d584bd1f55b7831b4ef95104cad4`. The shuffled packet SHA-256 is `b288dd1fa9429790b3e24e661e64343d60ef4f4baf3da74f7879a0215f6e0c95`. [Independent run audit](local-ai-ministral-corrected-supervision-run-audit-2026-12-08.md)
