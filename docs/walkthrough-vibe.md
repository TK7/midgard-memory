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

The Mistral installer targets `$VIBE_HOME`, defaulting to `~/.vibe`. It merges a marked hook block into `config.toml`, adds a marked block to `AGENTS.md`, and installs three owned skill directories. Rerunning it is idempotent. Existing settings and unowned skill files are preserved; uninstall removes only Midgard-owned additions and does not touch Claude or the vault.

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
/skill:midgard-register-project my-app
```

Or run this from the repository root:

```
python <vault>/_system/midgard.py register my-app
```

Both update `Projects/_registry.md` and create `Projects/my-app/Memory.md` if needed. The mapping takes effect in the next session.

## 4. What happens during a session

### SessionStart

The SessionStart hook (`midgard.py session-start --agent mistral`) works out the project from the repo's git remote and prints the Midgard context: the vault path, the project, the session id, the thread log file for checkpoints, the global `Memory.md`, the project's `Memory.md`, and the Decisions and Open items from the last 3 threads.

### During the session

Vibe loads the marked `AGENTS.md` block, which imports the global `Memory.md` and lists the Midgard skills. `/skill:midgard-log [title]` writes a checkpoint to the thread log; the session-end summary replaces it, so nothing is lost if you keep working.

### Stop and SessionEnd

The Stop hook (`midgard.py session-stop --agent mistral`) caches the main agent's transcript path under `~/.midgard/vibe-sessions/`. The SessionEnd hook (`midgard.py session-end --agent mistral`) finds the transcript — from the hook payload, the Stop cache, or `$VIBE_HOME/sessions/*/<session_id>/transcript.jsonl` — and queues a detached job. The job parses the Vibe `transcript.jsonl`, redacts secrets, sends the digest to `vibe -p --stdin`, and writes the thread file with `agent: mistral` in the frontmatter. Sessions with fewer than 2 prompts and no edits are skipped. Errors go to `~/.midgard/midgard.log` and never break the session.

## 5. Weekly review

`python _system/install.py --mistral --reviews` schedules `midgard.py review --agent mistral --vibe <cli>` on the configured day and time (launchd, Task Scheduler or cron). The review runs through `vibe -p` and only writes under `Reviews/`. Apply the approved items in Vibe with `/skill:midgard-promote`.

## Verification boundary

The test suite covers installation, hook wiring, transcript parsing, summarizer invocation and review flags with a stubbed `vibe` binary. A live Vibe session was not run in CI.
