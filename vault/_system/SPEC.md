---
type: spec
---
# Midgard — how this vault works

Midgard is long-term memory for Claude Code and Mistral's Vibe. It's an Obsidian vault holding global tenets, per-project memory and a log of every local agent session. Each agent reads it at the start of a session and adds to it at the end. Full docs: https://github.com/TK7/midgard-memory

## What lives where
- **This vault**: the agent's memory. Global tenets, per-project memory, one file per session ("thread"), and weekly reviews.
- **A structured tracker (optional)**: Notion, Linear or GitHub Projects hold to-dos, roadmaps and decision records that people work in together. The vault links to them and doesn't copy them.
- **Each repo's CLAUDE.md**: code rules, such as stack, branching and conventions, so they travel with the code.

## Layout
| Path | What it holds |
| --- | --- |
| `Memory.md` | Global tenets: preferences that hold for every new project. Cap 200 lines (`global_cap`). |
| `Projects/_registry.md` | Git remote → project map. Unlisted repos log under `_general`. |
| `Projects/<name>/Memory.md` | Purpose, tenets, architecture snapshot, links, glossary. Cap 150 lines (`project_cap`). |
| `Daily/YYYY-MM-DD.md` | The day's note; embeds each thread under `## Threads`. |
| `Daily/YYYY-MM-DD/HHMM-<project>-<slug>.md` | One file per thread, so parallel sessions never write the same file. |
| `Reviews/` | Weekly (`YYYY-Www`) and quarterly (`YYYY-Qn`) proposals with checkboxes. |
| `Archive/` | Daily notes older than 90 days, and `retired-tenets.md`. |
| `_system/` | This spec, `config.json`, `midgard.py`, `install.py`, templates, prompts, commands, Vibe skills, repo kit. |

## A local Claude Code session
1. **Start.** The user-level CLAUDE.md imports `Memory.md`. A SessionStart hook works out the project from the repo's git remote, then adds that project's Memory.md plus the Decisions and Open items from its last 3 threads.
2. **During.** `/log [title]` writes a checkpoint.
3. **End.** A SessionEnd hook queues a job and returns at once. A detached process sends a redacted digest of the transcript to `claude -p` and writes the thread file, replacing any checkpoint from the same session. A resumed session is dated by its latest stretch of work. Sessions with fewer than 2 prompts and no edits are skipped. Errors go to `~/.midgard/midgard.log`.

## A local Vibe session (Mistral)
1. **Start.** The user-level `AGENTS.md` in `$VIBE_HOME` (default `~/.vibe`) imports `Memory.md`. A SessionStart hook (`midgard.py session-start --agent mistral`) adds the project's Memory.md plus recent decisions and open items, and the global Memory.md.
2. **During.** `/skill:midgard-log [title]` writes a checkpoint.
3. **End.** A Stop hook caches the transcript path; a SessionEnd hook queues a job. A detached process parses the Vibe `transcript.jsonl` from `$VIBE_HOME/sessions/`, sends a redacted digest to `vibe -p --stdin`, and writes the thread file with `agent: mistral`.

## A cloud Claude Code session (Claude Code on the web)
1. Each project repo carries the repo kit. Its SessionStart hook runs only when `CLAUDE_CODE_REMOTE=true`. It clones the vault from GitHub into `~/.midgard-vault` and loads the global memory, the project's memory and recent threads.
2. The repo's CLAUDE.md asks Claude to write the thread entry before its final message for each task, then run `midgard.py publish <file>`. A cloud sandbox can stop without warning, so there's no end-of-session hook in the cloud.

## Keeping copies in step
- **GitHub bridge**: exactly one computer, `sync_host` in config, runs `midgard.py git-sync` every 5 minutes. It commits local changes, pulls cloud entries, rebuilds daily notes and pushes. Its git data lives outside the vault (`git_dir`), so no sync service ever touches it.
- **Git-only**: every computer's vault is its own clone, and each one runs `git-sync`.
- Cloud sessions only add thread files and never edit daily notes or Memory.md, so parallel pushes don't conflict.

## Tenets
- **Global**: preferences that stay the same for every new project.
- **Project**: rules for one project. A project departs from a global tenet only with `Overrides global: <tenet> → <rule>`.
- Claude never edits a Memory.md on its own. It proposes tenet candidates, the owner ticks them in a review, and `/promote` applies them.
- Retired tenets move to `Archive/retired-tenets.md` with the date and reason.

## Reviews
- **Weekly**: promotions from the week's tenet candidates, cuts for files over their cap, and archiving of daily notes older than 90 days.
- **Quarterly** (first weekly run of Jan/Apr/Jul/Oct): contradictions, unused tenets, cross-project duplicates, overtaken tenets, and a cap report.
- Run by `install.py --reviews` (launchd, Task Scheduler or cron, running `midgard.py review`) or by a Claude app scheduled task.

## Commands and skills (local agents)
- Claude Code: `/log [title]` · `/promote [review]` · `/register-project <name>`
- Vibe: `/skill:midgard-log [title]` · `/skill:midgard-promote [review]` · `/skill:midgard-register-project <name>`

## Maintenance
`midgard.py context` · `review-data --days 7` · `archive --days 90` · `daily` · `register <project>` · `onboard <project> --repo DIR` · `install-kit --repo DIR` · `publish <file>` · `git-sync` · `review`
