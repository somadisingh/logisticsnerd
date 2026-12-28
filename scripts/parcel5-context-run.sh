#!/bin/bash
# Local-only research. Serialize the workstation's MLX jobs and localhost app trials.
set -euo pipefail
cd "$(dirname "$0")/.."
report=docs/parcel-sft16-context
work=.local-planning/local-ai/parcel-sft16-context
mkdir -p "$work"
if [[ "${1:-}" == "--after-regression" ]]; then
    until [[ -s "$report/regression.json" ]]; do sleep 15; done
    sleep 2
fi
run_stage() {
    local label="$1"
    shift
    printf '%s starting %s\n' "$(date)" "$label"
    "$@" 2>&1 | tee -a "$work/$label.log"
    printf '%s finished %s\n' "$(date)" "$label"
}
run_stage regression-proof .venv/bin/python -u scripts/parcel5_context_regression.py
if [[ ! -s "$report/spans.json" ]]; then
    run_stage spans bash scripts/parcel-sft.sh scripts/parcel5_context_data.py inspect
fi
run_stage data .venv/bin/python -u scripts/parcel5_context_data.py lock
if [[ ! -s "$report/grid.json" ]]; then
    run_stage training bash scripts/parcel-sft.sh scripts/parcel5_context_train.py
fi
run_stage evaluation .venv/bin/python -u scripts/parcel5_context_eval.py
run_stage score .venv/bin/python -u scripts/parcel5_context_score.py
