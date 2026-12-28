# Phase 6.1 · Clarification experiment

[Protocol](protocol.md) · [Study results](../../../../results/ministral-phase-6-1-experiment-2026-12-19.md) · [Research](../../../../results/ministral-phase-6-1-alignment-2026-12-19.md)

## Evidence

- [48 training conversations](train.jsonl) contain 102 supervised replies. Only the ordered turn pairs enter the model. The area and source tags are for reviewers.
- [60 fresh development prompts](development.json) cover 20 families outside the training families, each with a missing fact, a complete case and a correction. Every prompt is scored separately. Revised cases in this set contain a correction within one user message. The [legacy 16 turns](../../phase-6/validation.json) also include multi-turn memory.
- [Recorded run](results.json) includes model and file hashes, training traces, checkpoint digests, reference losses and actual greedy replies. The legacy field `ok` is a historical keyword check. Reviewed scores use the [decision file](review.json) for both sets. Each distinct combination of question ID, stop reason and answer has one decision, shared where outputs match.
- [Verification code](../../../../../../scripts/check_ministral_phase61.py) checks the recorded evidence, regenerates question-by-question review cards with model names hidden and computes [paired gains and losses](scores.json). A reviewer familiar with old answers may still recognise them.

## Offline verification

From the repository root with Python 3.11 or newer, verify the stored evidence, view an example review batch and run the tests.

```sh
.venv/bin/python scripts/check_ministral_phase61.py | diff -u docs/standalone/local-ai/conversations/phase-6-1/experiment/scores.json -
.venv/bin/python scripts/check_ministral_phase61.py --show development --first 1 --last 5
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral_phase61.py'
```

The checker requires the original Phase 5 pool and Phase 6 results. It verifies the recorded settings, input hashes, step order, midpoint losses, validation coverage, repeated screens, reference token counts, answer identifiers and review completeness. No archive from the internet is needed for these commands.

## Rerun on the provisioned Mac

Use the cached model, the existing Phase 6 reference checkpoint under `.local-planning/local-ai/phase6-large/sweep/reference/pass-1` and the offline environment. Training and evaluation write only to a fresh private folder. The runner verifies that the saved reference matches the [original sweep](../../phase-6/large/README.md). Do not overwrite the published review with a new run.

```sh
out=$(mktemp -d .local-planning/local-ai/phase61-rebuild-XXXXXXXX)
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
  -p '(version 1) (allow default) (deny network*)' \
  .local-planning/local-ai/gemma-qlora/venv/bin/python -u \
  scripts/ministral_phase61.py "$out" train 24 48 stock original
```

The original sweep trainer saves at the end of a pass. To check the midpoint without changing that trainer, the runner first replays the exact 24-example prefix from stock, then fits all 48 from stock. The prefix and full replay must match at every shared step. This is one pass for the candidate. The old adapter is reloaded for evaluation only. No adapter is registered with the application.

The private `*-raw.json` intermediate files reuse the old evaluation helper with an empty pattern list. Its boolean in those files indicates only that generation stopped. The captured development rows omit it. Read the reviewed decisions for correctness.
