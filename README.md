# Midgard

**Long-term memory for coding agents (Claude Code, Codex, Gemini CLI, Antigravity, Kimi Code, Mistral's Vibe, and more), kept in an Obsidian vault you own.**

Every coding agent session starts from zero. Midgard gives each session the context it needs: your standing preferences, what this project is and how it's built, and what was decided and left open last time. Every session also leaves a short, readable entry behind. It's all plain Markdown in an Obsidian vault, so you can read it, edit it, search it and keep it forever.

```
                    ┌──────────────── Obsidian vault ("Midgard") ────────────────┐
 session starts ──▶ │ Memory.md               global tenets (always loaded)      │
   hook loads:      │ Projects/<name>/Memory.md   this project's purpose & rules │
                    │ Daily/…                 last 3 threads: decisions, open items│
                    └──────────────────────────────────────────────────────────────┘
 session ends   ──▶  a summary is written to Daily/2026-03-02/<project>-<agent>-<session>.md
   (or /log)         and listed in that day's note
 every week     ──▶  a review proposes which tenet candidates become tenets;
                     you tick boxes, then apply them
```

## What you get

- **Session memory with no copy-pasting.** A `SessionStart` hook loads the global tenets, the current project's memory, and recent decisions and open items for Claude Code, Codex, Gemini CLI, Antigravity, Kimi Code, and Mistral's Vibe. The project is detected from the repo's git remote.
- **Automatic or explicit session logs.** Claude Code and Gemini CLI summarize finished sessions in the background via a configurable CLI backend (`claude`, `gemini`, `auto`, or custom backends in `config.json`). Codex, Kimi Code and Vibe sessions are summarized with their own CLIs (`codex exec`, `kimi -p`, `vibe -p`). Antigravity uses explicit `/log` (`midgard-log` skill) and end-of-task logging. Common secret formats are redacted first.
- **One file per session, conflict-safe across agents.** Each session writes its own file, named after the agent and session, never another session's file. Each day's thread list is a generated file that the daily note embeds; cloud/remote sessions only publish thread files and never edit daily notes directly.
- **Curated, not bloated.** Agents never edit your Memory files on their own. They propose tenet candidates, a weekly review turns them into checkboxes, and you approve what sticks. A quarterly review looks for contradictions, unused tenets and duplicates. Files have line caps.
- **Works in cloud and remote sessions.** A multi-agent repo kit (`.claude/`, `.agents/`, `.gemini/`, `CLAUDE.md`, `AGENTS.md`) lets cloud sessions use an attached vault repo or clone it from GitHub, load context, and publish thread entries back. One computer syncs the vault with GitHub every 5 minutes.
- **Plain files, standard library.** Python 3.10+, no dependencies. The test suite runs on macOS, Windows and Linux.

## Quick start with Claude Code

1. Copy the `vault/` folder from this repo to where you keep Obsidian vaults, and open it in Obsidian.
2. In a terminal, from the vault folder:
   ```
   python3 _system/install.py --init               # your name, the GitHub repo for the vault, timezone
   python3 _system/install.py --target all         # wires Claude Code, Gemini CLI, and Antigravity
   # or pick specific agents: --target claude | --target gemini,antigravity
   python3 _system/install.py --kimi               # wires Kimi Code
   python3 _system/install.py --mistral            # wires Mistral's Vibe
   ```
   On Windows, use `python` instead of `python3`.
3. In each project repo, register it: `python3 <vault>/_system/midgard.py onboard my-app --repo .` For local-only use, `register my-app` is enough.
4. Start a session in that repo and ask *"What Midgard project is this?"*

Full guide: **[docs/quickstart.md](docs/quickstart.md)**. Kimi-specific setup: **[docs/walkthrough-kimi.md](docs/walkthrough-kimi.md)**. Vibe-specific setup: **[docs/walkthrough-vibe.md](docs/walkthrough-vibe.md)**.

For Codex on the computer that holds your vault, see the [local Codex walkthrough](docs/walkthrough-codex.md). You can point a checkout of Midgard at an existing vault while keeping its scripts in place.

If several computers share the vault, choose one to [maintain the daily index](docs/sync-options.md#daily-index-ownership). With one computer there is nothing to set up.

## Docs

| | |
| --- | --- |
| [Quickstart](docs/quickstart.md) | Install in about 10 minutes |
| [Walkthrough: local Claude Code](docs/walkthrough-local.md) | Mac, Windows, Linux: hooks, `/log`, what a session leaves behind |
| [Walkthrough: local Codex](docs/walkthrough-codex.md) | Connect the Codex CLI or desktop app to a new or existing vault |
| [Walkthrough: local Kimi Code](docs/walkthrough-kimi.md) | Local CLI/Desktop hooks, skills, wire transcripts, and reviews |
| [Walkthrough: local Vibe (Mistral)](docs/walkthrough-vibe.md) | Wiring Vibe hooks, skills, and what a Vibe session leaves behind |
| [Walkthrough: Claude Code on the web](docs/walkthrough-cloud.md) | The GitHub bridge and the repo kit |
| [Walkthrough: reviews and `/promote`](docs/walkthrough-reviews.md) | Turning tenet candidates into tenets |
| [Walkthrough: adding projects](docs/walkthrough-projects.md) | `onboard`, the registry, project memory |
| [Sync options](docs/sync-options.md) | Obsidian Sync, git-only, and others |
| [Design decisions](docs/design.md) | Why it works this way |
| [Privacy and secrets](docs/privacy.md) | What's stored, what's redacted, what leaves your computer |
| [Troubleshooting](docs/troubleshooting.md) | When something doesn't load or log |

## Status

Version 0.2. Midgard supports local Claude Code, local Kimi Code CLI/Desktop and Mistral's Vibe, plus Claude Code on the web through the GitHub bridge. Kimi remote targets are not supported: Kimi hooks run on the local carrier. Other sync setups are covered in [sync options](docs/sync-options.md). Issues and pull requests are welcome; see [CONTRIBUTING](CONTRIBUTING.md).

## Credit

Created by Jay Nerger ([TK7](https://github.com/TK7)). The idea of an Obsidian vault as a second brain for Claude was inspired by Jiradett Kerdsri's article ["My Brain Is a Markdown File: How I Use Obsidian + Claude as a Second Mind"](https://jiradett.medium.com/my-brain-is-a-markdown-file-how-i-use-obsidian-claude-as-a-second-mind-ead7737635e2).

MIT licensed; see [LICENSE](LICENSE).
