#!/bin/bash
# Serialize local GPU and PostgreSQL work. Checkpoints and receipts are append-only.
set -euo pipefail
cd "$(dirname "$0")/.."
work=.local-planning/local-ai/parcel-phase6
report=docs/parcel-phase6
mkdir -p "$work"
exec >>"$work/queue.log" 2>&1
trap 'echo "FAILED at line $LINENO on $(date)"' ERR
echo "Starting Phase 6 $(date)"
echo "$$" > "$work/queue.pid"
.venv/bin/python -u scripts/parcel6_train.py verify
if [[ ! -s "$report/training.json" ]]; then
    bash scripts/parcel-sft.sh scripts/parcel6_train.py train 2>&1 | tee "$work/training.log"
fi
echo "Checking evaluation inputs $(date)"
.venv/bin/python -u scripts/parcel6_eval.py freeze
.venv/bin/python -u scripts/parcel6_eval.py run 2>&1 | tee -a "$work/evaluation.log"
.venv/bin/python -u scripts/parcel6_score.py
echo "Finished Phase 6 $(date)"
