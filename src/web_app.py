"""Standalone FastAPI web server & API for Live Clipper."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .database import get_db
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

app = FastAPI(title="Live Clipper", version="1.0.0")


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
                   c.hook_title, c.virality_score, c.reasoning, c.workflow_meta, c.created_at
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
                "virality_score": r.virality_score or 0,
                "duration": round(float(r.duration or 0), 1),
                "uploaded": str(meta.get("uploaded", "")).lower() == "true",
                "youtube_url": meta.get("youtube_url"),
                "file_exists": file_exists,
                "video_url": f"/api/clips/{r.id}/video" if file_exists else None,
                "thumb_url": f"/api/clips/{r.id}/thumb" if has_thumb else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return {"clips": clips}


@app.get("/api/clips/{clip_id}/video")
async def stream_clip_video(
    clip_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    await require_current_user(request, db)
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
    await require_current_user(request, db)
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
