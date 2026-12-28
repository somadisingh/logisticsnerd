# Phase 6.1 · Clarification refinement

[Results](../../../../results/ministral-phase-6-1-refinement-2026-12-19.md) · [Protocol](protocol.md) · [Revised 48](train.jsonl) · [Eight transfer pairs](pairs.json)

The input IDs and source tags correspond to the [previous experiment](../experiment/README.md). Each revised dialogue asks one specific question before the user corrects or supplies the missing information. The underlying research is described in the [alignment audit](../../../../results/ministral-phase-6-1-alignment-2026-12-19.md). These are authored simulations.

## Evidence

[results.json](results.json) contains the two traces and model transcripts, including stock and previous-adapter outputs on the new pairs. The previous 60 development and 16 legacy answers are read from the [pinned comparison](../experiment/results.json). Existing question, answer and stop-reason combinations retain their earlier grades. [review.json](review.json) records the new decisions. Each question in a pair starts with empty history and the original system message. The pair score requires both the missing and supplied versions to pass.

Recheck [scores.json](scores.json) without a GPU from the repository root. The review display groups identical replies under stable pseudonyms and hides model names.

```sh
.venv/bin/python scripts/check_ministral_phase61_refine.py | diff -u docs/standalone/local-ai/conversations/phase-6-1/refinement/scores.json -
.venv/bin/python scripts/check_ministral_phase61_refine.py --show pairs
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral_phase61_refine.py'
```

## Repeat the comparison locally

The [runner](../../../../../../scripts/ministral_phase61_refine.py) uses the original offline environment and the previous rebuild checkpoint in `.local-planning/local-ai/phase61-rebuild-01/48/pass-1`. It checks the checkpoint digests before using it. The prefix replay recreates the midpoint separately from stock to avoid modifying the pinned trainer. The final candidate receives exactly one pass.

```sh
out=$(mktemp -d .local-planning/local-ai/phase61-refinement-XXXXXXXX)
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
  -p '(version 1) (allow default) (deny network*)' \
  .local-planning/local-ai/gemma-qlora/venv/bin/python -u \
  scripts/ministral_phase61_refine.py "$out" train 24 48 rebuilt stock
```

The [checker](../../../../../../scripts/check_ministral_phase61_refine.py) validates run inputs, step order, supervised tokens, loss checks, answer coverage, replay and review completeness. Its capture option is for initial recording only and refuses to overwrite evidence. Weights remain in the ignored local research cache.
