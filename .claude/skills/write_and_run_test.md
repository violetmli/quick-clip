# Write and Run Test

When the user says "Write and Run Test" or "/write_and_run_test", perform the following steps in order:

## Step 1 — Identify the Untested Function

Scan the project root for all `.py` source files (excluding `tests/`, `conftest.py`, and `main.py`).

For each source file found, check whether a corresponding test file exists in `tests/` (e.g., `storage.py` → `tests/test_storage.py`).

If multiple source files lack tests, pick the **most recently modified** one — that is almost always the function just developed. If all source files have test files, check the most recent test file against its source to find any methods or classes not yet covered.

Report which source file you are targeting and why.

## Step 2 — Read the Source File

Read the target source file in full. Identify every public method, function, and class that needs test coverage. Note:
- Method signatures and return types
- Any dependencies on other modules (e.g., `ClipDatabase`, `storage.py`)
- Edge cases that should be tested (empty inputs, invalid args, boundary values)

Also read `conftest.py` if it exists, so you can reuse existing fixtures rather than duplicating setup code.

## Step 3 — Write the Test File

Create or update `tests/test_<module_name>.py`.

Requirements:
- Use `pytest` conventions throughout (no `unittest.TestCase` unless existing tests already use it).
- Write one test function per behavior, named `test_<method>_<scenario>` (e.g., `test_add_clip_returns_id`, `test_get_clip_not_found`).
- Cover: happy path, edge cases, and expected exceptions.
- Use `pytest.raises` for exception assertions.
- Reuse fixtures from `conftest.py` where available; add new fixtures to the test file itself (not `conftest.py`) unless they are clearly reusable across multiple test files.
- Do not mock the database unless the module itself is a pure business-logic layer — prefer real in-memory or temp-file SQLite instances, consistent with how existing tests are written in this project.
- Add a module-level docstring briefly describing what is being tested.

## Step 4 — Run the Tests

Run:
```
pytest tests/test_<module_name>.py -v
```

Capture the full output.

## Step 5 — Handle Failures (Repeat Until Green)

If any test fails:

1. **Analyze the root cause** — read the traceback and the relevant source code carefully. Identify whether the bug is in the test itself (wrong assertion, bad fixture) or in the production code.

2. **Log the error** — append an entry to `docs/ERROR_LOG.md` using this format:
   ```
   ## [YYYY-MM-DD] <short title>
   **File:** `tests/test_<module>.py` (or the source file if the bug is there)
   **Error:** one-line description
   **Root cause:** brief analysis
   **Fix:** what was changed and why
   **Status:** Fixed
   ```
   Use today's date. Do not overwrite existing entries.

3. **Fix the code** — make the minimal change needed. Fix production code if the logic is wrong; fix the test only if the test itself is incorrect. Do not suppress failures by weakening assertions.

4. **Re-run** — go back to Step 4.

Once all tests pass, print the final pytest summary and confirm: "All tests pass."
