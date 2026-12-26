import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from test_midgard import load_module


def test_codex_install_uses_existing_vault(env):
    vault = env.tmp / "Existing vault"
    (vault / "_system").mkdir(parents=True)
    (vault / "Memory.md").write_text("A standing preference.", encoding="utf-8")
    legacy = vault / "_system" / "midgard.py"
    legacy.write_text("# Existing scripts\n", encoding="utf-8")
    codex_dir = env.home / "Codex home"
    codex_dir.mkdir()
    path = codex_dir / "hooks.json"
    other = {"description": "My hooks", "hooks": {"SessionStart": [
        {"hooks": [{"type": "command", "command": "do-something-else"}]},
    ]}}
    original = json.dumps(other)
    path.write_text(original, encoding="utf-8")
    args = ("--client", "codex", "--codex-dir", str(codex_dir), "--vault", str(vault))
    assert "would write" in env.install(*args, "--dry-run").stdout
    assert path.read_text(encoding="utf-8") == original

    env.install(*args)
    settings = json.loads(path.read_text(encoding="utf-8"))
    assert settings["description"] == other["description"]
    assert settings["hooks"]["SessionStart"][0] == other["hooks"]["SessionStart"][0]
    command = settings["hooks"]["SessionStart"][1]["hooks"][0]["command"]
    shell = (["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command] if os.name == "nt"
             else ["sh", "-c", command])
    started = subprocess.run(shell, input=json.dumps({"cwd": str(env.tmp)}), env=env.env,
                             cwd=env.tmp, capture_output=True, encoding="utf-8", check=True)
    assert "A standing preference." in json.loads(started.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "unchanged" in env.install(*args).stdout
    assert not (env.home / ".claude").exists()
    assert legacy.read_text(encoding="utf-8") == "# Existing scripts\n"
    env.install(*args, "--uninstall")
    assert json.loads(path.read_text(encoding="utf-8")) == other


@pytest.mark.parametrize("paginated", [False, True])
def test_codex_hooks_read_and_log_project_memory(env, paginated):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    env.midgard("register", "app", "--path", str(repo))
    (env.vault / "Memory.md").write_text("Global tenet.", encoding="utf-8")
    session_id = "019edb11-1234-7777-a111-49d84364df01"
    cwd = str(repo)
    payload = {"cwd": cwd, "session_id": session_id}
    response = env.midgard("session-start", "--client", "codex", stdin=json.dumps(payload))
    ctx = json.loads(response.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Global tenet." in ctx and "Project memory (Projects/app/Memory.md)" in ctx

    def event(timestamp, **fields):
        return {"type": "event_msg", "timestamp": timestamp, "payload": fields}

    old = "2026-03-01T12:00:00Z"
    new = "2026-03-02T13:00:00Z"
    done = "2026-03-02T13:04:00Z"
    prompt = "Fix the login bug API_KEY=supersecretvalue"
    turns = [
        {"type": "session_meta", "payload": {"id": session_id, "cwd": cwd, "git": {"branch": "fix/login"}}},
        {"type": "response_item", "timestamp": new, "payload": {"type": "message", "role": "user",
                                                               "content": [{"text": "generated context"}]}},
    ]
    if paginated:
        turns.extend([
            event(old, type="item_completed", item={"type": "UserMessage", "content": [{"text": "Old prompt"}]}),
            event(new, type="item_completed", item={"type": "UserMessage", "content": [{"text": prompt}]}),
            event(done, type="item_completed", item={"type": "FileChange", "status": "completed",
                                                     "changes": {"login.py": {"type": "update"}}}),
            event(done, type="item_completed", item={"type": "AgentMessage", "content": [{"text": "Done"}]}),
        ])
    else:
        turns.extend([
            event(old, type="user_message", message="Old prompt"),
            event(new, type="user_message", message=prompt),
            event(done, type="patch_apply_end", success=True, changes={"login.py": {"type": "update"}}),
            event(done, type="agent_message", message="Done"),
        ])
    transcript = env.transcript(turns)
    payload["transcript_path"] = str(transcript)
    data = load_module(env).parse_transcript(transcript, "codex")
    assert data["user_turns"] == 1 and data["turns"] == [("USER", prompt), ("CODEX", "Done")]

    env.midgard("session-end", "--client", "codex", "--codex", str(env.tmp / "no-codex"),
                stdin=json.dumps(payload))
    thread, = env.wait_for("2026-03-02/*.md")
    note = thread.read_text(encoding="utf-8")
    assert 'client: "codex"' in note and 'branch: "fix/login"' in note
    assert "Fix the login bug API_KEY=[REDACTED]" in note and "login.py" in note
    assert "Old prompt" not in note and "supersecretvalue" not in note
    assert not thread.parent.with_suffix(".md").exists()


def test_codex_summary_uses_stdin_and_isolated_exec(env, monkeypatch):
    env.init()
    midgard = load_module(env)

    def run(cmd, *, input, cwd, **kwargs):
        assert cmd[0] == sys.executable and cmd[-1] == "-"
        assert "--ephemeral" in cmd and "--ignore-user-config" in cmd and "read-only" in cmd
        assert "CODEX: Done" in input and "supersecretvalue" not in input
        output = Path(cmd[cmd.index("--output-last-message") + 1])
        assert output.parent == Path(cwd)
        output.write_text("TITLE: Fix login\nSLUG: fix-login\n---BODY---\n### Goal\nFix login.", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(midgard.subprocess, "run", run)
    digest = midgard.build_digest([("USER", "API_KEY=supersecretvalue"), ("CODEX", "Done")])
    assert midgard.call_codex(sys.executable, None, "app", ["login.py"], digest)[:2] == ("Fix login", "fix-login")
