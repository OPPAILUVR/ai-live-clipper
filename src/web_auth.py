"""Local PostgreSQL authentication and session management for standalone Live Clipper."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

SESSION_COOKIE_NAME = "lc_session"
SESSION_TTL_DAYS = 30


async def ensure_auth_tables(db: AsyncSession) -> None:
    """Create local user and session tables if they do not exist."""
    await db.execute(
        text("""
            CREATE TABLE IF NOT EXISTS lc_users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)
    )
    await db.execute(
        text("""
            CREATE TABLE IF NOT EXISTS lc_sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES lc_users(id) ON DELETE CASCADE,
                expires_at TIMESTAMPTZ NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)
    )
    await db.commit()


def hash_password(password: str) -> str:
    """Hash password using stdlib scrypt with random 16-byte salt."""
    salt = os.urandom(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"{salt.hex()}:{derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification against stored scrypt hash."""
    try:
        salt_hex, hash_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


async def create_user(db: AsyncSession, email: str, name: str, password: str) -> Dict[str, Any]:
    await ensure_auth_tables(db)
    clean_email = email.strip().lower()
    clean_name = name.strip() or clean_email.split("@")[0]

    if len(password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")

    existing = await db.execute(
        text("SELECT id FROM lc_users WHERE email = :email"),
        {"email": clean_email},
    )
    if existing.fetchone():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user_id = str(uuid.uuid4())
    pw_hash = hash_password(password)

    # If an existing `users` table exists in the same DB, satisfy live_streamers_user_id_fkey
    users_exists = await db.execute(
        text("SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'users'")
    )
    if users_exists.fetchone():
        existing_supo = await db.execute(
            text("SELECT id FROM users WHERE LOWER(email) = :email"),
            {"email": clean_email},
        )
        supo_row = existing_supo.fetchone()
        if supo_row:
            user_id = supo_row.id
        else:
            await db.execute(
                text("INSERT INTO users (id, name, email) VALUES (:id, :name, :email) ON CONFLICT (id) DO NOTHING"),
                {"id": user_id, "name": clean_name, "email": clean_email},
            )

    await db.execute(
        text("""
            INSERT INTO lc_users (id, email, name, password_hash)
            VALUES (:id, :email, :name, :password_hash)
        """),
        {"id": user_id, "email": clean_email, "name": clean_name, "password_hash": pw_hash},
    )
    await db.commit()
    return {"id": user_id, "email": clean_email, "name": clean_name}


async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[Dict[str, Any]]:
    await ensure_auth_tables(db)
    clean_email = email.strip().lower()
    res = await db.execute(
        text("SELECT id, email, name, password_hash FROM lc_users WHERE email = :email"),
        {"email": clean_email},
    )
    row = res.fetchone()
    if not row or not verify_password(password, row.password_hash):
        return None
    return {"id": row.id, "email": row.email, "name": row.name}


async def create_session(db: AsyncSession, user_id: str) -> str:
    await ensure_auth_tables(db)
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)
    await db.execute(
        text("""
            INSERT INTO lc_sessions (token, user_id, expires_at)
            VALUES (:token, :user_id, :expires_at)
        """),
        {"token": token, "user_id": user_id, "expires_at": expires_at},
    )
    await db.commit()
    return token


async def delete_session(db: AsyncSession, token: str) -> None:
    if not token:
        return
    await ensure_auth_tables(db)
    await db.execute(text("DELETE FROM lc_sessions WHERE token = :token"), {"token": token})
    await db.commit()


async def get_current_user(request: Request, db: AsyncSession) -> Optional[Dict[str, Any]]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    await ensure_auth_tables(db)
    res = await db.execute(
        text("""
            SELECT u.id, u.email, u.name, s.expires_at
            FROM lc_sessions s
            JOIN lc_users u ON u.id = s.user_id
            WHERE s.token = :token
        """),
        {"token": token},
    )
    row = res.fetchone()
    if not row:
        return None
    if row.expires_at <= datetime.now(timezone.utc):
        await delete_session(db, token)
        return None
    return {"id": row.id, "email": row.email, "name": row.name}


async def require_current_user(request: Request, db: AsyncSession) -> Dict[str, Any]:
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user
