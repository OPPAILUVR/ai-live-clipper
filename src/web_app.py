"""Standalone FastAPI web server & API for Live Clipper."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ._provenance import AUTHOR_GITHUB, LICENSE_SPDX, PRODUCT_NAME, verify_provenance
from .database import get_db
from .services.live_clipper.single_video_clipper import (
    cancel_or_delete_single_video_job,
    create_single_video_job,
    list_single_video_jobs,
)
from .services.live_stream_service import LiveStreamService
from .web_auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_DAYS,
    authenticate_user,
    create_session,
    create_user,
    delete_session,
    get_current_user,
    require_current_user,
)

UI_PATH = Path(__file__).resolve().parent / "web_ui" / "index.html"

verify_provenance()
app = FastAPI(title=f"{PRODUCT_NAME} by {AUTHOR_GITHUB}", version="1.0.0")


@app.middleware("http")
async def _provenance_header_middleware(request: Request, call_next):
    verify_provenance()
    response = await call_next(request)
    response.headers["X-Powered-By"] = f"{PRODUCT_NAME} by {AUTHOR_GITHUB} ({LICENSE_SPDX})"
    return response


class RegisterBody(BaseModel):
    email: str
    password: str
    name: str = ""


class LoginBody(BaseModel):
    email: str
    password: str


class AddStreamerBody(BaseModel):
    name: str
    platform: str
    identifier: str
    buffer_minutes: int = 20
    min_virality_score: int = 75
    clip_format: str = "40_60"


class ToggleBody(BaseModel):
    is_active: bool


class FormatBody(BaseModel):
    clip_format: str


class MarkUploadedBody(BaseModel):
    uploaded: bool = True


class ClipSingleVideoBody(BaseModel):
    url: str
    creator_name: str = ""
    clip_format: str = "40_60"
    min_virality_score: int = 75
    content_mode: str = "auto"


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_DAYS * 86400,
        path="/",
    )


@app.get("/", response_class=HTMLResponse)
async def serve_ui() -> HTMLResponse:
    if not UI_PATH.exists():
        raise HTTPException(status_code=500, detail="UI bundle missing")
    return HTMLResponse(UI_PATH.read_text(encoding="utf-8"))


@app.get("/api/auth/me")
async def auth_me(request: Request, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    user = await get_current_user(request, db)
    return {"user": user}


@app.post("/api/auth/register")
async def auth_register(
    body: RegisterBody,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await create_user(db, body.email, body.name, body.password)
    token = await create_session(db, user["id"])
    _set_session_cookie(response, token)
    return {"user": user}


@app.post("/api/auth/login")
async def auth_login(
    body: LoginBody,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await authenticate_user(db, body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = await create_session(db, user["id"])
    _set_session_cookie(response, token)
    return {"user": user}


@app.post("/api/auth/logout")
async def auth_logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        await delete_session(db, token)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/streamers")
async def list_streamers_route(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    streamers = await LiveStreamService.list_streamers(db, user["id"])
    return {"streamers": streamers}


@app.post("/api/streamers")
async def add_streamer_route(
    body: AddStreamerBody,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    if body.platform not in {"youtube", "twitch", "kick"}:
        raise HTTPException(status_code=400, detail="Platform must be youtube, twitch, or kick")
    if body.clip_format not in {"40_60", "crop"}:
        raise HTTPException(status_code=400, detail="Format must be 40_60 or crop")
    streamer = await LiveStreamService.add_streamer(
        db=db,
        user_id=user["id"],
        name=body.name.strip(),
        platform=body.platform,
        identifier=body.identifier.strip(),
        buffer_minutes=body.buffer_minutes,
        min_virality_score=body.min_virality_score,
        clip_format=body.clip_format,
    )
    return {"streamer": streamer}


@app.patch("/api/streamers/{streamer_id}/toggle")
async def toggle_streamer_route(
    streamer_id: str,
    body: ToggleBody,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    ok = await LiveStreamService.toggle_streamer(db, user["id"], streamer_id, body.is_active)
    if not ok:
        raise HTTPException(status_code=404, detail="Streamer not found")
    return {"ok": True}


@app.patch("/api/streamers/{streamer_id}/format")
async def format_streamer_route(
    streamer_id: str,
    body: FormatBody,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    if body.clip_format not in {"40_60", "crop"}:
        raise HTTPException(status_code=400, detail="Format must be 40_60 or crop")
    ok = await LiveStreamService.update_streamer_format(db, user["id"], streamer_id, body.clip_format)
    if not ok:
        raise HTTPException(status_code=404, detail="Streamer not found")
    return {"ok": True}


@app.delete("/api/streamers/{streamer_id}")
async def delete_streamer_route(
    streamer_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    ok = await LiveStreamService.delete_streamer(db, user["id"], streamer_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Streamer not found")
    return {"ok": True}


@app.post("/api/videos/clip")
async def clip_single_video_route(
    body: ClipSingleVideoBody,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    if body.clip_format not in {"40_60", "crop"}:
        raise HTTPException(status_code=400, detail="Format must be 40_60 or crop")
    if body.content_mode not in {"auto", "live", "podcast", "movie", "silent", "music"}:
        raise HTTPException(status_code=400, detail="Invalid content_mode")
    try:
        job = await create_single_video_job(
            db=db,
            user_id=user["id"],
            url=body.url,
            creator_name=body.creator_name,
            clip_format=body.clip_format,
            min_virality_score=body.min_virality_score,
            content_mode=body.content_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"job": job}


@app.get("/api/videos/jobs")
async def list_single_video_jobs_route(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    jobs = await list_single_video_jobs(db, user["id"])
    return {"jobs": jobs}


@app.delete("/api/videos/jobs/{job_id}")
async def delete_single_video_job_route(
    job_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)
    ok = await cancel_or_delete_single_video_job(db, user["id"], job_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Video job not found")
    return {"ok": True}


@app.post("/api/streamers/claim-existing")
async def claim_existing_streamers(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Optional helper: import existing local DB streamers that are not yet owned by an lc_users account."""
    user = await require_current_user(request, db)
    res_s = await db.execute(
        text("""
            UPDATE live_streamers
            SET user_id = :uid
            WHERE user_id NOT IN (SELECT id FROM lc_users)
        """),
        {"uid": user["id"]},
    )
    res_t = await db.execute(
        text("""
            UPDATE tasks
            SET user_id = :uid
            WHERE user_id NOT IN (SELECT id FROM lc_users)
        """),
        {"uid": user["id"]},
    )
    await db.commit()
    return {"claimed_streamers": res_s.rowcount or 0, "claimed_tasks": res_t.rowcount or 0}


@app.get("/api/library")
async def get_library(
    request: Request,
    scope: str = Query("mine", pattern="^(mine|all)$"),
    streamer: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)

    where_clauses = []
    params: Dict[str, Any] = {"lim": limit}

    if scope == "mine":
        where_clauses.append("t.user_id = :uid")
        params["uid"] = user["id"]

    if streamer and streamer != "all":
        where_clauses.append("LOWER(c.workflow_meta->>'streamer') = :streamer")
        params["streamer"] = streamer.lower()

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    res = await db.execute(
        text(f"""
            SELECT c.id, c.task_id, c.filename, c.file_path, c.duration,
                   c.hook_title, c.virality_score, c.hook_score, c.reasoning, c.text, c.workflow_meta, c.created_at
            FROM generated_clips c
            LEFT JOIN tasks t ON t.id = c.task_id
            {where_sql}
            ORDER BY c.created_at DESC NULLS LAST
            LIMIT :lim
        """),
        params,
    )
    rows = res.fetchall()

    clips = []
    for r in rows:
        meta = r.workflow_meta if isinstance(r.workflow_meta, dict) else (json.loads(r.workflow_meta) if r.workflow_meta else {})
        file_exists = bool(r.file_path and Path(r.file_path).exists())
        thumb_path = meta.get("thumbnail_path")
        has_thumb = bool(thumb_path and Path(thumb_path).exists())
        clips.append(
            {
                "id": r.id,
                "task_id": r.task_id,
                "title": r.hook_title or r.filename or "Untitled Clip",
                "streamer": meta.get("streamer") or "unknown",
                "platform": meta.get("platform") or "",
                "clip_format": meta.get("clip_format") or "40_60",
                "virality_score": r.virality_score or 0,
                "hook_score": r.hook_score or 0,
                "reasoning": r.reasoning or "",
                "text": r.text or "",
                "content_mode": meta.get("content_mode") or (meta.get("multimodal_breakdown") or {}).get("content_mode") or "",
                "topic_niche": meta.get("topic_niche") or (meta.get("multimodal_breakdown") or {}).get("topic_niche") or "",
                "multimodal_breakdown": meta.get("multimodal_breakdown") or {},
                "duration": round(float(r.duration or 0), 1),
                "uploaded": str(meta.get("uploaded", "")).lower() == "true",
                "youtube_url": meta.get("youtube_url"),
                "file_exists": file_exists,
                "file_path": str(Path(r.file_path).resolve()) if r.file_path else None,
                "video_url": f"/api/clips/{r.id}/video" if file_exists else None,
                "thumb_url": f"/api/clips/{r.id}/thumb" if has_thumb else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return {"clips": clips}


@app.get("/api/system/status")
async def get_system_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    user = await require_current_user(request, db)

    est = ZoneInfo("America/New_York")
    now_est = datetime.now(est)
    slots = [
        ("Slot 1 (Early Morning)", dtime(5, 30), dtime(7, 0)),
        ("Slot 2 (Midday Lunch)", dtime(13, 0), dtime(14, 30)),
        ("Slot 3 (Prime Night)", dtime(22, 0), dtime(23, 30)),
    ]
    active_slot = None
    next_slot_label = ""
    next_slot_mins = 0
    for name, s_t, e_t in slots:
        sdt = datetime.combine(now_est.date(), s_t, tzinfo=est)
        edt = datetime.combine(now_est.date(), e_t, tzinfo=est)
        if sdt <= now_est <= edt:
            active_slot = name
            next_slot_mins = max(0, int((edt - now_est).total_seconds() // 60))
            break
    if not active_slot:
        upcoming = []
        for name, s_t, _ in slots:
            sdt = datetime.combine(now_est.date(), s_t, tzinfo=est)
            if sdt > now_est:
                upcoming.append((sdt, name))
        if not upcoming:
            sdt = datetime.combine(now_est.date() + timedelta(days=1), slots[0][1], tzinfo=est)
            upcoming.append((sdt, slots[0][0]))
        next_dt, next_slot_label = upcoming[0]
        next_slot_mins = max(0, int((next_dt - now_est).total_seconds() // 60))

    # Scope clip stats & disk usage strictly to the logged-in user
    res = await db.execute(
        text("""
            SELECT COUNT(c.id),
                   COUNT(c.id) FILTER (WHERE c.workflow_meta->>'uploaded' = 'true')
            FROM generated_clips c
            JOIN tasks t ON t.id = c.task_id
            WHERE t.user_id = :uid
        """),
        {"uid": user["id"]},
    )
    row = res.fetchone()
    total_clips = int(row[0] or 0)
    uploaded_clips = int(row[1] or 0)

    root_dir = Path(__file__).resolve().parent.parent
    media_bytes = 0

    clip_paths_res = await db.execute(
        text("""
            SELECT c.file_path, c.workflow_meta->>'thumbnail_path' AS thumb_path
            FROM generated_clips c
            JOIN tasks t ON t.id = c.task_id
            WHERE t.user_id = :uid
        """),
        {"uid": user["id"]},
    )
    for cp in clip_paths_res.fetchall():
        for raw_p in (cp[0], cp[1]):
            if raw_p:
                p = Path(raw_p)
                if p.exists() and p.is_file():
                    try:
                        media_bytes += p.stat().st_size
                    except Exception:
                        pass

    streamer_ids_res = await db.execute(
        text("SELECT id FROM live_streamers WHERE user_id = :uid"),
        {"uid": user["id"]},
    )
    for sr in streamer_ids_res.fetchall():
        bdir = root_dir / "uploads" / "live_buffers" / str(sr[0])
        if bdir.exists():
            for f in bdir.rglob("*"):
                if f.is_file():
                    try:
                        media_bytes += f.stat().st_size
                    except Exception:
                        pass

    # Detect only workers running inside THIS live-clipper project directory
    workers = {"live_stream_worker": False, "youtube_upload_worker": False, "web_app": True}
    try:
        ps = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True)
        root_resolved = str(root_dir.resolve())
        for line in ps.stdout.splitlines():
            if "live_stream_worker" not in line and "youtube_upload_worker" not in line:
                continue
            parts = line.strip().split(None, 1)
            if len(parts) < 2:
                continue
            pid, cmdline = parts[0], parts[1]
            in_this_repo = root_resolved in cmdline
            if not in_this_repo:
                cwd_chk = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fn", "-p", pid], capture_output=True, text=True)
                in_this_repo = f"n{root_resolved}" in cwd_chk.stdout
            if in_this_repo:
                if "live_stream_worker" in cmdline:
                    workers["live_stream_worker"] = True
                if "youtube_upload_worker" in cmdline:
                    workers["youtube_upload_worker"] = True
    except Exception:
        pass

    return {
        "total_clips": total_clips,
        "uploaded_clips": uploaded_clips,
        "storage_gb": round(media_bytes / (1024 ** 3), 2),
        "storage_limit_gb": 10.0,
        "est_time": now_est.strftime("%I:%M %p EST"),
        "active_slot": active_slot,
        "next_slot": next_slot_label,
        "slot_minutes": next_slot_mins,
        "schedule_label": "2-1-1",
        "daily_target": 4,
        "product": PRODUCT_NAME,
        "author": AUTHOR_GITHUB,
        "license": LICENSE_SPDX,
        "workers": workers,
    }


@app.get("/api/clips/{clip_id}/video")
async def stream_clip_video(
    clip_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    user = await require_current_user(request, db)
    res = await db.execute(
        text("SELECT file_path, filename FROM generated_clips WHERE id = :id"),
        {"id": clip_id},
    )
    row = res.fetchone()
    if not row or not row.file_path:
        raise HTTPException(status_code=404, detail="Clip not found")
    path = Path(row.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Clip file missing on disk")
    return FileResponse(path, media_type="video/mp4", filename=row.filename or path.name)


@app.get("/api/clips/{clip_id}/thumb")
async def get_clip_thumb(
    clip_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    user = await require_current_user(request, db)
    res = await db.execute(
        text("SELECT workflow_meta FROM generated_clips WHERE id = :id"),
        {"id": clip_id},
    )
    row = res.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Clip not found")
    meta = row.workflow_meta if isinstance(row.workflow_meta, dict) else (json.loads(row.workflow_meta) if row.workflow_meta else {})
    thumb_path = meta.get("thumbnail_path")
    if not thumb_path or not Path(thumb_path).exists():
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(Path(thumb_path), media_type="image/jpeg")


@app.patch("/api/clips/{clip_id}/uploaded")
async def mark_clip_uploaded_route(
    clip_id: str,
    body: MarkUploadedBody,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    await require_current_user(request, db)
    res = await db.execute(
        text("SELECT id FROM generated_clips WHERE id = :id"),
        {"id": clip_id},
    )
    if not res.fetchone():
        raise HTTPException(status_code=404, detail="Clip not found")
    meta_patch: Dict[str, Any] = {
        "uploaded": bool(body.uploaded),
        "manual_uploaded": bool(body.uploaded),
    }
    if body.uploaded:
        meta_patch["published_at"] = datetime.now(timezone.utc).isoformat()
    await db.execute(
        text("""
            UPDATE generated_clips
            SET workflow_meta = COALESCE(workflow_meta, '{}'::jsonb) || CAST(:meta AS jsonb)
            WHERE id = :id
        """),
        {"id": clip_id, "meta": json.dumps(meta_patch)},
    )
    await db.commit()
    return {"ok": True, "clip_id": clip_id, "uploaded": bool(body.uploaded)}
