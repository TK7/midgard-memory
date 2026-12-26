#!/usr/bin/env python3
"""Midgard: long-term memory for Claude Code, Kimi Code and Mistral's Vibe, kept in an Obsidian vault.

Lives in <vault>/_system/ and travels with the vault. Settings come from
_system/config.json (written by `install.py --init`).
Standard library only, Python 3.10+. Hook handlers never fail loudly: any
error is written to ~/.midgard/midgard.log and the hook exits 0.

Subcommands
  session-start          SessionStart hook (reads hook JSON on stdin)
  session-stop           Kimi Stop hook; caches the main agent transcript path
  session-end            SessionEnd hook; queues a detached summarize job
  summarize JOB          write the thread entry for a finished session
  thread-path            print a thread file path for a manual checkpoint
  daily [--date D]       rebuild the thread embeds in a daily note
  register PROJECT       map the current repo's git remote to PROJECT
  archive [--days N]     move daily notes older than N days to Archive/
  review-data [--days N] caps, decisions and tenet candidates for reviews
  review                 run the weekly/quarterly review with the selected agent CLI
  context [--cwd DIR]    print the session-start context (debugging)
  publish FILE           cloud sessions: commit and push a thread file to GitHub
  git-sync               scheduled every 5 min on the sync computer: sync the vault with GitHub
  install-kit --repo DIR add the Midgard repo kit to a project repo (idempotent)
  onboard PROJECT --repo DIR   register + publish + install-kit, in one step
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import gzip
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
SYSTEM = VAULT / "_system"
DAILY = VAULT / "Daily"
PROJECTS = VAULT / "Projects"
REVIEWS = VAULT / "Reviews"
ARCHIVE = VAULT / "Archive"
REGISTRY = PROJECTS / "_registry.md"
GLOBAL_MEMORY = VAULT / "Memory.md"



def _load_config() -> dict:
    try:
        return json.loads((SYSTEM / "config.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


CONFIG = _load_config()
OWNER = CONFIG.get("owner_name") or "the vault owner"
GLOBAL_CAP = int(CONFIG.get("global_cap", 200))
PROJECT_CAP = int(CONFIG.get("project_cap", 150))
RECENT_THREADS = int(CONFIG.get("recent_threads", 3))
SESSION_GAP_HOURS = 6         # a longer pause in a transcript starts a new stretch of work
CONTEXT_LIMIT = 9500          # Claude Code caps hook context at 10,000 chars
DIGEST_LIMIT = 60000          # transcript characters sent to the summarizer
MIN_USER_TURNS = 2            # shorter sessions with no edits are not logged
DEFAULT_MODEL = CONFIG.get("summary_model") or "sonnet"

CHILD_ENV = "MIDGARD_CHILD"
STATE_DIR = Path.home() / ".midgard"
MARK_START = "<!-- threads:start -->"
MARK_END = "<!-- threads:end -->"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
IS_CLOUD = os.environ.get("CLAUDE_CODE_REMOTE") == "true"
GIT = shutil.which("git") or "git"
GIT_DIR = Path(os.path.expanduser(CONFIG.get("git_dir") or "~/.midgard/git"))


def _load_tz():
    try:
        name = CONFIG.get("timezone")
        if name:
            from zoneinfo import ZoneInfo
            return ZoneInfo(name)
    except Exception:
        pass
    return None


TZ = _load_tz()                # the owner's timezone, so cloud (UTC) sessions date entries correctly


# ---------------------------------------------------------------- helpers

def now() -> dt.datetime:
    return dt.datetime.now(TZ).astimezone(TZ) if TZ else dt.datetime.now().astimezone()


def log(msg: str) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with open(STATE_DIR / "midgard.log", "a", encoding="utf-8") as f:
            f.write(f"{now().isoformat(timespec='seconds')} {msg}\n")
    except Exception:
        pass


def run(cmd, cwd=None, timeout=5) -> str:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                           timeout=timeout, **_no_window())
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def _no_window() -> dict:
    return {"creationflags": 0x08000000} if os.name == "nt" else {}  # CREATE_NO_WINDOW


def slugify(text: str, max_words: int = 4) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(words[:max_words]) or "session"


def file_project(project: str) -> str:
    return project.lstrip("_") or "general"


def normalize_remote(url: str) -> str:
    u = url.strip().lower()
    u = re.sub(r"^[a-z][a-z0-9+.-]*://", "", u)      # scheme
    u = re.sub(r"^[^@/]+@", "", u)                     # user[:token]@
    head = u.split("/", 1)[0]
    if ":" in head:                                    # git@host:owner/repo
        host, _, port_or_owner = head.partition(":")
        rest = u[len(head):]
        u = host + ("" if port_or_owner.isdigit() else "/" + port_or_owner) + rest
    u = re.sub(r"\.git$", "", u.rstrip("/"))
    return u


def repo_remote(cwd) -> str:
    url = run(["git", "-C", str(cwd), "remote", "get-url", "origin"])
    return normalize_remote(url) if url else ""


def repo_branch(cwd) -> str:
    return run(["git", "-C", str(cwd), "rev-parse", "--abbrev-ref", "HEAD"])


def load_registry() -> dict:
    reg = {}
    if not REGISTRY.exists():
        return reg
    for line in REGISTRY.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or not cells[1]:
            continue
        if set(cells[0]) <= set("-: ") or cells[0].lower() in ("remote", "repo"):
            continue
        reg[normalize_remote(cells[0])] = cells[1]
    return reg


def project_for(cwd) -> tuple:
    remote = repo_remote(cwd) if cwd and Path(cwd).exists() else ""
    reg = load_registry()
    if remote in reg:
        return reg[remote], remote
    tail = "/".join(remote.split("/")[-2:])      # proxied remotes: match on owner/repo
    for key, project in reg.items():
        if tail and "/".join(key.split("/")[-2:]) == tail:
            return project, key
    return "_general", remote


def read_note(path: Path) -> tuple:
    text = path.read_text(encoding="utf-8", errors="replace")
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


def section(body: str, name: str) -> str:
    m = re.search(r"^#{2,4}\s+" + re.escape(name) + r"\s*$(.*?)(?=^#{2,4}\s|\Z)",
                  body, re.M | re.S | re.I)
    return m.group(1).strip() if m else ""


def thread_files():
    if not DAILY.exists():
        return []
    return [p for d in DAILY.iterdir() if d.is_dir() and DATE_RE.match(d.name)
            for p in d.glob("*.md")]


def threads_by_session(sid: str):
    if not sid:
        return []
    return [p for p in thread_files() if read_note(p)[0].get("session_id") == sid]


def recent_threads(project: str, n: int):
    items = []
    for p in thread_files():
        meta, body = read_note(p)
        if meta.get("project") == project:
            items.append((meta.get("date", ""), meta.get("start", ""), p, meta, body))
    items.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return items[:n]


def thread_path(start: dt.datetime, project: str, tag: str) -> Path:
    return DAILY / f"{start:%Y-%m-%d}" / f"{start:%H%M}-{file_project(project)}-{tag}.md"


def strip_frontmatter(path: Path) -> str:
    return read_note(path)[1].strip()


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8", errors="replace").splitlines())


def read_hook_input() -> dict:
    try:
        data = sys.stdin.read()
        return json.loads(data) if data.strip() else {}
    except Exception:
        return {}


# ---------------------------------------------------------------- secrets

_SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[REDACTED PRIVATE KEY]"),
    (re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{16,}"), "[REDACTED]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), "[REDACTED]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "[REDACTED]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED]"),
    (re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"), "[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"), "[REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"), "[REDACTED JWT]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{16,}"), r"\1[REDACTED]"),
    (re.compile(r"\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD)[A-Z0-9_]*\s*[=:]\s*[\"']?)([^\s\"']+)"),
     r"\1[REDACTED]"),
]


def redact(text: str) -> str:
    for pat, repl in _SECRET_PATTERNS:
        text = pat.sub(repl, text)
    return text


# ---------------------------------------------------------------- daily notes

def render_daily_template(date: str) -> str:
    tpl_path = SYSTEM / "templates" / "daily.md"
    d = dt.date.fromisoformat(date)
    long_date = f"{d:%A}, {d:%B} {d.day}, {d.year}"
    tpl = tpl_path.read_text(encoding="utf-8") if tpl_path.exists() else (
        "---\ntype: daily\ndate: {{date:YYYY-MM-DD}}\n---\n# {{date:dddd, MMMM D, YYYY}}\n\n"
        "## Notes\n\n\n## Threads\n" + MARK_START + "\n" + MARK_END + "\n")
    return tpl.replace("{{date:YYYY-MM-DD}}", date).replace("{{date:dddd, MMMM D, YYYY}}", long_date)


def rebuild_daily(date: str) -> Path:
    note = DAILY / f"{date}.md"
    folder = DAILY / date
    files = sorted(folder.glob("*.md")) if folder.exists() else []
    embeds = "\n\n".join(f"![[Daily/{date}/{p.stem}]]" for p in files) or "_No threads yet._"
    block = f"{MARK_START}\n{embeds}\n{MARK_END}"
    DAILY.mkdir(parents=True, exist_ok=True)
    text = note.read_text(encoding="utf-8") if note.exists() else render_daily_template(date)
    if MARK_START in text and MARK_END in text:
        pre, rest = text.split(MARK_START, 1)
        post = rest.split(MARK_END, 1)[1]
        text = pre + block + post
    else:
        text = text.rstrip() + "\n\n## Threads\n" + block + "\n"
    note.write_text(text, encoding="utf-8")
    return note


# ---------------------------------------------------------------- hooks

def build_context(cwd, sid: str, start: dt.datetime, agent: str = "claude") -> str:
    project, remote = project_for(cwd)
    tpath = thread_path(start, project, (sid or "manual")[:8])
    parts = [
        f"Midgard memory vault: {VAULT.as_posix()}",
        f"Midgard project for this session: {project}"
        + (f" (repo {remote})" if remote else " (no registered repo; logs under _general)"),
        f"Midgard session id: {sid or 'unknown'}; agent: {agent}; session start {start:%Y-%m-%d %H:%M}",
        f"Thread log file for /log checkpoints: {tpath.as_posix()}",
        ("This is a cloud session: the thread log is written by Claude before its final message for a task, "
         f"from {(SYSTEM / 'templates' / 'thread.md').as_posix()} with logged_by: cloud, then published with "
         f"`python3 {(SYSTEM / 'midgard.py').as_posix()} publish <file>`."
         if IS_CLOUD else
         "A summary of this session is written to that thread log automatically when the session ends."),
        f"Memory.md files change only through {OWNER}'s reviews; durable rules go under Tenet candidates in the thread log.",
    ]
    if (IS_CLOUD or agent in ("kimi", "mistral")) and GLOBAL_MEMORY.exists():
        parts.append(f"\n## Global memory (Memory.md)\n{strip_frontmatter(GLOBAL_MEMORY)}")
    pm = PROJECTS / project / "Memory.md"
    if pm.exists():
        parts.append(f"\n## Project memory ({pm.relative_to(VAULT).as_posix()})\n{strip_frontmatter(pm)}")
    recent = recent_threads(project, RECENT_THREADS)
    if recent:
        parts.append("\n## Recent threads in this project: decisions and open items")
        for date, start_s, _p, meta, body in recent:
            parts.append(
                f"\n### {date} {start_s} · {meta.get('title', '')}\n"
                f"Decisions:\n{section(body, 'Decisions') or 'None.'}\n"
                f"Open items:\n{section(body, 'Open items') or 'None.'}")
    ctx = "\n".join(parts)
    if len(ctx) > CONTEXT_LIMIT:
        ctx = ctx[:CONTEXT_LIMIT] + "\n[Midgard context truncated]"
    return ctx


def cmd_session_start(args) -> None:
    if os.environ.get(CHILD_ENV):
        return
    payload = read_hook_input()
    ctx = build_context(payload.get("cwd") or os.getcwd(), payload.get("session_id", ""), now(), args.agent)
    if args.agent == "mistral":
        print(json.dumps({"hook_specific_output": {"additional_context": ctx}}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": ctx}}))


def kimi_cache_path(sid: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", sid or "unknown")
    return STATE_DIR / "kimi-sessions" / f"{safe}.json"


def cmd_session_stop(args) -> None:
    if os.environ.get(CHILD_ENV):
        return
    payload = read_hook_input()
    if payload.get("agent_id", "main") != "main" or not payload.get("transcript_path"):
        return
    path = kimi_cache_path(payload.get("session_id", ""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"session_id": payload.get("session_id", ""),
                                "cwd": payload.get("cwd") or os.getcwd(),
                                "transcript_path": payload["transcript_path"]}), encoding="utf-8")


def kimi_transcript(payload: dict) -> Path | None:
    candidates = [payload.get("transcript_path", "")]
    cached = kimi_cache_path(payload.get("session_id", ""))
    if cached.exists():
        try:
            saved = json.loads(cached.read_text(encoding="utf-8"))
            payload["cwd"] = payload.get("cwd") or saved.get("cwd")
            candidates.append(saved.get("transcript_path", ""))
        except Exception:
            pass
    home = Path(os.environ.get("KIMI_CODE_HOME") or (Path.home() / ".kimi-code"))
    sid = payload.get("session_id", "")
    if sid:
        candidates.extend(str(p) for p in home.glob(f"sessions/*/{sid}/agents/main/wire.jsonl"))
    return next((Path(p) for p in candidates if p and Path(p).is_file()), None)


def spawn_detached(cmd) -> None:
    env = dict(os.environ)
    env[CHILD_ENV] = "1"
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, close_fds=True, env=env)
    if os.name == "nt":
        base = 0x00000200 | 0x08000000   # NEW_PROCESS_GROUP | NO_WINDOW
        try:
            subprocess.Popen(cmd, creationflags=base | 0x01000000, **kw)  # BREAKAWAY_FROM_JOB
            return
        except OSError:
            subprocess.Popen(cmd, creationflags=base, **kw)
            return
    subprocess.Popen(cmd, start_new_session=True, **kw)


def cmd_session_end(args) -> None:
    if os.environ.get(CHILD_ENV):
        return
    payload = read_hook_input()
    if args.agent == "kimi":
        transcript = kimi_transcript(payload)
        if transcript is None:
            return
        payload["transcript_path"] = str(transcript)
        payload["agent"] = "kimi"
    elif not payload.get("transcript_path"):
        return
    payload["agent"] = args.agent
    queue = STATE_DIR / "queue"
    queue.mkdir(parents=True, exist_ok=True)
    payload["ended_at"] = now().isoformat(timespec="seconds")
    payload["machine"] = platform.node()
    job = queue / f"{payload.get('session_id') or now().strftime('%Y%m%d%H%M%S')}.json"
    job.write_text(json.dumps(payload), encoding="utf-8")
    cmd = [sys.executable, str(Path(__file__).resolve()), "summarize", str(job), "--agent", args.agent]
    if args.agent == "kimi":
        if args.kimi:
            cmd += ["--kimi", args.kimi]
        if args.model:
            cmd += ["--model", args.model]
    elif args.agent == "mistral":
        if args.vibe:
            cmd += ["--vibe", args.vibe]
        if args.model:
            cmd += ["--model", args.model]
    else:
        cmd += ["--model", args.model or DEFAULT_MODEL]
        if args.claude:
            cmd += ["--claude", args.claude]
    spawn_detached(cmd)


# ---------------------------------------------------------------- summarizer

def parse_ts(ts: str):
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(TZ)
    except Exception:
        return None


def window_start(stamps, gap_hours: float = SESSION_GAP_HOURS):
    """Start of the latest stretch of work: the first timestamp after the last long pause.

    A resumed session's transcript still holds the old turns, so dating an entry by the
    very first timestamp would file it under the day the conversation began."""
    if not stamps:
        return None
    ordered = sorted(stamps)
    start = ordered[0]
    for prev, cur in zip(ordered, ordered[1:]):
        if (cur - prev).total_seconds() > gap_hours * 3600:
            start = cur
    return start


def empty_transcript() -> dict:
    return {"turns": [], "files": [], "stamps": [], "user_turns": 0,
            "first_user": "", "cwd": None, "branch": None}


def finish_transcript(out: dict, raw: list) -> dict:
    start = window_start(out["stamps"])
    keep = [r for r in raw if start is None or r[0] is None or r[0] >= start]
    for ts, kind, payload in keep:
        if kind == "user":
            out["user_turns"] += 1
            out["first_user"] = out["first_user"] or payload
            out["turns"].append(("USER", payload[:4000]))
        elif kind in ("claude", "kimi", "vibe"):
            out["turns"].append((kind.upper(), payload[:2000]))
        elif kind == "file":
            if payload not in out["files"]:
                out["files"].append(payload)
        else:
            out["turns"].append(("TOOL", payload))
    out["start"] = start
    out["end"] = max(out["stamps"]) if out["stamps"] else None
    return out


def parse_transcript(path: Path) -> dict:
    if path.is_dir():
        return parse_vibe_session(path)
    if path.name == "wire.jsonl":
        return parse_kimi_transcript(path)
    out = empty_transcript()
    raw = []   # (ts, kind, payload) so the old part of a resumed session can be dropped
    _parse_lines(path, out, raw)
    return finish_transcript(out, raw)


def read_vibe_chunk(folder: Path, digest: str) -> list:
    packed = folder / f"{digest}.json.gz"
    if packed.exists():
        return json.loads(gzip.decompress(packed.read_bytes()))
    return json.loads((folder / f"{digest}.json").read_bytes())


def read_vibe_history(session: Path) -> list:
    """The conversation in a Vibe session directory ($VIBE_HOME/logs/session/unified/<id>).

    CURRENT names the latest saved generation. Its manifest lists the history chunks, and the
    journal segment holding every change since then."""
    current = json.loads((session / "CURRENT").read_text(encoding="utf-8"))
    if "generation" not in current:
        raise ValueError(f"unknown Vibe session layout in {session}")
    generation = session / "generations" / current["generation"]
    manifest = json.loads((generation / "manifest.json").read_text(encoding="utf-8"))
    saved = manifest["projection_state"]
    state = json.loads((generation / saved["path"]).read_text(encoding="utf-8"))
    entries = list(state["snapshot"]["history"]["entries"])
    for digest in saved.get("chunks") or []:
        entries += read_vibe_chunk(session / "chunks", digest)
    journal = session / manifest["recovery_journal_segment"]["path"]
    for line in journal.read_text(encoding="utf-8", errors="replace").split("\n") if journal.exists() else []:
        try:
            record = json.loads(line)
        except ValueError:                    # blank, or cut short by a crash
            continue
        for change in (record.get("payload") or {}).get("delta") or []:
            op, changed = change.get("op"), change.get("id")
            if op == "append_entry":
                entries.append(change["entry"])
            elif op == "replace_entry":
                entries = [change["entry"] if e.get("id") == changed else e for e in entries]
            elif op == "remove_entry":
                entries = [e for e in entries if e.get("id") != changed]
            elif op == "set_history_entries":
                entries = list(change["entries"])
    return entries


def parse_vibe_session(session: Path) -> dict:
    for attempt in range(3):
        try:
            entries = read_vibe_history(session)
            break
        except (OSError, ValueError):         # Vibe may be saving a new generation as it closes
            if attempt == 2:
                raise
            time.sleep(1)
    out = empty_transcript()
    raw = []
    for e in entries:
        times = [dt.datetime.fromtimestamp(e[k] / 1000, dt.timezone.utc).astimezone(TZ)
                 for k in ("createdAt", "updatedAt") if isinstance(e.get(k), (int, float))]
        out["stamps"] += times
        ts = times[0] if times else None
        if e.get("type") == "message" and e.get("role") in ("user", "assistant"):
            text = "\n".join(part.get("text") or "" for part in e.get("content") or []
                             if part.get("type") == "text").strip()
            if text:
                raw.append((ts, "user" if e["role"] == "user" else "vibe", text))
        elif e.get("type") == "effect":
            detail = e.get("detail") or {}
            name = (detail.get("toolName") or detail.get("kind") or "").rpartition(".")[2]
            inp = detail.get("input") if isinstance(detail.get("input"), dict) else {}
            path = inp.get("file_path") or inp.get("path")
            succeeded = ((e.get("state") or {}).get("output") or {}).get("type") == "success"
            if name in ("write_file", "edit") and path and succeeded:
                raw.append((ts, "file", path))
            target = path or inp.get("command") or inp.get("url") or inp.get("query") or inp.get("description") or ""
            raw.append((ts, "tool", f"{name} {str(target)[:200]}".strip()))
    return finish_transcript(out, raw)


def parse_kimi_ts(value):
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            return parse_ts(value)
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        seconds = value / 1000 if abs(value) >= 100_000_000_000 else value
        return dt.datetime.fromtimestamp(seconds, dt.timezone.utc).astimezone(TZ)
    except (OverflowError, OSError, ValueError):
        return None


def kimi_text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    parts = []
    for part in content:
        if isinstance(part, str):
            parts.append(part)
        elif isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
            parts.append(part["text"])
    return "\n".join(parts).strip()


def kimi_origin_allowed(*objects) -> bool:
    for obj in objects:
        origin = obj.get("origin") if isinstance(obj, dict) else None
        kind = origin.get("kind") if isinstance(origin, dict) else origin
        if kind in ("injection", "system"):
            return False
    return True


def parse_kimi_transcript(path: Path) -> dict:
    out = empty_transcript()
    raw = []
    seen_prompts = set()
    last_ts = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
            except Exception:
                continue
            if not isinstance(e, dict):
                continue
            agent_id = e.get("agent_id", e.get("agentId"))
            if agent_id not in (None, "", "main"):
                continue
            out["cwd"] = e.get("cwd") or out["cwd"]
            out["branch"] = e.get("gitBranch") or out["branch"]
            event_type = e.get("type")
            if event_type not in ("turn.prompt", "context.append_message", "context.append_loop_event"):
                continue

            ts = parse_kimi_ts(e.get("time"))
            if ts:
                out["stamps"].append(ts)
                last_ts = ts
            ts = ts or last_ts

            if event_type == "turn.prompt":
                if not kimi_origin_allowed(e):
                    continue
                text = kimi_text(e.get("input"))
                normalized = re.sub(r"\s+", " ", text).strip()
                if normalized and normalized not in seen_prompts:
                    seen_prompts.add(normalized)
                    raw.append((ts, "user", text))
                continue

            if event_type == "context.append_message":
                message = e.get("message") or {}
                role = message.get("role")
                if role not in ("user", "assistant") or not kimi_origin_allowed(e, message):
                    continue
                text = kimi_text(message.get("content"))
                if not text:
                    continue
                if role == "user":
                    normalized = re.sub(r"\s+", " ", text).strip()
                    if normalized in seen_prompts:
                        continue
                    seen_prompts.add(normalized)
                    raw.append((ts, "user", text))
                else:
                    raw.append((ts, "kimi", text))
                continue

            event = e.get("event") or {}
            if not kimi_origin_allowed(e, event):
                continue
            if event.get("type") == "content.part":
                part = event.get("part") or {}
                if part.get("type") == "text":
                    text = kimi_text(part.get("text"))
                    if text:
                        raw.append((ts, "kimi", text))
            elif event.get("type") == "tool.call":
                name = event.get("name", "")
                inp = event.get("args") or {}
                fp = inp.get("file_path") or inp.get("notebook_path") or inp.get("path")
                if name in ("Edit", "Write", "MultiEdit", "NotebookEdit", "ApplyPatch") and fp:
                    raw.append((ts, "file", fp))
                detail = fp or inp.get("command") or inp.get("pattern") or inp.get("url") \
                    or inp.get("description") or ""
                raw.append((ts, "tool", f"{name} {str(detail)[:200]}".strip()))
    return finish_transcript(out, raw)


def _parse_lines(path: Path, out: dict, raw: list) -> None:
    last_ts = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
            except Exception:
                continue
            if not isinstance(e, dict):
                continue
            ts = parse_ts(e["timestamp"]) if isinstance(e.get("timestamp"), str) else None
            if ts:
                out["stamps"].append(ts)
                last_ts = ts
            ts = ts or last_ts
            out["cwd"] = e.get("cwd") or out["cwd"]
            out["branch"] = e.get("gitBranch") or out["branch"]
            if e.get("isMeta") or e.get("isSidechain") or e.get("type") not in ("user", "assistant"):
                continue
            role = e["type"]
            content = (e.get("message") or {}).get("content")
            blocks = [{"type": "text", "text": content}] if isinstance(content, str) else (
                content if isinstance(content, list) else [])
            for b in blocks:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text":
                    txt = (b.get("text") or "").strip()
                    if not txt or txt.startswith("<local-command-stdout>"):
                        continue
                    raw.append((ts, "user" if role == "user" else "claude", txt))
                elif b.get("type") == "tool_use":
                    name = b.get("name", "")
                    inp = b.get("input") or {}
                    fp = inp.get("file_path") or inp.get("notebook_path")
                    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit") and fp:
                        raw.append((ts, "file", fp))
                    detail = fp or inp.get("path") or inp.get("command") or inp.get("pattern") \
                        or inp.get("url") or inp.get("description") or ""
                    raw.append((ts, "tool", f"{name} {str(detail)[:200]}".strip()))


def build_digest(turns) -> str:
    text = "\n\n".join(f"{who}: {txt}" for who, txt in turns)
    if len(text) > DIGEST_LIMIT:
        head = DIGEST_LIMIT // 6
        text = text[:head] + "\n\n[... middle of session omitted ...]\n\n" + text[-(DIGEST_LIMIT - head):]
    return redact(text)


def call_claude(claude, model, project, files, digest):
    claude = claude or shutil.which("claude")
    if not claude:
        log("summarize: claude CLI not found")
        return None
    prompt_path = SYSTEM / "prompts" / "summarize.md"
    instructions = prompt_path.read_text(encoding="utf-8") \
        .replace("{project}", project).replace("{files}", ", ".join(files) or "none")
    env = dict(os.environ)
    env[CHILD_ENV] = "1"
    cmd = [claude, "-p", instructions, "--model", model, "--output-format", "text",
           "--settings", json.dumps({"disableAllHooks": True})]
    try:
        r = subprocess.run(cmd, input=digest, capture_output=True, text=True, timeout=300,
                           cwd=tempfile.gettempdir(), env=env, encoding="utf-8", **_no_window())
    except Exception as exc:
        log(f"summarize: claude call failed: {exc}")
        return None
    if r.returncode != 0:
        log(f"summarize: claude exit {r.returncode}: {r.stderr.strip()[:300]}")
        return None
    return parse_claude_output(r.stdout)


def run_vibe(vibe, model, prompt, cwd, timeout, *options):
    """Run Vibe headless. The prompt goes in on stdin, so its length and content never hit a command line."""
    cmd = [vibe, "-p", "--output", "text"] + (["--model", model] if model else []) + list(options)
    return subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=str(cwd),
                          env={**os.environ, CHILD_ENV: "1"}, encoding="utf-8", **_no_window())


def call_vibe(vibe, model, project, files, digest):
    vibe = vibe or shutil.which("vibe")
    if not vibe:
        log("summarize: vibe CLI not found")
        return None
    instructions = (SYSTEM / "prompts" / "summarize.md").read_text(encoding="utf-8") \
        .replace("{project}", project).replace("{files}", ", ".join(files) or "none")
    try:
        r = run_vibe(vibe, model, instructions + "\n\nTranscript digest:\n" + digest, tempfile.gettempdir(), 300)
    except Exception as exc:
        log(f"summarize: vibe call failed: {exc}")
        return None
    if r.returncode != 0:
        log(f"summarize: vibe exit {r.returncode}: {r.stderr.strip()[:300]}")
        return None
    return parse_vibe_output(r.stdout)


def call_kimi(kimi, model, project, files, digest):
    kimi = kimi or shutil.which("kimi")
    if not kimi:
        log("summarize: kimi CLI not found")
        return None
    instructions = (SYSTEM / "prompts" / "summarize.md").read_text(encoding="utf-8") \
        .replace("{project}", project).replace("{files}", ", ".join(files) or "none")
    cmd = [kimi, "-p", "--stdin", "--output-format", "text"]
    if model:
        cmd += ["--model", model]
    env = dict(os.environ)
    env[CHILD_ENV] = "1"
    try:
        r = subprocess.run(cmd, input=instructions + "\n\nTranscript digest:\n" + digest,
                           capture_output=True, text=True, timeout=300, cwd=tempfile.gettempdir(),
                           env=env, encoding="utf-8", **_no_window())
    except Exception as exc:
        log(f"summarize: kimi call failed: {exc}")
        return None
    if r.returncode != 0:
        log(f"summarize: kimi exit {r.returncode}: {r.stderr.strip()[:300]}")
        return None
    return parse_kimi_output(r.stdout)


def parse_claude_output(out: str):
    title = re.search(r"^TITLE:\s*(.+)$", out, re.M)
    slug = re.search(r"^SLUG:\s*(.+)$", out, re.M)
    if "---BODY---" not in out:
        log("summarize: unexpected output shape")
        return None
    body = out.split("---BODY---", 1)[1].strip()
    if not re.search(r"^#{2,4}\s+Goal", body, re.M):
        log("summarize: body missing Goal section")
        return None
    body = re.sub(r"^##\s+", "### ", body, flags=re.M)
    return (title.group(1).strip() if title else "Session",
            slugify(slug.group(1) if slug else (title.group(1) if title else "session")), body)


def parse_vibe_output(out: str):
    return parse_kimi_output(out)


def parse_kimi_output(out: str):
    normalized = re.sub(r"(?m)^•\s?", "", out)
    return parse_claude_output(normalized)


def fallback_summary(data, transcript_path):
    first = redact(re.sub(r"\s+", " ", data["first_user"]))[:300] or "Unknown."
    files = "\n".join(f"- {f}" for f in data["files"]) or "- None."
    body = (f"### Goal\n{first}\n\n### Done\n- Automatic summary unavailable. "
            f"Transcript: `{transcript_path}`\n\n### Decisions\n- None recorded.\n\n"
            f"### Open items\n- None recorded.\n\n### Files touched\n{files}\n\n"
            f"### Tenet candidates\n- None.")
    return first[:60], slugify(first), redact(body)


def render_thread(meta: dict, title: str, body: str) -> str:
    lines = ["---"]
    for k, v in meta.items():
        lines.append(f"{k}: {v}" if k in ("type", "project", "date") else
                     f"{k}: {json.dumps(str(v), ensure_ascii=False)}")
    lines.append("---")
    p = meta["project"]
    heading = f"## {meta['start']} · [[Projects/{p}/Memory|{p}]] · {title}"
    return "\n".join(lines) + "\n" + heading + "\n\n" + body.strip() + "\n"


def cmd_summarize(args) -> None:
    job = Path(args.job)
    try:
        payload = json.loads(job.read_text(encoding="utf-8"))
        tp = Path(payload.get("transcript_path", ""))
        if not tp.exists():
            log(f"summarize: transcript missing {tp}")
            return
        data = parse_transcript(tp)
        sid = payload.get("session_id", "")
        existing = threads_by_session(sid)
        if data["user_turns"] < MIN_USER_TURNS and not data["files"] and not existing:
            log(f"summarize: skipped short session {sid}")
            return
        cwd = payload.get("cwd") or data["cwd"]
        project, remote = project_for(cwd)
        start = data["start"] or now()
        end = data["end"] or now()
        branch = data["branch"] or (repo_branch(cwd) if cwd else "")
        agent = args.agent or payload.get("agent") or "claude"
        digest = build_digest(data["turns"])
        if agent == "kimi":
            result = call_kimi(args.kimi, args.model, project, data["files"], digest)
        elif agent == "mistral":
            result = call_vibe(args.vibe, args.model, project, data["files"], digest)
        else:
            result = call_claude(args.claude, args.model or DEFAULT_MODEL, project, data["files"], digest)
        logged_by = "auto"
        if result is None:
            result = fallback_summary(data, tp)
            logged_by = "auto-fallback"
        title, slug, body = result
        title = redact(title)
        meta = {"type": "thread", "project": project, "title": title,
                "date": f"{start:%Y-%m-%d}", "start": f"{start:%H:%M}", "end": f"{end:%H:%M}",
                "machine": payload.get("machine") or platform.node(), "repo": remote,
                "branch": branch or "", "session_id": sid, "logged_by": logged_by}
        if agent != "claude":
            meta["agent"] = agent
        dest = thread_path(start, project, slug)
        n = 2
        while dest.exists() and dest not in existing:
            dest = dest.with_name(f"{re.sub(r'-v[0-9]+$', '', dest.stem)}-v{n}.md")
            n += 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render_thread(meta, title, redact(body)), encoding="utf-8")
        for old in existing:
            if old.resolve() != dest.resolve():
                try:
                    old.unlink()
                except OSError as exc:
                    log(f"summarize: could not remove checkpoint {old}: {exc}")
        dates = {f"{start:%Y-%m-%d}"} | {o.parent.name for o in existing}
        for d in dates:
            rebuild_daily(d)
        log(f"summarize: wrote {dest.relative_to(VAULT).as_posix()}")
    except Exception as exc:
        log(f"summarize: error {exc!r}")
    finally:
        try:
            job.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------- other commands

def cmd_thread_path(args) -> None:
    project, _ = project_for(args.cwd or os.getcwd())
    p = thread_path(now(), project, "manual")
    print(p.as_posix())


def cmd_daily(args) -> None:
    print(rebuild_daily(args.date or f"{now():%Y-%m-%d}").as_posix())


def cmd_register(args) -> None:
    project = args.project.strip().lower()
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", project):
        sys.exit("Project names are lowercase letters, digits and hyphens, e.g. household-finance")
    remote = repo_remote(args.path or os.getcwd())
    if not remote:
        sys.exit("No git remote 'origin' found here. Run this inside the repo.")
    lines = REGISTRY.read_text(encoding="utf-8").splitlines() if REGISTRY.exists() else [
        "# Repo → project registry", "", "| remote | project |", "| --- | --- |"]
    row = f"| {remote} | {project} |"
    replaced = False
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        if cells and normalize_remote(cells[0]) == remote:
            lines[i], replaced = row, True
    if not replaced:
        last = max((i for i, l in enumerate(lines) if l.strip().startswith("|")), default=len(lines) - 1)
        lines.insert(last + 1, row)
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text("\n".join(lines) + "\n", encoding="utf-8")
    pm = PROJECTS / project / "Memory.md"
    created = False
    if not pm.exists():
        tpl = (SYSTEM / "templates" / "project-memory.md").read_text(encoding="utf-8")
        pm.parent.mkdir(parents=True, exist_ok=True)
        pm.write_text(tpl.replace("{{project}}", project).replace("{{remote}}", remote)
                      .replace("{{date}}", f"{now():%Y-%m-%d}"), encoding="utf-8")
        created = True
    print(f"{remote} -> {project}" + (f"; created {pm.relative_to(VAULT).as_posix()}" if created else ""))


def cmd_archive(args) -> None:
    cutoff = now().date() - dt.timedelta(days=args.days)
    dest_root = ARCHIVE / "Daily"
    moved = 0
    if not DAILY.exists():
        print("moved 0")
        return
    for note in sorted(DAILY.glob("*.md")):
        if not DATE_RE.match(note.stem) or dt.date.fromisoformat(note.stem) >= cutoff:
            continue
        dest_root.mkdir(parents=True, exist_ok=True)
        folder = DAILY / note.stem
        if folder.exists() and not (dest_root / note.stem).exists():
            shutil.move(str(folder), str(dest_root / note.stem))
        if not (dest_root / note.name).exists():
            text = note.read_text(encoding="utf-8").replace("![[Daily/", "![[Archive/Daily/")
            (dest_root / note.name).write_text(text, encoding="utf-8")
            note.unlink()
            moved += 1
    print(f"moved {moved}")


def cmd_review_data(args) -> None:
    since = now().date() - dt.timedelta(days=args.days)
    print("# Cap report")
    files = [(GLOBAL_MEMORY, GLOBAL_CAP)] + [(p, PROJECT_CAP) for p in sorted(PROJECTS.glob("*/Memory.md"))]
    for path, cap in files:
        if path.exists():
            n = line_count(path)
            flag = "  OVER CAP" if n > cap else ("  near cap" if n > cap * 0.9 else "")
            print(f"- {path.relative_to(VAULT).as_posix()}: {n}/{cap}{flag}")
    print(f"\n# Threads since {since}")
    rows = []
    for p in thread_files():
        meta, body = read_note(p)
        try:
            d = dt.date.fromisoformat(meta.get("date", ""))
        except ValueError:
            continue
        if d >= since:
            rows.append((meta.get("date"), meta.get("start", ""), p, meta, body))
    for date, start, p, meta, body in sorted(rows, key=lambda r: (r[0], r[1])):
        print(f"\n## [[{p.relative_to(VAULT).with_suffix('').as_posix()}]] "
              f"({meta.get('project')}, {date} {start}) {meta.get('title', '')}")
        print("Decisions:\n" + (section(body, "Decisions") or "None."))
        print("Tenet candidates:\n" + (section(body, "Tenet candidates") or "None."))
    if not rows:
        print("No threads in this period.")


def git_base() -> list:
    """A vault that is itself a clone (cloud sessions, git-only setups) keeps .git inside.
    A vault in a synced folder keeps its git data outside, in config git_dir."""
    if (VAULT / ".git").exists():
        return [GIT, "-C", str(VAULT)]
    return [GIT, "--git-dir", str(GIT_DIR), "--work-tree", str(VAULT)]


def has_git() -> bool:
    return (VAULT / ".git").exists() or (GIT_DIR / "HEAD").exists()


def git(*a, timeout=60):
    return subprocess.run(git_base() + list(a), capture_output=True, text=True, cwd=str(VAULT),
                          timeout=timeout, **_no_window())


def push_with_retry(tries: int = 4) -> bool:
    import time
    for i in range(tries):
        pull = git("pull", "--rebase", "--autostash", "-q")
        if pull.returncode != 0:
            git("rebase", "--abort")
            log(f"git: pull failed: {pull.stderr.strip()[:300]}")
            return False
        if git("push", "-q").returncode == 0:
            return True
        time.sleep(2 * (i + 1))
    return False


def cmd_publish(args) -> None:
    f = Path(args.file).expanduser().resolve()
    try:
        rel = f.relative_to(VAULT.resolve())
    except ValueError:
        sys.exit(f"{f} is not inside the vault {VAULT}")
    if not f.exists():
        sys.exit(f"{f} does not exist")
    git("add", "--", rel.as_posix())
    git("commit", "-q", "-m", f"thread: {rel.stem}")
    if push_with_retry():
        print(f"published {rel.as_posix()}")
    else:
        sys.exit("publish failed: commit kept locally; run publish again, or check ~/.midgard/midgard.log")


def daily_needs_rebuild(date: str) -> bool:
    note = DAILY / f"{date}.md"
    stems = {p.stem for p in (DAILY / date).glob("*.md")}
    if not note.exists():
        return bool(stems)
    text = note.read_text(encoding="utf-8", errors="replace")
    embedded = set(re.findall(r"!\[\[Daily/" + re.escape(date) + r"/([^\]|]+)", text))
    return embedded != stems


def is_sync_host() -> bool:
    if (VAULT / ".git").exists():          # git-only: every clone syncs itself
        return True
    host = CONFIG.get("sync_host")
    return bool(host) and host == platform.node() and (GIT_DIR / "HEAD").exists()


def cmd_git_sync(_args) -> None:
    if not has_git():
        print("no git set up for this vault; run install.py --git-sync or --git-only first")
        return
    if not is_sync_host():
        print(f"not the sync computer ({CONFIG.get('sync_host') or 'none set'}); skipping")
        return
    try:
        git("add", "-A")
        git("commit", "-q", "-m", f"sync: {platform.node()} {now():%Y-%m-%d %H:%M}")
        pull = git("pull", "--rebase", "--autostash", "-q")
        if pull.returncode != 0:
            git("rebase", "--abort")
            log(f"git-sync: pull failed, left for {OWNER}: {pull.stderr.strip()[:300]}")
            return
        if DAILY.exists():
            for d in sorted(x.name for x in DAILY.iterdir() if x.is_dir() and DATE_RE.match(x.name)):
                if daily_needs_rebuild(d):
                    rebuild_daily(d)
        git("add", "-A")
        git("commit", "-q", "-m", f"daily notes: {now():%Y-%m-%d %H:%M}")
        if git("push", "-q").returncode != 0 and not push_with_retry():
            log("git-sync: push failed")
    except Exception as exc:
        log(f"git-sync: error {exc!r}")


KIT = SYSTEM / "repo-kit"
KIT_START, KIT_END = "<!-- midgard:start -->", "<!-- midgard:end -->"


def install_kit(repo: Path) -> list:
    """Copy the repo kit into a project repo. Safe to rerun; returns what changed."""
    changed = []
    claude_dir = repo / ".claude"
    claude_dir.mkdir(exist_ok=True)
    script = claude_dir / "midgard-start.sh"
    src = "".join(l for l in (KIT / "midgard-start.sh").read_text(encoding="utf-8").splitlines(True)
                  if not l.startswith("# Copy to"))
    if not script.exists() or script.read_text(encoding="utf-8") != src:
        script.write_text(src, encoding="utf-8")
        changed.append(".claude/midgard-start.sh")
    script.chmod(0o755)
    settings_path = claude_dir / "settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.exists() else {}
    ours = json.loads((KIT / "settings-hook.json").read_text(encoding="utf-8"))["hooks"]["SessionStart"][0]
    groups = [g for g in settings.setdefault("hooks", {}).get("SessionStart", [])
              if "midgard-start.sh" not in json.dumps(g)]
    new_groups = groups + [ours]
    if settings["hooks"].get("SessionStart") != new_groups:
        settings["hooks"]["SessionStart"] = new_groups
        settings_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        changed.append(".claude/settings.json")
    block = (KIT / "CLAUDE-block.md").read_text(encoding="utf-8").strip()
    cm = repo / "CLAUDE.md"
    text = cm.read_text(encoding="utf-8") if cm.exists() else ""
    if KIT_START in text and KIT_END in text:
        pre, rest = text.split(KIT_START, 1)
        new = pre + block + rest.split(KIT_END, 1)[1]
    else:
        new = (text.rstrip() + "\n\n" if text.strip() else "") + block + "\n"
    if new != text:
        cm.write_text(new, encoding="utf-8")
        changed.append("CLAUDE.md")
    return changed


def cmd_install_kit(args) -> None:
    repo = Path(args.repo).expanduser().resolve()
    if not (repo / ".git").exists():
        sys.exit(f"{repo} is not a git repo")
    changed = install_kit(repo)
    print("kit: " + (", ".join(changed) if changed else "already up to date"))


def cmd_onboard(args) -> None:
    repo = Path(args.repo).expanduser().resolve()
    args.path = str(repo)
    cmd_register(args)
    if has_git():
        name = args.project.strip().lower()
        for rel in ("Projects/_registry.md", f"Projects/{name}/Memory.md"):
            git("add", "--", rel)
        git("commit", "-q", "-m", f"register: {name}")
        print("vault: " + ("published registry and project memory" if push_with_retry()
                           else "PUBLISH FAILED, commit kept locally; rerun `midgard.py publish Projects/_registry.md`"))
    cmd_install_kit(args)
    print("Next: commit the kit files in the project repo and merge them into its default branch "
          "(or the integration branch its CONTRIBUTING rules name).")


REVIEW_TOOLS = "Read,Glob,Grep,Write,Edit,Bash(python3 _system/midgard.py:*),Bash(python _system/midgard.py:*)"


def quarterly_review_due() -> bool:
    today = now().date()
    return today.month in (1, 4, 7, 10) and today.day <= 7


def cmd_review(args) -> None:
    prompt = ("You are running the scheduled Midgard memory review. The current folder is the vault root. "
              "Read _system/prompts/weekly-review.md and follow it exactly. Only write files under Reviews/; "
              "the archive command may move old daily notes. Never edit any Memory.md, "
              "Archive/retired-tenets.md or thread file.")
    if args.agent == "kimi":
        kimi = args.kimi or shutil.which("kimi")
        if not kimi:
            sys.exit("kimi CLI not found; pass --kimi /path/to/kimi")
        cmd = [kimi, "-p", prompt, "--output-format", "text"]
        if args.model:
            cmd += ["--model", args.model]
    elif args.agent == "mistral":
        vibe = args.vibe or shutil.which("vibe")
        if not vibe:
            sys.exit("vibe CLI not found; pass --vibe /path/to/vibe")
        # Headless Vibe refuses shell commands unless every command is approved, so run them here instead.
        report = io.StringIO()
        with contextlib.redirect_stdout(report):
            days = 90 if quarterly_review_due() else 7
            cmd_review_data(argparse.Namespace(days=days))
        r = run_vibe(vibe, args.model,
                     f"{prompt}\n\nYou can't run shell commands in this session. The review-data output for the last {days} days is below, and "
                     f"the archive command runs by itself when you finish.\n\n{report.getvalue()}",
                     VAULT, 1800, "--trust", "--approval-policy", "accept-edits")
        if r.returncode == 0:
            cmd_archive(argparse.Namespace(days=90))
    else:
        claude = args.claude or shutil.which("claude")
        if not claude:
            sys.exit("claude CLI not found; pass --claude /path/to/claude")
        cmd = [claude, "-p", prompt, "--model", args.model or DEFAULT_MODEL,
               "--permission-mode", "acceptEdits", "--allowedTools", REVIEW_TOOLS]
    if args.agent != "mistral":
        env = dict(os.environ)
        env[CHILD_ENV] = "1"
        r = subprocess.run(cmd, cwd=str(VAULT), env=env, capture_output=True, text=True,
                           timeout=1800, encoding="utf-8", **_no_window())
    log(f"review: exit {r.returncode}: {(r.stdout or r.stderr).strip()[-300:]}")
    print((r.stdout or r.stderr).strip())
    if r.returncode != 0:
        sys.exit(r.returncode)


def cmd_context(args) -> None:
    print(build_context(args.cwd or os.getcwd(), "debug", now()))


def _utf8_stdio() -> None:
    # Windows consoles default to a legacy code page; never crash on a path or title.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main() -> None:
    _utf8_stdio()
    ap = argparse.ArgumentParser(prog="midgard")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("session-start")
    p.add_argument("--agent", choices=("claude", "kimi", "mistral"), default="claude")
    p = sub.add_parser("session-stop")
    p.add_argument("--agent", choices=("claude", "kimi"), default="claude")
    p = sub.add_parser("session-end")
    p.add_argument("--agent", choices=("claude", "kimi", "mistral"), default="claude")
    p.add_argument("--claude")
    p.add_argument("--kimi")
    p.add_argument("--vibe")
    p.add_argument("--model")
    p = sub.add_parser("summarize")
    p.add_argument("job")
    p.add_argument("--agent", choices=("claude", "kimi", "mistral"))
    p.add_argument("--claude")
    p.add_argument("--kimi")
    p.add_argument("--vibe")
    p.add_argument("--model")
    p = sub.add_parser("thread-path")
    p.add_argument("--cwd")
    p = sub.add_parser("daily")
    p.add_argument("--date")
    p = sub.add_parser("register")
    p.add_argument("project")
    p.add_argument("--path")
    p = sub.add_parser("archive")
    p.add_argument("--days", type=int, default=90)
    p = sub.add_parser("review-data")
    p.add_argument("--days", type=int, default=7)
    p = sub.add_parser("context")
    p.add_argument("--cwd")
    p = sub.add_parser("publish")
    p.add_argument("file")
    sub.add_parser("git-sync")
    p = sub.add_parser("review")
    p.add_argument("--agent", choices=("claude", "kimi", "mistral"), default="claude")
    p.add_argument("--claude")
    p.add_argument("--kimi")
    p.add_argument("--vibe")
    p.add_argument("--model")
    p = sub.add_parser("install-kit")
    p.add_argument("--repo", default=".")
    p = sub.add_parser("onboard")
    p.add_argument("project")
    p.add_argument("--repo", default=".")
    args = ap.parse_args()
    handlers = {"session-start": cmd_session_start, "session-stop": cmd_session_stop,
                "session-end": cmd_session_end, "summarize": cmd_summarize,
                "thread-path": cmd_thread_path, "daily": cmd_daily,
                "register": cmd_register, "archive": cmd_archive,
                "review-data": cmd_review_data, "context": cmd_context,
                "publish": cmd_publish, "git-sync": cmd_git_sync,
                "install-kit": cmd_install_kit, "onboard": cmd_onboard, "review": cmd_review}
    if args.cmd in ("session-start", "session-stop", "session-end"):
        try:
            handlers[args.cmd](args)
        except Exception as exc:          # a hook must never break the host agent
            log(f"{args.cmd}: error {exc!r}")
        return
    handlers[args.cmd](args)


if __name__ == "__main__":
    main()
