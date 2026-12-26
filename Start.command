#!/bin/bash
cd "$(dirname "$0")" || exit 1
if [ -x .runtime/bin/ollama ] && ! curl --noproxy '*' -sf --max-time 2 http://127.0.0.1:11434/api/version >/dev/null; then
  OLLAMA_MODELS="$PWD/.runtime/models" OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 .runtime/bin/ollama serve >.runtime/service.log 2>&1 &
  server=$!
  trap 'kill "$server" 2>/dev/null || true' EXIT
  sleep 2
fi
(sleep 1; open http://127.0.0.1:8765) &
python3 -B app.py
