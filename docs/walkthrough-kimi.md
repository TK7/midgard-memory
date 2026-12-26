# Walkthrough: local Kimi Code

Midgard supports the local Kimi Code CLI and Desktop app through Kimi's native hooks and directory-form skills. Claude Code and Kimi Code can share one Obsidian vault: project registration, thread files, redaction, daily notes, reviews, and the GitHub bridge use the same code and formats.

**Scope:** Kimi hooks execute on the local carrier. Remote Kimi targets are not supported by this integration.

## 1. Initialize the vault

Copy `vault/` to your Obsidian folder, open it as a vault, and run this once from that folder:

```
python _system/install.py --init
```

Use `python3` instead of `python` if your Mac or Linux installation requires it. On Windows, install `tzdata` if your Python does not include timezone data.

## 2. Install or remove Kimi support

```
python _system/install.py                 # Claude, unchanged
python _system/install.py --kimi          # Kimi
python _system/install.py --kimi --reviews
python _system/install.py --kimi --uninstall
```

The Kimi installer targets `$KIMI_CODE_HOME`, defaulting to `~/.kimi-code`. It merges a marked hook block into `config.toml`, adds a marked block to `AGENTS.md`, and installs three owned skill directories. Rerunning it is idempotent. Existing settings and unowned skill files are preserved; uninstall removes only Midgard-owned additions and does not touch Claude or the vault.

If the CLI is not on `PATH`, provide its location:

```
python _system/install.py --kimi --kimi-cli /path/to/kimi
```

Midgard does not choose a Kimi model by default. To pin one for summaries and scheduled reviews:

```
python _system/install.py --kimi --kimi-model <model>
```

The Claude `summary_model` value (including its `sonnet` default) is never passed to Kimi.

## 3. Register a project

Start Kimi in a repository with a git remote and run:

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

The hook returns `hookSpecificOutput.additionalContext` containing:

- global `Memory.md` tenets
- the current project's `Memory.md`, selected through the git-remote registry
- Decisions and Open items from the three most recent project threads
- the session id and checkpoint path

The global `AGENTS.md` block also explains that Memory files are review-controlled and lists the available skills.

### Stop

Kimi supplies the main agent's `transcript_path` on Stop. Midgard caches that path and the working directory under `~/.midgard/kimi-sessions/`. Subagent Stop events and child processes started by Midgard are ignored.

### SessionEnd

Midgard uses the supplied or cached transcript path. If neither is available, it searches:

```
$KIMI_CODE_HOME/sessions/*/<session-id>/agents/main/wire.jsonl
```

It then queues a detached summary job so the hook can return immediately. Errors go to `~/.midgard/midgard.log`.

## 5. How wire transcripts become entries

The `wire.jsonl` parser reads user prompts, visible assistant text, and tool calls. It deduplicates prompts that appear in both prompt and message records and collects edited paths from `file_path`, `notebook_path`, or `path`.

Reasoning (`think`) parts, injected/system messages, usage and model bookkeeping, and subagent journals are not included in the summary digest. As with Claude, only the latest stretch of work is summarized when a resumed session contains a pause longer than six hours.

The summarizer runs:

```
kimi -p --stdin --output-format text
```

It adds `--model <model>` only when one was configured. Kimi's paragraph bullets are normalized before the shared strict `TITLE` / `SLUG` / `---BODY---` parser runs. The digest is redacted before invocation. If the CLI call or parsing fails, Midgard still writes a basic `auto-fallback` entry with the first prompt and touched files.

Sessions with fewer than two user prompts and no file edits are skipped unless they replace an existing checkpoint.

## 6. Kimi skills

| Skill | Purpose |
| --- | --- |
| `/skill:midgard-log [optional title]` | Write a checkpoint for the current thread |
| `/skill:midgard-promote [review file]` | Apply ticked items from an open review |
| `/skill:midgard-register-project <project-name>` | Map the current repo to a Midgard project |

The skills use the same templates, caps, review rules, and redaction contract as their Claude command counterparts.

## 7. Scheduled reviews

`python _system/install.py --kimi --reviews` schedules the vault's weekly review with `review --agent kimi`, as its own `review-kimi` job. It doesn't replace a review already scheduled for Claude, so schedule reviews for one agent only unless you want both. Quarterly checks run as part of the same review flow when due. Kimi receives only its own CLI flags; Claude's permission and allowed-tool flags are not used.

## 8. Troubleshooting

Start with `~/.midgard/midgard.log`. Confirm that `config.toml` contains all three Midgard hooks, that the session used the expected `KIMI_CODE_HOME`, and that the CLI path in the SessionEnd hook is valid. An `auto-fallback` entry means transcript discovery and parsing succeeded but the Kimi summary call did not.

See [troubleshooting](troubleshooting.md) for project-registration, missing-entry, and scheduling checks.
