#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

check_proc() {
  local label="$1"
  local pattern="$2"
  local found_pid=""
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    local pid="${line%% *}"
    local cmd="${line#* }"
    if [[ "$cmd" == *"$DIR"* ]] || lsof -a -d cwd -Fn -p "$pid" 2>/dev/null | grep -qx "n$DIR"; then
      found_pid="$pid"
      break
    fi
  done < <(pgrep -af "$pattern" 2>/dev/null || true)

  if [ -n "$found_pid" ]; then
    echo "  [RUNNING] $label (PID $found_pid)"
  else
    echo "  [STOPPED] $label"
  fi
}

echo "Live Clipper Workers (3 total):"
check_proc "Worker 1 — Live Stream Monitor & AI Clipper" "src.workers.live_stream_worker"
check_proc "Worker 2 — YouTube 2-2-2 Auto-Uploader & Watchdog" "src.workers.youtube_upload_worker"
check_proc "Worker 3 — Login & Web Dashboard UI (port 8090)" "uvicorn src.web_app:app"
