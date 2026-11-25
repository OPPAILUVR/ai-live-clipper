#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "Stopping Live Clipper workers (3/3)..."
pkill -f "$DIR/.venv/bin/python -m src.workers.live_stream_worker" 2>/dev/null || true
pkill -f "$DIR/.venv/bin/python -m src.workers.youtube_upload_worker" 2>/dev/null || true
pkill -f "$DIR/.venv/bin/python -m uvicorn src.web_app:app" 2>/dev/null || true

if [ -f "$DIR/.worker_pids" ]; then
  while IFS= read -r pid; do
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
  done < "$DIR/.worker_pids"
  rm -f "$DIR/.worker_pids"
fi

echo "✓ All Live Clipper workers stopped."
