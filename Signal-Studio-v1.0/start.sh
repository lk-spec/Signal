#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export NEXT_TELEMETRY_DISABLED=1
PY=python3
if command -v python3.12 >/dev/null; then PY=python3.12; fi
"$PY" -c 'import sys; assert (3,11)<=sys.version_info[:2]<=(3,13), "Use Python 3.11–3.13, preferably 3.12"'
node -e 'if (Number(process.versions.node.split(".")[0]) < 20) throw Error("Use Node 22 or 24")'
if [[ ! -f .venv/bin/python ]]; then "$PY" -m venv .venv; fi
if [[ ! -e .venv/.installed || requirements.txt -nt .venv/.installed ]]; then
  .venv/bin/python -m pip install -r requirements.txt
  touch .venv/.installed
fi
if [[ ! -f models/node_modules/@xcidos/genesis-memory-model/onnx/model.onnx || models/package-lock.json -nt models/node_modules ]]; then
  npm --prefix models ci --ignore-scripts --no-fund --no-audit
fi
if [[ ! -d web/node_modules || web/package-lock.json -nt web/node_modules ]]; then
  npm --prefix web ci --no-fund --no-audit
fi
if [[ ! -f web/out/index.html || -n "$(find web/app web/next.config.mjs web/package-lock.json -newer web/out/index.html -print -quit)" ]]; then
  npm --prefix web run build
fi
echo "Open http://127.0.0.1:8000"
exec .venv/bin/python -m uvicorn server.api:app --host 127.0.0.1 --port 8000
