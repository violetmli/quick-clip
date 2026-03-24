# QuickClip

A Python-based CLI Clipboard Manager that silently monitors your system clipboard and persists every new entry to a local SQLite database for later retrieval.

## Status

| Module | Status |
|---|---|
| `storage.py` | Complete — `ClipDatabase` class, 36 tests passing |
| `monitor.py` | Not started |
| `cli.py` | Not started |
| `main.py` | Not started |

## Progress

### Session 3 — 2026-03-23
- Added `.claude/skills/write_and_run_test.md` custom skill for automated test writing and running.
- Expanded `tests/test_storage.py` with 5 edge-case tests (36 total, all passing).

### Session 2 — 2026-03-23
- Refactored `storage.py` to a `ClipDatabase` class; module-level shim preserves existing API.
- Added `conftest.py` to fix `ModuleNotFoundError` when running pytest from the repo root.
- Added `.claude/skills/health_check.md` and `.claude/skills/summarize_progress.md` as custom project skills.
- All 31 storage tests pass on Python 3.9.

### Session 1 — 2026-03-23
- Initial implementation of `storage.py` with SQLite backend (WAL mode, comma-wrapped tags, microsecond timestamps).
- Fixed Python 3.9 union-type incompatibility (`X | Y` → `Optional[X]`).
- Fixed non-deterministic test ordering caused by second-precision timestamps.

## Tech Stack

- Python 3.9+ (3.10+ recommended)
- SQLite (via `sqlite3` stdlib)
- `pyperclip` for clipboard access

## Project Structure

```
quick-clip/
├── main.py              # Entry point (planned)
├── storage.py           # Database logic (complete)
├── monitor.py           # Background clipboard monitor (planned)
├── cli.py               # User interface (planned)
├── tests/
│   └── test_storage.py  # Storage tests (36 passing)
└── docs/
    ├── ARCH.md          # System architecture
    ├── CONVENTIONS.md   # Coding style (planned)
    ├── DECISIONS.md     # Technical decision log
    └── ERROR_LOG.md     # Persistent error log
```

## Running

```bash
# Run the app (once main.py is implemented)
python main.py

# Run tests
pytest
```

## Documentation

- **[docs/ARCH.md](docs/ARCH.md)** — Full system design: database schema, module responsibilities, data flow diagrams.
- **[docs/DECISIONS.md](docs/DECISIONS.md)** — Rationale behind key technical choices (SQLite vs JSON, WAL mode, tag format, etc.).
- **[docs/ERROR_LOG.md](docs/ERROR_LOG.md)** — Log of persistent issues encountered during development.
- **[CLAUDE.md](CLAUDE.md)** — Guidance for AI-assisted development on this project.
