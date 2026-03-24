# QuickClip — Development Progress

---

## [2026-03-23] Implement Monitor class + branch feat/clipboard-monitor

### Changes

- `monitor.py` — Replaced module-level functions with a `Monitor` class that accepts a `ClipDatabase` instance as a constructor dependency. Exposes `start()` (daemon thread), `stop()` (signals via `threading.Event` and joins), and `run()` (blocking, exits cleanly on `KeyboardInterrupt`). Uses `_stop_event.wait(interval)` instead of `time.sleep` so `stop()` wakes the loop immediately. Handles non-text clipboard data and content exceeding `MAX_CONTENT_LENGTH` (100 KB) silently.

- `tests/test_monitor.py` — Full test suite for the `Monitor` class: 15 tests across save behaviour (new text, dedup, empty, oversized), error handling (pyperclip exceptions, non-string returns), `start`/`stop` lifecycle, and `run`/`KeyboardInterrupt`. All 51 tests (15 monitor + 36 storage) pass.

- `docs/ARCH.md` — Updated `monitor.py` subsection with an explicit 6-step poll-loop decision tree documenting when each condition skips vs. saves.

- `requirements.txt` — Created; pins `pyperclip>=1.8.0`.

- `CLAUDE.md` — Added Communication Style section instructing Claude to address the user as "V" at the start of each task.

### Problems & Solutions

- **Problem:** `test_two_different_texts_both_saved` failed because the `_run_loop_once` test helper called `next(paste_iter)` inside `fake_sleep` to detect loop end — consuming the second paste value before the loop could read it.
  **Fix:** Changed `fake_sleep` to count sleep calls and stop after `len(paste_values)` calls instead of peeking at the iterator. Each loop iteration produces exactly one sleep call, making the count a reliable termination signal.

---

## [2026-03-23] Write and Run Test skill + edge-case test coverage

### Changes

- `.claude/skills/write_and_run_test.md` — Added a new custom Claude Code skill: "Write and Run Test". When invoked, it identifies the most recently developed untested source file, writes unit tests for all uncovered methods using pytest, runs the tests, and loops — logging failures to `docs/ERROR_LOG.md` and fixing code — until all tests pass.

- `tests/test_storage.py` — Added 5 edge-case tests for previously uncovered behaviors: `test_save_clip_empty_string`, `test_add_tag_strips_whitespace`, `test_get_clips_tag_strips_whitespace`, `test_get_clips_tag_with_comma_raises`, `test_search_clips_empty_query_returns_all`. Total test count: 36.

### Problems & Solutions

- **Problem:** The `/write_and_run_test` slash command returned "Unknown skill" because the Claude Code `Skill` tool only resolves built-in harness skills, not project-level `.claude/skills/*.md` files.
  **Fix:** Project-level skills are invoked by reading and executing the markdown file directly. No harness registration is needed — Claude recognizes the invocation phrase and runs the skill steps manually.

---

## [2026-03-23] Refactor storage to ClipDatabase class + project skills

### Changes

- `storage.py` — Refactored from a flat module of functions into a `ClipDatabase` class that owns the SQLite connection (`self._conn`) and a `threading.Lock` (`self._lock`). All CRUD logic (`save_clip`, `get_clips`, `get_clip_by_id`, `delete_clip`, `add_tag`, `search_clips`) moved to instance methods. A module-level singleton (`_db`) and thin shim functions preserve the existing public API so `monitor.py` and `cli.py` can call `storage.save_clip()` etc. without instantiating anything directly.

- `conftest.py` — Created at the project root to insert the project directory onto `sys.path`, allowing `import storage` to resolve when pytest collects tests from the `tests/` subdirectory.

- `.claude/skills/health_check.md` — Added a custom Claude Code skill: "Project Health Check". When invoked, it reads `docs/ERROR_LOG.md` for unresolved bugs, compares `main.py` against `docs/ARCH.md` for architectural gaps, and outputs the top 3 priority tasks for the next session.

- `.claude/skills/summarize_progress.md` — Added a custom Claude Code skill: "Summarize Progress". When invoked, it appends a dated entry to this file, updates the Progress section of `README.md`, commits all session changes, and prompts for `/clear`.

### Problems & Solutions

- **Problem:** `pytest tests/test_storage.py` raised `ModuleNotFoundError: No module named 'storage'`. The test file uses `import storage` but pytest's working directory was the repo root and `tests/` was not on `sys.path`.
  **Fix:** Created `conftest.py` at the repo root with `sys.path.insert(0, os.path.dirname(__file__))`. pytest auto-discovers and executes `conftest.py` before collection, making `storage` importable in all test files.

- **Problem:** The `test_operations_fail_without_init` test resets state by setting `storage._conn = None` (not `storage._db`). A naive `_get_db()` that only checked `_db is None` would have let `_db.save_clip()` succeed on a stale instance, silently breaking the test.
  **Fix:** `_get_db()` guards on `_conn is None or _db is None`, so setting `storage._conn = None` is sufficient to trigger the expected `RuntimeError` — no test changes required.
