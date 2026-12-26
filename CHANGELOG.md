# Changelog

## Unreleased

- Native Mistral Vibe integration: `install.py --mistral` wires Vibe hooks (`config.toml`), `AGENTS.md`, and three skills under `$VIBE_HOME` (`~/.vibe`); `midgard.py` gains `--agent mistral` for session hooks, Vibe `transcript.jsonl` parsing, `vibe -p` summaries and reviews, and an `agent:` field on non-Claude threads.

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
