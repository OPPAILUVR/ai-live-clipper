#!/usr/bin/env python3
"""Standalone CLI for Live Clipper (monitoring, clipping, and YouTube auto-uploading)."""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from typing import Optional

from sqlalchemy import text

from src._provenance import verify_provenance
from src.database import AsyncSessionLocal
from src.services.live_stream_service import LiveStreamService
from src.web_auth import ensure_auth_tables

verify_provenance()


async def _get_default_user_id() -> str:
    async with AsyncSessionLocal() as db:
        res = await db.execute(text("SELECT user_id FROM live_streamers LIMIT 1"))
        row = res.fetchone()
        return row[0] if row else "standalone-user"


async def cmd_init_db() -> None:
    """Create required PostgreSQL tables if running against a fresh database."""
    ddl = """
    CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

    CREATE TABLE IF NOT EXISTS tasks (
        id VARCHAR(36) PRIMARY KEY DEFAULT (uuid_generate_v4())::text,
        user_id VARCHAR(36) NOT NULL,
        source_id VARCHAR(36),
        generated_clips_ids TEXT[],
        status VARCHAR(50) NOT NULL DEFAULT 'processing',
        progress INTEGER DEFAULT 0,
        progress_message TEXT,
        source_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
        source_duration_seconds INTEGER,
        font_family VARCHAR(100) DEFAULT 'TikTokSans-Regular',
        font_size INTEGER DEFAULT 24,
        font_color VARCHAR(20) DEFAULT '#FFFFFF',
        caption_template VARCHAR(50) DEFAULT 'default',
        include_broll BOOLEAN DEFAULT FALSE,
        processing_mode VARCHAR(50) NOT NULL DEFAULT 'fast',
        started_at TIMESTAMPTZ,
        completed_at TIMESTAMPTZ,
        cache_hit BOOLEAN NOT NULL DEFAULT FALSE,
        error_code VARCHAR(100),
        stage_timings_json TEXT,
        completion_notification_sent_at TIMESTAMPTZ,
        share_token VARCHAR(100),
        share_enabled BOOLEAN NOT NULL DEFAULT FALSE,
        workflow VARCHAR(50) NOT NULL DEFAULT 'highlights',
        workflow_options JSONB NOT NULL DEFAULT '{}'::jsonb,
        workflow_plan JSONB,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS live_streamers (
        id VARCHAR(36) PRIMARY KEY DEFAULT (uuid_generate_v4())::text,
        user_id VARCHAR(36) NOT NULL,
        name VARCHAR(255) NOT NULL,
        platform VARCHAR(32) NOT NULL,
        channel_url VARCHAR(500) NOT NULL,
        channel_handle VARCHAR(100),
        is_live BOOLEAN NOT NULL DEFAULT FALSE,
        current_stream_title VARCHAR(500),
        current_stream_url TEXT,
        current_stream_id VARCHAR(255),
        last_checked_at TIMESTAMPTZ,
        last_live_at TIMESTAMPTZ,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        buffer_minutes INTEGER NOT NULL DEFAULT 20,
        min_virality_score INTEGER NOT NULL DEFAULT 75,
        current_task_id VARCHAR(36) REFERENCES tasks(id) ON DELETE SET NULL,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        clip_format VARCHAR(32) NOT NULL DEFAULT '40_60'
    );

    CREATE TABLE IF NOT EXISTS generated_clips (
        id VARCHAR(36) PRIMARY KEY DEFAULT (uuid_generate_v4())::text,
        task_id VARCHAR(36) NOT NULL,
        filename VARCHAR(255) NOT NULL DEFAULT '',
        file_path VARCHAR(500) NOT NULL DEFAULT '',
        start_time VARCHAR(50) NOT NULL DEFAULT '0',
        end_time VARCHAR(50) NOT NULL DEFAULT '0',
        duration DOUBLE PRECISION NOT NULL DEFAULT 0.0,
        text TEXT,
        relevance_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
        reasoning TEXT,
        clip_order INTEGER NOT NULL DEFAULT 0,
        virality_score INTEGER DEFAULT 0,
        hook_score INTEGER DEFAULT 0,
        engagement_score INTEGER DEFAULT 0,
        value_score INTEGER DEFAULT 0,
        shareability_score INTEGER DEFAULT 0,
        hook_type VARCHAR(100),
        hook_title VARCHAR(500),
        workflow_role VARCHAR(100),
        part_number INTEGER,
        workflow_meta JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS live_stream_events (
        id VARCHAR(36) PRIMARY KEY DEFAULT (uuid_generate_v4())::text,
        streamer_id VARCHAR(36) NOT NULL REFERENCES live_streamers(id) ON DELETE CASCADE,
        task_id VARCHAR(36) REFERENCES tasks(id) ON DELETE SET NULL,
        clip_id VARCHAR(36) REFERENCES generated_clips(id) ON DELETE SET NULL,
        event_type VARCHAR(50) NOT NULL,
        title VARCHAR(500),
        virality_score INTEGER,
        details JSONB DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
    );

    CREATE INDEX IF NOT EXISTS idx_live_streamers_user ON live_streamers(user_id);
    CREATE INDEX IF NOT EXISTS idx_live_streamers_active ON live_streamers(is_active);
    CREATE INDEX IF NOT EXISTS idx_live_stream_events_streamer ON live_stream_events(streamer_id);
    """
    async with AsyncSessionLocal() as db:
        for stmt in [s.strip() for s in ddl.split(";") if s.strip()]:
            await db.execute(text(stmt))
        await db.commit()
        await ensure_auth_tables(db)
    print("Database schema initialized successfully.")


async def cmd_list(user_id: Optional[str]) -> None:
    uid = user_id or await _get_default_user_id()
    async with AsyncSessionLocal() as db:
        streamers = await LiveStreamService.list_streamers(db, uid)
    if not streamers:
        print("No streamers found.")
        return
    for s in streamers:
        live_badge = "LIVE" if s["is_live"] else "OFFLINE"
        active_badge = "ON" if s["is_active"] else "PAUSED"
        print(
            f"[{live_badge:7}] [{active_badge:6}] {s['name']} ({s['platform']}) "
            f"| id={s['id']} | format={s['clip_format']} | min_score={s['min_virality_score']} "
            f"| clips={s['clip_count']} | {s['channel_url']}"
        )


async def cmd_add(args: argparse.Namespace) -> None:
    uid = args.user_id or await _get_default_user_id()
    async with AsyncSessionLocal() as db:
        result = await LiveStreamService.add_streamer(
            db=db,
            user_id=uid,
            name=args.name,
            platform=args.platform,
            identifier=args.identifier,
            buffer_minutes=args.buffer_minutes,
            min_virality_score=args.min_score,
            clip_format=args.format,
        )
    print(json.dumps(result, indent=2))


async def cmd_toggle(args: argparse.Namespace) -> None:
    uid = args.user_id or await _get_default_user_id()
    async with AsyncSessionLocal() as db:
        ok = await LiveStreamService.toggle_streamer(db, uid, args.streamer_id, args.active)
    print("Updated." if ok else "Streamer not found.")


async def cmd_delete(args: argparse.Namespace) -> None:
    uid = args.user_id or await _get_default_user_id()
    async with AsyncSessionLocal() as db:
        ok = await LiveStreamService.delete_streamer(db, uid, args.streamer_id)
    print("Deleted." if ok else "Streamer not found.")


async def cmd_clips(args: argparse.Namespace) -> None:
    async with AsyncSessionLocal() as db:
        if args.streamer_id:
            clips = await LiveStreamService.get_streamer_clips(db, args.streamer_id)
            for c in clips[: args.limit]:
                print(
                    f"Score: {c.get('virality_score')} | {c.get('title')} "
                    f"| {c.get('duration')}s | {c.get('file_path')}"
                )
        else:
            res = await db.execute(
                text(
                    "SELECT id, hook_title, virality_score, duration, file_path, workflow_meta "
                    "FROM generated_clips ORDER BY created_at DESC LIMIT :lim"
                ),
                {"lim": args.limit},
            )
            for r in res.fetchall():
                meta = r.workflow_meta or {}
                uploaded = meta.get("uploaded", "no")
                streamer = meta.get("streamer", "unknown")
                print(
                    f"Score: {r.virality_score} | {streamer} | {r.hook_title} "
                    f"| uploaded={uploaded} | {r.file_path}"
                )


def cmd_probe(args: argparse.Namespace) -> None:
    channel_url, handle = LiveStreamService.normalize_streamer_url(args.platform, args.identifier)
    res = LiveStreamService.probe_live_status(args.platform, channel_url)
    print(json.dumps({"channel_url": channel_url, "handle": handle, **res}, indent=2, default=str))


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone Live Clipper CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Create database tables for a fresh DB")

    p_list = sub.add_parser("list", help="List tracked streamers")
    p_list.add_argument("--user-id", default=None)

    p_add = sub.add_parser("add", help="Add a streamer to monitor")
    p_add.add_argument("name")
    p_add.add_argument("platform", choices=["youtube", "twitch", "kick"])
    p_add.add_argument("identifier", help="Channel handle, username, or URL")
    p_add.add_argument("--buffer-minutes", type=int, default=20)
    p_add.add_argument("--min-score", type=int, default=75)
    p_add.add_argument("--format", choices=["40_60", "crop"], default="40_60")
    p_add.add_argument("--user-id", default=None)

    p_tog = sub.add_parser("toggle", help="Enable or pause a streamer")
    p_tog.add_argument("streamer_id")
    p_tog.add_argument("--active", action=argparse.BooleanOptionalAction, required=True)
    p_tog.add_argument("--user-id", default=None)

    p_del = sub.add_parser("delete", help="Delete a streamer and its local files")
    p_del.add_argument("streamer_id")
    p_del.add_argument("--user-id", default=None)

    p_clips = sub.add_parser("clips", help="List recent generated clips")
    p_clips.add_argument("--streamer-id", default=None)
    p_clips.add_argument("--limit", type=int, default=20)

    p_probe = sub.add_parser("probe", help="Check if a streamer is currently live")
    p_probe.add_argument("platform", choices=["youtube", "twitch", "kick"])
    p_probe.add_argument("identifier")

    sub.add_parser("run-live", help="Run Worker 1: live stream monitor & clipper worker")
    sub.add_parser("run-uploader", help="Run Worker 2: YouTube 2-2-2 auto-upload worker")

    p_web = sub.add_parser("run-web", help="Run Worker 3: Live Clipper Login & Web UI")
    p_web.add_argument("--host", default="0.0.0.0")
    p_web.add_argument("--port", type=int, default=8090)

    sub.add_parser("start-all", help="Start all 3 Live Clipper workers in the background")
    sub.add_parser("stop-all", help="Stop all 3 Live Clipper workers")
    sub.add_parser("status", help="Show running status of all 3 Live Clipper workers")

    args = parser.parse_args()

    if args.command == "init-db":
        asyncio.run(cmd_init_db())
    elif args.command == "list":
        asyncio.run(cmd_list(args.user_id))
    elif args.command == "add":
        asyncio.run(cmd_add(args))
    elif args.command == "toggle":
        asyncio.run(cmd_toggle(args))
    elif args.command == "delete":
        asyncio.run(cmd_delete(args))
    elif args.command == "clips":
        asyncio.run(cmd_clips(args))
    elif args.command == "probe":
        cmd_probe(args)
    elif args.command == "run-live":
        sys.exit(subprocess.call([sys.executable, "-m", "src.workers.live_stream_worker"]))
    elif args.command == "run-uploader":
        sys.exit(subprocess.call([sys.executable, "-m", "src.workers.youtube_upload_worker"]))
    elif args.command == "run-web":
        sys.exit(
            subprocess.call(
                [sys.executable, "-m", "uvicorn", "src.web_app:app", "--host", args.host, "--port", str(args.port)]
            )
        )
    elif args.command == "start-all":
        sys.exit(subprocess.call(["bash", "start.sh"]))
    elif args.command == "stop-all":
        sys.exit(subprocess.call(["bash", "stop.sh"]))
    elif args.command == "status":
        sys.exit(subprocess.call(["bash", "status.sh"]))


if __name__ == "__main__":
    main()
