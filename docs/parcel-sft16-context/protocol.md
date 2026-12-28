# Phase 5 • supervised conversation context

## Questions and commitments

First complete the earlier 16-layer conversational data and Adam correction trial on the frozen 670 cases for seeds 73 and 109. Keep its 41 run and all prior scoring intact. These are retrospective diagnostics against the corrected 3.3 tag, with the same case IDs and reference log. No model selection or tuning on those scores.

Then test whether supervised examples can improve both interpretation of authorized conversation history and discrimination between available and absent fields. Use the existing two model calls that decide coverage and resolve disputed references. The latter receives earlier approved user requests, the current question and the stock model's focus span. It is separate from the action and write checks. Preserve model inputs, prompts, grammar, backend, catalog, application, database, validation and execution. No question-specific overrides, alternate prompts, answer lookups or postprocessing. Keep this experiment offline.

## Training

Train a joint rank-8 adapter on the last 16 Q/V/O projections of the frozen 4-bit model. Use the same three initialization seeds and matched batch order seeds 41, 73 and 109. Keep the earlier corrected Adam recipe, one epoch, learning rate 0.00002 and zero dropout. Use the previous 288 coverage examples plus 48 reviewed continuations, retaining the ratio of four available, one missing field and one unknown name per six. Add two relation examples per update, one continuation and one independent or ambiguous request. Use 56 updates, averaging eight example gradients per update. Use only frozen-model spans for new supervision. Verify masked-loss parity, the original initialization, complete batch membership, inputs and weight digests. This tests a package of changes. It cannot attribute gains separately to training volume, added data and the added decision task.

## Evaluation

Independently author 48 multi-turn and 48 single-turn scenarios. Check for overlap with earlier training and evaluation, including all context and question text. Verify numeric keys using disposable PostgreSQL on the December 19 Olist replay. Save the prompt list separately from keys and lock source digests before inference. Run stock, all three previous combined checkpoints and all three new checkpoints on these same scenarios. Reuse only byte-identical structured stock requests outside the model stages under test. Generate every adapted decision live. Also evaluate all three new checkpoints on the 670-case reference. Never present held-out results as development metrics.

The primary fresh comparison is the preselected new seed 41 versus frozen 3.3 with paired family-level sign flips and a 95% family bootstrap interval. Report all seeds individually, gains and losses, new errors, unsupported requests, control outcomes and continuation turns. Treat other comparisons as descriptive. Repeated answers to the same holdout are not independent samples. Keep the existing release gates and leave production on corrected 3.3. No preference training or later phases.
