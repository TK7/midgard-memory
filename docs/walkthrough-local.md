# Walkthrough: local Claude Code

What happens in a Claude Code session on your own computer (macOS, Windows or Linux) once `install.py` has run.

## When the session starts

Claude Code reads `~/.claude/CLAUDE.md`, which imports the vault's `Memory.md`, so your global tenets are always in context.

Then the **SessionStart hook** runs `midgard.py session-start`:

1. It reads the repo's `origin` remote and normalizes it (`git@github.com:Alex/App.git` → `github.com/alex/app`).
2. It looks the remote up in `Projects/_registry.md`. Repos that aren't registered fall under `_general`.
3. It hands Claude:
   - the project name and the path of this session's thread file
   - the project's `Memory.md`
   - the **Decisions** and **Open items** from the project's last 3 threads

All of this stays under Claude Code's 10,000-character limit for hook context. To see exactly what a session in the current folder would load, run:

```
python3 <vault>/_system/midgard.py context
```

## During the session

`/log [title]` writes a checkpoint of the session so far to its thread file. This is useful before a long break, or when you want the entry in Obsidian right away. The end-of-session summary replaces the checkpoint later, so nothing is duplicated.

## When the session ends

Claude Code gives end-of-session hooks only about 1.5 seconds, so the **SessionEnd hook** just queues a job and returns. A detached process then:

1. Reads the session transcript and keeps only the latest stretch of work. A resumed conversation is dated by today's work, not by the day it started.
2. Skips sessions with fewer than 2 prompts and no file edits.
3. Redacts common secret formats (API keys, tokens, JWTs, `PASSWORD=` style assignments).
4. Asks `claude -p` (hooks disabled for that run) for a short entry: Goal, Done, Decisions, Open items, Files touched, Tenet candidates.
5. Writes `Daily/YYYY-MM-DD/<project>-claude-<session>.md`. It then lists the entry in the day's note, unless another computer is the designated [index computer](sync-options.md#daily-index-ownership).

If the `claude` call fails, a basic entry is written from the transcript instead, so the session is never lost. Errors go to `~/.midgard/midgard.log`.

## A thread entry

```markdown
---
type: thread
project: my-app
title: "Fix login redirect loop"
date: 2026-03-02
start: "14:16"
end: "15:02"
machine: "laptop"
repo: "github.com/alex/my-app"
branch: "fix/login-loop"
session_id: "…"
logged_by: "auto"
---
## 14:16 · [[Projects/my-app/Memory|my-app]] · Fix login redirect loop

### Goal
Stop the redirect loop after OAuth sign-in.

### Done
- Found the callback re-entering the auth guard; added a session check.

### Decisions
- Keep sessions in an HTTP-only cookie, not local storage. Safer against XSS.

### Open items
- [ ] Add a regression test for the callback route

### Files touched
- src/auth/callback.ts

### Tenet candidates
- (global) Prefer HTTP-only cookies for session tokens
```

## Windows notes

- The installer writes hook commands with the full path to your Python, so they don't depend on PATH.
- Background summaries run without opening a console window.
- `pip install tzdata` once, or timezones fall back to the computer's local time.
