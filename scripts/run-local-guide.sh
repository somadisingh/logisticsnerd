#!/bin/bash
# Run the optional walkthrough model without an external network route.
set -euo pipefail

repo="$(cd -- "$(dirname -- "$0")/.." && pwd)"
cache="$repo/.local-planning/local-ai"
profile='(version 1) (allow default) (deny network-outbound) (allow network-outbound (remote ip "localhost:*"))'
if [[ "${LOGISTICS_GUIDE_BACKEND:-ollama}" == mlx ]]; then
  export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
  export PYTHONPATH="$cache/ministral-qlora/decoder"
  export LOGISTICS_GUIDE_OLLAMA_PORT="${LOGISTICS_GUIDE_OLLAMA_PORT:-11438}"
  exec /usr/bin/sandbox-exec -p "$profile" "$cache/gemma-qlora/venv/bin/python" "$repo/scripts/parcel109_mlx.py"
fi
runtime="${LOGISTICS_BENCH_OLLAMA:-$cache/runtime-0.40.21/ollama}"
port="${LOGISTICS_GUIDE_OLLAMA_PORT:-11438}"
export OLLAMA_HOST="127.0.0.1:$port"
export OLLAMA_MODELS="${LOGISTICS_BENCH_MODELS:-$cache/models}"
export OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
unset OLLAMA_API_KEY

manifest="$OLLAMA_MODELS/manifests/registry.ollama.ai/library/ministral-3/8b-instruct-2512-q4_K_M"
if [[ "${LOGISTICS_GUIDE_BACKEND:-}" == ollama-lora ]]; then
  manifest="$OLLAMA_MODELS/manifests-v2/ollama.com/library/logisticsnerd-ministral/v1"
fi
if [[ ! -x "$runtime" || ! -f "$manifest" ]]; then
  echo 'The local Ollama runtime or Ministral weights are missing. Use the provisioned LogisticsNerd model cache.' >&2
  exit 1
fi
exec /usr/bin/sandbox-exec -p "$profile" "$runtime" serve
