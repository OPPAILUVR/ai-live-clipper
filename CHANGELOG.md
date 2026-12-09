# Live Clipper — Version History & Changelog

Complete chronological record of every feature, fix, and upgrade built in **Live Clipper** (`OPPAILUVR/ai-live-clipper`) from Version 1 onward.

---

## Version 6 — Single-Video URL Clipper, Smart Uploader Guards & 1-1-1 Schedule (2026-12-09 | `e0b252b` – `659b9c8`)
- **Clip Single Video URL Support:** Added **Clip Video** in Live Studio + `/api/videos/clip`, `/api/videos/jobs`, and `DELETE /api/videos/jobs/{job_id}` backed by `src/services/live_clipper/single_video_clipper.py`. Uses the **exact same** `evaluate_buffer_for_moments` pipeline as live streams (`is_vod=True`).
- **VOD Chunk Validation & Fault Isolation:** `_segment_video_chunks()` verifies every `-c copy` MP4 chunk via `_is_valid_mp4()` with automatic re-encode fallback, empty `fresh_chunks` guard, and per-window error isolation so one bad window never aborts the rest of a video.
- **Transcript-Overlap & Lineage Deduplication:** `youtube_upload_worker.py` checks `condensed_from` lineage and content-word transcript overlap (`>= 45%` containment, `>= 6` shared words) so two versions of the same story are never uploaded twice even with different titles.
- **User-Scheduled Slot Skipping:** `youtube_upload_worker.py` checks PostgreSQL `scheduled_for` (with YouTube Studio fallback) and skips auto-uploading on any slot where you already scheduled a video.
- **1-Click Mark Uploaded / Undo Uploaded:** Added `PATCH /api/clips/{clip_id}/uploaded` and **Mark Uploaded** / **Undo Uploaded** buttons in Clip Library cards and the inspect modal so manually uploaded clips are excluded from auto-upload.
- **Cross-Platform Worker Status Fix:** Replaced `pgrep -af` with `ps -axo pid=,command=` in `src/web_app.py` so Worker 1 & Worker 2 status reports accurately on macOS and Linux.
- **1-1-1 Upload Schedule (3 Videos/Day):**
  - **Slot 1 (Morning):** `07:30 – 09:00 EST` (`6:00 PM – 7:30 PM IST`) — 1 video
  - **Slot 2 (Midday / Lunch):** `13:00 – 14:30 EST` (`11:30 PM – 1:00 AM IST`) — 1 video
  - **Slot 3 (Prime Night):** `21:30 – 23:00 EST` (`8:00 AM – 9:30 AM IST`) — 1 video

---

## Version 5 — Smart Multi-Span Story Condensation, Searchable Titles & Chrome Persistence (2026-12-09 | `c91c014` – `f446432`)
- **Smart Multi-Span Story Condensation (`story_condenser.py`):** Automatically condenses `> 85s` dialogue/commentary clips down to `50–85s` complete story arcs with a **Blind Stranger Check** and 1-pass auto-bridge repair (`movie`, `silent`, `music`, `action_climax`, and `physical_comedy` remain continuous).
- **Specific, Searchable Headlines:** Replaced generic `😭` clickbait templates with specific 5–8 word searchable headlines naming the exact person, topic, or conflict.
- **YouTube Chrome Session Persistence Fixes:** Preserved rotating profile cookies instead of overwriting them, preferred real Chrome (`channel="chrome"`) with native user-agent, fixed `ROOT_DIR` watchdog crash, added deterministic `fcntl.flock` profile locking, and handled the `"SKIP TO YOUTUBE STUDIO"` interstitial.
- **Live Library Auto-Polling (`v0.2.0`):** Added 10-second zero-flicker auto-polling with new-clip toast notifications in `src/web_ui/index.html`.

---

## Version 4 — Phase 1 Universal Multimodal Clipper & Reliability (2026-12-08 | `10ad6b8` – `7f43412`)
- **Universal Content Router (`content_router.py`):** Auto-detects `live`, `podcast`, `movie`, `silent`, and `music` modes plus mood filters (`all`, `comedy`, `action`, `drama`, `reaction`), removing audio/transcript hard blockers for silent & physical-comedy clips.
- **Word-Aligned Cold-Open Hooks (`hook_boundary.py`):** Snaps cold-open hooks to Whisper word/sentence boundaries with `0.02s`/`0.05s` fades (eliminating mid-word cutoffs) and removed the on-screen cyan/white title banner.
- **Pause-Preserving Jump-Cuts & Genre-Aware Virality:** `jump_cut_editor.py` preserves comedic/dramatic beats (`min_silence_s >= 0.85s`) and `script_virality_scorer.py` exempts visual/action/cinema genres from speaking-pace penalties.
- **On-Demand Thumbnails & Copy Link:** Moved viral thumbnail generation to upload time only (zero-cost `<video>` frame preview in Clip Library) and added **Copy Link** beside Download.
- **3-Layer JSON Repair, 600-Chunk Buffer & PragCoT Intent:** Added non-blocking JSON repair + single bounded retry, expanded buffer retention from `60` to `600` chunks (10 hours), removed the hardcoded max-3 clips/window cap, and added universal *Speaker Intent & Social Context over Surface Words* reasoning to PragCoT.

---

## Version 3 — Universal Open-Source Release & AGPL-3.0 Protection (2026-12-08 | `394c0cc` – `ab47863`)
- **Universal Codebase Cleanup:** Removed personal streamer configs and local archives so anyone can install and configure their own channels via `.env` and the UI.
- **AGPL-3.0 & Provenance Guard:** Added GNU AGPL-3.0 `LICENSE`, `NOTICE`, `AGENTS.md`, and SHA-256 runtime provenance verification in `src/_provenance.py`.

---

## Version 2 — Multimodal Virality, Vision Gate, Jump-Cuts & Safety (2026-12-07 – 2026-12-08 | `1f4f01c` – `4706f35`)
- **Multimodal Scoring:** Integrated Silero VAD, Librosa acoustic prosody, and Facecam arousal scoring alongside YuNet/SFace verification.
- **3-Frame Vision Gate & Safety:** Added 3-frame visual state classification (skipping idle/pure-gameplay chunks), combo profanity bleeping, YouTube Studio duplicate checks, Studio calendar fixes, and resilient HLS capture flags.

---

## Version 1 — Core Standalone Live Clipper (2026-11-25 | `ebe7262` – `2f5bf81`)
- **3-Worker Autonomous Architecture:** Built `live_stream_worker`, `youtube_upload_worker`, and FastAPI `web_app` with PostgreSQL persistence.
- **Studio Web UI:** Built dark Studio UI with per-user auth/clip isolation, live channel monitoring (YouTube/Twitch/Kick), `40/60 Split` & `Top-Down Blur` 9:16 vertical rendering, Clip Library, and Clip Inspector modal.
