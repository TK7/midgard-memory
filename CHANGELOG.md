# Changelog

## Unreleased

- Native Mistral Vibe integration: `install.py --mistral` wires Vibe hooks (`hooks.toml`), `AGENTS.md`, and three skills under `$VIBE_HOME` (`~/.vibe`); `midgard.py` gains `--agent mistral` for session hooks, Vibe session parsing, `vibe -p` summaries and reviews, and an `agent:` field on non-Claude threads.

## 0.2.0 — Kimi Code integration

- Native local Kimi Code CLI/Desktop installer with marked TOML hooks, `AGENTS.md` instructions, and three `/skill:midgard-*` skills. Installation and uninstall are independent of Claude and honor `KIMI_CODE_HOME`.
- SessionStart context, Stop transcript caching, SessionEnd discovery of Kimi's main-agent `wire.jsonl`, and the shared detached summary queue.
- Kimi wire parsing with prompt deduplication, visible-text and edited-file extraction, latest-work-window handling, redaction, and filtering of reasoning, injected messages, bookkeeping, and subagent events.
- Kimi summaries via `kimi -p --stdin` and scheduled reviews via `review --agent kimi`, with optional explicit model selection and no inherited Claude model or permission flags.
- Kimi installation, privacy, design, troubleshooting, and walkthrough documentation, plus deterministic fixture and CLI-stub test coverage.

## 0.1.0 — first public release

- Session memory for Claude Code: global tenets, project memory, and recent decisions and open items loaded at session start.
- Automatic session entries via a detached `claude -p` summary, with secret redaction and a fallback entry.
- One file per session, embedded in daily notes. Resumed sessions are dated by their latest stretch of work.
- Weekly and quarterly reviews with checkbox proposals; `/promote` applies approved items, with line caps and an archive of retired tenets.
- Claude Code on the web: repo kit, `publish`, and a GitHub bridge with one sync computer and git data kept outside the vault.
- Git-only mode for setups without a sync service.
- Installer for macOS, Windows and Linux: hooks, commands, and scheduled sync and review jobs.
- Test suite on all three systems.

Created by Jay Nerger (TK7).
