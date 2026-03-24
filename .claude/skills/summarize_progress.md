# Summarize Progress

When the user says "Summarize Progress" or "/summarize_progress", perform the following steps in order:

## Step 1 — Update docs/Progress.md

Read the current `docs/Progress.md` (create it if it does not exist). Append a new dated entry that covers:
- **What changed:** every file created or modified in this session, with a brief description of what each does.
- **Problems encountered:** any errors, test failures, or blockers that came up during the session.
- **How they were solved:** the fix applied and why it worked.

Format each entry as:

```
## [YYYY-MM-DD] <short session title>

### Changes
- `file.py` — what was added or changed

### Problems & Solutions
- **Problem:** description
  **Fix:** what was done and why
```

Do not overwrite existing entries — always append below them.

## Step 2 — Update README.md

Read the current `README.md` (create it if it does not exist). Update or add a **Progress** section that reflects the current state of the project:
- Which modules are complete and tested.
- Which modules are still pending.
- Any known issues or limitations.

Keep all other README sections intact — only update the Progress section.

## Step 3 — Commit All Changes

Stage every file that was created or modified during the session (be specific — do not use `git add .` blindly). Then create a git commit with a concise message summarising the session's work.

Use this commit message format:
```
docs: summarize session progress and update README

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
```

Adjust the subject line to reflect the actual work done this session.

## Step 4 — Suggest a /clear

Tell the user:
> Session summarized and committed. Run `/clear` to start a fresh context for the next session.
