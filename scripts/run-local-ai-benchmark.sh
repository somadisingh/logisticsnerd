#!/bin/bash
# Run the benchmark through a temporary Ollama server with loopback-only egress.
set -euo pipefail

repo="$(cd -- "$(dirname -- "$0")/.." && pwd)"
cache="$repo/.local-planning/local-ai"
runtime="${LOGISTICS_BENCH_OLLAMA:-$cache/runtime-0.40.21/ollama}"
export OLLAMA_HOST="127.0.0.1:${LOGISTICS_BENCH_PORT:-11437}"
export OLLAMA_MODELS="${LOGISTICS_BENCH_MODELS:-$cache/models}"
export OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
unset OLLAMA_API_KEY

if ! command -v sandbox-exec >/dev/null || [[ ! -x "$runtime" || ! -d "$OLLAMA_MODELS" ]]; then
  echo 'The wrapper needs the macOS sandbox and a provisioned local Ollama runtime and model cache.' >&2
  exit 1
fi
if curl --noproxy '*' --fail --silent --max-time 1 "http://$OLLAMA_HOST/api/version" >/dev/null; then
  echo 'The benchmark port is already in use. Choose another loopback port.' >&2
  exit 1
fi

profile='(version 1) (allow default) (deny network-outbound) (allow network-outbound (remote ip "localhost:*"))'
mkdir -p "$cache"
log="$(mktemp "$cache/retrieval-runtime.XXXXXX")"
sandbox-exec -p "$profile" "$runtime" serve > "$log" 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; wait "$server_pid" 2>/dev/null || true' EXIT
for attempt in {1..80}; do
  if curl --noproxy '*' --fail --silent --max-time 1 "http://$OLLAMA_HOST/api/version" >/dev/null; then
    break
  fi
  if ! kill -0 "$server_pid" 2>/dev/null || [[ "$attempt" == 80 ]]; then
    printf 'The local Ollama server failed to start. Logs are in %s\n' "$log" >&2
    exit 1
  fi
  sleep 0.25
done

sandbox-exec -p "$profile" python3 "$repo/scripts/benchmark-local-ai.py" --url "http://$OLLAMA_HOST" "$@"
