import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TEMPLATE = REPO / "vault"


class Env:
    """A throwaway vault, home folder and git setup for one test."""

    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.home = tmp / "home"
        self.home.mkdir()
        self.vault = tmp / "Midgard"
        shutil.copytree(TEMPLATE, self.vault, ignore=shutil.ignore_patterns("__pycache__"))
        gitconfig = tmp / "gitconfig"
        gitconfig.write_text("[user]\n\tname = Test\n\temail = test@example.com\n"
                             "[commit]\n\tgpgsign = false\n[init]\n\tdefaultBranch = main\n")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GIT_CONFIG", "CLAUDE_CODE", "MIDGARD"))}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home),
                        GIT_CONFIG_GLOBAL=str(gitconfig), GIT_CONFIG_NOSYSTEM="1",
                        GIT_TERMINAL_PROMPT="0")

    @property
    def script(self) -> Path:
        return self.vault / "_system" / "midgard.py"

    def midgard(self, *args, stdin=None, env=None, cwd=None, check=True):
        e = dict(self.env, **(env or {}))
        r = subprocess.run([sys.executable, str(self.script), *args], input=stdin or "", env=e,
                           capture_output=True, text=True, encoding="utf-8", cwd=cwd or str(self.tmp))
        if check and r.returncode != 0:
            raise AssertionError(f"midgard {args} failed:\n{r.stdout}\n{r.stderr}")
        return r

    def install(self, *args, check=True):
        r = subprocess.run([sys.executable, str(self.vault / "_system" / "install.py"), *args,
                            "--claude-dir", str(self.home / ".claude"),
                            "--gemini-dir", str(self.home / ".gemini"),
                            "--antigravity-dir", str(self.home / ".gemini" / "config"),
                            "--no-schedule"],
                           env=self.env, capture_output=True, text=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, cwd=str(self.tmp))
        if check and r.returncode != 0:
            raise AssertionError(f"install {args} failed:\n{r.stdout}\n{r.stderr}")
        return r

    def kimi(self, *args, check=True):
        r = subprocess.run([sys.executable, str(self.vault / "_system" / "install.py"), "--kimi", *args,
                            "--kimi-dir", str(self.home / ".kimi-code"), "--no-schedule"],
                           env=self.env, capture_output=True, text=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, cwd=str(self.tmp))
        if check and r.returncode != 0:
            raise AssertionError(f"install --kimi {args} failed:\n{r.stdout}\n{r.stderr}")
        return r

    def mistral(self, *args, check=True):
        r = subprocess.run([sys.executable, str(self.vault / "_system" / "install.py"), "--mistral", *args,
                            "--vibe-dir", str(self.home / ".vibe"), "--no-schedule"],
                           env=self.env, capture_output=True, text=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, cwd=str(self.tmp))
        if check and r.returncode != 0:
            raise AssertionError(f"install --mistral {args} failed:\n{r.stdout}\n{r.stderr}")
        return r

    def init(self, repo="alex/midgard"):
        return self.install("--init", "--owner", "Alex", "--memory-repo", repo, "--timezone", "UTC")

    def git(self, *args, cwd):
        return subprocess.run(["git", *args], cwd=str(cwd), env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def make_repo(self, name: str, remote: str) -> Path:
        d = self.tmp / name
        d.mkdir()
        self.git("init", "-q", cwd=d)
        self.git("remote", "add", "origin", remote, cwd=d)
        return d

    def register(self, remote_key: str, project: str) -> None:
        reg = self.vault / "Projects" / "_registry.md"
        reg.write_text(reg.read_text(encoding="utf-8") + f"| {remote_key} | {project} |\n", encoding="utf-8")

    def config(self) -> dict:
        return json.loads((self.vault / "_system" / "config.json").read_text())

    def transcript(self, entries) -> Path:
        p = self.tmp / f"t{time.time_ns()}.jsonl"
        p.write_text("\n".join(json.dumps(e) for e in entries))
        return p

    def kimi_wire(self, session_id, records) -> Path:
        p = (self.home / ".kimi-code" / "sessions" / "wd_test" / session_id /
             "agents" / "main" / "wire.jsonl")
        p.parent.mkdir(parents=True, exist_ok=True)
        entries = [{"type": "metadata", "protocol_version": "1.5", "created_at": 1760000000000}, *records]
        p.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")
        return p

    def vibe_session(self, session_id, entries, journal=(), compress=False) -> Path:
        """A session directory as Vibe 3.2 stores it: CURRENT names a generation, whose manifest lists
        the history chunks and the journal segment with everything recorded since."""
        d = self.home / ".vibe" / "logs" / "session" / "unified" / session_id
        gen = d / "generations" / "0000000000000016"
        gen.mkdir(parents=True)
        (d / "chunks").mkdir()
        (d / "journal").mkdir()
        chunks = []
        for i in range(0, len(entries), 2):          # more than one chunk, to check their order
            body = json.dumps(entries[i:i + 2]).encode()
            chunks.append(hashlib.sha256(body).hexdigest())
            name = d / "chunks" / f"{chunks[-1]}.json"
            if compress:
                name.with_suffix(".json.gz").write_bytes(gzip.compress(body))
            else:
                name.write_bytes(body)
        (gen / "projection-state.json").write_text(json.dumps({"snapshot": {"history": {"entries": []}}}))
        (gen / "manifest.json").write_text(json.dumps({
            "projection_state": {"path": "projection-state.json", "chunks": chunks},
            "recovery_journal_segment": {"first_sequence": 17, "path": "journal/0000000000000017.jsonl"}}))
        (d / "journal" / "0000000000000017.jsonl").write_text("".join(
            json.dumps({"type": "projection_delta", "payload": {"delta": [op]}}) + "\n" for op in journal))
        (d / "CURRENT").write_text(json.dumps({"generation": gen.name, "store_format_minor": 10}))
        return d

    def wait_for(self, pattern: str, timeout=20):
        deadline = time.time() + timeout
        while time.time() < deadline:
            hits = list((self.vault / "Daily").glob(pattern))
            if hits:
                time.sleep(0.3)
                return hits
            time.sleep(0.2)
        log = self.home / ".midgard" / "midgard.log"
        raise AssertionError(f"no file matching {pattern}; log:\n{log.read_text() if log.exists() else '(none)'}")


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


def user(text, ts, cwd=None):
    e = {"type": "user", "timestamp": ts, "message": {"role": "user", "content": text}}
    if cwd:
        e["cwd"] = cwd
    return e


def edit(path, ts):
    return {"type": "assistant", "timestamp": ts,
            "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Edit",
                                                          "input": {"file_path": path}}]}}


def kimi_prompt(text, ts):
    return {"type": "turn.prompt", "time": ts,
            "input": [{"type": "text", "text": text}], "origin": {"kind": "user"}}


def vibe_message(role, text, ms):
    return {"type": "message", "role": role, "id": f"{role}-{ms}", "createdAt": ms, "updatedAt": ms,
            "content": [{"type": "text", "text": text}]}


def vibe_tool(name, args, ms, ok=True):
    return {"type": "effect", "id": f"effect-{ms}", "createdAt": ms, "updatedAt": ms,
            "detail": {"kind": "tool", "toolName": name, "input": args},
            "state": {"status": "completed", "output": {"type": "success" if ok else "failure"}}}
