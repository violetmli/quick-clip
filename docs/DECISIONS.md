# QuickClip — Technical Decisions

This document records key architectural and implementation decisions made during development, along with the rationale behind each choice.

---

## 1. SQLite over JSON (or other storage formats)

**Decision:** Use SQLite via Python's built-in `sqlite3` module.

**Alternatives considered:** Flat JSON file, CSV, plain text log.

**Rationale:**
- SQLite supports indexed queries (`ORDER BY timestamp`, `LIKE` tag filters) without loading the entire dataset into memory — important as the clips database grows over time.
- Concurrent access from the monitor thread and separate CLI invocations is handled safely by SQLite's WAL (Write-Ahead Logging) mode, which allows readers and writers to operate without blocking each other.
- A JSON file would require reading and rewriting the entire file on every save — fragile under concurrent writes and slow at scale.
- SQLite is part of Python's standard library; no extra dependency is needed.

---

## 2. WAL Journal Mode

**Decision:** Enable `PRAGMA journal_mode=WAL` on database initialization.

**Rationale:**
- The monitor process writes continuously while CLI commands read concurrently (in separate processes).
- WAL mode allows readers to proceed without waiting for the writer to finish, eliminating the most common source of `database is locked` errors in this usage pattern.
- The alternative (default DELETE journal mode) would serialize reads and writes, causing CLI commands to block while the monitor is mid-insert.

---

## 3. Tags as Comma-Wrapped String (`,tag,`)

**Decision:** Store tags in a single TEXT column using comma-wrapped format: `,work,code,`.

**Alternatives considered:** Separate `clip_tags` join table, JSON array column.

**Rationale:**
- A join table is the "correct" relational model but adds significant complexity (extra table, JOIN queries, cascade deletes) for a v1 personal tool where tag counts per clip are small (typically 0–5).
- JSON array (e.g., `["work","code"]`) would require `json.loads()` on every read and a `json.dumps()` on every write, adding overhead and making raw SQL inspection harder.
- Comma-wrapped format (`,tag,`) over plain comma-separated (`tag,tag`) was chosen because it enables precise `LIKE '%,work,%'` queries that avoid false positives. For example, plain `LIKE '%work%'` would incorrectly match clips tagged `homework` or `rework`.
- All tags are normalized (lowercased, stripped) on write, and commas within a tag name are disallowed.
- **Upgrade path:** if tag-heavy querying becomes a bottleneck, migrating to a `clip_tags` join table is straightforward since all tag manipulation is encapsulated in `storage.py`.

---

## 4. Module-Level `threading.Lock()` in `storage.py`

**Decision:** Protect all write operations in `storage.py` with a single module-level `threading.Lock()`.

**Rationale:**
- SQLite's `check_same_thread=False` allows multiple threads to share one connection object, but it does not make individual operations atomic with respect to each other.
- The monitor thread and any in-process CLI calls could interleave writes without a lock, potentially causing data corruption or lost updates on the `tags` column (which requires a read-modify-write cycle in `add_tag`).
- A single coarse-grained lock is sufficient for v1; the write rate is low (clipboard changes are human-speed).

---

## 5. Microsecond-Precision ISO-8601 Timestamps

**Decision:** Store timestamps as `%Y-%m-%dT%H:%M:%S.%fZ` (UTC, microsecond precision).

**Alternatives considered:** Unix epoch integer, second-precision ISO-8601.

**Rationale:**
- ISO-8601 strings are human-readable when inspecting the database directly, unlike Unix integers.
- Lexicographic ordering of this format matches chronological ordering, so `ORDER BY timestamp DESC` works correctly without a type cast.
- Second precision was initially used but caused non-deterministic ordering in tests when two clips were inserted within the same second (discovered during testing — see `docs/ERROR_LOG.md`). Microsecond precision eliminates this issue for all practical insert rates.

---

## 6. `from __future__ import annotations` + `Optional[X]`

**Decision:** Use `from __future__ import annotations` and `typing.Optional` instead of the `X | Y` union syntax.

**Rationale:**
- `ARCH.md` specifies Python 3.10+, but the active development environment runs Python 3.9.13 (Anaconda). The `X | Y` runtime union syntax (PEP 604) requires Python 3.10+.
- Using `Optional[X]` from `typing` and deferring annotation evaluation via `from __future__ import annotations` (PEP 563) keeps the code compatible with Python 3.9 while retaining modern-style type hints.
- This is a temporary compatibility shim; annotations can be simplified to `X | Y` once the environment is upgraded to 3.10+.
