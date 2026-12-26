import json
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest import mock

import pytest

from conftest import vibe_prompt
from test_midgard import load_module


def test_mistral_install_merges_config_and_uninstalls(env):
    env.init()
    vd = env.home / ".vibe"
    vd.mkdir()
    original = 'default_model = "mine"\n\n[[hooks]]\nevent = "Notification"\ncommand = "notify"\n'
    (vd / "config.toml").write_text(original)
    env.mistral()
    text = (vd / "config.toml").read_text()
    assert 'default_model = "mine"' in text and 'command = "notify"' in text
    assert text.count("# midgard:start") == 1
    assert 'event = "SessionStart"' in text and 'event = "Stop"' in text and 'event = "SessionEnd"' in text
    assert "session-start --agent mistral" in text and "session-stop --agent mistral" in text
    assert "session-end --agent mistral" in text
    assert "--model sonnet" not in text
    assert (vd / "AGENTS.md").exists()
    for name in ("midgard-log", "midgard-promote", "midgard-register-project"):
        assert (vd / "skills" / name / "SKILL.md").exists()
    assert "unchanged" in env.mistral().stdout
    env.mistral("--uninstall")
    assert "midgard.py" not in (vd / "config.toml").read_text()
    assert 'command = "notify"' in (vd / "config.toml").read_text()
    assert "midgard:start" not in (vd / "AGENTS.md").read_text()
    assert not (vd / "skills" / "midgard-log" / "SKILL.md").exists()


def test_mistral_install_does_not_touch_claude(env):
    env.init()
    env.mistral()
    assert not (env.home / ".claude" / "CLAUDE.md").exists()


def test_mistral_start_includes_global_memory_and_stop_saves_path(env):
    env.init()
    r = env.midgard("session-start", "--agent", "mistral",
                    stdin=json.dumps({"session_id": "v1", "cwd": str(env.tmp)}))
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Global memory (Memory.md)" in ctx
    assert "agent: mistral" in ctx
    wire = env.vibe_transcript("v1", [])
    env.midgard("session-stop", "--agent", "mistral", stdin=json.dumps({
        "session_id": "v1", "agent_id": "main", "cwd": str(env.tmp), "transcript_path": str(wire)}))
    cached = env.home / ".midgard" / "vibe-sessions" / "v1.json"
    assert json.loads(cached.read_text())["transcript_path"] == str(wire)


def test_mistral_stop_ignores_subagents_and_child_sessions(env):
    env.init()
    wire = env.vibe_transcript("v2", [])
    payload = json.dumps({"session_id": "v2", "agent_id": "agent-0", "transcript_path": str(wire)})
    env.midgard("session-stop", "--agent", "mistral", stdin=payload)
    env.midgard("session-stop", "--agent", "mistral", stdin=payload.replace("agent-0", "main"),
                env={"MIDGARD_CHILD": "1"})
    assert not (env.home / ".midgard" / "vibe-sessions" / "v2.json").exists()


def test_mistral_end_discovers_official_transcript_layout(env):
    env.init()
    wire = env.vibe_transcript("v3", [])
    m = load_module(env)
    m.STATE_DIR = env.home / ".midgard"
    with mock.patch.dict(os.environ, {"VIBE_HOME": str(env.home / ".vibe")}):
        assert m.vibe_transcript({"session_id": "v3"}) == wire


def test_parse_vibe_transcript_filters_noise_and_collects_files(env):
    env.init()
    m = load_module(env)
    wire = env.tmp / "transcript.jsonl"
    records = [
        {"type": "metadata", "protocol_version": "1.0", "created_at": 1760000000000},
        {"type": "turn.prompt", "time": 1772431200000, "input": [{"type": "text", "text": "Fix login"}],
         "origin": {"kind": "user"}},
        {"type": "context.append_message", "time": 1772431200001,
         "message": {"role": "user", "content": [{"type": "text", "text": "Fix login"}],
                     "origin": {"kind": "user"}}},
        {"type": "turn.prompt", "time": 1772431200002,
         "input": [{"type": "text", "text": "injected"}], "origin": {"kind": "injection"}},
        {"type": "context.append_loop_event", "time": 1772431201000,
         "event": {"type": "content.part", "part": {"type": "think", "think": "private reasoning"}}},
        {"type": "context.append_loop_event", "time": 1772431202000,
         "event": {"type": "content.part", "part": {"type": "text", "text": "I found the redirect loop."}}},
        {"type": "context.append_loop_event", "time": 1772431203000,
         "event": {"type": "tool.call", "name": "edit", "args": {"file_path": "src/login.ts"}}},
        {"type": "turn.prompt", "time": 1772431204000,
         "input": [{"type": "text", "text": "Add a test"}], "origin": {"kind": "user"}},
    ]
    wire.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    data = m.parse_transcript(wire)
    assert data["user_turns"] == 2 and data["first_user"] == "Fix login"
    assert data["files"] == ["src/login.ts"]
    digest = m.build_digest(data["turns"])
    assert "redirect loop" in digest and "private reasoning" not in digest and "injected" not in digest


def test_mistral_latest_stretch_omits_old_work(env):
    env.init()
    m = load_module(env)
    old = 1767225600000
    new = old + 7 * 60 * 60 * 1000
    wire = env.vibe_transcript("latest", [
        vibe_prompt("old work", old),
        vibe_prompt("more old work", old + 1000),
        vibe_prompt("new work", new),
        vibe_prompt("finish new work", new + 1000),
    ])
    data = m.parse_transcript(wire)
    digest = m.build_digest(data["turns"])
    assert data["user_turns"] == 2 and data["first_user"] == "new work"
    assert data["start"].timestamp() * 1000 == new
    assert "new work" in digest and "old work" not in digest


@pytest.mark.skipif(os.name == "nt", reason="shell stub for the vibe CLI")
def test_summary_from_vibe_cli(env):
    env.init()
    stub = env.tmp / "vibe"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf '• TITLE: Login fix\\nSLUG: login fix\\n---BODY---\\n"
                    "## Goal\\nFix login.\\n\\n## Decisions\\n- Use PKCE\\n'\n")
    stub.chmod(0o755)
    wire = env.vibe_transcript("v4", [
        vibe_prompt("fix login", 1772431200000),
        vibe_prompt("thanks", 1772431201000),
    ])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "v4", "cwd": str(env.tmp),
                               "transcript_path": str(wire), "agent": "mistral"}))
    env.midgard("summarize", str(job), "--agent", "mistral", "--vibe", str(stub))
    [entry] = list((env.vault / "Daily").glob("*/*-general-login-fix.md"))
    text = entry.read_text()
    assert 'logged_by: "auto"' in text and "Use PKCE" in text and 'agent: "mistral"' in text


def test_vibe_output_parser(env):
    m = load_module(env)
    result = m.parse_vibe_output("• TITLE: A b\nSLUG: x y\n---BODY---\n## Goal\ng\n")
    assert result == ("A b", "x-y", "### Goal\ng")


def test_call_vibe_uses_stdin_and_only_explicit_model(env, monkeypatch):
    env.init()
    m = load_module(env)
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="TITLE: T\nSLUG: s\n---BODY---\n## Goal\ng\n", stderr="")

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    for model in ("", "mistral-test-model"):
        result = m.call_vibe("vibe-bin", model, "project", ["a.py"], "digest")
        assert result == ("T", "s", "### Goal\ng")
    first, second = calls
    assert first[0][:5] == ["vibe-bin", "-p", "--stdin", "--output-format", "text"]
    assert "--model" not in first[0] and "sonnet" not in first[0]
    assert second[0][-2:] == ["--model", "mistral-test-model"]
    assert first[1]["input"].endswith("Transcript digest:\ndigest")
    assert first[1]["env"][m.CHILD_ENV] == "1"


def test_mistral_review_uses_vibe_flags_only(env, monkeypatch):
    env.init()
    m = load_module(env)
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="reviewed", stderr="")

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    m.cmd_review(SimpleNamespace(agent="mistral", vibe="vibe-bin", claude=None, model=""))
    m.cmd_review(SimpleNamespace(agent="mistral", vibe="vibe-bin", claude=None, model="mistral-test-model"))
    assert calls[0][0][:2] == ["vibe-bin", "-p"]
    assert calls[0][0][-2:] == ["--output-format", "text"]
    assert "--model" not in calls[0][0]
    assert calls[1][0][-2:] == ["--model", "mistral-test-model"]
    for cmd, kwargs in calls:
        assert "--permission-mode" not in cmd and "--allowedTools" not in cmd
        assert kwargs["cwd"] == str(m.VAULT) and kwargs["env"][m.CHILD_ENV] == "1"


def test_mistral_session_end_discovers_and_summarizes(env):
    env.init()
    env.vibe_transcript("v5", [
        vibe_prompt("fix login", 1772431200000),
        vibe_prompt("thanks", 1772431201000),
    ])
    env.midgard("session-end", "--agent", "mistral", "--vibe", str(env.tmp / "none"),
                stdin=json.dumps({"session_id": "v5", "cwd": str(env.tmp)}),
                env={"VIBE_HOME": str(env.home / ".vibe")})
    [entry] = env.wait_for("*/*-general-fix-login.md")
    assert 'logged_by: "auto-fallback"' in entry.read_text()
    assert 'agent: "mistral"' in entry.read_text()
    log = (env.home / ".midgard" / "midgard.log").read_text()
    assert "summarize: vibe " in log
    assert "summarize: claude " not in log


def test_mistral_install_uses_vibe_home(env):
    env.init()
    custom = env.tmp / "custom-vibe-home"
    result = subprocess.run(
        [sys.executable, str(env.vault / "_system" / "install.py"), "--mistral", "--no-schedule"],
        env=dict(env.env, VIBE_HOME=str(custom)), capture_output=True, text=True,
        encoding="utf-8", stdin=subprocess.DEVNULL, cwd=str(env.tmp))
    assert result.returncode == 0, result.stdout + result.stderr
    assert (custom / "config.toml").exists()
    assert not (env.home / ".vibe" / "config.toml").exists()
