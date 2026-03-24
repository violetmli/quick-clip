"""
monitor.py — Background clipboard monitor for QuickClip.

Polls the system clipboard on a configurable interval, detects new text
content, and persists it via ClipDatabase. Non-text clipboard data
(images, binary) is silently ignored.

Public API: Monitor class
"""
from __future__ import annotations

import threading
import time

import pyperclip

from storage import ClipDatabase

MAX_CONTENT_LENGTH = 100_000  # characters; clips above this are skipped


class Monitor:
    """Polls the clipboard and saves new text clips to a ClipDatabase.

    Usage::

        db = ClipDatabase(conn)
        m = Monitor(db)
        m.start()          # returns immediately; runs in a daemon thread
        ...
        m.stop()           # signals the loop to exit; waits for it to finish

    The monitor can also be run on the calling thread (blocking)::

        m.run()            # blocks; exits cleanly on KeyboardInterrupt
    """

    def __init__(self, db: ClipDatabase, interval: float = 1.0) -> None:
        self._db = db
        self._interval = interval
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the monitor in a background daemon thread."""
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Signal the monitor to stop and wait for the thread to finish."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def run(self) -> None:
        """Run the monitor on the calling thread. Exits cleanly on Ctrl+C."""
        self._stop_event.clear()
        try:
            self._loop()
        except KeyboardInterrupt:
            pass

    # ------------------------------------------------------------------
    # Internal loop
    # ------------------------------------------------------------------

    def _loop(self) -> None:
        last_seen: str = ""
        while not self._stop_event.is_set():
            try:
                content = pyperclip.paste()
            except Exception:
                # Non-text clipboard data (images, binary) or clipboard unavailable
                self._stop_event.wait(self._interval)
                continue

            if (
                isinstance(content, str)
                and content
                and content != last_seen
                and len(content) <= MAX_CONTENT_LENGTH
            ):
                self._db.save_clip(content)
                last_seen = content

            self._stop_event.wait(self._interval)
