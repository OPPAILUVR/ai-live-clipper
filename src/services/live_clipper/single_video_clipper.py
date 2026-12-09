"""Single-Video / VOD URL Clipper: downloads, segments, and evaluates via Live Clipper pipeline."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import AsyncSessionLocal
from .buffer_manager import ActiveLiveSession, BACKEND_DIR, _ffmpeg_path, _is_valid_mp4
from .cookies_and_probe import get_youtube_cookies_file
from .moment_evaluator import evaluate_buffer_for_moments

logger = logging.getLogger(__name__)

SINGLE_VIDEO_DIR = BACKEND_DIR / "uploads" / "single_videos"

# Active in-memory single-video background tasks: task_id -> asyncio.Task
_running_video_jobs: Dict[str, asyncio.Task] = {}


def detect_video_platform(url: str) -> str:
    """Detect platform label from a single video URL."""
    lower = (url or "").strip().lower()
    if "youtube.com" in lower or "youtu.be" in lower:
        return "youtube"
    if "twitch.tv" in lower:
        return "twitch"
    if "kick.com" in lower:
        return "kick"
    return "web"


def validate_video_url(url: str) -> str:
    """Validate and normalize a single video HTTP(S) URL."""
    clean = (url or "").strip()
    if not clean:
        raise ValueError("Video URL is required")
    if len(clean) > 2048:
        raise ValueError("Video URL exceeds 2048 characters")
    if not (clean.startswith("http://") or clean.startswith("https://")):
        raise ValueError("Video URL must start with http:// or https://")
    return clean


def build_vod_windows(
    chunks: List[Path],
    window_size: int = 8,
    step: int = 7,
) -> List[List[Path]]:
    """Partition ordered 60s VOD chunks into overlapping evaluation windows."""
    if not chunks:
        return []
    if len(chunks) <= window_size:
        return [list(chunks)]
    windows: List[List[Path]] = []
    start = 0
    while start < len(chunks):
        win = chunks[start : start + window_size]
        windows.append(list(win))
        if start + window_size >= len(chunks):
            break
        start += step
    return windows


def _ytdlp_path() -> str:
    venv_bin = BACKEND_DIR / ".venv" / "bin" / "yt-dlp"
    if venv_bin.exists():
        return str(venv_bin)
    return "yt-dlp"


def _node_runtime_arg() -> Optional[str]:
    node_bin = shutil.which("node") or ("/opt/homebrew/bin/node" if Path("/opt/homebrew/bin/node").exists() else None)
    return f"node:{node_bin}" if node_bin else None


def _format_job_row(row: Any, clip_count: int = 0) -> Dict[str, Any]:
    raw_meta = getattr(row, "source_metadata", None)
    meta = raw_meta if isinstance(raw_meta, dict) else (json.loads(raw_meta) if raw_meta else {})
    return {
        "id": row.id,
        "status": row.status or "queued",
        "progress": int(row.progress or 0),
        "progress_message": row.progress_message or "",
        "url": meta.get("url") or "",
        "platform": meta.get("platform") or "web",
        "title": meta.get("title") or meta.get("url") or "Single Video",
        "creator": meta.get("creator") or "",
        "clip_format": meta.get("clip_format") or "40_60",
        "min_virality_score": int(meta.get("min_virality_score") or 75),
        "content_mode": meta.get("content_mode") or "auto",
        "clips_generated": max(int(meta.get("clips_generated") or 0), int(clip_count or 0)),
        "windows_done": int(meta.get("windows_done") or 0),
        "windows_total": int(meta.get("windows_total") or 0),
        "created_at": row.created_at.isoformat() if getattr(row, "created_at", None) else None,
    }


async def _update_job_state(
    db: AsyncSession,
    task_id: str,
    status: str,
    progress: int,
    progress_message: str,
    meta_updates: Optional[Dict[str, Any]] = None,
) -> None:
    res = await db.execute(text("SELECT source_metadata FROM tasks WHERE id = :id"), {"id": task_id})
    row = res.fetchone()
    meta: Dict[str, Any] = {}
    if row and row.source_metadata:
        meta = row.source_metadata if isinstance(row.source_metadata, dict) else json.loads(row.source_metadata)
    if meta_updates:
        meta.update(meta_updates)
    await db.execute(
        text("""
            UPDATE tasks
            SET status = :status,
                progress = :progress,
                progress_message = :msg,
                source_metadata = :meta
            WHERE id = :id
        """),
        {
            "id": task_id,
            "status": status,
            "progress": progress,
            "msg": progress_message[:300],
            "meta": json.dumps(meta),
        },
    )
    await db.commit()


def _probe_video_metadata(url: str, platform: str) -> Dict[str, str]:
    """Fetch video title and uploader via yt-dlp --dump-single-json."""
    cmd = [_ytdlp_path(), "--dump-single-json", "--no-playlist", "--no-warnings"]
    node_rt = _node_runtime_arg()
    if node_rt:
        cmd.extend(["--js-runtimes", node_rt])
    if platform == "youtube":
        cookies = get_youtube_cookies_file()
        if cookies:
            cmd.extend(["--cookies", cookies])
    cmd.append(url)
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout.strip().splitlines()[-1])
            return {
                "title": str(data.get("title") or "").strip(),
                "uploader": str(data.get("uploader") or data.get("channel") or "").strip(),
            }
    except Exception as exc:
        logger.debug("Single-video metadata probe notice: %s", exc)
    return {"title": "", "uploader": ""}


def _download_video_mp4(url: str, platform: str, out_mp4: Path) -> None:
    """Download video <= 1080p as MP4 using yt-dlp."""
    ffmpeg_dir = str(Path(_ffmpeg_path()).parent) if "/" in _ffmpeg_path() else None
    cmd = [
        _ytdlp_path(),
        "--no-playlist",
        "--merge-output-format", "mp4",
        "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/bv*[height<=1080]+ba/b",
        "-o", str(out_mp4),
    ]
    node_rt = _node_runtime_arg()
    if node_rt:
        cmd.extend(["--js-runtimes", node_rt])
    if ffmpeg_dir:
        cmd.extend(["--ffmpeg-location", ffmpeg_dir])
    if platform == "youtube":
        cookies = get_youtube_cookies_file()
        if cookies:
            cmd.extend(["--cookies", cookies])
    cmd.append(url)
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if res.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10000:
        err_tail = (res.stderr or res.stdout or "yt-dlp failed").strip()[-220:]
        raise RuntimeError(f"Download failed: {err_tail}")


def _segment_video_chunks(source_mp4: Path, chunks_dir: Path) -> List[Path]:
    """Split source MP4 into 60s chunks (stream copy with re-encode fallback)."""
    chunks_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(chunks_dir / "chunk_%04d.mp4")
    copy_cmd = [
        _ffmpeg_path(), "-y", "-i", str(source_mp4),
        "-f", "segment", "-segment_time", "60", "-reset_timestamps", "1",
        "-c", "copy", pattern,
    ]
    res = subprocess.run(copy_cmd, capture_output=True, text=True, timeout=600)
    chunks = sorted(chunks_dir.glob("chunk_*.mp4"))
    if res.returncode != 0 or not chunks or not all(_is_valid_mp4(c) for c in chunks):
        for old in chunks:
            old.unlink(missing_ok=True)
        enc_cmd = [
            _ffmpeg_path(), "-y", "-i", str(source_mp4),
            "-f", "segment", "-segment_time", "60", "-reset_timestamps", "1",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", pattern,
        ]
        res2 = subprocess.run(enc_cmd, capture_output=True, text=True, timeout=1200)
        chunks = sorted(chunks_dir.glob("chunk_*.mp4"))
        if res2.returncode != 0 or not chunks:
            raise RuntimeError("Failed to segment video into 60s chunks")
    return chunks


async def _run_single_video_job(
    task_id: str,
    url: str,
    platform: str,
    creator_name: str,
    clip_format: str,
    min_virality_score: int,
    content_mode: str,
) -> None:
    job_dir = SINGLE_VIDEO_DIR / task_id
    job_dir.mkdir(parents=True, exist_ok=True)
    source_mp4 = job_dir / "source.mp4"
    chunks_dir = job_dir / "chunks"

    try:
        async with AsyncSessionLocal() as db:
            await _update_job_state(db, task_id, "downloading", 10, "Probing & downloading video...")
            probe_info = await asyncio.to_thread(_probe_video_metadata, url, platform)
            resolved_title = probe_info.get("title") or url
            resolved_creator = creator_name.strip() or probe_info.get("uploader") or "Single Video"
            await _update_job_state(
                db, task_id, "downloading", 15,
                f"Downloading: {resolved_title[:60]}...",
                {"title": resolved_title, "creator": resolved_creator},
            )

            await asyncio.to_thread(_download_video_mp4, url, platform, source_mp4)
            await _update_job_state(db, task_id, "segmenting", 30, "Splitting video into 60s chunks...")

            chunks = await asyncio.to_thread(_segment_video_chunks, source_mp4, chunks_dir)
            windows = build_vod_windows(chunks, window_size=8, step=7)
            await _update_job_state(
                db, task_id, "analyzing", 35,
                f"Analyzing {len(windows)} window(s) ({len(chunks)} min total)...",
                {"windows_total": len(windows), "windows_done": 0},
            )

            total_clips = 0
            failed_windows = 0
            for idx, win_chunks in enumerate(windows, start=1):
                win_dir = job_dir / f"win_{idx:03d}"
                win_dir.mkdir(parents=True, exist_ok=True)
                for c_idx, src_chunk in enumerate(win_chunks):
                    link_path = win_dir / f"chunk_{c_idx:04d}.mp4"
                    try:
                        os.symlink(src_chunk.resolve(), link_path)
                    except OSError:
                        shutil.copy2(src_chunk, link_path)

                session = ActiveLiveSession(
                    streamer_id=f"vod_{task_id[:12]}",
                    streamer_name=resolved_creator,
                    platform=platform,
                    stream_url=url,
                    task_id=task_id,
                    buffer_dir=win_dir,
                    clip_format=clip_format,
                    content_mode=content_mode,
                    is_vod=True,
                )
                try:
                    clips = await evaluate_buffer_for_moments(db, session, min_virality=min_virality_score)
                    await db.commit()
                    total_clips += len(clips)
                except Exception as win_err:
                    failed_windows += 1
                    try:
                        await db.rollback()
                    except Exception:
                        pass
                    logger.warning(
                        "Single-video job %s window %d/%d failed: %s",
                        task_id, idx, len(windows), win_err, exc_info=True,
                    )

                pct = 35 + int((idx / max(1, len(windows))) * 60)
                await _update_job_state(
                    db, task_id, "analyzing", pct,
                    f"Analyzed window {idx}/{len(windows)} — {total_clips} clip(s) generated",
                    {"windows_done": idx, "clips_generated": total_clips},
                )

            if failed_windows == len(windows) and total_clips == 0:
                await _update_job_state(
                    db, task_id, "failed", 0,
                    f"All {len(windows)} window(s) failed during analysis",
                    {"windows_done": len(windows), "clips_generated": 0},
                )
            else:
                done_msg = f"Done — {total_clips} clip(s) generated"
                if failed_windows > 0:
                    done_msg += f" ({failed_windows} window(s) skipped)"
                await _update_job_state(
                    db, task_id, "completed", 100,
                    done_msg,
                    {"windows_done": len(windows), "clips_generated": total_clips},
                )
    except asyncio.CancelledError:
        try:
            async with AsyncSessionLocal() as db:
                await _update_job_state(db, task_id, "cancelled", 0, "Cancelled by user")
        except Exception:
            pass
        raise
    except Exception as exc:
        logger.warning("Single-video job %s failed: %s", task_id, exc, exc_info=True)
        try:
            async with AsyncSessionLocal() as db:
                await _update_job_state(db, task_id, "failed", 0, str(exc)[:240])
        except Exception:
            pass
    finally:
        _running_video_jobs.pop(task_id, None)
        shutil.rmtree(job_dir, ignore_errors=True)


async def create_single_video_job(
    db: AsyncSession,
    user_id: str,
    url: str,
    creator_name: str = "",
    clip_format: str = "40_60",
    min_virality_score: int = 75,
    content_mode: str = "auto",
) -> Dict[str, Any]:
    """Validate URL, persist a single_video task, and launch background processing."""
    clean_url = validate_video_url(url)
    platform = detect_video_platform(clean_url)
    task_id = str(uuid.uuid4())
    meta = {
        "single_video": True,
        "url": clean_url,
        "platform": platform,
        "title": clean_url,
        "creator": creator_name.strip(),
        "clip_format": clip_format,
        "min_virality_score": int(min_virality_score),
        "content_mode": content_mode,
        "clips_generated": 0,
        "windows_done": 0,
        "windows_total": 0,
    }
    await db.execute(
        text("""
            INSERT INTO tasks (
                id, user_id, status, progress, progress_message,
                source_metadata, workflow, processing_mode
            ) VALUES (
                :id, :user_id, 'queued', 5, 'Queued single video...',
                :meta, 'single_video', 'fast'
            )
        """),
        {"id": task_id, "user_id": user_id, "meta": json.dumps(meta)},
    )
    await db.commit()

    task = asyncio.create_task(
        _run_single_video_job(
            task_id=task_id,
            url=clean_url,
            platform=platform,
            creator_name=creator_name.strip(),
            clip_format=clip_format,
            min_virality_score=int(min_virality_score),
            content_mode=content_mode,
        )
    )
    _running_video_jobs[task_id] = task

    res = await db.execute(
        text("SELECT id, status, progress, progress_message, source_metadata, created_at FROM tasks WHERE id = :id"),
        {"id": task_id},
    )
    return _format_job_row(res.fetchone(), 0)


async def list_single_video_jobs(db: AsyncSession, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    """List non-dismissed single-video jobs for a user with actual clip counts."""
    res = await db.execute(
        text("""
            SELECT t.id, t.status, t.progress, t.progress_message, t.source_metadata, t.created_at,
                   COUNT(c.id) AS clip_count
            FROM tasks t
            LEFT JOIN generated_clips c ON c.task_id = t.id
            WHERE t.user_id = :uid
              AND t.workflow = 'single_video'
              AND COALESCE((t.source_metadata::jsonb)->>'dismissed', 'false') != 'true'
            GROUP BY t.id
            ORDER BY t.created_at DESC NULLS LAST
            LIMIT :lim
        """),
        {"uid": user_id, "lim": limit},
    )
    return [_format_job_row(row, int(row.clip_count or 0)) for row in res.fetchall()]


async def cancel_or_delete_single_video_job(db: AsyncSession, user_id: str, job_id: str) -> bool:
    """Cancel an active single-video job and dismiss/delete it without losing generated clips."""
    res = await db.execute(
        text("""
            SELECT t.id, t.source_metadata, COUNT(c.id) AS clip_count
            FROM tasks t
            LEFT JOIN generated_clips c ON c.task_id = t.id
            WHERE t.id = :id AND t.user_id = :uid AND t.workflow = 'single_video'
            GROUP BY t.id
        """),
        {"id": job_id, "uid": user_id},
    )
    row = res.fetchone()
    if not row:
        return False

    running = _running_video_jobs.pop(job_id, None)
    if running and not running.done():
        running.cancel()
    shutil.rmtree(SINGLE_VIDEO_DIR / job_id, ignore_errors=True)

    if int(row.clip_count or 0) == 0:
        await db.execute(text("DELETE FROM tasks WHERE id = :id AND user_id = :uid"), {"id": job_id, "uid": user_id})
    else:
        meta = row.source_metadata if isinstance(row.source_metadata, dict) else (json.loads(row.source_metadata) if row.source_metadata else {})
        meta["dismissed"] = True
        await db.execute(
            text("UPDATE tasks SET source_metadata = :meta WHERE id = :id AND user_id = :uid"),
            {"id": job_id, "uid": user_id, "meta": json.dumps(meta)},
        )
    await db.commit()
    return True
