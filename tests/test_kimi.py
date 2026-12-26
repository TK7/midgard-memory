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
