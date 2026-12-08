# SYSTEM MASTER CHECKLIST & OPERATIONAL SPECIFICATION
**Live Clipper Production Engine — Ground Truth Rules**
*Version 2.6.0 | Audit Cycle: Every 3 Hours*

---

## 1. MANDATORY ATOMIC PRE-FLIGHT RULES (Zero Exceptions)

| # | Check Item | Requirement / Threshold | Failure Action |
|---|---|---|---|
| **1.1** | **Custom Viral Thumbnail** | YuNet DNN peak-emotion detection (15%–85% window). Multi-color Impact typography (`#FFFFFF` + `#FFE600`) with black stroke, cinematic gradient backing, neon arrow, red reaction badge. Attached in YouTube Studio. | **BLOCK UPLOAD**. Clip stays local. |
| **1.2** | **Clean Description (No `#` Hashtags)** | `>50` chars containing: title line, `🎮 <Streamer> (<@handle>)`, `📺 Watch: <url>`, Section 107 Copyright Fair Use disclaimer + contact email. **NO `#` hashtags** and **NO AI reasoning/intensity dumps**. | **BLOCK UPLOAD**. Clip stays local. |
| **1.3** | **Content-Grounded Title** | Specific `Who + What happened` action title. Unique vs channel & DB history. Ends with `#shorts`. Zero generic clickbait. | **BLOCK UPLOAD**. Regenerate title. |
| **1.4** | **Frame-0 Inverted Hook** | Opening 0–45 frames (1.5s) MUST have peak visual motion / acoustic surge (`>14 dB`) / expression shift. No 5–15s dead-air pre-rolls. | **RE-RENDER / TRIM**. Snap start to climax. |
| **1.5** | **Zero Drafts Policy** | Videos publish directly to `Public`. Wait up to 60s for `Pending` -> `Public`. Any left-over `Draft` is immediately discarded/purged by the 3-hour Audit Watchdog. | **AUTO-PURGE** drafts. |
| **1.6** | **Audio & Video Integrity** | `ffprobe` confirms valid H.264/H.265 video + AAC/Opus audio (zero-audio clips banned), duration **30.0s to 175.0s** (max 180s Shorts cap). | **BLOCK UPLOAD**. |

---

## 2. SUPPORTED VIDEO LAYOUT FORMATS (Per Streamer)

1. **40/60 Split (`40_60`)**: Top 40% Facecam (`1080x760`, Lanczos + unsharp `0.6`) + Bottom 60% Gameplay/Content (`1080x1160`, Lanczos), zero gap `vstack`, subtitles at `Y = 0.85`.
2. **Top-Down Blur (`crop`)**: Centered 16:9 stream (`6%` horizontal, `1%` vertical edge crop) over ambient `boxblur=25:5` `1080x1920` canvas, subtitles at `Y = 0.80`.

---

## 3. UPLOAD TIMING — 2-1-1 PEAK VIRALITY SCHEDULE (EST)

| Slot | Time Window (EST) | Uploads | Intra-Slot Gap | Selection Rule |
|---|---|---|---|---|
| **Slot 1 (Early Morning)** | `05:30 – 07:00 EST` | 2 videos | 35 minutes | Top `virality_score` + streamer interleave |
| **Slot 2 (Midday / Lunch)** | `13:00 – 14:30 EST` | 1 video | — | Top `virality_score` + streamer interleave |
| **Slot 3 (Prime Night)** | `22:00 – 23:30 EST` | 1 video | — | Top `virality_score` + streamer interleave |

---

## 4. WHAT TO AVOID (Hard Bans)

- **NO `#` hashtags inside YouTube descriptions** (keep `#shorts` strictly at the end of the title).
- **NO AI analysis text / hype scores in descriptions** (no *"Opens directly on high tension..."*).
- **NO abandoned drafts** in YouTube Studio.
- **NO blocked streamers** (any handle configured in `BLOCKED_STREAMERS` in `.env`).
- **NO copyright-claimed trailers/music segments** (`copyright_claim=true` stays blocked).
- **NO dead-air pre-rolls**, **NO zero-audio files**, **NO clips < 30s or > 180s**.
- **NO duplicate titles** on the channel.

---

## 5. GITHUB INSTALL — EXACT WORKER COUNT (3 WORKERS)

When installed from GitHub, **3 Workers** start via `./start.sh` or `.venv/bin/python cli.py start-all`:
1. **`live_stream_worker`** — 24/7 stream polling, rolling 1-min FFmpeg buffers (8-min batches), Whisper transcription, Antigravity/Gemini viral scoring + Silero VAD/Librosa prosody + facecam arousal, jump-cuts & combo profanity bleeping, 40/60 (3-frame SFace verified) & Crop rendering, YuNet thumbnails.
2. **`youtube_upload_worker`** — 2-1-1 EST slot auto-uploader, Pre-Flight Validator, Headless Studio Uploader, 3-hour Audit Watchdog, Zero-Drafts Enforcer, 10GB/48h Storage Retention, 24h+ Performance Tracker.
3. **`web_app`** (`uvicorn src.web_app:app --port 8090`) — Local PostgreSQL auth (Login/Signup), flexible responsive Dashboard UI, Clip Library & Settings.
