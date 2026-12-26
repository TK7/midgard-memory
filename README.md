# Midgard

**Long-term memory for Claude Code, local Codex and Kimi Code, kept in an Obsidian vault you own.**

Every coding-agent session starts from zero. Midgard gives each session the context it needs: your standing preferences, what this project is and how it's built, and what was decided and left open last time. Every session also leaves a short, readable entry behind. It's all plain Markdown in an Obsidian vault, so you can read it, edit it, search it and keep it forever.

```
                    ┌──────────────── Obsidian vault ("Midgard") ────────────────┐
 session starts ──▶ │ Memory.md               global tenets (always loaded)      │
   hook loads:      │ Projects/<name>/Memory.md   this project's purpose & rules │
                    │ Daily/…                 last 3 threads: decisions, open items│
                    └──────────────────────────────────────────────────────────────┘
 session ends   ──▶  a summary is written to Daily/2026-03-02/<project>-<client>-<session>.md
                     and listed in that day's note
 every week     ──▶  a review proposes which tenet candidates become tenets;
                     you tick boxes, then apply them
```

## What you get

- **Session memory with no copy-pasting.** A SessionStart hook loads the global tenets, the current project's memory, and recent decisions and open items. The project is detected from the repo's git remote.
- **Automatic session logs.** When an eligible session ends, a detached process summarizes it with `claude -p`, `codex exec` or `kimi -p` into Goal / Done / Decisions / Open items / Files touched / Tenet candidates. Common secret formats are redacted first.
- **Local Claude Code, Codex and Kimi Code support.** Independent installers preserve each host's existing configuration. All hosts share the same vault, registry, thread format, review workflow, and GitHub bridge.
- **One file per session.** Claude Code, Codex and Kimi Code can checkpoint in parallel using separate files. Each day's thread list is a generated file that the daily note embeds.
- **Curated, not bloated.** Agents never edit your Memory files on their own. They propose tenet candidates, a weekly review turns them into checkboxes, and you approve what sticks. A quarterly review looks for contradictions, unused tenets and duplicates. Files have line caps.
- **Works with Claude Code on the web.** A small kit in each repo lets cloud sessions clone the vault from a private GitHub repo, load it, and push their entries back. One computer syncs the vault with GitHub every 5 minutes.
- **Plain files, standard library.** Python 3.10+, no runtime dependencies. The test suite runs on macOS, Windows and Linux.

## Quick start with Claude Code

1. Copy the `vault/` folder from this repo to where you keep Obsidian vaults, and open it in Obsidian.
2. In a terminal, from the vault folder:
   ```
   python _system/install.py --init      # your name, the GitHub repo for the vault, timezone
   python _system/install.py             # Claude Code, unchanged
   python _system/install.py --kimi      # or Kimi Code
   ```
   On macOS and Linux, use `python3` if that is how your Python 3 installation is exposed.
3. In each project repo, register it: `python <vault>/_system/midgard.py onboard my-app --repo .` For local-only use, `register my-app` is enough.
4. Start Claude Code or Kimi Code in that repo and ask *"What Midgard project is this?"*

Full guide: **[docs/quickstart.md](docs/quickstart.md)**. Kimi-specific setup: **[docs/walkthrough-kimi.md](docs/walkthrough-kimi.md)**.

For Codex on the computer that holds your vault, see the [local Codex walkthrough](docs/walkthrough-codex.md). You can point a checkout of Midgard at an existing vault while keeping its scripts in place.

If several computers share the vault, choose one to [maintain the daily index](docs/sync-options.md#daily-index-ownership). With one computer there is nothing to set up.

## Docs

| | |
| --- | --- |
| [Quickstart](docs/quickstart.md) | Install in about 10 minutes |
| [Walkthrough: local Claude Code](docs/walkthrough-local.md) | Mac, Windows, Linux: hooks, `/log`, what a session leaves behind |
| [Walkthrough: local Codex](docs/walkthrough-codex.md) | Connect the Codex CLI or desktop app to a new or existing vault |
| [Walkthrough: local Kimi Code](docs/walkthrough-kimi.md) | Local CLI/Desktop hooks, skills, wire transcripts, and reviews |
| [Walkthrough: Claude Code on the web](docs/walkthrough-cloud.md) | The GitHub bridge and the repo kit |
| [Walkthrough: reviews and `/promote`](docs/walkthrough-reviews.md) | Turning tenet candidates into tenets |
| [Walkthrough: adding projects](docs/walkthrough-projects.md) | `onboard`, the registry, project memory |
| [Sync options](docs/sync-options.md) | Obsidian Sync, git-only, and others |
| [Design decisions](docs/design.md) | Why it works this way |
| [Privacy and secrets](docs/privacy.md) | What's stored, what's redacted, what leaves your computer |
| [Troubleshooting](docs/troubleshooting.md) | When something doesn't load or log |

## Status

Version 0.2. Midgard supports local Claude Code and local Kimi Code CLI/Desktop, plus Claude Code on the web through the GitHub bridge. Kimi remote targets are not supported: Kimi hooks run on the local carrier. Other sync setups are covered in [sync options](docs/sync-options.md). Issues and pull requests are welcome; see [CONTRIBUTING](CONTRIBUTING.md).

## Credit

Created by Jay Nerger ([TK7](https://github.com/TK7)). The idea of an Obsidian vault as a second brain for Claude was inspired by Jiradett Kerdsri's article ["My Brain Is a Markdown File: How I Use Obsidian + Claude as a Second Mind"](https://jiradett.medium.com/my-brain-is-a-markdown-file-how-i-use-obsidian-claude-as-a-second-mind-ead7737635e2).

MIT licensed; see [LICENSE](LICENSE).
