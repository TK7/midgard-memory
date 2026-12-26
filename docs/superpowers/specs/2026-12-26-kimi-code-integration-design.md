# Kimi Code integration design

Date: 2026-12-26
Status: approved architecture, data flow, and verification design; pending implementation

## Goal

Add full local Kimi Code CLI/Desktop parity to Midgard while preserving the existing Claude Code behavior and one shared Obsidian vault. Kimi support includes startup context, automatic session summaries, manual checkpoints, project registration, and optional scheduled reviews.

Remote Kimi environments are out of scope. Kimi hooks run on the local carrier, not the remote target, so the Claude cloud repo-kit model cannot be reused faithfully.

## Chosen approach

Extend the existing standard-library Python tools with host-specific adapters. Keep the vault layout, project registry, thread schema, redaction, latest-work-window logic, GitHub bridge, and review prompts shared. Isolate differences in installer configuration, lifecycle handling, transcript parsing, CLI invocation, and agent skills.

A separate wrapper implementation would duplicate orchestration. An MCP memory service would add a long-running process and still require lifecycle hooks for automatic logging. Neither is necessary for this release.

## Installer and configuration

`python _system/install.py --kimi` installs Kimi support independently of the default Claude installer. `--kimi --uninstall` removes only the Kimi integration. Existing commands retain their current defaults.

The Kimi installer:

- resolves `$KIMI_CODE_HOME`, defaulting to `~/.kimi-code`;
- adds or replaces a marked `[[hooks]]` block in `config.toml`;
- adds a marked Midgard block to global `AGENTS.md`;
- installs directory-form skills named `midgard-log`, `midgard-promote`, and `midgard-register-project`;
- preserves unrelated providers, models, hooks, instructions, and skills;
- creates backups before overwriting existing files and is idempotent;
- accepts an optional Kimi CLI path and summary model, with hidden directory overrides for tests.

The TOML block is appended at end of file so no subsequent top-level setting can accidentally become part of a hook table. Only Midgard's marked block is rewritten. Kimi-specific skills use `<!-- midgard -->` ownership markers and are never used to overwrite unrelated files.

Running both the default installer and `--kimi` enables both hosts against the same vault. No repository-local hook kit is required for local Kimi sessions because Kimi hook rules are user-level.

## Lifecycle and data flow

### Session start

A `SessionStart` hook matching `startup|resume` invokes `midgard.py session-start --agent kimi`. The existing project detection uses the repository's normalized `origin` remote and `Projects/_registry.md`.

Kimi's `hookSpecificOutput.additionalContext` receives:

- global tenets from `Memory.md`;
- the current project's `Memory.md`;
- decisions and open items from recent project threads;
- session id, project name, and checkpoint path;
- the rule that durable tenets are proposed rather than edited directly.

Claude retains its existing global-memory import and context behavior.

### During the session

A `Stop` hook invokes `midgard.py session-stop --agent kimi`. For the main agent only, it caches the session id, working directory, and `transcript_path` under Midgard's state directory. Subagent stop events are ignored. Repeated stop events overwrite a small per-session state file; they do not create thread entries.

`/skill:midgard-log` writes a checkpoint using the existing thread template and daily-note rebuild command. The other skills expose project registration and review promotion through Kimi's documented `/skill:` interface.

### Session end

A `SessionEnd` hook matching `exit|archive` invokes `midgard.py session-end --agent kimi`. It resolves the transcript in this order:

1. a `transcript_path` supplied directly by the hook payload;
2. the path cached by `Stop`;
3. `$KIMI_CODE_HOME/sessions/*/<session-id>/agents/main/wire.jsonl`.

The hook queues a detached job and returns immediately. If no transcript can be found, it records a diagnostic in `~/.midgard/midgard.log` and exits without blocking the host. Summarizer child sessions inherit the existing recursion guard.

## Kimi transcript adapter

Kimi's `agents/main/wire.jsonl` is an event journal, not Claude's message-oriented JSONL. The adapter recognizes it by filename and official event shapes.

It extracts:

- real user prompts from `turn.prompt` with user or missing origin, plus legacy user `context.append_message` records;
- visible assistant text from `context.append_loop_event` where `event.type` is `content.part` and `part.type` is `text`;
- legacy assistant messages when present, without repeating identical event-derived text;
- tool activity from `tool.call`, with edited or written paths collected as files touched;
- timestamps from epoch-millisecond `time` fields, with legacy timestamp support.

It deduplicates the prompt's `turn.prompt` and `context.append_message` representations. It ignores injected/system-originated user messages, `think` parts, usage records, model requests, compaction bookkeeping, and subagent journals. Existing latest-stretch selection, digest limits, secret redaction, short-session skipping, and fallback summaries then apply unchanged.

## Summarization and reviews

Claude continues to use `claude -p` with its existing flags. Kimi uses `kimi -p --stdin --output-format text`, passing the summary instructions and redacted digest together on stdin. A Kimi model flag is emitted only when explicitly configured; Claude's `sonnet` default is never sent to Kimi.

Kimi plain-text paragraph bullets are normalized before parsing the existing `TITLE`, `SLUG`, and `---BODY---` contract. A missing or failing Kimi CLI produces the same redacted basic fallback entry as Claude.

`midgard.py review --agent kimi` uses the Kimi CLI and existing review prompt. The installer can schedule this form when `--kimi --reviews` is requested. Review write restrictions remain prompt-level instructions, as they are for the current Claude implementation.

## Thread and vault compatibility

The thread schema gains no host-specific required fields. Existing `logged_by` values remain valid, and both hosts write one file per session into the same `Daily/YYYY-MM-DD/` folders. Existing Obsidian embeds, recent-thread loading, weekly reviews, quarterly reviews, archiving, and GitHub synchronization require no format migration.

The local vault copy inspected during design contains Markdown system resources but no `_system/config.json`, `_system/install.py`, or `_system/midgard.py`. Implementation and tests will modify only the cloned public repository in the task workspace, not the local Obsidian vault.

## Error handling and security

- Hook errors are recorded in Midgard's log and do not interrupt the host.
- Existing secret redaction runs before both model summarization and vault writes.
- Thinking/reasoning content and system injections are not sent to the summary model.
- The summarizer's recursion guard covers start, stop, and end hooks.
- Existing unrelated configuration is preserved byte-for-byte outside managed blocks where practical.
- No real account credentials, private vault threads, or live configuration are used in tests.
- No support is claimed for Kimi remote targets or versions lacking the required hook payload/context capabilities.

## Verification

Add tests for:

- Kimi installation into a TOML file containing unrelated provider and hook settings;
- rerun idempotence and independent uninstall;
- global `AGENTS.md` and all three skills;
- startup context including global and project memory;
- main-agent stop caching and subagent exclusion;
- end-to-end Stop → SessionEnd → detached fallback entry;
- official-layout transcript discovery when no cached path exists;
- Kimi event parsing, prompt deduplication, injection/reasoning filtering, file extraction, timestamps, and redaction;
- stubbed Kimi CLI output normalization and optional model arguments;
- recursion guards for all Kimi hooks;
- Windows command quoting through the existing cross-platform test suite.

Run the complete existing and new pytest suite. Use official Kimi event shapes and a stub CLI for deterministic verification. A live authenticated Kimi session is not required for the code-level acceptance tests; any lack of live CLI verification must be stated explicitly in the final handoff.

## Documentation and release notes

Update the README, quickstart, design notes, privacy/troubleshooting guidance, vault specification, and changelog. Add a Kimi local walkthrough covering installation, lifecycle behavior, `/skill:` commands, limitations, and diagnostics. Keep Claude cloud documentation distinct from Kimi local support.
