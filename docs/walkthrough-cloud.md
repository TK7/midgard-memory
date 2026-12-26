# Walkthrough: Claude Code on the web

Cloud sessions run in a sandbox that can't see your computer or your Obsidian folder. Midgard reaches them through a **private GitHub repo** that mirrors the vault.

```
 Obsidian vault ──(sync computer: git-sync every 5 min)──▶ github.com/you/midgard (private)
        ▲                                                        │  clone at session start
        │ Obsidian Sync / git-only                               ▼  publish entries at task end
   other computers, phones                          Claude Code on the web sessions
```

## 1. Create the memory repo

Create an **empty, private** repo on GitHub, for example `you/midgard`, with no README. Give `install.py --init` the same `owner/name`. If you skipped it the first time, run `python3 _system/install.py --init --memory-repo you/midgard` now.

## 2. Pick the sync computer

Choose one computer that's on most of the time. From the vault folder:

```
python3 _system/install.py --git-sync https://github.com/you/midgard.git
```

This:

- creates git data **outside** the vault, in `~/.midgard/git`, so sync services never touch it
- pushes the vault to GitHub
- records this computer as `sync_host` in the config
- schedules `midgard.py git-sync` every 5 minutes (launchd on macOS, Task Scheduler on Windows, cron on Linux)

Each sync commits local changes, pulls entries from cloud sessions, builds the daily indexes and pushes. Daily notes embed a separate generated file, so new threads leave handwritten notes in place. The sync computer owns the index unless you designate another computer. [Daily index ownership](sync-options.md#daily-index-ownership)

Git needs to be able to push. If the first push fails, sign git in to GitHub, for example with `gh auth setup-git`, and rerun.

> If every computer's vault is its own git clone, use `--git-only` on each one instead. See [sync options](sync-options.md).

## 3. The repo kit

Each project repo needs three small files so cloud sessions know about Midgard. `onboard` adds them:

```
python3 <vault>/_system/midgard.py onboard my-app --repo .
```

| File | Purpose |
| --- | --- |
| `.claude/midgard-start.sh` | Runs only when `CLAUDE_CODE_REMOTE=true`. Clones or pulls the memory repo into `~/.midgard-vault` and loads memory, like the local hook does. |
| `.claude/settings.json` | Registers that script as a SessionStart hook, merged with any hooks already there. |
| `CLAUDE.md` | A marked Midgard section: how to log and publish an entry, and never to edit Memory files. |

These files are for Claude Code. To use Antigravity or Gemini CLI in the repo as well, add `--agents all`, which also writes `.agents/`, `.gemini/settings.json` and a Midgard section in `AGENTS.md`. If `CLAUDE.md` and `AGENTS.md` are the same file, it keeps the Claude section.

Commit the kit and merge it into the branch your cloud sessions start from. `onboard` is safe to rerun.

You can do all of this from a cloud session too, with no local clone. Start a session on the project repo and say:

> Set up Midgard for this repo as project my-app. The steps are in you/midgard: _system/prompts/onboard-repo.md.

## 4. A cloud session

1. **Start.** The hook clones the vault and loads the global memory, the project memory and recent threads.
2. **Each task.** A cloud sandbox can stop without warning, so there's no end-of-session hook. Instead, the repo's CLAUDE.md asks Claude to write the thread entry before its final message for each task, then run:
   ```
   python3 ~/.midgard-vault/_system/midgard.py publish <file>
   ```
   `publish` commits the one file from a temporary worktree, retries if another session pushed first, and verifies the note at the remote. The original checkpoint is available locally if a publish fails.
3. Within about 5 minutes, the sync computer pulls the entry and it appears in Obsidian.

## If the clone fails

Some setups only let a cloud session reach the repos attached to it. If the session reports that Midgard isn't loaded, add your memory repo to the session and say "load Midgard". The repo's CLAUDE.md tells Claude what to do from there.
