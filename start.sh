#!/usr/bin/env bash
set -euo pipefail

# Live Clipper — Multi-Worker Startup Script
# Starts ALL 3 core workers automatically:
#   Worker 1: live_stream_worker     (24/7 stream monitor, rolling buffer, AI clip & thumbnail renderer)
#   Worker 2: youtube_upload_worker  (2-2-2 EST slot auto-uploader, preflight validator, 3h audit watchdog)
#   Worker 3: web_app                (Login/Auth + Live Clipper UI + Clip Library on http://localhost:8090)

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

mkdir -p "$DIR/logs" "$DIR/clips" "$DIR/uploads/live_buffers"

if [ ! -x "$DIR/.venv/bin/python" ]; then
  echo "Error: .venv not found. Run: uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -e ."
  exit 1
fi

export PYTHONPATH="$DIR"
export PATH="$DIR/.venv/bin:$DIR/.tools/env/bin:$PATH"

if [ -d "$DIR/.pgdata" ] && [ -x "$DIR/.tools/env/bin/pg_ctl" ]; then
  if ! "$DIR/.tools/env/bin/pg_ctl" -D "$DIR/.pgdata" status >/dev/null 2>&1; then
    echo "--> Starting local PostgreSQL cluster..."
    "$DIR/.tools/env/bin/pg_ctl" -D "$DIR/.pgdata" -l "$DIR/logs/postgres.log" start
  fi
fi

# Stop only prior worker instances launched from THIS directory
if [ -f "$DIR/.worker_pids" ]; then
  while IFS= read -r pid; do
    [ -n "$pid" ] && kill "$pid" 2>/dev/null || true
  done < "$DIR/.worker_pids"
fi
pkill -f "$DIR/.venv/bin/python -m src.workers.live_stream_worker" 2>/dev/null || true
pkill -f "$DIR/.venv/bin/python -m src.workers.youtube_upload_worker" 2>/dev/null || true
pkill -f "$DIR/.venv/bin/python -m uvicorn src.web_app:app" 2>/dev/null || true
sleep 1

echo "--> Starting Worker 1/3: Live Stream Monitor & AI Clipper (live_stream_worker)..."
nohup "$DIR/.venv/bin/python" -m src.workers.live_stream_worker </dev/null >> "$DIR/logs/live_stream_worker.log" 2>&1 &
PID_LIVE=$!

echo "--> Starting Worker 2/3: YouTube 2-2-2 Auto-Uploader & Watchdog (youtube_upload_worker)..."
nohup "$DIR/.venv/bin/python" -m src.workers.youtube_upload_worker </dev/null >> "$DIR/logs/youtube_upload_worker.log" 2>&1 &
PID_UPLOAD=$!

echo "--> Starting Worker 3/3: Login & Web Dashboard UI (http://localhost:8090)..."
nohup "$DIR/.venv/bin/python" -m uvicorn src.web_app:app --host 0.0.0.0 --port 8090 </dev/null >> "$DIR/logs/web_app.log" 2>&1 &
PID_WEB=$!

printf "%s\n%s\n%s\n" "$PID_LIVE" "$PID_UPLOAD" "$PID_WEB" > "$DIR/.worker_pids"

sleep 2
echo "✓ All 3 Live Clipper workers started!"
echo "  • Worker 1 (live_stream_worker):    PID $PID_LIVE  -> logs/live_stream_worker.log"
echo "  • Worker 2 (youtube_upload_worker): PID $PID_UPLOAD -> logs/youtube_upload_worker.log"
echo "  • Worker 3 (web_app Dashboard):     PID $PID_WEB   -> http://localhost:8090 (logs/web_app.log)"
