# QuickClip — Error Log

---

## [2026-03-23] TypeError: `|` union syntax not supported on Python 3.9

**File:** `storage.py:12`
**Test run:** `pytest tests/test_storage.py`
**Exit code:** 2 (collection error — module failed to import)

### Error message

```
storage.py:12: in <module>
    _conn: sqlite3.Connection | None = None
TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'
```

### Analysis

`ARCH.md` specifies Python 3.10+, but the active interpreter is Python 3.9.13 (Anaconda). The `X | Y` union type syntax for annotations was introduced in **PEP 604 (Python 3.10)**. At module scope, type annotations are evaluated eagerly in Python 3.9, so using `Connection | None` raises a `TypeError` at import time.

The same issue affects `get_clips` and `add_tag` signatures which use `str | None`.

### Fix applied

Replaced all `X | Y` union annotations with `Optional[X]` from `typing`, which is compatible back to Python 3.5. Also added `from __future__ import annotations` as a belt-and-suspenders measure to defer annotation evaluation on Python 3.9 (PEP 563).

**Files changed:** `storage.py`

---

## [2026-03-23] test_get_clips_order_newest_first — ordering non-deterministic at second precision

**File:** `tests/test_storage.py::test_get_clips_order_newest_first`
**Exit code:** 1

### Error message

```
assert clips[0]["id"] == id2
AssertionError: assert 1 == 2
```

### Analysis

`_now_utc()` formatted timestamps to second precision (`%Y-%m-%dT%H:%M:%SZ`). Two consecutive `save_clip()` calls within the same second produce identical timestamp strings. SQLite's `ORDER BY timestamp DESC` is then non-deterministic for equal values, so the "newer" clip (id2) does not reliably sort first.

### Fix applied

Changed `_now_utc()` to include microseconds (`%Y-%m-%dT%H:%M:%S.%fZ`). ISO-8601 allows fractional seconds, and lexicographic ordering of this format still sorts correctly. The tiebreaker is now effectively sub-millisecond, which is sufficient for sequential inserts in the same process.

**Files changed:** `storage.py`
