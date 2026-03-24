"""
tests/test_monitor.py — Unit tests for the Monitor class in monitor.py.
"""
from __future__ import annotations

import sqlite3
import threading
from unittest.mock import MagicMock, patch

import pytest

from monitor import MAX_CONTENT_LENGTH, Monitor
from storage import ClipDatabase


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    db = ClipDatabase(conn)
    db.init_schema()
    return db


def _make_monitor(db, paste_values: list, interval: float = 1.0) -> tuple[Monitor, MagicMock]:
    """
    Build a Monitor whose _stop_event fires after all paste_values are consumed.
    Returns (monitor, mock_save) so callers can assert on save calls.
    """
    m = Monitor(db, interval=interval)
    paste_iter = iter(paste_values)

    original_wait = m._stop_event.wait

    call_count = [0]
    total = len(paste_values)

    def fake_wait(timeout=None):
        call_count[0] += 1
        if call_count[0] >= total:
            m._stop_event.set()

    m._stop_event.wait = fake_wait

    return m, paste_iter


# ---------------------------------------------------------------------------
# Helper: run the loop synchronously with controlled paste sequence
# ---------------------------------------------------------------------------

def run_loop(db, paste_returns: list) -> MagicMock:
    """Run Monitor._loop synchronously; returns a mock for ClipDatabase.save_clip."""
    m = Monitor(db, interval=0.0)

    call_count = [0]
    total = len(paste_returns)
    paste_iter = iter(paste_returns)

    def fake_paste():
        return next(paste_iter)

    def fake_wait(timeout=None):
        call_count[0] += 1
        if call_count[0] >= total:
            m._stop_event.set()

    m._stop_event.wait = fake_wait

    with patch("monitor.pyperclip.paste", side_effect=fake_paste), \
         patch.object(db, "save_clip", wraps=db.save_clip) as mock_save:
        m._loop()

    return mock_save


# ---------------------------------------------------------------------------
# _loop — save behaviour
# ---------------------------------------------------------------------------

class TestMonitorLoopSave:
    def test_new_text_is_saved(self, db):
        mock_save = run_loop(db, ["hello"])
        mock_save.assert_called_once_with("hello")

    def test_same_text_not_saved_twice(self, db):
        mock_save = run_loop(db, ["hello", "hello"])
        mock_save.assert_called_once_with("hello")

    def test_two_different_texts_both_saved(self, db):
        mock_save = run_loop(db, ["hello", "world"])
        assert mock_save.call_count == 2
        mock_save.assert_any_call("hello")
        mock_save.assert_any_call("world")

    def test_empty_string_not_saved(self, db):
        mock_save = run_loop(db, [""])
        mock_save.assert_not_called()

    def test_content_over_max_length_not_saved(self, db):
        big = "x" * (MAX_CONTENT_LENGTH + 1)
        mock_save = run_loop(db, [big])
        mock_save.assert_not_called()

    def test_content_at_exact_max_length_is_saved(self, db):
        exact = "x" * MAX_CONTENT_LENGTH
        mock_save = run_loop(db, [exact])
        mock_save.assert_called_once_with(exact)

    def test_clips_are_actually_persisted(self, db):
        run_loop(db, ["persistent"])
        clips = db.get_clips()
        assert len(clips) == 1
        assert clips[0]["content"] == "persistent"


# ---------------------------------------------------------------------------
# _loop — non-text / error handling
# ---------------------------------------------------------------------------

class TestMonitorLoopErrors:
    def test_pyperclip_exception_does_not_crash(self, db):
        call_count = [0]

        def flaky_paste():
            call_count[0] += 1
            if call_count[0] == 1:
                raise RuntimeError("no clipboard")
            return "recovered"

        m = Monitor(db, interval=0.0)
        wait_count = [0]

        def fake_wait(timeout=None):
            wait_count[0] += 1
            if wait_count[0] >= 2:
                m._stop_event.set()

        m._stop_event.wait = fake_wait

        with patch("monitor.pyperclip.paste", side_effect=flaky_paste), \
             patch.object(db, "save_clip", wraps=db.save_clip) as mock_save:
            m._loop()

        mock_save.assert_called_once_with("recovered")

    def test_none_return_not_saved(self, db):
        mock_save = run_loop(db, [None])
        mock_save.assert_not_called()


# ---------------------------------------------------------------------------
# Monitor.start / stop
# ---------------------------------------------------------------------------

class TestMonitorStartStop:
    def test_start_returns_immediately(self, db):
        m = Monitor(db, interval=9999.0)
        with patch("monitor.pyperclip.paste", return_value=""):
            m.start()
            assert m._thread is not None and m._thread.is_alive()
            m.stop()

    def test_thread_is_daemon(self, db):
        m = Monitor(db, interval=9999.0)
        with patch("monitor.pyperclip.paste", return_value=""):
            m.start()
            assert m._thread.daemon is True
            m.stop()

    def test_stop_joins_thread(self, db):
        m = Monitor(db, interval=9999.0)
        with patch("monitor.pyperclip.paste", return_value=""):
            m.start()
            m.stop(timeout=2.0)
        assert m._thread is None

    def test_stop_event_exits_loop(self, db):
        """Loop exits promptly when stop() is called."""
        m = Monitor(db, interval=5.0)
        with patch("monitor.pyperclip.paste", return_value=""):
            m.start()
            m.stop(timeout=2.0)
        assert not (m._thread and m._thread.is_alive())


# ---------------------------------------------------------------------------
# Monitor.run — KeyboardInterrupt handling
# ---------------------------------------------------------------------------

class TestMonitorRun:
    def test_run_exits_on_keyboard_interrupt(self, db):
        m = Monitor(db, interval=0.0)

        def raise_interrupt():
            return next(iter([]))  # StopIteration — won't be raised as KeyboardInterrupt

        # Simulate KeyboardInterrupt from pyperclip.paste on first call
        with patch("monitor.pyperclip.paste", side_effect=KeyboardInterrupt):
            # run() should catch KeyboardInterrupt and return cleanly
            m.run()  # must not raise

    def test_run_saves_before_interrupt(self, db):
        call_count = [0]

        def paste_then_interrupt():
            call_count[0] += 1
            if call_count[0] == 1:
                return "captured"
            raise KeyboardInterrupt

        m = Monitor(db, interval=0.0)
        # Disable wait so the loop goes straight to next iteration
        m._stop_event.wait = lambda timeout=None: None

        with patch("monitor.pyperclip.paste", side_effect=paste_then_interrupt):
            m.run()

        clips = db.get_clips()
        assert any(c["content"] == "captured" for c in clips)
