# Larger Phase 6 trials

[Design](protocol.md) · [Pilot](../README.md) · [Validation prompts](../validation.json) · [Results](../../../../results/ministral-phase-6-large-2026-12-18.md)

## Recheck the recorded evidence

Run from the repository root. These commands need the Python environment and checked-in data only.

```sh
.venv/bin/python scripts/check_ministral_phase6.py
.venv/bin/python scripts/check_ministral_phase6_large.py
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'
```

The [results](results.json) contain optimizer traces, adapter and configuration digests, reference losses and raw greedy answers. The [review](review.json) records deviations from simple text matching. Each named turn reverses one automatic decision. This is an unblinded implementation review. No independent human evaluation is implied.

## Replay on the provisioned Mac

The shell below uses the same offline environment as the pilot. Choose a new output folder. Do not point the product at these experiments. The original stock comparison is shared with the pilot.

```sh
set -e
out=$(mktemp -d .local-planning/local-ai/phase6-large-XXXXXXXX)
phase6_offline() {
  HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
    -p '(version 1) (allow default) (deny network*)' \
    .local-planning/local-ai/gemma-qlora/venv/bin/python -u "$@"
}
for arm in 2 1 3 4 5; do
  phase6_offline scripts/ministral_phase6.py "$out/scale" "$arm" --limit 128
done
phase6_offline scripts/ministral_phase6_sweep.py "$out/sweep" \
  reference rank4 rank16 rank32 last4 last16 all34 slow fast drop05 drop10 down seed73 seed109
phase6_offline scripts/ministral_phase6_transfer.py "$out" reference 3
phase6_offline scripts/ministral_phase6_transfer.py "$out" midpoint 3
```

The 128-conversation trials use the original training loop. The settings study uses the same assistant-only token objective with two optimizations. It caches the frozen layers' outputs for each training example, and computes vocabulary logits only where the next token belongs to an assistant answer or its end marker. Each variant starts with fresh stock tensors and optimizer state. No adapter is present during caching. Only the frozen prefix for that variant is reused.

Before training, the study compares its loss with full forward passes on the first and longest training examples at each tested depth. A difference above 0.001 stops the study. This checks the starting loss, not identical gradients or bit-for-bit training. Each transfer command loads a saved adapter from disk and measures all 16 pilot turns, including the four already scored at that checkpoint. Overlapping turns are repeated observations, not extra test cases.

The step count includes one optimizer update per conversation. Within each conversation the loss is averaged over supervised tokens. For validation the reported loss weights each reference answer by its token count. Generated answers use model history. Reference tokens are used only for loss. Time and peak-memory fields are diagnostic. Checkpoint times can include earlier evaluations and should not be treated as throughput comparisons.
