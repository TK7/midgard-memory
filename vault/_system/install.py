#!/usr/bin/env python3
"""Set up Midgard on this computer. Safe to rerun.

    python3 install.py --init           first time only: owner name, memory repo, timezone
    python3 install.py                  wire Claude Code on this computer to the vault
    python3 install.py --client codex   wire local Codex to the vault
    python3 install.py --target all     wire Claude Code, Gemini CLI, and Antigravity
    python3 install.py --target gemini,antigravity   wire specific agents only
    python3 install.py --kimi           wire local Kimi Code CLI/Desktop instead
    python3 install.py --mistral        wire Mistral's Vibe CLI instead
    python3 install.py --git-sync URL   make this the one computer that syncs the vault with
                                        GitHub every 5 minutes (vault in a synced folder)
    python3 install.py --git-only       the vault is itself a git clone: sync it every 5 minutes
    python3 install.py --daily-index    make this computer responsible for the daily index
    python3 install.py --reviews        run the weekly review on a schedule with the configured backend, or the --kimi/--mistral agent
    python3 install.py --dry-run        show what would change
    python3 install.py --uninstall      remove Claude's wiring and the scheduled jobs (--target all:
                                        every --target agent; --kimi or --mistral: only that one)

On Windows use `python` instead of `python3`.

Targets:
  claude       ~/.claude/CLAUDE.md, settings.json hooks, commands/*.md
  gemini       ~/.gemini/GEMINI.md, settings.json hooks, commands/*.toml
  antigravity  ~/.gemini/config/plugins/midgard/ (plugin.json, hooks.json, rules/AGENTS.md, skills/)
Kimi mode touches config.toml, AGENTS.md, and skills/ under $KIMI_CODE_HOME (default ~/.kimi-code).
Mistral mode touches hooks.toml, AGENTS.md, and skills/ under $VIBE_HOME (default ~/.vibe).
Existing files are backed up before Midgard changes them.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
SYSTEM = VAULT / "_system"
SCRIPT = SYSTEM / "midgard.py"
START, END = "<!-- midgard:start -->", "<!-- midgard:end -->"
MARKER = "midgard"
CONFIG_PATH = SYSTEM / "config.json"
DEFAULT_CONFIG = {
    "owner_name": "",
    "memory_repo": "",
    "timezone": "",
    "summary_backend": "auto",
    "summary_model": "sonnet",
    "global_cap": 200,
    "project_cap": 150,
    "recent_threads": 3,
    "review_day": "sunday",
    "review_time": "18:40",
    "git_dir": "~/.midgard/git",
    "sync_host": "",
    "daily_index_host": "",
}
PLACEHOLDERS = ("{{OWNER}}", "{{MEMORY_REPO}}")
VALID_TARGETS = ("claude", "gemini", "antigravity")


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def owner() -> str:
    return load_config().get("owner_name") or "the vault owner"


def posix(p) -> str:
    return str(p).replace("\\", "/")


def q(p) -> str:
    return '"' + posix(p) + '"'


def backup(path: Path, dry: bool) -> None:
    if path.exists() and not dry:
        shutil.copy2(path, path.with_name(f"{path.name}.bak-midgard-{time.strftime('%Y%m%d-%H%M%S')}"))


def write(path: Path, text: str, dry: bool, label: str) -> None:
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == text:
        print(f"  unchanged  {label}")
        return
    print(f"  {'would write' if dry else 'wrote'}  {label}")
    if not dry:
        backup(path, dry)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def claude_md_block() -> str:
    return (f"{START}\n"
            "## Midgard memory\n"
            f"Global tenets, always loaded:\n@{posix(VAULT)}/Memory.md\n\n"
            f"The Midgard vault at {posix(VAULT)} holds per-project memory and daily thread logs. "
            "A SessionStart hook adds the current project's Memory.md plus recent decisions and open items. "
            f"Memory.md files change only through {owner()}'s weekly and quarterly reviews: "
            "durable rules go under Tenet candidates in the thread log instead.\n"
            f"{END}")


def strip_block(text: str) -> str:
    if START in text and END in text:
        pre, rest = text.split(START, 1)
        text = pre.rstrip() + "\n" + rest.split(END, 1)[1].lstrip()
    return text.strip() + "\n" if text.strip() else ""


def update_claude_md(claude_dir: Path, dry: bool, remove: bool) -> None:
    path = claude_dir / "CLAUDE.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = strip_block(text)
    if not remove:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + claude_md_block() + "\n"
    write(path, text, dry, posix(path))


def agents_md_block() -> str:
    return (f"{START}\n"
            "## Midgard memory\n"
            f"Global tenets, always loaded:\n@{posix(VAULT)}/Memory.md\n\n"
            f"The Midgard vault at {posix(VAULT)} holds per-project memory and daily thread logs. "
            "SessionStart, Stop, and SessionEnd hooks load context and capture the session transcript. "
            f"Memory.md files are review-controlled by {owner()}; durable rules go under Tenet candidates "
            "in the thread log instead.\n\n"
            "Available Midgard skills:\n"
            "- `/skill:midgard-log [optional title]` — checkpoint the current session.\n"
            "- `/skill:midgard-promote [review file]` — apply approved review items.\n"
            "- `/skill:midgard-register-project <project-name>` — register the current repository.\n"
            f"{END}")


def update_agents_md(kimi_dir: Path, dry: bool, remove: bool) -> None:
    path = kimi_dir / "AGENTS.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = strip_block(text)
    if not remove:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + agents_md_block() + "\n"
    write(path, text, dry, posix(path))


def vibe_agents_md_block() -> str:
    # Vibe doesn't expand @imports, so the session_start hook supplies the global Memory.md.
    return (f"{START}\n"
            "## Midgard memory\n"
            f"The Midgard vault at {posix(VAULT)} holds global tenets, per-project memory and daily thread logs. "
            "A hook adds the relevant memory to the first message of each session, and another logs the session "
            f"when it ends. Memory.md files are review-controlled by {owner()}; durable rules go under Tenet "
            "candidates in the thread log instead.\n\n"
            "Available Midgard skills:\n"
            "- `/midgard-log [optional title]` — checkpoint the current session.\n"
            "- `/midgard-promote [review file]` — apply approved review items.\n"
            "- `/midgard-register-project <project-name>` — register the current repository.\n"
            f"{END}")


def update_vibe_agents_md(vibe_dir: Path, dry: bool, remove: bool) -> None:
    path = vibe_dir / "AGENTS.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = strip_block(text)
    if not remove:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + vibe_agents_md_block() + "\n"
    write(path, text, dry, posix(path))


TOML_START, TOML_END = "# midgard:start", "# midgard:end"


def strip_toml_block(text: str) -> str:
    if TOML_START in text and TOML_END in text:
        pre, rest = text.split(TOML_START, 1)
        text = pre.rstrip() + "\n" + rest.split(TOML_END, 1)[1].lstrip()
    return text.rstrip() + "\n" if text.strip() else ""


def toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def update_kimi_config(kimi_dir: Path, kimi_cli, model: str, dry: bool, remove: bool) -> None:
    path = kimi_dir / "config.toml"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = strip_toml_block(text)
    if not remove:
        py = q(sys.executable)
        start = f"{py} {q(SCRIPT)} session-start --agent kimi"
        stop = f"{py} {q(SCRIPT)} session-stop --agent kimi"
        end = f"{py} {q(SCRIPT)} session-end --agent kimi"
        if kimi_cli:
            end += f" --kimi {q(kimi_cli)}"
        if model:
            end += f" --model {q(model)}"
        rows = [("SessionStart", "startup|resume", start, 15),
                ("Stop", None, stop, 15),
                ("SessionEnd", "exit|archive", end, 15)]
        block = [TOML_START]
        for event, matcher, command, timeout in rows:
            block += ["[[hooks]]", f"event = {toml_string(event)}"]
            if matcher:
                block += [f"matcher = {toml_string(matcher)}"]
            block += [f"command = {toml_string(command)}", f"timeout = {timeout}", ""]
        block += [TOML_END]
        text = (text.rstrip() + "\n\n" if text.strip() else "") + "\n".join(block) + "\n"
    write(path, text, dry, posix(path))


def hook_program(path) -> str:
    """Vibe runs hooks in PowerShell on Windows without Git Bash, where a quoted program name is just a string."""
    text = posix(path)
    return text if re.fullmatch(r"[\w./:~+-]+", text) else q(path)


def update_vibe_hooks(vibe_dir: Path, vibe_cli, model: str, dry: bool, remove: bool) -> None:
    config = vibe_dir / "config.toml"         # where an earlier version of this installer put its hooks
    if config.exists() and TOML_START in (text := config.read_text(encoding="utf-8")):
        write(config, strip_toml_block(text), dry, posix(config))
    path = vibe_dir / "hooks.toml"
    if remove and not path.exists():
        return
    text = strip_toml_block(path.read_text(encoding="utf-8")) if path.exists() else ""
    if not remove:
        if re.search(r"(?m)^\s*hooks\s*=", text):
            sys.exit(f"{path} defines hooks as one inline list, which can't be extended; "
                     "rewrite it as [[hooks]] tables and rerun.")
        start = f"{hook_program(sys.executable)} {q(SCRIPT)} session-start --agent mistral"
        end = f"{hook_program(sys.executable)} {q(SCRIPT)} session-end --agent mistral"
        if vibe_cli:
            end += f" --vibe {q(vibe_cli)}"
        if model:
            end += f" --model {q(model)}"
        block = [TOML_START]
        for name, event, command in (("midgard-memory", "session_start", start), ("midgard-log", "session_end", end)):
            block += ["[[hooks]]", f'name = "{name}"', f'type = "{event}"',
                      f"command = {toml_string(command)}", "timeout = 15", ""]
        block[-1] = TOML_END
        text = (text.rstrip() + "\n\n" if text.strip() else "") + "\n".join(block) + "\n"
    write(path, text, dry, posix(path))


def update_kimi_skills(kimi_dir: Path, dry: bool, remove: bool) -> None:
    update_skills(SYSTEM / "kimi-skills", kimi_dir, dry, remove)


def update_vibe_skills(vibe_dir: Path, dry: bool, remove: bool) -> None:
    update_skills(SYSTEM / "vibe-skills", vibe_dir, dry, remove)


def update_skills(source: Path, agent_dir: Path, dry: bool, remove: bool) -> None:
    for src_dir in sorted(source.iterdir()):
        if not src_dir.is_dir():
            continue
        src = src_dir / "SKILL.md"
        dest = agent_dir / "skills" / src_dir.name / "SKILL.md"
        existing = dest.read_text(encoding="utf-8") if dest.exists() else None
        if existing is not None and MARKER not in existing:
            print(f"  skipped    {posix(dest)} (exists and isn't Midgard's; rename it and rerun)")
            continue
        if remove:
            if existing is not None:
                print(f"  {'would remove' if dry else 'removed'}  {posix(dest)}")
                if not dry:
                    dest.unlink()
            continue
        text = (src.read_text(encoding="utf-8")
                .replace("{{VAULT}}", posix(VAULT))
                .replace("{{PYTHON}}", posix(sys.executable)))
        write(dest, text, dry, posix(dest))


def is_ours(group) -> bool:
    return "midgard.py" in json.dumps(group)


def update_settings(claude_dir: Path, claude_cli, model: str, dry: bool, remove: bool) -> None:
    path = claude_dir / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except json.JSONDecodeError as exc:
        sys.exit(f"{path} is not valid JSON ({exc}); fix it and rerun.")
    hooks = settings.setdefault("hooks", {})
    py = q(sys.executable)
    end_cmd = f"{py} {q(SCRIPT)} session-end --model {model}"
    if claude_cli:
        end_cmd += f" --claude {q(claude_cli)}"
    ours = {
        "SessionStart": {"matcher": "startup|resume|clear|compact",
                         "hooks": [{"type": "command", "timeout": 15,
                                    "command": f"{py} {q(SCRIPT)} session-start"}]},
        "SessionEnd": {"hooks": [{"type": "command", "command": end_cmd}]},
    }
    for event, group in ours.items():
        groups = [g for g in hooks.get(event, []) if not is_ours(g)]
        if not remove:
            groups.append(group)
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if not hooks:
        settings.pop("hooks", None)
    write(path, json.dumps(settings, indent=2) + "\n", dry, posix(path))


def update_commands(claude_dir: Path, dry: bool, remove: bool) -> None:
    dest_dir = claude_dir / "commands"
    for src in sorted((SYSTEM / "commands").glob("*.md")):
        dest = dest_dir / src.name
        existing = dest.read_text(encoding="utf-8") if dest.exists() else None
        if existing is not None and MARKER not in existing:
            print(f"  skipped    {posix(dest)} (exists and isn't Midgard's; rename it and rerun)")
            continue
        if remove:
            if existing is not None:
                print(f"  {'would remove' if dry else 'removed'}  {posix(dest)}")
                if not dry:
                    dest.unlink()
            continue
        text = (src.read_text(encoding="utf-8")
                .replace("{{VAULT}}", posix(VAULT))
                .replace("{{PYTHON}}", posix(sys.executable)))
        write(dest, text, dry, posix(dest))


def update_codex_hooks(path: Path, vault: Path, cli: str | None, model: str | None,
                       dry: bool, remove: bool) -> None:
    if remove and not path.exists():
        return
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
        hooks = settings.get("hooks", {})
        if not isinstance(hooks, dict):
            raise ValueError("hooks must be an object")
    except (AttributeError, ValueError) as exc:
        sys.exit(f"{path} is not a valid Codex hooks file ({exc}); fix it and rerun.")

    args = [sys.executable, str(SCRIPT), "--vault", str(vault)]
    for event, action, label in (("SessionStart", "session-start", "Loading Midgard memory"),
                                 ("SessionEnd", "session-end", "Queuing Midgard summary")):
        command = args + [action, "--client", "codex"]
        handler = {"type": "command", "timeout": 15 if event == "SessionStart" else 3, "statusMessage": label}
        group = {"hooks": [handler]}
        if event == "SessionStart":
            group["matcher"] = "startup|resume|clear|compact|fork"
        else:
            if cli:
                command += ["--codex", cli]
            if model:
                command += ["--model", model]
        if os.name == "nt":   # Codex's native Windows shell is PowerShell.
            handler["command"] = "& " + " ".join("'" + arg.replace("'", "''") + "'" for arg in command)
        else:
            handler["command"] = shlex.join(command)

        updated = []
        for existing in hooks.get(event, []):
            remaining = [h for h in existing.get("hooks", [])
                         if h.get("statusMessage") != label or "midgard.py" not in h.get("command", "")]
            if remaining or not existing.get("hooks"):
                updated.append({**existing, "hooks": remaining} if "hooks" in existing else existing)
        if not remove:
            updated.append(group)
        if updated:
            hooks[event] = updated
        else:
            hooks.pop(event, None)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    write(path, json.dumps(settings, indent=2) + "\n", dry, posix(path))


def _parse_command_md(src: Path) -> tuple[dict, str]:
    text = (src.read_text(encoding="utf-8")
            .replace("{{VAULT}}", posix(VAULT))
            .replace("{{PYTHON}}", posix(sys.executable)))
    meta, body = {}, text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for line in text[3:end].splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"\'')
            body = text[end + 4:].lstrip("\n")
    return meta, body


def _toml_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


# ---------------------------------------------------------------- Gemini CLI

def gemini_md_block() -> str:
    return (f"{START}\n"
            "## Midgard memory\n"
            f"Global tenets, always loaded:\n@{posix(VAULT)}/Memory.md\n\n"
            f"The Midgard vault at {posix(VAULT)} holds per-project memory and daily thread logs. "
            "A SessionStart hook adds the current project's Memory.md plus recent decisions and open items. "
            f"Memory.md files change only through {owner()}'s weekly and quarterly reviews: "
            "durable rules go under Tenet candidates in the thread log instead.\n"
            f"{END}")


def update_gemini_md(gemini_dir: Path, dry: bool, remove: bool) -> None:
    path = gemini_dir / "GEMINI.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    text = strip_block(text)
    if not remove:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + gemini_md_block() + "\n"
    write(path, text, dry, posix(path))


def update_gemini_settings(gemini_dir: Path, backend: str, cli, model: str, dry: bool, remove: bool) -> None:
    path = gemini_dir / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except json.JSONDecodeError as exc:
        sys.exit(f"{path} is not valid JSON ({exc}); fix it and rerun.")
    hooks = settings.setdefault("hooks", {})
    py = q(sys.executable)
    end_cmd = f"{py} {q(SCRIPT)} session-end --agent gemini --backend {backend}"
    if model and backend == "claude":
        end_cmd += f" --model {model}"
    elif model and backend != "auto":
        end_cmd += f" --model {model}"
    if cli:
        end_cmd += f" --cli {q(cli)}"
    ours = {
        "SessionStart": {
            "matcher": "startup|resume|clear",
            "hooks": [{
                "name": "midgard-session-start",
                "type": "command",
                "timeout": 15000,
                "command": f"{py} {q(SCRIPT)} session-start --agent gemini",
            }],
        },
        "SessionEnd": {
            "hooks": [{
                "name": "midgard-session-end",
                "type": "command",
                "command": end_cmd,
            }],
        },
    }
    for event, group in ours.items():
        groups = [g for g in hooks.get(event, []) if not is_ours(g)]
        if not remove:
            groups.append(group)
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if not hooks:
        settings.pop("hooks", None)
    write(path, json.dumps(settings, indent=2) + "\n", dry, posix(path))


def update_gemini_commands(gemini_dir: Path, dry: bool, remove: bool) -> None:
    dest_dir = gemini_dir / "commands"
    for src in sorted((SYSTEM / "commands").glob("*.md")):
        dest = dest_dir / f"{src.stem}.toml"
        existing = dest.read_text(encoding="utf-8") if dest.exists() else None
        if existing is not None and MARKER not in existing:
            print(f"  skipped    {posix(dest)} (exists and isn't Midgard's; rename it and rerun)")
            continue
        if remove:
            if existing is not None:
                print(f"  {'would remove' if dry else 'removed'}  {posix(dest)}")
                if not dry:
                    dest.unlink()
            continue
        meta, body = _parse_command_md(src)
        prompt_body = body.replace("$ARGUMENTS", "{{args}}").replace('"""', '\\"\\"\\"').strip()
        desc = _toml_escape(meta.get("description", f"Midgard {src.stem} command"))
        toml = f'# midgard\ndescription = "{desc}"\nprompt = """\n{prompt_body}\n"""\n'
        write(dest, toml, dry, posix(dest))


# ---------------------------------------------------------------- Antigravity plugin

def antigravity_agents_md() -> str:
    return (
        f"{START}\n"
        "# Midgard memory\n\n"
        f"Global tenets (always loaded):\n@[Midgard Global Memory]({posix(VAULT)}/Memory.md)\n\n"
        f"The Midgard vault at `{posix(VAULT)}` holds per-project memory and daily thread logs. "
        "A `SessionStart` hook loads the current project's `Memory.md` plus recent decisions and open items.\n\n"
        "## Logging rules (explicit / end-of-task)\n"
        "- Write or update this session's thread log when asked to log (use the `midgard-log` skill) "
        "or at the end of a substantial task.\n"
        f"- Follow `{posix(VAULT)}/_system/templates/thread.md`, set `agent: antigravity` and "
        "`logged_by: manual` (or `logged_by: cloud` in remote sessions).\n"
        f"- Locally, refresh today's daily note with `\"{posix(sys.executable)}\" \"{posix(SCRIPT)}\" daily`. "
        "In cloud/remote sessions, never edit `Daily/YYYY-MM-DD.md` — run `publish <file>` instead.\n"
        f"- Never edit any `Memory.md` directly. Durable rules go under `Tenet candidates` for {owner()}'s reviews.\n"
        "- Secret names are fine; secret values never go in the vault.\n"
        f"{END}\n"
    )


def update_antigravity_plugin(antigravity_dir: Path, dry: bool, remove: bool) -> None:
    plugin_dir = antigravity_dir / "plugins" / "midgard"
    if remove:
        if plugin_dir.exists():
            manifest = plugin_dir / "plugin.json"
            if manifest.exists() and MARKER in manifest.read_text(encoding="utf-8"):
                print(f"  {'would remove' if dry else 'removed'}  {posix(plugin_dir)}")
                if not dry:
                    shutil.rmtree(plugin_dir)
            else:
                print(f"  skipped    {posix(plugin_dir)} (exists and isn't Midgard's)")
        return

    manifest = {
        "name": "midgard",
        "description": "Midgard long-term memory vault integration (Obsidian)",
    }
    write(plugin_dir / "plugin.json", json.dumps(manifest, indent=2) + "\n", dry,
          posix(plugin_dir / "plugin.json"))

    py = q(sys.executable)
    hooks = {
        "midgard": {
            "SessionStart": [
                {
                    "type": "command",
                    "timeout": 15,
                    "command": f"{py} {q(SCRIPT)} session-start --agent antigravity",
                }
            ]
        }
    }
    write(plugin_dir / "hooks.json", json.dumps(hooks, indent=2) + "\n", dry,
          posix(plugin_dir / "hooks.json"))

    write(plugin_dir / "rules" / "AGENTS.md", antigravity_agents_md(), dry,
          posix(plugin_dir / "rules" / "AGENTS.md"))

    for src in sorted((SYSTEM / "commands").glob("*.md")):
        meta, body = _parse_command_md(src)
        skill_name = f"midgard-{src.stem}"
        desc = meta.get("description", f"Midgard {src.stem} workflow")
        skill_body = (body
                      .replace("$ARGUMENTS", "<arguments>")
                      .replace("logged_by: checkpoint", "logged_by: manual` and `agent: antigravity")
                      .replace("When the session ends, the automatic summary replaces this checkpoint, "
                               "so nothing is lost if you keep working.",
                               "Re-running this skill updates the same session's thread file.")
                      .strip())
        skill_md = (
            "---\n"
            f"name: {skill_name}\n"
            f"description: {json.dumps(desc)}\n"
            "---\n"
            f"{skill_body}\n"
        )
        dest = plugin_dir / "skills" / skill_name / "SKILL.md"
        write(dest, skill_md, dry, posix(dest))


# ---------------------------------------------------------------- first-time setup

def ask(label: str, current: str, example: str) -> str:
    if not sys.stdin or not sys.stdin.isatty():
        return current
    try:
        answer = input(f"{label} [{current or example}]: ").strip()
    except EOFError:
        return current
    return answer or current


def run_init(args, dry: bool) -> None:
    cfg = load_config()
    cfg["owner_name"] = args.owner or cfg["owner_name"] or ask("Your name, as Claude should refer to you", "", "Alex")
    cfg["memory_repo"] = args.memory_repo or cfg["memory_repo"] or ask(
        "GitHub repo for the vault (owner/name), blank if you only use Claude Code locally", "", "alex/midgard")
    cfg["timezone"] = args.timezone or cfg["timezone"] or ask("Timezone (IANA name)", "", "America/Chicago")
    if not cfg["owner_name"]:
        sys.exit("--init needs a name: pass --owner \"Your Name\"")
    if cfg["timezone"]:
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(cfg["timezone"])
        except Exception:
            sys.exit(f"Unknown timezone {cfg['timezone']!r}; use an IANA name like America/Chicago")
    # An empty value leaves its placeholder in place, so a later --init can still fill it.
    values = {k: v for k, v in {"{{OWNER}}": cfg["owner_name"], "{{MEMORY_REPO}}": cfg["memory_repo"]}.items() if v}
    files = [VAULT / "Memory.md"] + [p for p in SYSTEM.rglob("*") if p.is_file() and p.suffix in (".md", ".sh", ".json")]
    changed = 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        new = text
        for token, value in values.items():
            new = new.replace(token, value)
        if new != text:
            changed += 1
            if not dry:
                path.write_text(new, encoding="utf-8")
    print(f"  {'would fill' if dry else 'filled'} your settings into {changed} vault files")
    if not dry:
        save_config(cfg)
        print(f"  wrote {posix(CONFIG_PATH)}")


# ---------------------------------------------------------------- git

GITIGNORE = """# Midgard: per-machine Obsidian state stays out of git
.obsidian/workspace*.json
.obsidian/cache
.trash/
.DS_Store
*.bak-midgard-*
"""


def git_dir(cfg) -> Path:
    return Path(os.path.expanduser(cfg.get("git_dir") or "~/.midgard/git"))


def git(cfg, *a, check=True):
    base = (["git", "-C", str(VAULT)] if (VAULT / ".git").exists()
            else ["git", "--git-dir", str(git_dir(cfg)), "--work-tree", str(VAULT)])
    r = subprocess.run(base + list(a), capture_output=True, text=True, cwd=str(VAULT))
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(a)} failed:\n{r.stderr.strip()}")
    return r


def setup_git_hub(remote: str, force: bool, dry: bool) -> None:
    """This computer becomes the only one that syncs the (Obsidian Sync'd) vault with GitHub."""
    cfg = load_config()
    me = platform.node()
    if (VAULT / ".git").exists():
        sys.exit("This vault is already a git clone; use --git-only instead of --git-sync.")
    if cfg.get("sync_host") and cfg["sync_host"] != me and not force:
        sys.exit(f"{cfg['sync_host']} is already the sync computer. Two computers syncing the same "
                 "shared folder collide; rerun with --force only if you're moving the job here.")
    if not shutil.which("git"):
        sys.exit("git isn't installed (macOS: xcode-select --install; Windows: git-scm.com).")
    gd = git_dir(cfg)
    if dry:
        print(f"  would keep git data in {posix(gd)}, sync {posix(VAULT)} with {remote}, "
              f"and record {me} as the sync computer")
        return
    gi = VAULT / ".gitignore"
    if not gi.exists():
        gi.write_text(GITIGNORE, encoding="utf-8")
    if not (gd / "HEAD").exists():
        gd.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "--git-dir", str(gd), "--work-tree", str(VAULT), "init", "-q", "-b", "main"],
                       check=True, capture_output=True)
        print(f"  created git data in {posix(gd)} (outside the vault, so sync services never touch it)")
    if git(cfg, "remote", "get-url", "origin", check=False).returncode != 0:
        git(cfg, "remote", "add", "origin", remote)
    else:
        git(cfg, "remote", "set-url", "origin", remote)
    heads = git(cfg, "ls-remote", "--heads", "origin", "main", check=False)
    if heads.returncode != 0:
        sys.exit("Can't reach the GitHub repo. Check it exists and that git here can sign in "
                 "(for example `gh auth setup-git`).\n" + heads.stderr.strip())
    git(cfg, "add", "-A")
    git(cfg, "commit", "-q", "-m", "Midgard: initial vault", check=False)
    if heads.stdout.strip():
        git(cfg, "pull", "--rebase", "-q", "origin", "main")
    git(cfg, "push", "-q", "-u", "origin", "main")
    print(f"  pushed the vault to {remote}")
    cfg["sync_host"] = me
    save_config(cfg)
    print(f"  recorded {me} as the sync computer")


def check_git_only() -> None:
    if not (VAULT / ".git").exists():
        sys.exit("--git-only expects the vault to be a git clone (git clone <repo> <vault folder>).")


# ---------------------------------------------------------------- schedulers

def py_for_jobs() -> str:
    if os.name == "nt":
        pyw = Path(sys.executable).with_name("pythonw.exe")
        if pyw.exists():
            return str(pyw)
    return sys.executable


DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def schedule(name: str, args: list, every_minutes=None, weekly=None, dry=False, remove=False) -> None:
    """Create or remove a recurring job. weekly = (day_name, "HH:MM")."""
    label = f"com.midgard.{name}"
    cmd = [py_for_jobs(), str(SCRIPT)] + args
    system = platform.system()
    log_dir = Path.home() / ".midgard"
    if dry:
        when = f"every {every_minutes} min" if every_minutes else f"{weekly[0]}s at {weekly[1]}"
        print(f"  would {'remove' if remove else 'schedule'} {name} ({when})")
        return
    if system == "Darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
        uid = os.getuid()
        subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(plist)], capture_output=True)
        if remove:
            if plist.exists():
                plist.unlink()
                print(f"  removed {posix(plist)}")
            return
        if every_minutes:
            timing = f"<key>StartInterval</key><integer>{every_minutes * 60}</integer>\n  <key>RunAtLoad</key><true/>"
        else:
            hh, mm = weekly[1].split(":")
            dow = (DAYS.index(weekly[0]) + 1) % 7          # launchd: 0 = Sunday
            timing = (f"<key>StartCalendarInterval</key><dict><key>Weekday</key><integer>{dow}</integer>"
                      f"<key>Hour</key><integer>{int(hh)}</integer><key>Minute</key><integer>{int(mm)}</integer></dict>")
        args_xml = "".join(f"<string>{a}</string>" for a in cmd)
        log_dir.mkdir(exist_ok=True)
        plist.parent.mkdir(parents=True, exist_ok=True)
        plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{label}</string>
  <key>ProgramArguments</key><array>{args_xml}</array>
  {timing}
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:{Path.home()}/.local/bin</string>
  </dict>
  <key>StandardOutPath</key><string>{log_dir}/{name}.log</string>
  <key>StandardErrorPath</key><string>{log_dir}/{name}.log</string>
</dict></plist>
""", encoding="utf-8")
        r = subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(plist)], capture_output=True, text=True)
        print(f"  {'scheduled' if r.returncode == 0 else 'could not load: ' + r.stderr.strip()} {name} (launchd)")
    elif system == "Windows":
        task = f"Midgard {name}"
        subprocess.run(["schtasks", "/Delete", "/TN", task, "/F"], capture_output=True)
        if remove:
            print(f"  removed scheduled task {task}")
            return
        tr = " ".join(f'"{a}"' for a in cmd)
        when = (["/SC", "MINUTE", "/MO", str(every_minutes)] if every_minutes else
                ["/SC", "WEEKLY", "/D", weekly[0][:3].upper(), "/ST", weekly[1]])
        r = subprocess.run(["schtasks", "/Create", "/TN", task, "/TR", tr, "/F"] + when,
                           capture_output=True, text=True)
        print(f"  {'scheduled' if r.returncode == 0 else 'could not schedule: ' + r.stderr.strip()} {name} (Task Scheduler)")
    else:
        tag = f"# midgard:{name}"
        current = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        lines = [l for l in (current.stdout.splitlines() if current.returncode == 0 else []) if tag not in l]
        if not remove:
            if every_minutes:
                spec = f"*/{every_minutes} * * * *"
            else:
                hh, mm = weekly[1].split(":")
                spec = f"{int(mm)} {int(hh)} * * {(DAYS.index(weekly[0]) + 1) % 7}"
            log_dir.mkdir(exist_ok=True)
            line = " ".join(f"'{a}'" for a in cmd)
            lines.append(f"{spec} {line} >> '{log_dir}/{name}.log' 2>&1 {tag}")
        r = subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", capture_output=True, text=True)
        verb = "removed" if remove else "scheduled"
        print(f"  {verb if r.returncode == 0 else 'crontab failed: ' + r.stderr.strip()} {name} (cron)")


# ---------------------------------------------------------------- main

def parse_targets(raw: str) -> list[str]:
    if raw.strip().lower() == "all":
        return list(VALID_TARGETS)
    picked = [t.strip().lower() for t in raw.split(",") if t.strip()]
    bad = [t for t in picked if t not in VALID_TARGETS]
    if bad:
        sys.exit(f"Unknown --target value(s): {', '.join(bad)} (expected: {', '.join(VALID_TARGETS)}, all)")
    return list(dict.fromkeys(picked))


def resolve_review_backend(backend: str, cli_override, claude_override) -> tuple[str | None, str | None]:
    req = (backend or "auto").lower()
    if claude_override and req == "auto" and not cli_override:
        return "claude", claude_override
    if req == "auto":
        for name in ("claude", "gemini"):
            found = cli_override or shutil.which(name)
            if found:
                return name, found
        return None, None
    cli = cli_override or (claude_override if req == "claude" else None) or shutil.which(req)
    return req, cli


def main() -> None:
    for stream in (sys.stdout, sys.stderr):      # Windows consoles: never crash on a path
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--init", action="store_true", help="first-time setup of config.json")
    ap.add_argument("--owner", help="with --init: your name")
    ap.add_argument("--memory-repo", help="with --init: GitHub repo for the vault, owner/name")
    ap.add_argument("--timezone", help="with --init: IANA timezone, e.g. America/Chicago")
    ap.add_argument("--target", default="claude",
                    help="comma-separated agents to wire: claude, gemini, antigravity, or all (default: claude)")
    ap.add_argument("--git-sync", metavar="REMOTE_URL", help="make this the computer that syncs the vault with GitHub")
    ap.add_argument("--git-only", action="store_true", help="the vault is a git clone; sync it on a schedule")
    ap.add_argument("--daily-index", action="store_true", help="make this computer responsible for daily indexes")
    ap.add_argument("--force", action="store_true", help="take over the requested sync or index role")
    ap.add_argument("--reviews", action="store_true", help="schedule the weekly review via configured backend")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--backend", help="summary/review CLI backend: auto, claude, gemini, or custom (default: config)")
    ap.add_argument("--cli", help="path to the backend CLI (default: found on PATH)")
    ap.add_argument("--kimi", action="store_true", help="wire Kimi Code instead of Claude Code")
    ap.add_argument("--kimi-cli", help="path to the kimi CLI (default: found on PATH)")
    ap.add_argument("--kimi-dir", default=str(Path(os.environ.get("KIMI_CODE_HOME") or
                                                   (Path.home() / ".kimi-code")).expanduser()),
                    help=argparse.SUPPRESS)
    ap.add_argument("--kimi-model", default="", help="model for Kimi summaries and reviews (default: CLI choice)")
    ap.add_argument("--mistral", action="store_true", help="wire Mistral's Vibe CLI instead of Claude Code")
    ap.add_argument("--vibe-cli", help="path to the vibe CLI (default: found on PATH)")
    ap.add_argument("--vibe-dir", default=str(Path(os.environ.get("VIBE_HOME") or
                                                  (Path.home() / ".vibe")).expanduser()),
                    help=argparse.SUPPRESS)
    ap.add_argument("--vibe-model", default="", help="model for Vibe summaries and reviews (default: CLI choice)")
    ap.add_argument("--claude", help="path to the claude CLI (default: found on PATH)")
    ap.add_argument("--model", help="model for session summaries")
    ap.add_argument("--client", choices=("claude", "codex"), default="claude")
    ap.add_argument("--codex", help="path to the Codex CLI (default: found on PATH)")
    ap.add_argument("--vault", type=Path, help="with --client codex: use an existing vault")
    ap.add_argument("--codex-dir", type=Path, default=os.environ.get("CODEX_HOME") or Path.home() / ".codex",
                    help="Codex configuration directory (default: CODEX_HOME or ~/.codex)")
    ap.add_argument("--claude-dir", default=str(Path.home() / ".claude"), help=argparse.SUPPRESS)
    ap.add_argument("--gemini-dir", default=str(Path.home() / ".gemini"), help=argparse.SUPPRESS)
    ap.add_argument("--antigravity-dir", default=str(Path.home() / ".gemini" / "config"), help=argparse.SUPPRESS)
    ap.add_argument("--no-schedule", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is needed.")
    if args.vault and args.client != "codex":
        ap.error("--vault requires --client codex")
    vault = args.vault.expanduser().resolve() if args.vault else VAULT
    print(f"Midgard vault: {posix(vault)}")
    print(f"Python:        {posix(sys.executable)}")

    if args.kimi and args.mistral:
        ap.error("--kimi and --mistral are separate installs; run one at a time")
    if args.daily_index:
        if any((args.init, args.git_sync, args.vault, args.reviews, args.uninstall, args.kimi, args.mistral, args.target != "claude",
                args.client == "codex")):
            ap.error("Run --daily-index separately from initialization and client setup. It can accompany --git-only.")
        if not (VAULT / "Memory.md").is_file():
            sys.exit("Run --daily-index from a vault with a Memory.md file.")
        if args.git_only:
            check_git_only()
        index_cfg = load_config()
        index_host = index_cfg.get("daily_index_host") or index_cfg.get("sync_host")
        if index_host and index_host != platform.node() and not args.force:
            sys.exit(f"{index_host} already handles daily indexes. Use --force to move the job here.")
        if not args.dry_run:
            index_cfg["daily_index_host"] = platform.node()
            save_config(index_cfg)
        print(f"  {'would designate' if args.dry_run else 'designated'} this computer to update daily indexes")
        if not args.no_schedule:
            if args.git_only:
                schedule("git-sync", ["git-sync"], every_minutes=5, dry=args.dry_run)
            else:
                schedule("daily-index", ["daily", "--all"], every_minutes=5, dry=args.dry_run)
        return

    if args.client == "codex":
        if any((args.init, args.git_sync, args.git_only, args.reviews, args.claude, args.kimi, args.mistral, args.target != "claude")):
            ap.error("--client codex configures local hooks; run initialization and scheduled jobs separately")
        if not args.uninstall and not (vault / "Memory.md").is_file():
            sys.exit(f"Could not find Memory.md in {vault}; specify the Midgard vault root with --vault.")
        codex = args.codex or shutil.which("codex")
        if not codex and not args.uninstall:
            print("  Codex CLI not found. Logging will use basic entries unless Codex is on PATH or set with --codex.")
        update_codex_hooks(args.codex_dir.expanduser() / "hooks.json", vault, codex, args.model,
                           args.dry_run, args.uninstall)
        if not (args.uninstall or args.dry_run):
            print("Review the Midgard hooks in Codex under /hooks or Settings > Hooks.")
        return

    if args.init:
        run_init(args, args.dry_run)
        if not any([args.git_sync, args.git_only, args.reviews]):
            if args.kimi or args.mistral:
                flag, agent = ("--kimi", "Kimi Code") if args.kimi else ("--mistral", "Vibe")
                print(f"Next: run install.py {flag} again to wire up {agent} on this computer.")
            else:
                print("Next: run install.py again without --init (or with --target all) to wire up your agents.")
            return

    cfg = load_config()
    if not cfg.get("owner_name") and not args.uninstall:
        sys.exit("Run `install.py --init` first.")

    targets = ["kimi"] if args.kimi else ["mistral"] if args.mistral else parse_targets(args.target)
    backend = args.backend or cfg.get("summary_backend") or "auto"
    model = args.model or cfg.get("summary_model") or "sonnet"
    claude_dir = Path(args.claude_dir).expanduser()
    gemini_dir = Path(args.gemini_dir).expanduser()
    antigravity_dir = Path(args.antigravity_dir).expanduser()
    claude_cli = args.claude or shutil.which("claude")
    gemini_cli = (args.cli if backend == "gemini" else None) or shutil.which("gemini")

    print(f"Targets:       {', '.join(targets)}")
    if args.kimi:
        kimi_dir = Path(args.kimi_dir).expanduser()
        kimi_cli = args.kimi_cli or shutil.which("kimi")
        kimi_model = args.kimi_model
        print(f"Kimi CLI:      {posix(kimi_cli) if kimi_cli else 'NOT FOUND'}")
        if not args.uninstall and not kimi_cli:
            print("  warning: kimi isn't on PATH; session summaries will fall back to a basic entry.\n"
                  "           Rerun with --kimi-cli /path/to/kimi to fix.")
        update_kimi_config(kimi_dir, kimi_cli, kimi_model, args.dry_run, args.uninstall)
        update_agents_md(kimi_dir, args.dry_run, args.uninstall)
        update_kimi_skills(kimi_dir, args.dry_run, args.uninstall)
    if args.mistral:
        vibe_dir = Path(args.vibe_dir).expanduser()
        vibe_cli = args.vibe_cli or shutil.which("vibe")
        vibe_model = args.vibe_model
        print(f"Vibe CLI:      {posix(vibe_cli) if vibe_cli else 'NOT FOUND'}")
        if not args.uninstall and not vibe_cli:
            print("  warning: vibe isn't on PATH; session summaries will fall back to a basic entry.\n"
                  "           Rerun with --vibe-cli /path/to/vibe to fix.")
        update_vibe_hooks(vibe_dir, vibe_cli, vibe_model, args.dry_run, args.uninstall)
        update_vibe_agents_md(vibe_dir, args.dry_run, args.uninstall)
        update_vibe_skills(vibe_dir, args.dry_run, args.uninstall)
    if "claude" in targets:
        print(f"Claude CLI:    {posix(claude_cli) if claude_cli else 'NOT FOUND'}")
        if not args.uninstall and not claude_cli:
            print("  warning: claude isn't on PATH; session summaries will fall back to a basic entry.\n"
                  "           Rerun with --claude /path/to/claude to fix.")
        update_claude_md(claude_dir, args.dry_run, args.uninstall)
        update_settings(claude_dir, claude_cli, model, args.dry_run, args.uninstall)
        update_commands(claude_dir, args.dry_run, args.uninstall)

    if "gemini" in targets:
        print(f"Gemini CLI:    {posix(gemini_cli) if gemini_cli else 'NOT FOUND'}")
        if not args.uninstall and not gemini_cli and not claude_cli:
            print("  warning: neither gemini nor claude is on PATH; session summaries will fall back to a basic entry.")
        gem_backend = backend if backend != "auto" else ("gemini" if gemini_cli else "auto")
        gem_cli = args.cli or (gemini_cli if gem_backend == "gemini" else None)
        update_gemini_md(gemini_dir, args.dry_run, args.uninstall)
        update_gemini_settings(gemini_dir, gem_backend, gem_cli, model if args.model else "", args.dry_run, args.uninstall)
        update_gemini_commands(gemini_dir, args.dry_run, args.uninstall)

    if "antigravity" in targets:
        update_antigravity_plugin(antigravity_dir, args.dry_run, args.uninstall)

    sched = not args.no_schedule
    if args.uninstall:
        if sched:
            # git-sync and the shared review serve the whole vault, so removing another agent leaves them running.
            jobs = ("review-kimi",) if args.kimi else ("review-mistral",) if args.mistral else ("git-sync", "review", "daily-index") if "claude" in targets else ()
            for name in jobs:
                schedule(name, [], every_minutes=5, dry=args.dry_run, remove=True)
        print(f"Done. Midgard is unhooked from {', '.join(targets)} on this computer; the vault is untouched.")
        return
    if args.git_sync:
        setup_git_hub(args.git_sync, args.force, args.dry_run)
    if args.git_only:
        check_git_only()
    if (args.git_sync or args.git_only) and sched:
        schedule("git-sync", ["git-sync"], every_minutes=5, dry=args.dry_run)
    if args.reviews and sched:
        weekly = (cfg.get("review_day", "sunday").lower(), cfg.get("review_time", "18:40"))
        if args.kimi:
            if not kimi_cli:
                sys.exit("--reviews needs the kimi CLI; pass --kimi-cli /path/to/kimi")
            review_args = ["review", "--agent", "kimi", "--kimi", kimi_cli]
            if kimi_model:
                review_args += ["--model", kimi_model]
            schedule("review-kimi", review_args, weekly=weekly, dry=args.dry_run)
        elif args.mistral:
            if not vibe_cli:
                sys.exit("--reviews needs the vibe CLI; pass --vibe-cli /path/to/vibe")
            review_args = ["review", "--agent", "mistral", "--vibe", vibe_cli]
            if vibe_model:
                review_args += ["--model", vibe_model]
            schedule("review-mistral", review_args, weekly=weekly, dry=args.dry_run)
        else:
            rev_backend, rev_cli = resolve_review_backend(backend, args.cli, args.claude)
            if not rev_cli:
                sys.exit("--reviews needs a backend CLI (claude or gemini); pass --backend and --cli /path/to/cli")
            schedule("review", ["review", "--backend", rev_backend, "--cli", rev_cli], weekly=weekly, dry=args.dry_run)
    if not args.dry_run:
        print("Done. Start a new session in a registered repo and ask:\n"
              "  \"What Midgard project is this?\"")


if __name__ == "__main__":
    main()
