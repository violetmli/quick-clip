"""
storage.py — SQLite database logic for QuickClip.

All database access goes through this module. No other module may import
monitor or cli; this module must not import either.

The ClipDatabase class owns the connection and all CRUD logic. The
module-level functions below are a thin shim around a singleton instance
so that monitor.py and cli.py can call storage.save_clip() etc. directly.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from typing import Optional


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _normalize_tag(tag: str) -> str:
    """Lowercase, strip whitespace, reject tags containing commas."""
    tag = tag.strip().lower()
    if "," in tag:
        raise ValueError(f"Tag must not contain a comma: {tag!r}")
    return tag


# ---------------------------------------------------------------------------
# ClipDatabase class
# ---------------------------------------------------------------------------

class ClipDatabase:
    """Handles the SQLite connection lifecycle and all CRUD for clipboard clips."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = threading.Lock()

    def init_schema(self) -> None:
        """Create the clips table and timestamp index if they do not exist."""
        with self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS clips (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    content   TEXT    NOT NULL,
                    timestamp TEXT    NOT NULL,
                    tags      TEXT    NOT NULL DEFAULT ''
                )
            """)
            self._conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_clips_timestamp
                ON clips (timestamp DESC)
            """)

    def save_clip(self, content: str) -> int:
        """Insert a new clip and return its id."""
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "INSERT INTO clips (content, timestamp, tags) VALUES (?, ?, '')",
                    (content, _now_utc()),
                )
                return cursor.lastrowid

    def get_clips(self, limit: int = 50, tag: Optional[str] = None) -> list[dict]:
        """Return the most recent clips, optionally filtered by tag."""
        if tag is not None:
            tag = _normalize_tag(tag)
            rows = self._conn.execute(
                "SELECT * FROM clips WHERE tags LIKE ? ORDER BY timestamp DESC LIMIT ?",
                (f"%,{tag},%", limit),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM clips ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_clip_by_id(self, clip_id: int) -> Optional[dict]:
        """Return a single clip by id, or None if not found."""
        row = self._conn.execute(
            "SELECT * FROM clips WHERE id = ?", (clip_id,)
        ).fetchone()
        return dict(row) if row else None

    def delete_clip(self, clip_id: int) -> bool:
        """Delete a clip by id. Returns True if a row was deleted."""
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "DELETE FROM clips WHERE id = ?", (clip_id,)
                )
                return cursor.rowcount > 0

    def add_tag(self, clip_id: int, tag: str) -> bool:
        """
        Append a tag to a clip's tag list. Returns True if the clip exists.
        Silently skips if the tag is already present.
        """
        tag = _normalize_tag(tag)
        with self._lock:
            row = self._conn.execute(
                "SELECT tags FROM clips WHERE id = ?", (clip_id,)
            ).fetchone()
            if row is None:
                return False
            current_tags: str = row["tags"]
            if f",{tag}," in current_tags or current_tags == f",{tag},":
                return True
            new_tags = current_tags.rstrip(",") + f",{tag},"
            if not new_tags.startswith(","):
                new_tags = "," + new_tags
            with self._conn:
                self._conn.execute(
                    "UPDATE clips SET tags = ? WHERE id = ?",
                    (new_tags, clip_id),
                )
            return True

    def search_clips(self, query: str) -> list[dict]:
        """Return clips whose content contains the query string (case-insensitive)."""
        rows = self._conn.execute(
            "SELECT * FROM clips WHERE content LIKE ? ORDER BY timestamp DESC",
            (f"%{query}%",),
        ).fetchall()
        return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Module-level singleton and public API
# ---------------------------------------------------------------------------

_conn: Optional[sqlite3.Connection] = None
_db: Optional[ClipDatabase] = None


def _get_db() -> ClipDatabase:
    # Check _conn so tests can reset state by setting storage._conn = None.
    if _conn is None or _db is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _db


def init_db(db_path: str) -> None:
    """Open (or create) the SQLite database and initialize the schema."""
    global _conn, _db
    _conn = sqlite3.connect(db_path, check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    _db = ClipDatabase(_conn)
    _db.init_schema()


def save_clip(content: str) -> int:
    return _get_db().save_clip(content)


def get_clips(limit: int = 50, tag: Optional[str] = None) -> list[dict]:
    return _get_db().get_clips(limit=limit, tag=tag)


def get_clip_by_id(clip_id: int) -> Optional[dict]:
    return _get_db().get_clip_by_id(clip_id)


def delete_clip(clip_id: int) -> bool:
    return _get_db().delete_clip(clip_id)


def add_tag(clip_id: int, tag: str) -> bool:
    return _get_db().add_tag(clip_id, tag)


def search_clips(query: str) -> list[dict]:
    return _get_db().search_clips(query)
