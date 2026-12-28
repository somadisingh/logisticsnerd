#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=.local-planning/local-ai/parcel-sft16-split
reports=docs/parcel-sft16-split
exec >>"$work/queue.log" 2>&1
trap 'echo "FAILED at line $LINENO on $(date)"' ERR
echo "Checking frozen inputs $(date)"
.venv/bin/python -u scripts/parcel5_split_eval.py check
if [[ ! -s "$reports/checkpoint.json" ]]; then
    bash scripts/parcel-sft.sh scripts/parcel5_split_train.py train 2>&1 | tee "$work/training.log"
fi
.venv/bin/python -u scripts/parcel5_split_train.py verify
.venv/bin/python -u scripts/parcel5_split_eval.py check
if [[ ! -s "$work/direct-predictions.json" ]]; then
    bash scripts/parcel-sft.sh scripts/parcel5_split_model.py direct 2>&1 | tee "$work/contrast.log"
fi
.venv/bin/python -u scripts/parcel5_split_eval.py direct
.venv/bin/python -u scripts/parcel5_split_eval.py run 2>&1 | tee -a "$work/evaluation.log"
echo "Finished $(date)"
