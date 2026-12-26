import json
import os
from types import SimpleNamespace
from unittest import mock

import pytest

from conftest import kimi_prompt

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


def test_parse_kimi_wire_filters_noise_and_collects_files(env):
    env.init()
    m = load_module(env)
    wire = env.tmp / "wire.jsonl"
    records = [
        {"type": "metadata", "protocol_version": "1.5", "created_at": 1760000000000},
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
         "event": {"type": "tool.call", "name": "Edit", "args": {"file_path": "src/login.ts"}}},
        {"type": "turn.prompt", "time": 1772431204000,
         "input": [{"type": "text", "text": "Add a test"}], "origin": {"kind": "user"}},
    ]
    wire.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    data = m.parse_transcript(wire)
    assert data["user_turns"] == 2 and data["first_user"] == "Fix login"
    assert data["files"] == ["src/login.ts"]
    digest = m.build_digest(data["turns"])
    assert "redirect loop" in digest and "private reasoning" not in digest and "injected" not in digest


def test_kimi_latest_stretch_omits_old_work(env):
    env.init()
    m = load_module(env)
    old = 1767225600000
    new = old + 7 * 60 * 60 * 1000
    wire = env.kimi_wire("latest", [
        {"type": "turn.prompt", "time": old, "input": "old work", "origin": {"kind": "user"}},
        {"type": "turn.prompt", "time": old + 1000, "input": "more old work", "origin": {"kind": "user"}},
        {"type": "turn.prompt", "time": new, "input": "new work", "origin": {"kind": "user"}},
        {"type": "turn.prompt", "time": new + 1000, "input": "finish new work", "origin": {"kind": "user"}},
    ])
    data = m.parse_transcript(wire)
    digest = m.build_digest(data["turns"])
    assert data["user_turns"] == 2 and data["first_user"] == "new work"
    assert data["start"].timestamp() * 1000 == new
    assert "new work" in digest and "old work" not in digest


@pytest.mark.skipif(os.name == "nt", reason="shell stub for the kimi CLI")
def test_summary_from_kimi_cli(env):
    env.init()
    stub = env.tmp / "kimi"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf '• TITLE: Login fix\\nSLUG: login fix\\n---BODY---\\n"
                    "## Goal\\nFix login.\\n\\n## Decisions\\n- Use PKCE\\n'\n")
    stub.chmod(0o755)
    wire = env.kimi_wire("k4", [
        {"type": "turn.prompt", "time": 1772431200000, "input": "fix login", "origin": {"kind": "user"}},
        {"type": "turn.prompt", "time": 1772431201000, "input": "thanks", "origin": {"kind": "user"}},
    ])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "k4", "cwd": str(env.tmp),
                               "transcript_path": str(wire), "agent": "kimi"}))
    env.midgard("summarize", str(job), "--agent", "kimi", "--kimi", str(stub))
    [entry] = list((env.vault / "Daily").glob("*/*-general-login-fix.md"))
    assert 'logged_by: "auto"' in entry.read_text() and "Use PKCE" in entry.read_text()


def test_kimi_output_parser(env):
    m = load_module(env)
    result = m.parse_kimi_output("• TITLE: A b\nSLUG: x y\n---BODY---\n## Goal\ng\n")
    assert result == ("A b", "x-y", "### Goal\ng")


def test_call_kimi_uses_stdin_and_only_explicit_model(env, monkeypatch):
    env.init()
    m = load_module(env)
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="TITLE: T\nSLUG: s\n---BODY---\n## Goal\ng\n", stderr="")

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    for model in ("", "kimi-test-model"):
        result = m.call_kimi("kimi-bin", model, "project", ["a.py"], "digest")
        assert result == ("T", "s", "### Goal\ng")
    first, second = calls
    assert first[0][:5] == ["kimi-bin", "-p", "--stdin", "--output-format", "text"]
    assert "--model" not in first[0] and "sonnet" not in first[0]
    assert second[0][-2:] == ["--model", "kimi-test-model"]
    assert first[1]["input"].endswith("Transcript digest:\ndigest")
    assert first[1]["env"][m.CHILD_ENV] == "1"


def test_kimi_review_uses_kimi_flags_only(env, monkeypatch):
    env.init()
    m = load_module(env)
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="reviewed", stderr="")

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    m.cmd_review(SimpleNamespace(agent="kimi", kimi="kimi-bin", claude=None, model=""))
    m.cmd_review(SimpleNamespace(agent="kimi", kimi="kimi-bin", claude=None, model="kimi-test-model"))
    assert calls[0][0][:2] == ["kimi-bin", "-p"]
    assert calls[0][0][-2:] == ["--output-format", "text"]
    assert "--model" not in calls[0][0]
    assert calls[1][0][-2:] == ["--model", "kimi-test-model"]
    for cmd, kwargs in calls:
        assert "--permission-mode" not in cmd and "--allowedTools" not in cmd
        assert kwargs["cwd"] == str(m.VAULT) and kwargs["env"][m.CHILD_ENV] == "1"


def test_kimi_session_end_discovers_and_summarizes(env):
    env.init()
    wire = env.kimi_wire("k5", [
        {"type": "turn.prompt", "time": 1772431200000, "input": "fix login", "origin": {"kind": "user"}},
        {"type": "turn.prompt", "time": 1772431201000, "input": "thanks", "origin": {"kind": "user"}},
    ])
    env.midgard("session-end", "--agent", "kimi", "--kimi", str(env.tmp / "none"),
                stdin=json.dumps({"session_id": "k5", "cwd": str(env.tmp)}),
                env={"KIMI_CODE_HOME": str(env.home / ".kimi-code")})
    [entry] = env.wait_for("*/*-general-fix-login.md")
    assert 'logged_by: "auto-fallback"' in entry.read_text()
    log = (env.home / ".midgard" / "midgard.log").read_text()
    assert "summarize: kimi " in log
    assert "summarize: claude " not in log


def test_kimi_install_uses_kimi_code_home(env):
    import subprocess
    import sys

    env.init()
    custom = env.tmp / "custom-kimi-home"
    result = subprocess.run(
        [sys.executable, str(env.vault / "_system" / "install.py"), "--kimi", "--no-schedule"],
        env=dict(env.env, KIMI_CODE_HOME=str(custom)), capture_output=True, text=True,
        encoding="utf-8", stdin=subprocess.DEVNULL, cwd=str(env.tmp))
    assert result.returncode == 0, result.stdout + result.stderr
    assert (custom / "config.toml").exists()
    assert not (env.home / ".kimi-code" / "config.toml").exists()


def scheduled(env, *args):
    """The job lines a dry run prints, with scheduling switched on."""
    import subprocess
    import sys

    out = subprocess.run([sys.executable, str(env.vault / "_system" / "install.py"), *args, "--dry-run",
                          "--claude-dir", str(env.home / ".claude"), "--kimi-dir", str(env.home / ".kimi-code")],
                         env=env.env, capture_output=True, text=True, encoding="utf-8", check=True,
                         stdin=subprocess.DEVNULL, cwd=str(env.tmp)).stdout
    return [" ".join(line.split()[1:3]) for line in out.splitlines() if "min)" in line or "s at " in line]


def test_kimi_uninstall_leaves_shared_and_claude_jobs(env):
    env.init()
    assert scheduled(env, "--kimi", "--uninstall") == ["remove review-kimi"]
    assert scheduled(env, "--uninstall") == ["remove git-sync", "remove review", "remove daily-index"]


def test_kimi_review_has_its_own_job(env):
    env.init()
    assert scheduled(env, "--kimi", "--reviews", "--kimi-cli", "kimi-bin") == ["schedule review-kimi"]
    assert scheduled(env, "--reviews", "--claude", "claude-bin") == ["schedule review"]


def test_kimi_checkpoint_is_replaced_by_the_session_summary(env):
    env.init()
    wire = env.kimi_wire("k-checkpoint", [kimi_prompt("fix login", 1772431200000), kimi_prompt("thanks", 1772431201000)])
    checkpoint = env.vault / "Daily" / "2026-03-02" / "early.md"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_text('---\ntype: thread\nproject: _general\nagent: kimi\nsession_id: k-checkpoint\n---\nearly\n')
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "k-checkpoint", "cwd": str(env.tmp),
                               "transcript_path": str(wire), "agent": "kimi"}))
    env.midgard("summarize", str(job), "--kimi", str(env.tmp / "none"))
    [entry] = (env.vault / "Daily" / "2026-03-02").glob("*.md")
    assert 'agent: "kimi"' in entry.read_text() and "early" not in entry.read_text()


def test_kimi_checkpoint_skill_names_its_own_thread_file(env):
    env.init()
    env.kimi()
    skill = (env.home / ".kimi-code" / "skills" / "midgard-log" / "SKILL.md").read_text(encoding="utf-8")
    assert "thread-path --agent kimi" in skill and "`agent: kimi`" in skill
    start = json.loads(env.midgard("session-start", "--agent", "kimi", stdin=json.dumps(
        {"session_id": "k-path", "cwd": str(env.tmp)})).stdout)["hookSpecificOutput"]["additionalContext"]
    path = env.midgard("thread-path", "--client", "kimi", "--session-id", "k-path").stdout.strip()
    assert path.rsplit("/", 1)[1][4:] in start


def test_kimi_and_codex_installs_run_one_at_a_time(env):
    env.init()
    r = env.install("--kimi", "--client", "codex", check=False)
    assert r.returncode != 0 and not (env.home / ".kimi-code").exists()
