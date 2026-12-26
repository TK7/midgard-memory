---
type: spec
---
# Midgard — how this vault works

Midgard is long-term memory for Claude Code and Codex. The Obsidian vault holds global tenets, project memory and session logs. Full docs: https://github.com/TK7/midgard-memory

## What lives where
- **This vault**: Claude's memory. Global tenets, per-project memory, one file per session ("thread"), and weekly reviews.
- **A structured tracker (optional)**: Notion, Linear or GitHub Projects hold to-dos, roadmaps and decision records that people work in together. The vault links to them and doesn't copy them.
- **Each repo's CLAUDE.md**: code rules, such as stack, branching and conventions, so they travel with the code.

## Layout
| Path | What it holds |
| --- | --- |
| `Memory.md` | Global tenets: preferences that hold for every new project. Cap 200 lines (`global_cap`). |
| `Projects/_registry.md` | Git remote → project map. Unlisted repos log under `_general`. |
| `Projects/<name>/Memory.md` | Purpose, tenets, architecture snapshot, links, glossary. Cap 150 lines (`project_cap`). |
| `Daily/YYYY-MM-DD.md` | The day's handwritten note with an embed for the generated index. |
| `Daily/_indexes/YYYY-MM-DD.md` | One generated thread list per day. |
| `Daily/YYYY-MM-DD/<project>-<client>-<session>.md` | One file per session, updated by its checkpoints and summary. |
| `Reviews/` | Weekly (`YYYY-Www`) and quarterly (`YYYY-Qn`) proposals with checkboxes. |
| `Archive/` | Daily notes older than 90 days, and `retired-tenets.md`. |
| `_system/` | This spec, `config.json`, `midgard.py`, `install.py`, templates, prompts, commands, repo kit. |

## A local Claude Code session
1. **Start.** The user-level CLAUDE.md imports `Memory.md`. A SessionStart hook works out the project from the repo's git remote, then adds that project's Memory.md plus the Decisions and Open items from its last 3 threads.
2. **During.** `/log [title]` writes a checkpoint.
3. **End.** A SessionEnd hook queues a job. A detached process sends a redacted digest of the transcript to `claude -p` for Claude Code or `codex exec` for Codex and updates the session's thread file, then refreshes the daily note. A resumed session is dated by its latest stretch of work, and its entry moves to that day. Sessions with fewer than 2 prompts, no edits and no earlier checkpoint are skipped. Errors go to `~/.midgard/midgard.log`.

## A cloud Claude Code session (Claude Code on the web)
1. Each project repo carries the repo kit. Its SessionStart hook runs only when `CLAUDE_CODE_REMOTE=true`. It clones the vault from GitHub into `~/.midgard-vault` and loads the global memory, the project's memory and recent threads.
2. The repo's CLAUDE.md asks Claude to write the thread entry before its final message for each task, then run `midgard.py publish <file>`. A cloud sandbox can stop without warning, so there's no end-of-session hook in the cloud.

## Keeping copies in step
- **GitHub bridge**: `sync_host` runs `midgard.py git-sync` every five minutes. It commits local changes, pulls entries, generates daily indexes and pushes. The bridge keeps its Git data outside the vault (`git_dir`).
- **Git-only**: every computer syncs its own clone. With several clones, set `daily_index_host` on one computer using `install.py --git-only --daily-index`.
- Claude Code and Codex write and publish their own thread path. Any computer refreshes the daily lists unless `daily_index_host` or `sync_host` names one; then only that computer does.

## Tenets
- **Global**: preferences that stay the same for every new project.
- **Project**: rules for one project. A project departs from a global tenet only with `Overrides global: <tenet> → <rule>`.
- Claude never edits a Memory.md on its own. It proposes tenet candidates, the owner ticks them in a review, and `/promote` applies them.
- Retired tenets move to `Archive/retired-tenets.md` with the date and reason.

## Reviews
- **Weekly**: promotions from the week's tenet candidates, cuts for files over their cap, and archiving of daily notes older than 90 days.
- **Quarterly** (first weekly run of Jan/Apr/Jul/Oct): contradictions, unused tenets, cross-project duplicates, overtaken tenets, and a cap report.
- Run by `install.py --reviews` (launchd, Task Scheduler or cron, running `midgard.py review`) or by a Claude app scheduled task.

## Commands (local Claude Code)
`/log [title]` · `/promote [review]` · `/register-project <name>`

## Maintenance
`midgard.py context` · `review-data --days 7` · `archive --days 90` · `daily` · `register <project>` · `onboard <project> --repo DIR` · `install-kit --repo DIR` · `publish <file>` · `git-sync` · `review`
