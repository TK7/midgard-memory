import json
import os
from unittest import mock

from test_midgard import load_module


def test_kimi_install_merges_config_and_uninstalls(env):
    env.init()
    kd = env.home / ".kimi-code"
    kd.mkdir()
    original = 'default_model = "mine"\n\n[[hooks]]\nevent = "Notification"\ncommand = "notify"\n'
    (kd / "config.toml").write_text(original)
    env.kimi()
    text = (kd / "config.toml").read_text()
    assert 'default_model = "mine"' in text and 'command = "notify"' in text
    assert text.count("# midgard:start") == 1
    assert 'event = "SessionStart"' in text and 'event = "Stop"' in text and 'event = "SessionEnd"' in text
    assert "session-start --agent kimi" in text and "session-stop --agent kimi" in text
    assert "session-end --agent kimi" in text
    assert "--model sonnet" not in text
    assert (kd / "AGENTS.md").exists()
    for name in ("midgard-log", "midgard-promote", "midgard-register-project"):
        assert (kd / "skills" / name / "SKILL.md").exists()
    assert "unchanged" in env.kimi().stdout
    env.kimi("--uninstall")
    assert "midgard.py" not in (kd / "config.toml").read_text()
    assert 'command = "notify"' in (kd / "config.toml").read_text()
    assert "midgard:start" not in (kd / "AGENTS.md").read_text()
    assert not (kd / "skills" / "midgard-log" / "SKILL.md").exists()


def test_kimi_install_does_not_touch_claude(env):
    env.init()
    env.kimi()
    assert not (env.home / ".claude" / "CLAUDE.md").exists()


def test_kimi_start_includes_global_memory_and_stop_saves_path(env):
    env.init()
    r = env.midgard("session-start", "--agent", "kimi",
                    stdin=json.dumps({"session_id": "k1", "cwd": str(env.tmp)}))
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Global memory (Memory.md)" in ctx
    wire = env.kimi_wire("k1", [])
    env.midgard("session-stop", "--agent", "kimi", stdin=json.dumps({
        "session_id": "k1", "agent_id": "main", "cwd": str(env.tmp), "transcript_path": str(wire)}))
    cached = env.home / ".midgard" / "kimi-sessions" / "k1.json"
    assert json.loads(cached.read_text())["transcript_path"] == str(wire)


def test_kimi_stop_ignores_subagents_and_child_sessions(env):
    env.init()
    wire = env.kimi_wire("k2", [])
    payload = json.dumps({"session_id": "k2", "agent_id": "agent-0", "transcript_path": str(wire)})
    env.midgard("session-stop", "--agent", "kimi", stdin=payload)
    env.midgard("session-stop", "--agent", "kimi", stdin=payload.replace("agent-0", "main"),
                env={"MIDGARD_CHILD": "1"})
    assert not (env.home / ".midgard" / "kimi-sessions" / "k2.json").exists()


def test_kimi_end_discovers_official_wire_layout(env):
    env.init()
    wire = env.kimi_wire("k3", [])
    m = load_module(env)
    m.STATE_DIR = env.home / ".midgard"
    with mock.patch.dict(os.environ, {"KIMI_CODE_HOME": str(env.home / ".kimi-code")}):
        assert m.kimi_transcript({"session_id": "k3"}) == wire
