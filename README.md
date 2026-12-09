# Live Clipper

Autonomous live stream monitoring, AI moment detection, facecam/vertical clip rendering, high-CTR thumbnail generation, and YouTube Shorts auto-uploading — built as a completely standalone application by **OPPAILUVR** (`https://github.com/OPPAILUVR/ai-live-clipper`).

> **License & Attribution:** Licensed under **GNU AGPL-3.0** ([LICENSE](LICENSE), [NOTICE](NOTICE)). Under AGPL-3.0 Section 7(b)–(c), original author attribution (**OPPAILUVR**) and product identity (**Live Clipper**) must be preserved.

---

## How Many Workers Start on Install (GitHub Setup)

When someone installs **Live Clipper** from GitHub and runs `./start.sh` (or `.venv/bin/python cli.py start-all`), **exactly 3 background workers start automatically**:

| Worker | Module / Command | Responsibility |
|---|---|---|
| **Worker 1 — Live Clipper** | `.venv/bin/python -m src.workers.live_stream_worker` | Polls YouTube, Twitch & Kick 24/7 (`yt-dlp`), captures 1-minute rolling FFmpeg buffers (up to **600 chunks / 10h** retention, 8-min batches), runs **Phase 1 Universal Auto-Router** (`live | podcast | movie | silent | music`), **PragCoT** reasoning (*Speaker Intent & Social Context over Surface Words*, rolling context, 3-layer JSON repair), **Smart Multi-Span Story Condensation** (`> 85s` dialogue clips condensed to `50–85s` with Blind "Stranger Reader" Check + auto-bridge repair), pause-preserving jump-cuts, word-aligned clean cold-open hooks (no on-screen title text), specific searchable 5–8 word headlines, `40/60 Split` / `Top-Down Blur` 9:16 rendering, and deferred thumbnail generation. |
| **Worker 2 — YouTube Auto-Uploader & Watchdog** | `.venv/bin/python -m src.workers.youtube_upload_worker` | Enforces the **2-1-1 EST Peak Slot Schedule** (`4` videos/day), runs Fair-Share streamer interleaving, validates every Pre-Flight rule (including intentional `silent` clips), generates YuNet viral thumbnails **on-demand at upload time only**, uploads via persistent real Google Chrome (`channel="chrome"` + native UA + `fcntl.flock` profile lock), verifies `Public`/`Scheduled` status, purges any `Draft`, runs the **3-Hour Audit Watchdog**, and enforces the **48-hour** disk retention policy. |
| **Worker 3 — Web Auth & Dashboard UI** | `.venv/bin/python -m uvicorn src.web_app:app --port 8090` | Local PostgreSQL authentication (`lc_users` + `lc_sessions`), responsive **Live Studio** dashboard (`http://localhost:8090`), **Clip Library** with 10s auto-poll (new-clip toast alerts, zero-flicker diff, **Copy Link** button, zero-cost `<video>` frame preview, sort/score/streamer filters & player), and **Settings**. |

---

## GitHub Installation (Fresh Machine)

### 1. Prerequisites
- **Python 3.11** + [`uv`](https://docs.astral.sh/uv/)
- **PostgreSQL 15+** running locally
- **FFmpeg** & **FFprobe** (`brew install ffmpeg` on macOS)

### 2. Clone & Install Dependencies
```bash
git clone https://github.com/OPPAILUVR/ai-live-clipper.git live-clipper
cd live-clipper

uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -e .
.venv/bin/playwright install chromium
```

### 3. Configure `.env` & Initialize PostgreSQL
```bash
cp .env.example .env
# Edit .env: set DATABASE_URL, GEMINI_API_KEY / GOOGLE_API_KEY, and TAKEDOWN_EMAIL

createdb live_clipper
.venv/bin/python cli.py init-db
```

### 4. One-Time YouTube Studio Authentication
```bash
.venv/bin/python scripts/setup_youtube_auth.py
```
Log into your YouTube Studio account in the headed browser window once; cookies and persistent session state are saved to `browser_data/`.

### 5. Start All 3 Workers
```bash
./start.sh
# Check status anytime: ./status.sh
# Stop all workers:    ./stop.sh
```
Open **http://localhost:8090** in your browser to create your local account, monitor live channels, or paste any single video URL via **Clip Video** in Live Studio.

---

## Upload Schedule & Timing (2-1-1 EST Peak Slots)

All uploads run on **US/Canada Eastern Time (`America/New_York`)**, targeting **4 videos/day** with a mandatory **35-minute gap** between uploads inside the same slot:

| Slot | Time Window (EST) | Target Uploads | Intra-Slot Gap | Selection Rule |
|---|---|---|---|---|
| **Slot 1 (Early Morning)** | `05:30 – 07:00 EST` | 2 videos | 35 minutes | Highest `virality_score` + streamer interleave |
| **Slot 2 (Midday / Lunch)** | `13:00 – 14:30 EST` | 1 video | — | Highest `virality_score` + streamer interleave |
| **Slot 3 (Prime Night)** | `22:00 – 23:30 EST` | 1 video | — | Highest `virality_score` + streamer interleave |

Selection happens **dynamically at upload time** (after the 35-min gap finishes) so any higher-scoring clip generated during the wait window is picked first.

---

## Step-by-Step Upload Workflow (`youtube_upload_worker`)

1. **Candidate Selection:** Picks highest `virality_score` unuploaded clip (`uploaded != true`, `preflight_blocked != true`, `copyright_claim != true`), interleaving streamers so the same streamer isn't posted back-to-back when alternatives exist.
2. **Metadata Strip:** Runs FFmpeg (`-map_metadata -1`) via `strip_and_embed_video_metadata()` to clear prior encoder headers.
3. **Clean Description Build:** Calls `build_viral_youtube_description()` producing clean attribution + Section 107 fair-use notice with **zero hashtags**.
4. **On-Demand Thumbnail Generation:** Generates a `9:16` viral thumbnail via `generate_viral_thumbnail()` **only** when a clip is selected for YouTube upload (YuNet DNN face climax frame + Impact bold typography + gradient + arrow + badge).
5. **Pre-Flight Checklist Gate:** Runs `run_preflight()` (file integrity, video+audio streams — allowing intentional `silent`/`physical_comedy` clips while blocking broken zero-audio live clips — `30–180s` duration, non-empty unique `#shorts` title, clean description, thumbnail exists, allowed streamer, not duplicate). Any failure keeps the clip local.
6. **YouTube Studio Duplicate Check & Upload:** Playwright opens Studio, scans existing titles to block duplicates, attaches `.mp4` (waits up to 180s for upload), fills title & description, attaches custom thumbnail, selects **Not made for kids**, sets Visibility = **Public**, and publishes.
7. **Post-Upload Verification (`Pending` → `Public`):** Polls YouTube Studio (up to 60s across reloads while processing/HD checks complete) to confirm `Public` status, records `youtube_url` + `published_at` in PostgreSQL `workflow_meta`, and prunes the local `.mp4` and `.jpg` files.

---

## What to Avoid (Hard Production Bans)

- **NO `#` hashtags in descriptions** — keep `#shorts` strictly for upload/description compliance, not in the visible headline; spammy hashtag blocks trigger zero-view suppression.
- **NO AI analysis / score hype text in descriptions** — never include lines like *"Opens directly on a high tension..."* or intensity numbers.
- **NO abandoned Drafts in YouTube Studio** — failed uploads are discarded; any leftover `Draft` is automatically purged by the 3-hour Audit Watchdog.
- **NO dead-air Frame-0 pre-rolls** — the opening `0.0–1.5s` must start on peak action/speech/emotion (`frame0_motion_threshold` & `acoustic_flux_threshold`).
- **NO broken zero-audio live clips, files `< 30s`, or files `> 180s`** (intentional `silent` / `physical_comedy` clips are allowed).
- **NO duplicate titles** or blocked streamers (any handle configured in `BLOCKED_STREAMERS` in `.env`).

See [UPLOAD_CHECKLIST.md](technical/guides/UPLOAD_CHECKLIST.md) and [SYSTEM_MASTER_CHECKLIST.md](technical/audits/SYSTEM_MASTER_CHECKLIST.md) for the complete item-by-item gatekeeper rules.

---

## Research, Audits & Operational Scripts

- **Research Library (`research/`):** All empirical studies (`viral_clipper_master_study.md`, `universal_multimodal_virality_matrix.md`, `master_multimodal_viral_synthesis.md`, `cutting_skill_mastery_and_transcript_analysis.md`, `ronald_view_jail_study/`, `asmongold_commentary_study/`, `gta_study/`, `high_ctr_9_16_thumbnail_engine.md`, `youtube_upload_time_analysis.md`, `upload_checklist.md`).
- **Audits & Calibration (`technical/audits/` & `src/data/`):** `SYSTEM_MASTER_CHECKLIST.json`, `AGY_SYSTEM_MEMORY.json`, `SYSTEM_AUDIT_LOG.json`, `ground_truth_calibration_matrix.json`.
- **Scripts (`scripts/`):** `setup_youtube_auth.py`, `open_headed_browser.py`, `complete_security_check.py`, `prepare_clip_for_youtube.py`, `fix_duplicate_titles.py`, `retrofit_all_descriptions.py`.

---

## CLI Quick Reference

```bash
.venv/bin/python cli.py start-all     # Start all 3 workers
.venv/bin/python cli.py stop-all      # Stop all 3 workers
.venv/bin/python cli.py status        # Check status of all 3 workers
.venv/bin/python cli.py list          # List tracked streamers
.venv/bin/python cli.py probe youtube @IShowSpeed
.venv/bin/python cli.py add "IShowSpeed" youtube @IShowSpeed --format 40_60 --min-score 75 --buffer-minutes 20
.venv/bin/python cli.py clips --limit 20
```
