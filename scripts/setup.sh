#!/usr/bin/env bash
# One-shot setup: venv + package + ffmpeg check + free offline voice model + .env
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "⚠️  ffmpeg not found. Install it first:"
  echo "    macOS:   brew install ffmpeg"
  echo "    Ubuntu:  sudo apt install ffmpeg"
  echo "    Windows: winget install Gyan.FFmpeg"
  exit 1
fi

[ -d .venv ] || "$PY" -m venv .venv
./.venv/bin/python -m pip install -q --upgrade pip
./.venv/bin/python -m pip install -q -e ".[all,dev]"

if [ "${SKIP_LOCAL_MODEL:-0}" != "1" ]; then
  ./.venv/bin/rvs download-local-model
fi

[ -f .env ] || cp .env.example .env
./.venv/bin/rvs engines
echo
echo "✅ Ready. Try:  .venv/bin/rvs speak \"Stop scrolling.\" -v energetic_coach"
echo "   Or open this folder in Claude Code (run: claude) and approve the reels-voice-studio MCP server."
