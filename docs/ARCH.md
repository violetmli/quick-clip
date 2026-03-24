# QuickClip — System Architecture

## 1. System Overview

QuickClip is a Python 3.10+ CLI application that silently monitors the system clipboard in the background and persists every new clipboard entry to a local SQLite database. Users interact with saved clips through a command-line interface.

```
[ System Clipboard ]
        |
        v (pyperclip.paste)
  [ monitor.py ]
        |
        v (storage.save_clip)
  [ storage.py ] <-----------> [ clips.db (SQLite) ]
        ^
        | (storage.get_clips / get_clip_by_id / etc.)
  [ cli.py ]
```

**Key constraint:** `monitor.py` and `cli.py` never communicate directly. All coordination flows through `storage.py` and the database.

---

## 2. Database Schema

Single table: `clips`

```sql
CREATE TABLE IF NOT EXISTS clips (
    id        INTEGER  PRIMARY KEY AUTOINCREMENT,
    content   TEXT     NOT NULL,
    timestamp TEXT     NOT NULL,   -- ISO-8601 UTC, e.g. "2026-03-23T21:31:00Z"
    tags      TEXT     NOT NULL DEFAULT ''  -- comma-wrapped, e.g. ",work,code,"
);

CREATE INDEX IF NOT EXISTS idx_clips_timestamp ON clips (timestamp DESC);
```

### Column notes

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Surrogate key; stable handle for all CLI operations (copy, delete, tag) |
| `content` | TEXT | Raw clipboard text; UTF-8. Payloads above `MAX_CONTENT_LENGTH` (100 KB default) are skipped by the monitor |
| `timestamp` | TEXT | ISO-8601 UTC string. Sorts correctly as text; avoids timezone conversion bugs |
| `tags` | TEXT | Comma-wrapped string (e.g. `,work,code,`). Use `LIKE '%,work,%'` for safe tag filtering without false positives |

### Tags format rationale

Tags are stored with leading and trailing commas (`,tag1,tag2,`) so that `LIKE '%,work,%'` matches only the exact tag `work` and not substrings like `homework` or `rework`. All tags are lowercased and stripped on write; commas within a tag name are disallowed.

---

## 3. Module Breakdown

### `main.py` — Entry Point

- Parse the top-level subcommand (`monitor`, `list`, `copy`, `delete`, `tag`, `search`).
- Start the monitor daemon thread when the user runs `python main.py monitor`.
- Delegate all other subcommands to `cli.py`.
- Owns **no** business logic.

### `monitor.py` — Background Clipboard Monitor

Runs as `threading.Thread(daemon=True)` — exits automatically when the parent process exits. Exposes a single public function: `start_monitor(interval=1.0) -> threading.Thread`.

**Poll loop** (repeats every `interval` seconds, default: **1.0**):

```
1. try:
       content = pyperclip.paste()
   except Exception:
       # Non-text clipboard data (images, binary) or clipboard unavailable
       sleep(interval) → continue

2. if not isinstance(content, str) or content == "":
       skip → sleep(interval) → continue

3. if content == last_seen:
       skip (in-memory deduplication) → sleep(interval) → continue

4. if len(content) > MAX_CONTENT_LENGTH (100 KB):
       skip → sleep(interval) → continue

5. storage.save_clip(content)   # persists to SQLite via ClipDatabase
   last_seen = content

6. sleep(interval)
```

`last_seen` is initialised to `""` so the first non-empty clipboard value is always captured. Deduplication state resets on process restart.

**Dependencies:** `storage`, `pyperclip`. Must **not** import `cli`.

### `storage.py` — Database Logic

- Owns the SQLite connection lifecycle.
- Enables WAL journal mode (`PRAGMA journal_mode=WAL`) on `init_db` for concurrent read/write safety.
- Uses a module-level `threading.Lock()` wrapping all write operations.
- Uses `check_same_thread=False` on the connection to allow monitor thread and CLI to share a connection.

Public API:

| Function | Description |
|---|---|
| `init_db(db_path: str) -> None` | Creates the table and index if they don't exist |
| `save_clip(content: str) -> int` | Inserts a new clip; returns the new `id` |
| `get_clips(limit: int, tag: str \| None) -> list[dict]` | Retrieves clips, optionally filtered by tag |
| `get_clip_by_id(clip_id: int) -> dict \| None` | Retrieves a single clip by id |
| `delete_clip(clip_id: int) -> bool` | Removes a clip; returns True if deleted |
| `add_tag(clip_id: int, tag: str) -> bool` | Appends a tag to a clip |
| `search_clips(query: str) -> list[dict]` | Substring search on `content` |

**Dependencies:** `sqlite3`, `threading`. Must **not** import `monitor` or `cli`.

### `cli.py` — User Interface

Implements each subcommand as a standalone function:

| Function | CLI usage |
|---|---|
| `cmd_list(limit, tag)` | `quickclip list [--limit N] [--tag TAG]` |
| `cmd_copy(clip_id)` | `quickclip copy <id>` |
| `cmd_delete(clip_id)` | `quickclip delete <id>` |
| `cmd_tag(clip_id, tag)` | `quickclip tag <id> <tag>` |
| `cmd_search(query)` | `quickclip search <query>` |

- Outputs to stdout. Uses plain `print` (or optionally `rich` for table formatting).
- Returns non-zero exit codes on user-facing errors (clip not found, empty result, etc.).

**Dependencies:** `storage`, `pyperclip`. Must **not** import `monitor`.

---

## 4. Data Flow

### Write path (monitor saves a clip)

```
pyperclip.paste()              [monitor.py — polling loop]
  → content changed?
  → storage.save_clip(content)
      → INSERT INTO clips (content, timestamp, tags) VALUES (?, ?, '')
      → returns new id
```

### Read path (user lists clips)

```
user: python main.py list --limit 10 --tag work
  → cli.cmd_list(limit=10, tag="work")
      → storage.get_clips(limit=10, tag="work")
          → SELECT * FROM clips WHERE tags LIKE '%,work,%'
            ORDER BY timestamp DESC LIMIT 10
      → print formatted table to stdout
```

### Copy path (user restores a clip to clipboard)

```
user: python main.py copy 42
  → cli.cmd_copy(clip_id=42)
      → storage.get_clip_by_id(42)
      → pyperclip.copy(clip["content"])
      → print confirmation to stdout
```

---

## 5. Architectural Decisions and Constraints

1. **CLI-first, no GUI.** All output goes to stdout. `rich` is optional; plain `print` is sufficient for v1.

2. **Daemon thread model.** The monitor runs as a daemon thread inside a long-lived process. Users must keep `python main.py monitor` running (or background it with `&`). There is no OS-level service (launchd/systemd) integration in v1. The monitor and CLI communicate only through the database, not via IPC.

3. **SQLite WAL mode + threading.Lock.** WAL mode allows concurrent reads without blocking writes across processes. A module-level `threading.Lock()` in `storage.py` serializes writes within a single process to prevent data races between the monitor thread and any in-process CLI calls.

4. **In-memory deduplication.** The monitor skips saving if the new content equals the in-memory `last_seen` value. This prevents duplicate rows from accumulating when the user copies the same value repeatedly. This dedup state resets on process restart.

5. **Tags as comma-wrapped string.** Chosen for v1 simplicity. Stored as `,tag1,tag2,` to enable safe `LIKE '%,tag,%'` filtering. A normalized `clip_tags` join table is the natural upgrade path if tag-heavy querying is needed.

6. **MAX_CONTENT_LENGTH.** The monitor enforces a configurable size cap (default: 100 KB) to prevent large copies from bloating the database.

7. **Database location.** Defaults to `~/.local/share/quickclip/clips.db` (Linux) or `~/Library/Application Support/quickclip/clips.db` (macOS). Configurable via environment variable or CLI flag. Hardcoding the repo root is acceptable for local development only.
