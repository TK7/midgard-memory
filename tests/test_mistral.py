import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from conftest import vibe_message, vibe_tool
from test_midgard import load_module


def test_mistral_install_does_not_touch_claude(env):
    env.init()
    env.mistral()
    assert not (env.home / ".claude" / "CLAUDE.md").exists()


@pytest.mark.skipif(os.name == "nt", reason="shell stub for the vibe CLI")
def test_summary_from_vibe_cli(env):
    env.init()
    stub = env.tmp / "vibe"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf '• TITLE: Login fix\\nSLUG: login fix\\n---BODY---\\n"
                    "## Goal\\nFix login.\\n\\n## Decisions\\n- Use PKCE\\n'\n")
    stub.chmod(0o755)
    session = env.vibe_session("v4", [
        vibe_message("user", "fix login", 1772431200000),
        vibe_message("user", "thanks", 1772431201000),
    ])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "v4", "cwd": str(env.tmp),
                               "transcript_path": str(session), "agent": "mistral"}))
    env.midgard("summarize", str(job), "--agent", "mistral", "--vibe", str(stub))
    [entry] = list((env.vault / "Daily").glob("*/*-general-login-fix.md"))
    text = entry.read_text()
    assert 'logged_by: "auto"' in text and "Use PKCE" in text and 'agent: "mistral"' in text


def test_vibe_output_parser(env):
    m = load_module(env)
    result = m.parse_vibe_output("• TITLE: A b\nSLUG: x y\n---BODY---\n## Goal\ng\n")
    assert result == ("A b", "x-y", "### Goal\ng")


def test_mistral_install_uses_vibe_home(env):
    env.init()
    custom = env.tmp / "custom-vibe-home"
    result = subprocess.run(
        [sys.executable, str(env.vault / "_system" / "install.py"), "--mistral", "--no-schedule"],
        env=dict(env.env, VIBE_HOME=str(custom)), capture_output=True, text=True,
        encoding="utf-8", stdin=subprocess.DEVNULL, cwd=str(env.tmp))
    assert result.returncode == 0, result.stdout + result.stderr
    assert (custom / "hooks.toml").exists()
    assert not (env.home / ".vibe").exists()


OTHER_HOOK = '[[hooks]]\nname = "mine"\ntype = "post_agent"\ncommand = "notify"\n'


def test_mistral_install_adds_hooks_and_uninstalls(env):
    env.init()
    vd = env.home / ".vibe"
    vd.mkdir()
    (vd / "config.toml").write_text('active_model = "mine"\n')
    (vd / "hooks.toml").write_text(OTHER_HOOK)
    env.mistral()
    text = (vd / "hooks.toml").read_text()
    assert text.startswith(OTHER_HOOK) and text.count("# midgard:start") == 1
    assert 'type = "session_start"' in text and "session-start --agent mistral" in text
    assert 'type = "session_end"' in text and "session-end --agent mistral" in text
    assert "--model sonnet" not in text
    for name in ("midgard-log", "midgard-promote", "midgard-register-project"):
        assert (vd / "skills" / name / "SKILL.md").exists()
    assert "wrote" not in env.mistral().stdout
    env.mistral("--uninstall")
    assert (vd / "hooks.toml").read_text() == OTHER_HOOK
    assert (vd / "config.toml").read_text() == 'active_model = "mine"\n'
    assert "midgard:start" not in (vd / "AGENTS.md").read_text()
    assert not (vd / "skills" / "midgard-log" / "SKILL.md").exists()


def test_mistral_hooks_file_is_valid_toml_with_unique_names(env):
    tomllib = pytest.importorskip("tomllib")          # Python 3.11+
    env.init()
    (env.home / ".vibe").mkdir()
    (env.home / ".vibe" / "hooks.toml").write_text(OTHER_HOOK)
    env.mistral("--vibe-cli", "/opt/my tools/vibe")
    hooks = tomllib.loads((env.home / ".vibe" / "hooks.toml").read_text(encoding="utf-8"))["hooks"]
    assert [h["type"] for h in hooks] == ["post_agent", "session_start", "session_end"]
    assert len({h["name"] for h in hooks}) == 3
    assert '--vibe "/opt/my tools/vibe"' in hooks[2]["command"]


def test_mistral_install_moves_an_earlier_block_out_of_config(env):
    env.init()
    vd = env.home / ".vibe"
    vd.mkdir()
    (vd / "config.toml").write_text('active_model = "mine"\n\n# midgard:start\n[[hooks]]\n'
                                    'event = "Stop"\ncommand = "old"\n# midgard:end\n')
    env.mistral()
    assert (vd / "config.toml").read_text() == 'active_model = "mine"\n'


def test_mistral_install_refuses_an_inline_hooks_array(env):
    env.init()
    vd = env.home / ".vibe"
    vd.mkdir()
    (vd / "hooks.toml").write_text("hooks = []\n")
    r = env.mistral(check=False)
    assert r.returncode != 0 and "hooks.toml" in r.stderr
    assert (vd / "hooks.toml").read_text() == "hooks = []\n"


def test_mistral_skills_use_vibe_frontmatter_and_commands(env):
    env.init()
    env.mistral()
    for path in (env.home / ".vibe" / "skills").glob("*/SKILL.md"):
        text = path.read_text(encoding="utf-8")
        assert "user-invocable: true" in text and "disable-model-invocation: true" in text
        assert f"`/{path.parent.name}" in text
        assert "/skill:" not in text and "$ARGUMENTS" not in text      # Vibe has neither
    agents = (env.home / ".vibe" / "AGENTS.md").read_text(encoding="utf-8")
    assert "`/midgard-log" in agents and "/skill:" not in agents
    assert not any(line.startswith("@") for line in agents.splitlines())      # Vibe doesn't expand imports


def test_mistral_start_adds_context_in_vibes_format(env):
    env.init()
    r = env.midgard("session-start", "--agent", "mistral",
                    stdin=json.dumps({"hook_event_name": "session_start", "session_id": "v1", "cwd": str(env.tmp)}))
    ctx = json.loads(r.stdout)["hook_specific_output"]["additional_context"]
    assert "Global memory (Memory.md)" in ctx and "agent: mistral" in ctx


@pytest.mark.parametrize("compress", [False, True])
def test_parse_vibe_session(env, compress):
    env.init()
    m = load_module(env)
    t0 = 1772431200000
    replaced = vibe_message("assistant", "I found the redirect", t0 + 5000)
    session = env.vibe_session("p1", [
        vibe_message("user", "Fix login", t0),
        vibe_message("context", "injected", t0 + 1),
        {"type": "reasoning", "id": "r", "createdAt": t0 + 2, "content": [{"type": "text", "text": "private reasoning"}]},
        vibe_tool("file_system.edit", {"file_path": "src/login.ts"}, t0 + 1000),
        vibe_tool("file_system.write_file", {"path": "src/new.ts"}, t0 + 2000),
        vibe_tool("file_system.write_file", {"path": "src/denied.ts"}, t0 + 3000, ok=False),
        vibe_tool("bash", {"command": "npm test"}, t0 + 4000),
        replaced,
        vibe_message("user", "taken back", t0 + 5500),
    ], journal=[
        {"op": "replace_entry", "id": replaced["id"], "entry": vibe_message("assistant", "I found the redirect loop.", t0 + 5000)},
        {"op": "remove_entry", "id": f"user-{t0 + 5500}"},
        {"op": "append_entry", "entry": vibe_message("user", "Add a test", t0 + 6000)},
        {"op": "set_envelope", "state": {}},
    ], compress=compress)
    data = m.parse_transcript(session)
    assert data["user_turns"] == 2 and data["first_user"] == "Fix login"
    assert data["files"] == ["src/login.ts", "src/new.ts"]
    assert data["turns"][-2:] == [("VIBE", "I found the redirect loop."), ("USER", "Add a test")]
    assert ("TOOL", "bash npm test") in data["turns"]
    digest = m.build_digest(data["turns"])
    assert "private reasoning" not in digest and "injected" not in digest and "taken back" not in digest


def test_vibe_journal_can_replace_the_whole_history(env):
    env.init()
    session = env.vibe_session("p2", [vibe_message("user", "gone", 1772431200000)], journal=[
        {"op": "set_history_entries", "entries": [vibe_message("user", "kept", 1772431201000)]}])
    assert load_module(env).parse_transcript(session)["first_user"] == "kept"


def test_mistral_latest_stretch_omits_old_work(env):
    env.init()
    m = load_module(env)
    old = 1767225600000
    new = old + 7 * 60 * 60 * 1000
    session = env.vibe_session("latest", [
        vibe_message("user", "old work", old),
        vibe_message("user", "more old work", old + 1000),
        vibe_message("user", "new work", new),
        vibe_message("user", "finish new work", new + 1000),
    ])
    data = m.parse_transcript(session)
    digest = m.build_digest(data["turns"])
    assert data["user_turns"] == 2 and data["first_user"] == "new work"
    assert data["start"].timestamp() * 1000 == new
    assert "new work" in digest and "old work" not in digest


def test_mistral_session_end_summarizes(env):
    env.init()
    session = env.vibe_session("v5", [
        vibe_message("user", "fix login", 1772431200000),
        vibe_message("user", "thanks", 1772431201000),
    ])
    env.midgard("session-end", "--agent", "mistral", "--vibe", str(env.tmp / "none"),
                stdin=json.dumps({"hook_event_name": "session_end", "session_id": "v5", "cwd": str(env.tmp),
                                  "transcript_path": str(session), "reason": "exit"}))
    [entry] = env.wait_for("*/*-general-fix-login.md")
    assert 'logged_by: "auto-fallback"' in entry.read_text()
    assert 'agent: "mistral"' in entry.read_text()
    log = (env.home / ".midgard" / "midgard.log").read_text()
    assert "summarize: vibe " in log
    assert "summarize: claude " not in log


@pytest.fixture
def vibe_calls(env, monkeypatch):
    """Loads midgard with the vibe CLI replaced; returns the module and the recorded calls."""
    env.init()
    m = load_module(env)
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="TITLE: T\nSLUG: s\n---BODY---\n## Goal\ng\n", stderr="")

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    return m, calls


def test_call_vibe_uses_stdin_and_only_explicit_model(vibe_calls):
    m, calls = vibe_calls
    for model in ("", "mistral-test-model"):
        assert m.call_vibe("vibe-bin", model, "project", ["a.py"], "digest") == ("T", "s", "### Goal\ng")
    first, second = calls
    assert first[0] == ["vibe-bin", "-p", "--output", "text"]
    assert second[0] == ["vibe-bin", "-p", "--output", "text", "--model", "mistral-test-model"]
    assert first[1]["input"].endswith("Transcript digest:\ndigest")
    assert first[1]["env"][m.CHILD_ENV] == "1"


def test_mistral_review_needs_no_shell_access(env, vibe_calls):
    m, calls = vibe_calls
    day = env.vault / "Daily" / "2020-01-01"
    day.mkdir(parents=True)
    (day / "0900-x-y.md").write_text("---\nproject: x\n---\n")
    m.rebuild_daily("2020-01-01")
    m.cmd_review(SimpleNamespace(agent="mistral", vibe="vibe-bin", claude=None, model="mistral-test-model"))
    [(cmd, kwargs)] = calls
    assert cmd == ["vibe-bin", "-p", "--output", "text", "--model", "mistral-test-model",
                   "--trust", "--approval-policy", "accept-edits"]
    assert "weekly-review.md" in kwargs["input"] and "# Cap report" in kwargs["input"]
    assert kwargs["cwd"] == str(m.VAULT) and kwargs["env"][m.CHILD_ENV] == "1"
    assert (env.vault / "Archive" / "Daily" / "2020-01-01.md").exists()


def scheduled(env, *args):
    """The job lines a dry run prints, with scheduling switched on."""
    out = subprocess.run([sys.executable, str(env.vault / "_system" / "install.py"), *args, "--dry-run",
                          "--claude-dir", str(env.home / ".claude"), "--vibe-dir", str(env.home / ".vibe")],
                         env=env.env, capture_output=True, text=True, encoding="utf-8", check=True,
                         stdin=subprocess.DEVNULL, cwd=str(env.tmp)).stdout
    return [" ".join(line.split()[1:3]) for line in out.splitlines() if "min)" in line or "s at " in line]


def test_mistral_uninstall_leaves_shared_and_claude_jobs(env):
    env.init()
    assert scheduled(env, "--mistral", "--uninstall") == ["remove review-mistral"]
    assert scheduled(env, "--uninstall") == ["remove git-sync", "remove review", "remove daily-index"]


def test_mistral_review_has_its_own_job(env):
    env.init()
    assert scheduled(env, "--mistral", "--reviews", "--vibe-cli", "vibe-bin") == ["schedule review-mistral"]
    assert scheduled(env, "--reviews", "--claude", "claude-bin") == ["schedule review"]


def test_kimi_and_mistral_installs_run_one_at_a_time(env):
    env.init()
    r = env.install("--kimi", "--mistral", check=False)
    assert r.returncode != 0 and "one at a time" in r.stderr


def test_vibe_session_is_read_again_while_vibe_is_saving(env, monkeypatch):
    env.init()
    m = load_module(env)
    session = env.vibe_session("busy", [vibe_message("user", "Fix login", 1772431200000)])
    current = (session / "CURRENT").read_text()
    (session / "CURRENT").write_text("")                      # half-written
    monkeypatch.setattr("time.sleep", lambda _s: (session / "CURRENT").write_text(current))
    assert m.parse_transcript(session)["first_user"] == "Fix login"


def test_mistral_and_codex_installs_run_one_at_a_time(env):
    env.init()
    r = env.install("--mistral", "--client", "codex", check=False)
    assert r.returncode != 0 and not (env.home / ".vibe").exists()


def test_mistral_checkpoint_skill_names_its_own_thread_file(env):
    env.init()
    env.mistral()
    skill = (env.home / ".vibe" / "skills" / "midgard-log" / "SKILL.md").read_text(encoding="utf-8")
    assert "thread-path --agent mistral" in skill and "`agent: mistral`" in skill
    start = json.loads(env.midgard("session-start", "--agent", "mistral", stdin=json.dumps(
        {"session_id": "v-path", "cwd": str(env.tmp)})).stdout)["hook_specific_output"]["additional_context"]
    path = env.midgard("thread-path", "--agent", "mistral", "--session-id", "v-path").stdout.strip()
    assert path.rsplit("/", 1)[1][4:] in start
