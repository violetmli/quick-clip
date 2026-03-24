"""
tests/manual_test_monitor.py — Manual integration test for the Monitor class.

Runs the monitor for 10 seconds against a real SQLite database, copies a
sentinel string to the clipboard, then verifies it was persisted.

Usage:
    python tests/manual_test_monitor.py

Exit codes:
    0  — sentinel text was detected and saved correctly
    1  — detection failed or an error occurred (details logged to docs/ERROR_LOG.md)
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

# Make sure the project root is importable when run from any directory
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pyperclip

from storage import ClipDatabase
from monitor import Monitor

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MONITOR_DURATION = 10          # seconds to run the monitor
COPY_DELAY       = 2           # seconds after start before copying to clipboard
SENTINEL         = "quickclip-manual-test-sentinel-42"
ERROR_LOG        = ROOT / "docs" / "ERROR_LOG.md"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log_error(title: str, body: str) -> None:
    """Append a dated error entry to docs/ERROR_LOG.md."""
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    entry = f"""
---

## [{date}] {title}

**Script:** `tests/manual_test_monitor.py`

{body}
"""
    with open(ERROR_LOG, "a") as f:
        f.write(entry)
    print(f"\n[ERROR_LOG] Entry appended to {ERROR_LOG}")


def _banner(msg: str) -> None:
    print(f"\n{'─' * 60}")
    print(f"  {msg}")
    print(f"{'─' * 60}")


# ---------------------------------------------------------------------------
# Main test
# ---------------------------------------------------------------------------

def run() -> int:
    _banner("QuickClip — Manual Monitor Integration Test")

    # --- Set up a temporary SQLite database ---
    db_fd, db_path = tempfile.mkstemp(suffix=".db", prefix="quickclip_test_")
    os.close(db_fd)
    print(f"[setup]   Temp DB: {db_path}")

    try:
        conn = sqlite3.connect(db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        db = ClipDatabase(conn)
        db.init_schema()

        # --- Verify pyperclip can access the clipboard before starting ---
        print("[setup]   Checking clipboard access …")
        try:
            original_clipboard = pyperclip.paste()
        except Exception as exc:
            tb = traceback.format_exc()
            _log_error(
                "pyperclip.paste() raised a Permissions error on startup",
                f"### Error message\n\n```\n{tb}```\n\n"
                "### Analysis\n\npyperclip could not read the clipboard before the "
                "monitor started. On macOS this usually means the Terminal (or the "
                "Python process) has not been granted Accessibility / clipboard "
                "permissions.\n\n"
                "### Suggested fix\n\n"
                "1. Open **System Settings → Privacy & Security → Accessibility** "
                "and add your Terminal app (Terminal.app, iTerm2, VS Code, etc.).\n"
                "2. Alternatively run: `pbpaste` in your shell to confirm raw "
                "clipboard access works outside Python.\n"
                "3. If using a virtual environment or conda, ensure the correct "
                "Python binary has the permission — macOS ties permissions to the "
                "executable path.",
            )
            return 1

        # --- Start the monitor ---
        monitor = Monitor(db, interval=0.5)
        monitor.start()
        print(f"[monitor] Started (polling every 0.5 s for {MONITOR_DURATION} s)")

        # --- Wait, then copy the sentinel to the clipboard ---
        print(f"[copy]    Waiting {COPY_DELAY} s before copying sentinel …")
        time.sleep(COPY_DELAY)

        try:
            pyperclip.copy(SENTINEL)
            print(f"[copy]    Copied to clipboard: {SENTINEL!r}")
        except Exception as exc:
            tb = traceback.format_exc()
            monitor.stop()
            _log_error(
                "pyperclip.copy() raised a Permissions error",
                f"### Error message\n\n```\n{tb}```\n\n"
                "### Analysis\n\npyperclip raised an exception when attempting to "
                "write to the clipboard. On macOS this is typically caused by the "
                "process lacking Accessibility permissions, or by running inside a "
                "restricted sandbox (e.g. some CI environments).\n\n"
                "### Suggested fix\n\n"
                "1. Open **System Settings → Privacy & Security → Accessibility** "
                "and enable your Terminal application.\n"
                "2. Test with `echo 'hello' | pbcopy && pbpaste` in your shell to "
                "confirm the clipboard pipeline is functional.\n"
                "3. If running in CI, set `DISPLAY=:0` or use a virtual framebuffer "
                "(xvfb) on Linux; on macOS CI use `pbcopy` directly via subprocess.",
            )
            return 1

        # --- Wait for the rest of the monitor window ---
        remaining = MONITOR_DURATION - COPY_DELAY
        print(f"[monitor] Letting monitor run for {remaining} more seconds …")
        time.sleep(remaining)

        monitor.stop()
        print("[monitor] Stopped.")

        # --- Verify the sentinel was persisted ---
        _banner("Verification")
        clips = db.get_clips(limit=20)

        if not clips:
            msg = "No clips were saved to the database during the test window."
            print(f"[FAIL]    {msg}")
            _log_error(
                "Monitor did not save any clips during 10-second test window",
                f"### Analysis\n\n{msg} The monitor ran for {MONITOR_DURATION} s "
                "with a 0.5 s poll interval. Either pyperclip.paste() returned an "
                "empty string throughout, or the sentinel copy did not reach the "
                "clipboard before the monitor stopped.\n\n"
                "### Suggested fix\n\n"
                "- Confirm `pyperclip.paste()` returns the expected value by running "
                "`python -c \"import pyperclip; print(repr(pyperclip.paste()))\"`"
                " immediately after copying.\n"
                "- Increase `COPY_DELAY` or `MONITOR_DURATION` in the script if the "
                "clipboard operation is slow on your system.",
            )
            return 1

        matched = [c for c in clips if c["content"] == SENTINEL]

        print(f"[db]      {len(clips)} clip(s) found in database:")
        for c in clips:
            marker = "✓" if c["content"] == SENTINEL else " "
            preview = c["content"][:60].replace("\n", "↵")
            print(f"          [{marker}] id={c['id']}  {preview!r}")

        if matched:
            print(f"\n[PASS]    Sentinel detected and saved correctly (id={matched[0]['id']}).")
            return 0
        else:
            msg = f"Sentinel {SENTINEL!r} was not found among the {len(clips)} saved clip(s)."
            print(f"\n[FAIL]    {msg}")
            _log_error(
                "Monitor saved clips but sentinel was not among them",
                f"### Analysis\n\n{msg}\n\n"
                "The monitor is running and saving content, but the specific sentinel "
                "value was not captured. Possible causes:\n"
                "- The clipboard copy happened after the monitor's last poll.\n"
                "- Another application overwrote the clipboard between the copy and "
                "the next poll cycle.\n\n"
                "### Suggested fix\n\n"
                "- Reduce `MONITOR_DURATION` to keep the window focused, or increase "
                "`COPY_DELAY` to ensure copying happens mid-window.\n"
                "- Close other applications that may be writing to the clipboard.",
            )
            return 1

    except Exception as exc:
        tb = traceback.format_exc()
        print(f"\n[ERROR]   Unexpected exception:\n{tb}")
        _log_error(
            "Unexpected exception during manual monitor test",
            f"### Error message\n\n```\n{tb}```\n\n"
            "### Suggested fix\n\nReview the traceback above and ensure all "
            "dependencies (`pyperclip`, `storage.py`, `monitor.py`) are importable "
            "from the project root.",
        )
        return 1

    finally:
        # Restore original clipboard content
        try:
            pyperclip.copy(original_clipboard)
        except Exception:
            pass
        # Clean up temp DB
        try:
            os.unlink(db_path)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(run())
