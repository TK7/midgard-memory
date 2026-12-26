# Quickstart

About 10 minutes. You need [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) or [Vibe](https://github.com/mistralai/vibe) (Mistral's CLI), [Obsidian](https://obsidian.md), Python 3.10 or newer, and git.

> On Windows, use `python` wherever this guide says `python3`, and run `pip install tzdata` once so timezones work.

## 1. Create the vault

1. Download or clone this repo.
2. Copy its `vault/` folder to where you keep vaults and rename it if you like (for example `~/Obsidian/Midgard`). The rest of the docs call this folder "the vault".
3. In Obsidian, choose **Open folder as vault** and pick it.

## 2. Tell Midgard who you are

From the vault folder:

```
python3 _system/install.py --init
```

It asks three questions. You can also pass them as flags: `--owner "Alex" --memory-repo alex/midgard --timezone America/Chicago`.

- **Name**: how the agent refers to you in prompts and reviews.
- **Memory repo**: a *private* GitHub repo for the vault, as `owner/name`. You only need it for Claude Code on the web or the GitHub bridge, and you can leave it blank for now.
- **Timezone**: an IANA name. Entries are dated in this timezone even when a cloud session runs on UTC.

This writes `_system/config.json` and fills your settings into the vault's prompts and templates. Run it once, on one computer.

## 3. Wire a local coding agent

Use the installer for the host you want. The two modes are independent and can live on the same computer.

```
python3 _system/install.py                 # Claude Code, unchanged
python3 _system/install.py --mistral       # Vibe (Mistral)
python3 _system/install.py --mistral --reviews
python3 _system/install.py --mistral --uninstall
```

### Claude Code files

The default installer changes three things under `~/.claude`, backing each file up first:

| File | What's added |
| --- | --- |
| `CLAUDE.md` | A marked block that imports the vault's `Memory.md` |
| `settings.json` | A SessionStart hook (loads project memory) and a SessionEnd hook (writes the session entry) |
| `commands/` | `/log`, `/promote`, `/register-project` |

### Vibe (Mistral) files

`--mistral` changes files under `$VIBE_HOME`, or `~/.vibe` when that variable is not set:

| File | What's added |
| --- | --- |
| `config.toml` | A marked block containing SessionStart, Stop, and SessionEnd hooks |
| `AGENTS.md` | A marked block with vault rules and skill names |
| `skills/` | `midgard-log`, `midgard-promote`, and `midgard-register-project` |

If Vibe is not on `PATH`, pass `--vibe-cli /path/to/vibe`. Midgard otherwise lets Vibe choose its model; pass `--vibe-model <model>` only when you want to pin one. Claude's `summary_model` default is never sent to Vibe.

Repeat the relevant installer on every computer that uses the agent. Rerun it after updating Midgard. `--dry-run` shows what would change, and each mode's `--uninstall` removes only that host's Midgard-owned additions. Existing unowned configuration and skill-name collisions are left alone.

See the [Vibe walkthrough](walkthrough-vibe.md) for the complete hook and transcript lifecycle.

## 4. Register a project

From inside a project repo (it needs a git remote):

```
python3 ~/Obsidian/Midgard/_system/midgard.py onboard my-app --repo .
```

This maps the repo's remote to `my-app` in `Projects/_registry.md`, creates `Projects/my-app/Memory.md`, and adds the [repo kit](walkthrough-cloud.md#the-repo-kit) for Claude Code on the web. If you only use local Claude Code or Vibe, `midgard.py register my-app` is enough.

In Vibe, you can instead run `/skill:midgard-register-project my-app` after starting a session in the repo.

Open `Projects/my-app/Memory.md` in Obsidian and write two or three lines under **Purpose**.

## 5. Try it

Start your configured agent in the repo and ask:

> What Midgard project is this?

It should name `my-app` and know its purpose. Do a small task, then exit. About a minute later, open today's note in `Daily/`: the session is there, with Goal, Done, Decisions, Open items, Files touched and Tenet candidates.

## Next

- Use more than one computer? See [sync options](sync-options.md).
- Use Claude Code on the web? See the [cloud walkthrough](walkthrough-cloud.md).
- Set up the weekly review: `python3 _system/install.py --reviews` for Claude or `python3 _system/install.py --mistral --reviews` for Vibe, then read the [reviews walkthrough](walkthrough-reviews.md).
