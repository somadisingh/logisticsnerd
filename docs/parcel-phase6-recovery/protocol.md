# Pre-registered experiment

See the [plan and self-audit](plan.md). Scope is Phase 6 only. The verified 109 model uses the stock network for the output task. It continues using the unchanged coverage adapter for every inventory decision. All other tasks, safeguards, prompts, schemas, tools and permissions remain as frozen.

## Fit and compare

Use 540 reviewed training pairs and 135 validation examples in separate families. Each example supplies a genuine application output request with a preferred choice and a plausible rejected alternative. The label token is determined from each allowed completion by the tokenizer. Train only an additive projection from the last normalized hidden state into those distinct token rows in the vocabulary. Standardize the input with training-only moments and a small scale floor. Fit an intercept. Center the correction over the label vocabulary. The adapter stays inside the MLX language model during constrained generation. No prompt features besides the model activations and no hand-set class bias.

All training starts at an exact zero change. Use 3 seeds (41, 73, 109) for example shuffling and independently stratify by preferred option for balanced updates. Use batches of 27, Adam with bias correction, a global gradient norm cap of 10, L2 coefficient 0.05 on weights, and rates 0.001 and 0.004. Save checkpoints after 1, 2, 4, 8 and 12 passes. Report both training loss and validation performance. This is cheap because lower weights are frozen and their activations can be reused. The unadapted reference uses the exact same feature extraction.

- Supervised control uses nine-choice cross-entropy plus 0.05 times forward KL from the original constrained probabilities.
- Relative DPO uses softplus of minus 0.5 times the increase in preferred versus rejected log odds, without the supervised anchor.
- Absolute pairwise logistic uses softplus of minus the current preferred versus rejected log odds.
- Anchored DPO adds the supervised control objective to relative DPO.

Score each configuration by mean validation utility across seeds. The unit is a validation family. Give one point per correct label, zero for a wrong label, and subtract one additional point when the model routes guide or unavailable into a report. For equal utility prefer higher worst-seed utility, then lower mean validation negative log likelihood, fewer passes, smaller rate and method name. Select one preference finalist and one supervised finalist separately. Average the three fitted weight deltas for that configuration. Do not tune on the averaged result. Measure agreement between the token proxy and the actual decoder on a deterministic validation subset and verify a zero update leaves decoding unchanged. Full application results take precedence. Keep data, checkpoint, code and replay receipts.

## Primary and supporting comparisons

Use paired complete conversations on the new panel for preference versus 109 and preference versus matched supervised training. Record both comparisons even if results are unfavorable. The prespecified research threshold is at least three additional fresh completions over both baselines, net improvements in at least two families against each, positive development utility over 109 in at least two of three shuffles, and no additional critical errors. Treat small effects as uncertain and report family-level sign flips and 95% bootstrap intervals. If the threshold is missed, recommend ending the current preference effort and moving to Phase 7 with 109. If met, recommend a confirmatory experiment before promotion. Apply the stricter roadmap promotion veto independently on every panel. Hold out earlier panels from training or selection. Human review remains separate.

The training task does not address downstream proposal, verification or edit failures. The study can support an allocation decision for this application. It cannot establish whether all forms of preference training work.

Use the archived 109 control for the historical 670, everyday 72 and first Phase 6 panel of 72. Verify the original traces and reproduce their grades. Run 109 live on the fresh panel. Reuse only structured model calls verified by exact request digest and unchanged weights outside output. Generate all output decisions live. Keep the full submitted proposals and recompute SQL and approvals on independent application runs. Reassess browser behavior with the frozen 24-check harness. Compare end-to-end time only between fully live arms. Keep prior 3.3, split 109 and failed Phase 6 results as historical context.

## Authorship and numerical checks

Training and validation were authored together in separate scenario families, with a second agent reviewing both splits. This is a departure from the draft's separate validation authorship. The new application panel has a separate author and is excluded from fitting. Use the last written example of every validation family for decoder checks. Record any difference between cached batched logits and an uncached single prompt calculation at twelve evenly spaced indices. Quantized evaluation can change close decisions. Score the full conversation using live constrained decoding at every output choice.
