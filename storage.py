"""
storage.py — SQLite database logic for QuickClip.

All database access goes through this module. No other module may import
monitor or cli; this module must not import either.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from typing import Optional

_conn: Optional[sqlite3.Connection] = None
_lock = threading.Lock()


def _get_conn() -> sqlite3.Connection:
    if _conn is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _conn


def init_db(db_path: str) -> None:
    """Open (or create) the SQLite database and initialize the schema."""
    global _conn
    _conn = sqlite3.connect(db_path, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    with _conn:
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("""
            CREATE TABLE IF NOT EXISTS clips (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                content   TEXT    NOT NULL,
                timestamp TEXT    NOT NULL,
                tags      TEXT    NOT NULL DEFAULT ''
            )
        """)
        _conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_clips_timestamp
            ON clips (timestamp DESC)
        """)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _normalize_tag(tag: str) -> str:
    """Lowercase, strip whitespace, reject tags containing commas."""
    tag = tag.strip().lower()
    if "," in tag:
        raise ValueError(f"Tag must not contain a comma: {tag!r}")
    return tag


def save_clip(content: str) -> int:
    """Insert a new clip and return its id."""
    conn = _get_conn()
    with _lock:
        with conn:
            cursor = conn.execute(
                "INSERT INTO clips (content, timestamp, tags) VALUES (?, ?, '')",
                (content, _now_utc()),
            )
            return cursor.lastrowid


def get_clips(limit: int = 50, tag: Optional[str] = None) -> list[dict]:
    """Return the most recent clips, optionally filtered by tag."""
    conn = _get_conn()
    if tag is not None:
        tag = _normalize_tag(tag)
        rows = conn.execute(
            "SELECT * FROM clips WHERE tags LIKE ? ORDER BY timestamp DESC LIMIT ?",
            (f"%,{tag},%", limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM clips ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_clip_by_id(clip_id: int) -> Optional[dict]:
    """Return a single clip by id, or None if not found."""
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM clips WHERE id = ?", (clip_id,)
    ).fetchone()
    return dict(row) if row else None


def delete_clip(clip_id: int) -> bool:
    """Delete a clip by id. Returns True if a row was deleted."""
    conn = _get_conn()
    with _lock:
        with conn:
            cursor = conn.execute(
                "DELETE FROM clips WHERE id = ?", (clip_id,)
            )
            return cursor.rowcount > 0


def add_tag(clip_id: int, tag: str) -> bool:
    """
    Append a tag to a clip's tag list. Returns True if the clip exists.
    Silently skips if the tag is already present.
    """
    tag = _normalize_tag(tag)
    conn = _get_conn()
    with _lock:
        row = conn.execute(
            "SELECT tags FROM clips WHERE id = ?", (clip_id,)
        ).fetchone()
        if row is None:
            return False
        current_tags: str = row["tags"]
        # Check if tag already present (comma-wrapped format)
        if f",{tag}," in current_tags or current_tags == f",{tag},":
            return True
        new_tags = current_tags.rstrip(",") + f",{tag},"
        if not new_tags.startswith(","):
            new_tags = "," + new_tags
        with conn:
            conn.execute(
                "UPDATE clips SET tags = ? WHERE id = ?",
                (new_tags, clip_id),
            )
        return True


def search_clips(query: str) -> list[dict]:
    """Return clips whose content contains the query string (case-insensitive)."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM clips WHERE content LIKE ? ORDER BY timestamp DESC",
        (f"%{query}%",),
    ).fetchall()
    return [dict(row) for row in rows]
