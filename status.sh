#!/usr/bin/env bash
set -euo pipefail

check_proc() {
  local label="$1"
  local pattern="$2"
  local pid
  pid=$(pgrep -f "$pattern" | head -n 1 || true)
  if [ -n "$pid" ]; then
    echo "  [RUNNING] $label (PID $pid)"
  else
    echo "  [STOPPED] $label"
  fi
}

echo "Live Clipper Workers (3 total):"
check_proc "Worker 1 — Live Stream Monitor & AI Clipper" "src.workers.live_stream_worker"
check_proc "Worker 2 — YouTube 2-2-2 Auto-Uploader & Watchdog" "src.workers.youtube_upload_worker"
check_proc "Worker 3 — Login & Web Dashboard UI (port 8090)" "uvicorn src.web_app:app"
