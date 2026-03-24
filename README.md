# QuickClip

A Python-based CLI Clipboard Manager that silently monitors your system clipboard and persists every new entry to a local SQLite database for later retrieval.

## Status

| Module | Status |
|---|---|
| `storage.py` | Complete — 31 tests passing |
| `monitor.py` | Not started |
| `cli.py` | Not started |
| `main.py` | Not started |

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
│   └── test_storage.py  # Storage tests (31 passing)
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
