# Live Clipper — YouTube Upload Pre-Flight Checklist
**Current Operational Specification (Version 2.6.0)**

Every clip **must** pass every item below before the upload worker sends it to YouTube.
If any check fails, the clip is **held locally** and the failure is logged. No video touches YouTube until every box is verified.

---

## 1. Video File Integrity & Format

- [ ] **File exists on disk** — `file_path` resolves to a real `.mp4` file. If missing, mark `file_not_found` and skip.
- [ ] **File is not empty** — file size > 0 bytes.
- [ ] **Has video stream** — `ffprobe` confirms at least one video track (codec: h264/h265).
- [ ] **Has audio stream** — `ffprobe` confirms at least one audio track (codec: aac/opus). Zero-audio clips must never upload.
- [ ] **Correct Streamer Layout Format** — Rendered according to the streamer's configured preference:
  - **`40/60 Split`**: Top 40% facecam (`1080x760`, Lanczos + `unsharp 0.6`) + Bottom 60% gameplay (`1080x1160`, Lanczos) with zero gap.
  - **`Top-Down Blur`**: Centered stream overlay (`6%` horizontal / `1%` vertical edge crop) over ambient blurred background canvas (`1080x1920`, `boxblur=25:5`).

## 2. Duration & Story Context

- [ ] **Minimum 30 seconds** — clip duration >= 30.0s. Reject anything shorter.
- [ ] **Frame-0 Inverted Hook** — First 1.5s opens directly on high-energy action, emotion, or speech. Zero dead-air pre-rolls.
- [ ] **Context-appropriate length** — snipped cleanly on sentence/topic transitions without mid-explanation cuts. Expansions up to 175.0s allowed for long-format commentary/rants.
- [ ] **Under 180 seconds** — strictly within YouTube Shorts 3-minute limit.

## 3. Title

- [ ] **Title is not empty** — a non-blank `hook_title` exists.
- [ ] **Title is unique** — no other Public video on the channel or DB already has this exact title (fuzzy similarity checked).
- [ ] **Ends with `#shorts`** — append `#shorts` to the **title** if not already present (for YouTube Shorts classification).
- [ ] **Bespoke and content-grounded** — generated from actual dialogue (`Who + What happened`). Zero generic clickbait (`Wait for the end`, `Part 1`, etc.).

## 4. Description (Clean Format — STRICT NO HASHTAGS)

- [ ] **Description is not empty** — length > 50 characters.
- [ ] **Contains streamer attribution** — includes `🎮 <Display Name> (@handle)`.
- [ ] **Contains stream link** — includes `📺 Watch: <channel_url>`.
- [ ] **Contains fair use disclaimer** — includes Section 107 of the Copyright Act 1976 notice and takedown email.
- [ ] **NO `#` hashtags anywhere in description** — YouTube spam/zero-view filter triggers on description hashtag dumps. Keep `#shorts` in the **title** only.
- [ ] **NO AI hype / intensity analysis text** — never include "Opens directly on a high tension..." or numeric score notes in the description.

## 5. Thumbnail

- [ ] **High-CTR 9:16 Thumbnail generated** — YuNet DNN face-aware peak-emotion climax frame selection (15%–85% window), Polar White + Electric Yellow Impact bold typography, dark stroke & drop shadow, cinematic contrast gradient backing, curved neon arrow, red reaction badge (`1080x1920`).
- [ ] **Thumbnail was attached** — uploaded directly to YouTube Studio before publishing.

## 6. Allowed & Blocked Streamers (User-Configurable)

- [ ] **Active or approved streamer** — any active streamer added in Live Studio (or listed in optional `APPROVED_STREAMERS` in `.env`).
- [ ] **Blocked streamers rejected** — any streamer handle/name listed in optional `BLOCKED_STREAMERS` in `.env` is rejected.

## 7. Visibility & Zero-Drafts Policy

- [ ] **Visibility set to Public** — published directly as `Public`.
- [ ] **Post-upload verification** — confirm the YouTube Studio row transitions out of `Pending` to `Public` (wait loop up to 60s for HD/checks processing).
- [ ] **Zero Drafts Policy** — if any upload fails or lands in `Draft`, immediately discard or delete it via Studio audit watchdog. Zero drafts allowed.

## 8. Upload Cadence & Timing (2-1-1 EST Schedule)

- [ ] **Peak US/Canada EST Windows** (4 videos/day target):
  - **Slot 1 (Early Morning)**: `05:30 – 07:00 EST` (2 videos, **35 min** apart)
  - **Slot 2 (Midday / Lunch)**: `13:00 – 14:30 EST` (1 video)
  - **Slot 3 (Prime Night)**: `22:00 – 23:30 EST` (1 video)
- [ ] **Dynamic Selection**: Always pick the highest calibrated `virality_score` available at upload time (after the 35-min gap), interleaving streamers (`fair-share`) so no streamer floods consecutive slots.

## 9. No Duplicates & No Copyright Claims

- [ ] **Pre-upload channel audit** — scan YouTube Studio shorts list before uploading.
- [ ] **DB cross-check** — skip clips with `workflow_meta.uploaded = true`, `preflight_blocked = true`, or `copyright_claim = true`.

## 10. Storage & Retention

- [ ] **10 GB Disk Ceiling** & **48-Hour Retention** — delete published local files immediately after verified `Public` status; prune clips and expired rolling chunks automatically.
- [ ] **Metadata Strip** — strip prior encoder headers (`-map_metadata -1`) before upload.
