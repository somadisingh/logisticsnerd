# Phase 6 · Local QLoRA experiments

[Protocol](protocol.md) · [Validation set](validation.json) · [Phase 5 data](../phase-5/expansion/README.md) · [Results](../../../results/ministral-phase-6-2026-12-18.md)

## Verify without a model

Run from the repository root. The checks load the pinned Phase 5 data and transcripts, reconstruct the training sample and step order, verify prompt and configuration identities, and recalculate scores. The raw pattern hits are preserved. Each entry in the review's `flips` object reverses a pattern decision and gives the reason. The validation turns were reviewed by the implementer with run identities visible. No human sign-off is implied.

```sh
.venv/bin/python scripts/check_ministral_phase6.py
.venv/bin/python scripts/check_ministral_phase6.py --low-rate
.venv/bin/python -m unittest discover -s scripts -p 'test_ministral*.py'
```

## Repeat the pilot on a provisioned Mac

Keep each training arm in a fresh process. The loader verifies the cached model and tokenizer hashes. The network-denied launcher below uses the same local environment as the original conversation trial. Binaries stay under the ignored local research cache. The product does not load them.

```sh
set -e
out=$(mktemp -d .local-planning/local-ai/phase6-XXXXXXXX)
low=$(mktemp -d .local-planning/local-ai/phase6-low-XXXXXXXX)
phase6_run() {
  HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 /usr/bin/sandbox-exec \
    -p '(version 1) (allow default) (deny network*)' \
    .local-planning/local-ai/gemma-qlora/venv/bin/python -u scripts/ministral_phase6.py "$@"
}
for arm in stock 1 2 3 4 5; do
  phase6_run "$out" "$arm"
done
cp "$out/stock/validation.json" "$low/stock.json"
phase6_run "$low" 1 --rate 0.000005
```

Every saved step directory contains adapter weights, the MLX adapter configuration, the training trace so far and a validation transcript. The original stock run used the same load and measure functions directly and wrote `stock.json`. The replay CLI writes `stock/validation.json`. Checkpoints were evaluated in memory. The offline evidence check cannot reproduce the tensors or confirm performance on unseen users. Reassess changed outputs separately.
