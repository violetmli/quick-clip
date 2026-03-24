# Project Health Check

When the user says "Project Health Check" or "/health_check", perform the following steps in order:

## Step 1 — Check for Unresolved Bugs

Read `docs/ERROR_LOG.md`. Look for any issues that are not marked as resolved, fixed, or closed. Report:
- A count of unresolved vs. resolved issues.
- A brief description of each unresolved issue (title + status if present).
- If the log is empty or all issues are resolved, say so explicitly.

## Step 2 — Verify main.py Against Architecture

Read `main.py` and `docs/ARCH.md`. Compare the current implementation against the documented design:
- Check that the module structure and entry points match what ARCH.md describes.
- Note any missing components, deviations, or TODOs that indicate incomplete alignment.
- If main.py does not yet exist, flag that as a gap.

## Step 3 — List Top 3 Priority Tasks for Next Session

Based on everything you have observed — unresolved bugs, architectural gaps, and project context — output a concise, ordered list of the three highest-priority tasks to tackle next session. Format as:

1. **[Task title]** — one-sentence rationale.
2. **[Task title]** — one-sentence rationale.
3. **[Task title]** — one-sentence rationale.

Use what you know from memory (project_quickclip.md, project_quickclip_decisions.md) and the current codebase state to inform the priority order.
