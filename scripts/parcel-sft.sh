#!/bin/bash
# Pinned, local MLX environment. No network access except localhost for application tests.
set -euo pipefail
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH="$PWD/.local-planning/local-ai/ministral-qlora/decoder"
exec /usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network-outbound) (allow network-outbound (remote ip "localhost:*"))' .local-planning/local-ai/gemma-qlora/venv/bin/python -u "$@"
