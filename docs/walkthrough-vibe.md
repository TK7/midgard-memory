# Walkthrough: local Vibe (Mistral)

Midgard supports Mistral's [Vibe](https://github.com/mistralai/vibe) CLI through Vibe's native hooks and directory-form skills. Claude Code and Vibe can share one Obsidian vault: project registration, thread files, redaction, daily notes, reviews, and the GitHub bridge use the same code and formats.

**Scope:** Vibe hooks execute on the local machine. Remote Vibe targets are not supported by this integration.

## 1. Initialize the vault

Copy `vault/` to your Obsidian folder, open it as a vault, and run this once from that folder:

```
python _system/install.py --init
```

Use `python3` instead of `python` if your Mac or Linux installation requires it. On Windows, install `tzdata` if your Python does not include timezone data.

## 2. Install or remove Vibe support

```
python _system/install.py                 # Claude, unchanged
python _system/install.py --mistral       # Vibe
python _system/install.py --mistral --reviews
python _system/install.py --mistral --uninstall
```

The Mistral installer targets `$VIBE_HOME`, defaulting to `~/.vibe`. It adds a marked block to `hooks.toml`, adds a marked block to `AGENTS.md`, and installs three owned skill directories. Rerunning it is idempotent. Existing settings and unowned skill files are preserved; uninstall removes only Midgard-owned additions and does not touch Claude, the shared `git-sync` job or the vault.

If the CLI is not on `PATH`, provide its location:

```
python _system/install.py --mistral --vibe-cli /path/to/vibe
```

Midgard does not choose a Vibe model by default. To pin one for summaries and scheduled reviews:

```
python _system/install.py --mistral --vibe-model <model>
```

The Claude `summary_model` value (including its `sonnet` default) is never passed to Vibe.

## 3. Register a project

Start Vibe in a repository with a git remote and run:

```
/midgard-register-project my-app
```

Or run this from the repository root:

```
python <vault>/_system/midgard.py register my-app
```

Both update `Projects/_registry.md` and create `Projects/my-app/Memory.md` if needed. The mapping takes effect in the next session.

## 4. What happens during a session

### Start

The `session_start` hook (`midgard.py session-start --agent mistral`) works out the project from the repo's git remote. It adds the Midgard context to your first message: the vault path, the project, the session id, the thread log file for checkpoints, the global `Memory.md`, the project's `Memory.md`, and the Decisions and Open items from the last 3 threads.

### During the session

Vibe loads the marked `AGENTS.md` block, which lists the Midgard skills. `/midgard-log [title]` writes a checkpoint to the thread log; the session-end summary replaces it, so nothing is lost if you keep working.

### End

The `session_end` hook (`midgard.py session-end --agent mistral`) queues a detached job, which keeps running after Vibe quits. The job reads the session from `$VIBE_HOME/logs/session/unified/<session id>/`, redacts secrets, sends the digest to `vibe -p`, and writes the thread file with `agent: mistral` in the frontmatter. Sessions with fewer than 2 prompts and no edits are skipped, and Vibe doesn't run the hook after a crash or a kill. Errors go to `~/.midgard/midgard.log` and never break the session.

## 5. Weekly review

`python _system/install.py --mistral --reviews` schedules `midgard.py review --agent mistral --vibe <cli>` on the configured day and time (launchd, Task Scheduler or cron). It gets its own `review-mistral` job, so a review scheduled for Claude is left alone; schedule reviews for one agent only unless you want both. Headless Vibe can edit files but not run commands here, so Midgard collects the review data beforehand and archives old daily notes afterwards. The review is told to write only under `Reviews/`. Apply the approved items in Vibe with `/midgard-promote`.

## What was checked

The integration was run with Vibe 3.2.9 on Linux against a local stand-in for the model: context loading, a file edit, the session-end summary, a resumed session, a skill, and a review. It hasn't been run on macOS or Windows, or with Mistral's own models. The automated tests replace the `vibe` CLI and use the same session format.
