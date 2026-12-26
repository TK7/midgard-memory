import importlib.util
import datetime as dt
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from conftest import edit, user

POSIX = os.name != "nt"


def load_module(env):
    spec = importlib.util.spec_from_file_location("midgard_under_test", env.script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ setup

def test_init_fills_placeholders_and_config(env):
    env.init()
    cfg = env.config()
    assert cfg["owner_name"] == "Alex" and cfg["memory_repo"] == "alex/midgard" and cfg["timezone"] == "UTC"
    leftovers = [p for p in env.vault.rglob("*") if p.is_file() and p.suffix in (".md", ".sh", ".json")
                 and re.search(r"\{\{(OWNER|MEMORY_REPO)\}\}", p.read_text(encoding="utf-8"))]
    assert leftovers == []
    assert "alex/midgard" in (env.vault / "_system" / "repo-kit" / "midgard-start.sh").read_text()


def test_install_wires_claude_and_uninstalls(env):
    env.init()
    cd = env.home / ".claude"
    cd.mkdir()
    (cd / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "x"}]}]}}))
    env.install()
    settings = json.loads((cd / "settings.json").read_text())
    assert "PreToolUse" in settings["hooks"]
    assert "midgard.py" in json.dumps(settings["hooks"]["SessionStart"])
    assert "midgard.py" in json.dumps(settings["hooks"]["SessionEnd"])
    assert "@" in (cd / "CLAUDE.md").read_text() and "Alex" in (cd / "CLAUDE.md").read_text()
    assert (cd / "commands" / "log.md").exists()
    out = env.install().stdout                       # rerun is a no-op
    assert "unchanged" in out and "wrote" not in out
    env.install("--uninstall")
    settings = json.loads((cd / "settings.json").read_text())
    assert "midgard.py" not in json.dumps(settings) and "PreToolUse" in settings["hooks"]
    assert not (cd / "commands" / "log.md").exists()


def test_install_requires_init(env):
    r = env.install(check=False)
    assert r.returncode != 0 and "--init" in (r.stdout + r.stderr)


# ------------------------------------------------------------------ session start

def test_session_start_loads_project_memory(env):
    env.init()
    repo = env.make_repo("app", "git@github.com:Alex/App.git")
    env.register("github.com/alex/app", "app")
    env.midgard("register", "app", "--path", str(repo))
    r = env.midgard("session-start", stdin=json.dumps({"session_id": "abc12345xyz", "cwd": str(repo)}))
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Midgard project for this session: app" in ctx
    assert "Project memory (Projects/app/Memory.md)" in ctx
    assert "abc12345" in ctx and len(ctx) <= 10000


def test_proxied_remote_matches_registry(env):
    env.init()
    repo = env.make_repo("app", "http://local_proxy@127.0.0.1:5555/git/Alex/App")
    env.register("github.com/alex/app", "app")
    r = env.midgard("context", "--cwd", str(repo))
    assert "project for this session: app" in r.stdout


def test_unregistered_repo_is_general(env):
    env.init()
    repo = env.make_repo("other", "https://github.com/alex/other.git")
    assert "_general" in env.midgard("context", "--cwd", str(repo)).stdout


def test_child_guard_silences_hooks(env):
    env.init()
    r = env.midgard("session-start", stdin="{}", env={"MIDGARD_CHILD": "1"})
    assert r.stdout.strip() == ""


def test_cloud_context_includes_global_memory(env):
    env.init()
    r = env.midgard("session-start", stdin=json.dumps({"cwd": str(env.tmp)}), env={"CLAUDE_CODE_REMOTE": "true"})
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "cloud session" in ctx and "Global memory" in ctx


# ------------------------------------------------------------------ session end

def test_session_end_writes_fallback_entry(env):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    env.register("github.com/alex/app", "app")
    t = env.transcript([
        user("Fix the login bug. token ghp_abcdefghijklmnopqrstuvwx123456", "2026-03-02T14:00:00Z", str(repo)),
        edit("src/login.ts", "2026-03-02T14:05:00Z"),
        user("Also set API_KEY=supersecretvalue", "2026-03-02T14:10:00Z"),
    ])
    env.midgard("session-end", "--claude", str(env.tmp / "no-such-claude"),
                stdin=json.dumps({"session_id": "s1", "cwd": str(repo), "transcript_path": str(t)}))
    [entry] = env.wait_for("2026-03-02/1400-app-*.md")
    text = entry.read_text()
    assert 'logged_by: "auto-fallback"' in text and "src/login.ts" in text
    assert "ghp_abcdef" not in text and "supersecretvalue" not in text
    [note] = env.wait_for("2026-03-02.md")
    assert "![[Daily/_indexes/2026-03-02]]" in note.read_text()
    assert entry.stem in (env.vault / "Daily" / "_indexes" / "2026-03-02.md").read_text()


def test_resumed_session_is_dated_by_latest_stretch(env):
    env.init()
    t = env.transcript([
        user("old work", "2026-01-05T10:00:00Z"), user("more old", "2026-01-05T10:20:00Z"),
        user("back again", "2026-03-10T09:00:00Z"), edit("a.py", "2026-03-10T09:30:00Z"),
        user("done", "2026-03-10T09:40:00Z"),
    ])
    env.midgard("session-end", "--claude", str(env.tmp / "none"),
                stdin=json.dumps({"session_id": "r1", "cwd": str(env.tmp), "transcript_path": str(t)}))
    [entry] = env.wait_for("2026-03-10/0900-general-*.md")
    assert "back again" in entry.read_text() and "old work" not in entry.read_text()
    assert not (env.vault / "Daily" / "2026-01-05").exists()


def summarize(env, sid, entries):
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": sid, "cwd": str(env.tmp), "transcript_path": str(env.transcript(entries))}))
    env.midgard("summarize", str(job), "--claude", str(env.tmp / "none"))


def test_resuming_a_logged_session_moves_its_entry_to_the_new_day(env):
    env.init()
    first = [user("first", "2026-03-02T14:00:00Z"), user("more", "2026-03-02T14:05:00Z")]
    summarize(env, "r2", first)
    summarize(env, "r2", first + [user("back", "2026-03-10T09:00:00Z"), user("done", "2026-03-10T09:05:00Z")])
    [entry] = (env.vault / "Daily").glob("2026-*/*.md")
    text = entry.read_text()
    assert entry.parent.name == "2026-03-10"
    assert "date: 2026-03-10" in text and 'start: "09:00"' in text
    indexes = env.vault / "Daily" / "_indexes"
    assert entry.stem in (indexes / "2026-03-10.md").read_text()
    assert entry.stem not in (indexes / "2026-03-02.md").read_text()


def test_git_vault_without_an_index_host_still_gets_daily_notes(env):
    env.init()
    remote = env.tmp / "remote.git"
    env.git("init", "-q", "--bare", str(remote), cwd=env.tmp)
    env.git("init", "-q", cwd=env.vault)
    env.git("remote", "add", "origin", str(remote), cwd=env.vault)
    env.git("add", "-A", cwd=env.vault)
    env.git("commit", "-qm", "vault", cwd=env.vault)
    env.git("push", "-qu", "origin", "main", cwd=env.vault)
    summarize(env, "g1", [user("a", "2026-03-02T14:00:00Z"), user("b", "2026-03-02T14:05:00Z")])
    note = env.vault / "Daily" / "2026-03-02.md"
    assert note.exists()
    note.unlink()
    env.midgard("git-sync")
    assert "Daily/2026-03-02.md" in env.git("ls-tree", "-r", "--name-only", "main", cwd=remote).splitlines()


def test_only_the_designated_index_computer_writes_daily_notes(env):
    env.init()
    cfg = env.config()
    cfg["daily_index_host"] = "another-computer"
    (env.vault / "_system" / "config.json").write_text(json.dumps(cfg))
    summarize(env, "h1", [user("a", "2026-03-02T14:00:00Z"), user("b", "2026-03-02T14:05:00Z")])
    # /log commands installed before the index computer existed still run `daily`; it must not fail.
    assert "another-computer" in env.midgard("daily", "--date", "2026-03-02").stdout
    assert len(list((env.vault / "Daily").glob("2026-03-02/*.md"))) == 1
    assert not (env.vault / "Daily" / "2026-03-02.md").exists()


def test_short_session_is_skipped(env):
    env.init()
    t = env.transcript([user("hi", "2026-03-02T14:00:00Z")])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "s", "cwd": str(env.tmp), "transcript_path": str(t)}))
    env.midgard("summarize", str(job), "--claude", str(env.tmp / "none"))
    assert list((env.vault / "Daily").glob("*/*.md")) == []
    assert "skipped short session" in (env.home / ".midgard" / "midgard.log").read_text()


def test_checkpoint_is_replaced_by_summary(env):
    env.init()
    day = env.vault / "Daily" / "2026-03-02"
    day.mkdir(parents=True)
    (day / "1400-general-s2abcdef.md").write_text('---\ntype: thread\nproject: _general\nsession_id: "s2abcdef"\n---\nchk\n')
    t = env.transcript([user("a", "2026-03-02T14:00:00Z"), user("b", "2026-03-02T14:30:00Z")])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "s2abcdef", "cwd": str(env.tmp), "transcript_path": str(t)}))
    env.midgard("summarize", str(job), "--claude", str(env.tmp / "none"))
    files = sorted(p.name for p in day.glob("*.md"))
    assert len(files) == 1 and files[0] != "1400-general-s2abcdef.md"
    assert 'logged_by: "auto-fallback"' in (day / files[0]).read_text()


@pytest.mark.skipif(not POSIX, reason="shell stub for the claude CLI")
def test_summary_from_claude_cli(env):
    env.init()
    stub = env.tmp / "claude"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf 'TITLE: Login fix\\nSLUG: login fix\\n---BODY---\\n"
                    "## Goal\\nFix login.\\n\\n## Decisions\\n- Use PKCE\\n\\n## Open items\\n- [ ] deploy\\n'\n")
    stub.chmod(0o755)
    t = env.transcript([user("fix login", "2026-03-02T14:00:00Z"), user("ok", "2026-03-02T14:30:00Z")])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "s3", "cwd": str(env.tmp), "transcript_path": str(t)}))
    env.midgard("summarize", str(job), "--claude", str(stub))
    [entry] = list((env.vault / "Daily" / "2026-03-02").glob("1400-general-login-fix.md"))
    text = entry.read_text()
    assert 'logged_by: "auto"' in text and "### Decisions" in text and "Use PKCE" in text


def test_parse_summary_output(env):
    m = load_module(env)
    assert m.parse_summary_output("garbage") is None
    title, slug, body = m.parse_summary_output("TITLE: A b\nSLUG: x y\n---BODY---\n## Goal\ng\n")
    assert title == "A b" and slug == "x-y" and body.startswith("### Goal")


def test_redaction(env):
    m = load_module(env)
    out = m.redact('export API_KEY=abc123 DB_PASSWORD: "hunter2" Bearer abcdefghijklmnopqrstuv sk-ant-abcdefghijklmnopqrstu')
    assert "abc123" not in out and "hunter2" not in out and "abcdefghijklmnopqrstuv" not in out
    assert "API_KEY=" in out and "DB_PASSWORD" in out


def test_normalize_remote(env):
    m = load_module(env)
    for url in ["git@github.com:Alex/App.git", "https://github.com/Alex/App", "https://u:tok@github.com/Alex/App.git/",
                "ssh://git@github.com:22/Alex/App.git"]:
        assert m.normalize_remote(url) == "github.com/alex/app"


# ------------------------------------------------------------------ registry, kit, archive, reviews

def test_onboard_is_idempotent_and_merges_settings(env):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "npm ci"}]}]}}))
    (repo / "CLAUDE.md").write_text("# App\nUse pnpm.\n")
    out = env.midgard("onboard", "App", "--repo", str(repo)).stdout
    assert "github.com/alex/app -> app" in out and "created Projects/app/Memory.md" in out
    assert "already up to date" in env.midgard("onboard", "app", "--repo", str(repo)).stdout
    groups = json.loads((repo / ".claude" / "settings.json").read_text())["hooks"]["SessionStart"]
    assert len(groups) == 2 and "npm ci" in json.dumps(groups[0])
    claude_md = (repo / "CLAUDE.md").read_text()
    assert claude_md.startswith("# App") and claude_md.count("midgard:start") == 1
    assert "alex/midgard" in (repo / ".claude" / "midgard-start.sh").read_text()
    assert env.vault.joinpath("Projects/_registry.md").read_text().count("github.com/alex/app") == 1


def test_register_rejects_bad_names(env):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    assert env.midgard("register", "bad name!", "--path", str(repo), check=False).returncode != 0


def test_archive_moves_old_days(env):
    env.init()
    old = env.vault / "Daily" / "2020-01-01"
    old.mkdir(parents=True)
    (old / "0900-x-y.md").write_text("x")
    env.midgard("daily", "--date", "2020-01-01")
    assert "moved 1" in env.midgard("archive", "--days", "90").stdout
    moved = env.vault / "Archive" / "Daily" / "2020-01-01.md"
    assert "![[Archive/Daily/_indexes/2020-01-01]]" in moved.read_text()
    assert "![[Archive/Daily/2020-01-01/0900-x-y]]" in (moved.parent / "_indexes" / moved.name).read_text()


def test_review_data_reports_caps_and_candidates(env):
    env.init()
    m = load_module(env)
    day = env.vault / "Daily" / m.now().strftime("%Y-%m-%d")
    day.mkdir(parents=True)
    (day / "0900-general-x.md").write_text(
        f"---\ntype: thread\nproject: _general\ndate: {day.name}\nstart: \"09:00\"\n---\n## 09:00\n\n"
        "### Decisions\n- d1\n\n### Tenet candidates\n- (global) Prefer small PRs\n")
    out = env.midgard("review-data", "--days", "7").stdout
    assert "Memory.md:" in out and "Prefer small PRs" in out


# ------------------------------------------------------------------ GitHub bridge

def test_git_hub_publish_and_sync(env):
    remote = env.tmp / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, env=env.env)
    env.init(repo="alex/midgard")
    env.install("--git-sync", str(remote))
    assert not (env.vault / ".git").exists(), "git data must live outside the vault"
    assert env.config()["sync_host"]
    # a cloud session clones the vault, adds a thread and publishes it
    cloud = env.tmp / "cloud-vault"
    subprocess.run(["git", "clone", "-q", str(remote), str(cloud)], check=True, env=env.env)
    day = cloud / "Daily" / "2026-03-02"
    day.mkdir(parents=True)
    (day / "1400-app-cloud1.md").write_text('---\ntype: thread\nproject: app\nsession_id: "c1"\n---\n## 14:00\n')
    r = subprocess.run([sys.executable, str(cloud / "_system" / "midgard.py"), "publish", str(day / "1400-app-cloud1.md")],
                       env=env.env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # the sync computer pulls it and rebuilds the daily note
    env.midgard("git-sync")
    note = env.vault / "Daily" / "2026-03-02.md"
    assert "![[Daily/_indexes/2026-03-02]]" in note.read_text()
    index = env.vault / "Daily" / "_indexes" / "2026-03-02.md"
    assert "![[Daily/2026-03-02/1400-app-cloud1]]" in index.read_text()
    log = subprocess.run(["git", "--git-dir", str(remote), "log", "--oneline", "main"], capture_output=True, text=True, env=env.env).stdout
    assert "daily notes" in log
    cfg = env.config()                       # another computer reading the same synced folder
    cfg["sync_host"] = "a-different-computer"
    (env.vault / "_system" / "config.json").write_text(json.dumps(cfg))
    assert "not the sync computer" in env.midgard("git-sync").stdout


def test_concurrent_publish_leaves_daily_note_and_staged_files_alone(env):
    env.init()
    date = dt.datetime.now(dt.timezone.utc).date().isoformat()
    daily = env.vault / "Daily" / f"{date}.md"
    original = "## Notes\nKeep my handwritten note.\n\n## Threads\n<!-- threads:start -->\nOld index\n<!-- threads:end -->\n"
    daily.write_text(original, encoding="utf-8")
    remote = env.tmp / "remote.git"
    env.git("init", "-q", "--bare", str(remote), cwd=env.tmp)
    env.install("--git-sync", str(remote))
    cloud = env.tmp / "attached-vault"
    env.git("clone", "-q", str(remote), str(cloud), cwd=env.tmp)
    (cloud / "unrelated.md").write_text("Still staged locally.\n", encoding="utf-8")
    env.git("add", "unrelated.md", cwd=cloud)

    def midgard(*args, body=""):
        return subprocess.run([sys.executable, str(cloud / "_system" / "midgard.py"), *args], cwd=cloud,
                              env=env.env, input=body, capture_output=True, encoding="utf-8", check=True).stdout

    path = Path(midgard("thread-path", "--client", "claude", "--session-id", "same-id").strip())
    path.parent.mkdir()
    path.write_text("---\nproject: _general\nsession_id: same-id\n---\n### Decisions\n- Claude entry.\n",
                    encoding="utf-8")
    args = ("checkpoint", "--client", "codex", "--session-id", "same-id", "--title", "Codex entry", "--publish")
    with ThreadPoolExecutor(max_workers=2) as pool:
        claude = pool.submit(midgard, "publish", str(path))
        codex = pool.submit(midgard, *args, body="### Decisions\n- Codex entry.\n")
        assert "published" in claude.result()
        codex_path = Path(codex.result().splitlines()[0])

    assert codex_path.parent == path.parent and codex_path != path
    assert env.git("diff", "--cached", "--name-only", cwd=cloud) == "unrelated.md"
    committed = env.git("ls-tree", "-r", "--name-only", "main", cwd=remote).splitlines()
    assert {p.relative_to(cloud).as_posix() for p in (path, codex_path)} <= set(committed)
    assert "unrelated.md" not in committed and not any("_indexes" in p for p in committed)
    assert env.git("show", f"main:Daily/{date}.md", cwd=remote) == original.strip()

    count = env.git("rev-list", "--count", "main", cwd=remote)
    midgard("publish", str(codex_path))
    assert env.git("rev-list", "--count", "main", cwd=remote) == count
    env.midgard("git-sync")
    assert "Keep my handwritten note." in daily.read_text(encoding="utf-8")
    index = (env.vault / "Daily" / "_indexes" / f"{date}.md").read_text(encoding="utf-8")
    assert all(p.stem in index for p in (path, codex_path))
    after_migration = daily.read_bytes()
    midgard(*args, body="### Decisions\n- Updated Codex entry.\n")
    env.midgard("git-sync")
    assert daily.read_bytes() == after_migration
    assert "Updated Codex entry" in (env.vault / codex_path.relative_to(cloud)).read_text(encoding="utf-8")


def cloud_clone(env):
    """A vault on a bare remote plus a cloud-style clone of it, and a runner for the clone's midgard.py."""
    env.init()
    remote = env.tmp / "remote.git"
    env.git("init", "-q", "--bare", str(remote), cwd=env.tmp)
    env.install("--git-sync", str(remote))
    cloud = env.tmp / "cloud"
    env.git("clone", "-q", str(remote), str(cloud), cwd=env.tmp)

    def publish(rel, text=None):
        path = cloud / rel
        if text is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, str(cloud / "_system" / "midgard.py"), "publish", str(path)],
                              cwd=cloud, env=env.env, capture_output=True, encoding="utf-8")
    return remote, cloud, publish


def push_from_elsewhere(env, remote, rel, text):
    other = env.tmp / "other"
    if not other.exists():
        env.git("clone", "-q", str(remote), str(other), cwd=env.tmp)
    env.git("pull", "-q", cwd=other)
    (other / rel).parent.mkdir(parents=True, exist_ok=True)
    (other / rel).write_text(text, encoding="utf-8")
    env.git("add", "-A", cwd=other)
    env.git("commit", "-qm", rel, cwd=other)
    env.git("push", "-q", cwd=other)


@pytest.mark.parametrize("unpushed_commit", [False, True])
def test_vault_clone_can_still_pull_after_publishing(env, unpushed_commit):
    remote, cloud, publish = cloud_clone(env)
    if unpushed_commit:
        (cloud / "local.md").write_text("Not pushed yet.\n")
        env.git("add", "local.md", cwd=cloud)
        env.git("commit", "-qm", "local", cwd=cloud)
    rel = "Daily/2026-03-05/app-claude-x.md"
    for version in ("one\n", "two\n"):
        result = publish(rel, version)
        assert result.returncode == 0, result.stderr
        push_from_elsewhere(env, remote, f"Daily/2026-03-05/other-{version.strip()}.md", "other\n")
        env.git("pull", "-q", "--rebase", "--autostash", cwd=cloud)      # what midgard-start.sh runs
        assert (cloud / rel).read_text() == version
        assert (cloud / "Daily" / "2026-03-05" / f"other-{version.strip()}.md").exists()
        assert env.git("status", "--porcelain", cwd=cloud) == ""
    assert (cloud / "local.md").exists() == unpushed_commit


def test_publish_project_files_merges_with_the_remote(env):
    remote, cloud, publish = cloud_clone(env)
    registry = "Projects/_registry.md"
    rows = (cloud / registry).read_text(encoding="utf-8").rstrip("\n")
    push_from_elsewhere(env, remote, "Projects/other/Memory.md", "Other project.\n")
    result = publish(registry, rows + "\n| github.com/alex/app | app |\n")
    assert result.returncode == 0, result.stderr
    assert publish("Projects/app/Memory.md", "App.\n").returncode == 0
    assert "github.com/alex/app" in env.git("show", f"main:{registry}", cwd=remote)
    files = env.git("ls-tree", "-r", "--name-only", "main", cwd=remote).splitlines()
    assert {"Projects/other/Memory.md", "Projects/app/Memory.md"} <= set(files)
    assert publish("Memory.md").returncode != 0


def test_second_sync_computer_is_refused(env):
    remote = env.tmp / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, env=env.env)
    env.init()
    cfg = env.config()
    cfg["sync_host"] = "some-other-computer"
    (env.vault / "_system" / "config.json").write_text(json.dumps(cfg))
    r = env.install("--git-sync", str(remote), check=False)
    assert r.returncode != 0 and "already the sync computer" in (r.stdout + r.stderr)
    out = env.midgard("git-sync").stdout
    assert "not the sync computer" in out or "no git set up" in out


@pytest.mark.skipif(not POSIX, reason="the repo-kit hook is a bash script")
def test_repo_kit_hook_in_cloud(env):
    remote = env.tmp / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, env=env.env)
    env.init(repo="alex/midgard")
    env.install("--git-sync", str(remote))
    repo = env.make_repo("app", "http://proxy@127.0.0.1:1/git/alex/app")
    env.register("github.com/alex/app", "app")
    env.midgard("git-sync")
    env.midgard("install-kit", "--repo", str(repo))
    hook = (repo / ".claude" / "midgard-start.sh").read_text().replace("https://github.com/alex/midgard.git", str(remote))
    (repo / ".claude" / "midgard-start.sh").write_text(hook)
    local = subprocess.run(["bash", str(repo / ".claude" / "midgard-start.sh")], input="{}", capture_output=True,
                           text=True, env=env.env)
    assert local.stdout == ""
    cloud_env = dict(env.env, CLAUDE_CODE_REMOTE="true", CLAUDE_PROJECT_DIR=str(repo))
    r = subprocess.run(["bash", str(repo / ".claude" / "midgard-start.sh")], input=json.dumps({"cwd": str(repo)}),
                       capture_output=True, text=True, env=cloud_env)
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "project for this session: app" in ctx


def test_init_can_add_memory_repo_later(env):
    env.install("--init", "--owner", "Alex", "--timezone", "UTC")
    kit = env.vault / "_system" / "repo-kit" / "midgard-start.sh"
    assert "{{MEMORY_REPO}}" in kit.read_text()
    env.install("--init", "--memory-repo", "alex/memory")
    assert "alex/memory" in kit.read_text() and env.config()["memory_repo"] == "alex/memory"


# ------------------------------------------------------------------ multi-agent (Gemini CLI + Antigravity + custom backends)

def test_install_wires_gemini_and_antigravity_and_uninstalls(env):
    env.init()
    gd = env.home / ".gemini"
    gd.mkdir()
    (gd / "settings.json").write_text(json.dumps({"hooks": {"BeforeTool": [{"hooks": [{"type": "command", "command": "y"}]}]}}))
    env.install("--target", "all")

    # Gemini CLI wiring
    gsettings = json.loads((gd / "settings.json").read_text())
    assert "BeforeTool" in gsettings["hooks"]
    assert "session-start --agent gemini" in json.dumps(gsettings["hooks"]["SessionStart"])
    assert "session-end --agent gemini" in json.dumps(gsettings["hooks"]["SessionEnd"])
    assert "@" in (gd / "GEMINI.md").read_text() and "Alex" in (gd / "GEMINI.md").read_text()
    log_toml = (gd / "commands" / "log.toml").read_text()
    assert "# midgard" in log_toml and "{{args}}" in log_toml

    # Antigravity plugin wiring
    plugin = gd / "config" / "plugins" / "midgard"
    assert json.loads((plugin / "plugin.json").read_text())["name"] == "midgard"
    ahooks = json.loads((plugin / "hooks.json").read_text())
    assert "session-start --agent antigravity" in json.dumps(ahooks["midgard"]["SessionStart"])
    assert "Stop" not in ahooks["midgard"]
    assert "@[Midgard Global Memory]" in (plugin / "rules" / "AGENTS.md").read_text()
    assert (plugin / "skills" / "midgard-log" / "SKILL.md").exists()
    assert (plugin / "skills" / "midgard-promote" / "SKILL.md").exists()
    assert (plugin / "skills" / "midgard-register-project" / "SKILL.md").exists()

    # Rerun is idempotent
    out = env.install("--target", "all").stdout
    assert "unchanged" in out and "wrote" not in out

    # Uninstall removes Midgard wiring cleanly
    env.install("--target", "all", "--uninstall")
    gsettings = json.loads((gd / "settings.json").read_text())
    assert "midgard.py" not in json.dumps(gsettings) and "BeforeTool" in gsettings["hooks"]
    assert not (gd / "commands" / "log.toml").exists()
    assert not plugin.exists()


def test_session_start_antigravity_protojson_and_autodetect(env):
    env.init()
    repo = env.make_repo("app", "git@github.com:Alex/App.git")
    env.midgard("register", "app", "--path", str(repo))
    payload = {
        "conversationId": "conv-99887766",
        "workspacePaths": [str(repo)],
        "cwd": str(repo),
    }
    r = env.midgard("session-start", stdin=json.dumps(payload))
    out = json.loads(r.stdout)
    assert "injectSteps" in out and "hookSpecificOutput" not in out
    msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "Midgard project for this session: app" in msg
    assert "agent: antigravity" in msg
    assert "conv-998" in msg
    assert "when asked to /log" in msg


def test_session_start_gemini_cli(env):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    env.midgard("register", "app", "--path", str(repo))
    r = env.midgard("session-start", "--agent", "gemini",
                    stdin=json.dumps({"session_id": "gem12345", "cwd": str(repo)}))
    ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Midgard project for this session: app" in ctx
    assert "agent: gemini" in ctx


@pytest.mark.skipif(not POSIX, reason="shell stub for CLI backend")
def test_gemini_transcript_and_backend_stub(env):
    env.init()
    stub = env.tmp / "gemini"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf 'TITLE: Gemini sync\\nSLUG: gemini sync\\n---BODY---\\n"
                    "## Goal\\nSync memory.\\n\\n## Decisions\\n- Use gemini -p\\n\\n## Open items\\n- [ ] test\\n'\n")
    stub.chmod(0o755)
    t = env.tmp / "gemini-session.json"
    t.write_text(json.dumps({
        "cwd": str(env.tmp),
        "messages": [
            {"type": "user", "timestamp": "2026-03-04T15:00:00Z", "content": "Add Gemini support"},
            {"type": "gemini", "timestamp": "2026-03-04T15:05:00Z", "content": "Updating files",
             "toolCalls": [{"name": "write_file", "args": {"file_path": "src/gem.py"}}]},
            {"type": "user", "timestamp": "2026-03-04T15:10:00Z", "content": "Looks good"},
        ],
    }))
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "g1", "agent": "gemini", "cwd": str(env.tmp), "transcript_path": str(t)}))
    env.midgard("summarize", str(job), "--backend", "gemini", "--cli", str(stub), "--agent", "gemini")
    [entry] = list((env.vault / "Daily" / "2026-03-04").glob("1500-general-gemini-sync.md"))
    text = entry.read_text()
    assert 'agent: "gemini"' in text and 'logged_by: "auto"' in text and "Use gemini -p" in text


@pytest.mark.skipif(not POSIX, reason="shell stub for custom CLI backend")
def test_custom_backend_in_config(env):
    env.init()
    stub = env.tmp / "codex"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf 'TITLE: Codex run\\nSLUG: codex run\\n---BODY---\\n"
                    "## Goal\\nTest custom backend.\\n\\n## Decisions\\n- None.\\n'\n")
    stub.chmod(0o755)
    cfg = env.config()
    cfg["summary_backend"] = "codex"
    cfg["custom_backends"] = {"codex": {"bin": str(stub), "summarize": ["{cli}", "exec", "{prompt}"]}}
    (env.vault / "_system" / "config.json").write_text(json.dumps(cfg))
    t = env.transcript([user("run codex", "2026-03-05T11:00:00Z"), user("done", "2026-03-05T11:10:00Z")])
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "cx1", "agent": "claude", "cwd": str(env.tmp), "transcript_path": str(t)}))
    env.midgard("summarize", str(job), "--backend", "codex")
    [entry] = list((env.vault / "Daily" / "2026-03-05").glob("1100-general-codex-run.md"))
    assert 'title: "Codex run"' in entry.read_text() and "Test custom backend." in entry.read_text()


@pytest.mark.skipif(not POSIX, reason="repo-kit hook is a bash script")
def test_multi_agent_repo_kit_attached_vault(env):
    env.init(repo="alex/midgard")
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    env.register("github.com/alex/app", "app")
    env.midgard("install-kit", "--repo", str(repo), "--agents", "all")
    assert (repo / ".agents" / "midgard-start.sh").exists()
    assert (repo / ".agents" / "hooks.json").exists()
    assert (repo / "AGENTS.md").exists()
    assert (repo / ".gemini" / "settings.json").exists()
    assert "already up to date" in env.midgard("install-kit", "--repo", str(repo), "--agents", "all").stdout

    # Simulate attached vault at $HOME/alex/midgard (Antigravity project resource workflow)
    attached = env.home / "alex" / "midgard"
    attached.parent.mkdir(parents=True)
    env.git("init", "-q", cwd=env.vault)
    import shutil as _shutil
    _shutil.copytree(env.vault, attached)
    r = subprocess.run(
        ["bash", str(repo / ".agents" / "midgard-start.sh"), "antigravity"],
        input=json.dumps({"conversationId": "ag-12345678", "workspacePaths": [str(repo)]}),
        capture_output=True, text=True, env=env.env,
    )
    out = json.loads(r.stdout)
    msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "Midgard project for this session: app" in msg and "Global memory" in msg

    # If local Antigravity plugin is installed, repo-kit hook exits silently to avoid double-loading
    plugin_hooks = env.home / ".gemini" / "config" / "plugins" / "midgard" / "hooks.json"
    plugin_hooks.parent.mkdir(parents=True, exist_ok=True)
    plugin_hooks.write_text("{}")
    r_local = subprocess.run(
        ["bash", str(repo / ".agents" / "midgard-start.sh"), "antigravity"],
        input="{}", capture_output=True, text=True, env=env.env,
    )
    assert r_local.stdout == ""


def test_thread_path_unique_and_daily_lists_every_agent(env):
    env.init()
    p1 = env.midgard("thread-path", "--agent", "claude").stdout.strip()
    p2 = env.midgard("thread-path", "--agent", "antigravity").stdout.strip()
    assert p1 != p2 and "-claude-" in p1 and "-antigravity-" in p2

    day = env.vault / "Daily" / "2026-03-06"
    day.mkdir(parents=True)
    (day / "1000-app-claude.md").write_text("c")
    (day / "1000-app-antigravity.md").write_text("a")
    env.midgard("daily", "--date", "2026-03-06")
    note = (env.vault / "Daily" / "_indexes" / "2026-03-06.md").read_text()
    assert "![[Daily/2026-03-06/1000-app-claude]]" in note
    assert "![[Daily/2026-03-06/1000-app-antigravity]]" in note


def test_repo_kit_adds_only_claude_files_by_default(env):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    env.midgard("onboard", "app", "--repo", str(repo))
    assert sorted(p.name for p in repo.iterdir()) == [".claude", ".git", "CLAUDE.md"]


@pytest.mark.skipif(not POSIX, reason="creating symlinks on Windows needs extra rights")
@pytest.mark.parametrize("link,target", [("CLAUDE.md", "AGENTS.md"), ("AGENTS.md", "CLAUDE.md")])
def test_repo_kit_keeps_claude_block_when_claude_and_agents_md_are_one_file(env, link, target):
    env.init()
    repo = env.make_repo("app", "https://github.com/alex/app.git")
    (repo / target).write_text("# App\nUse pnpm.\n")
    (repo / link).symlink_to(target)
    kit = ("install-kit", "--repo", str(repo), "--agents")
    env.midgard(*kit, "claude")
    first = (repo / "CLAUDE.md").read_text()
    assert first.startswith("# App") and ".claude/midgard-start.sh" in first
    for agents in ("all", "antigravity", "all"):
        env.midgard(*kit, agents)
        assert (repo / "CLAUDE.md").read_text() == first
    assert "already up to date" in env.midgard(*kit, "all").stdout
    assert (repo / link).is_symlink()


def test_transcript_line_with_unicode_separators_is_kept(env):
    m = load_module(env)
    t = env.tmp / "separators.jsonl"
    entries = [user("one\u2028two\x85three", "2026-03-02T14:00:00Z"), user("next", "2026-03-02T14:05:00Z")]
    t.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entries), encoding="utf-8")
    assert m.parse_transcript(t)["user_turns"] == 2


@pytest.mark.parametrize("target,removed", [
    ("gemini", []), ("antigravity", []), ("gemini,antigravity", []),
    ("claude", ["git-sync", "review"]), ("all", ["git-sync", "review"]),
])
def test_uninstalling_one_agent_keeps_shared_jobs(env, target, removed):
    env.init()
    out = subprocess.run([sys.executable, str(env.vault / "_system" / "install.py"), "--target", target,
                          "--uninstall", "--dry-run"], env=env.env, capture_output=True, text=True,
                         encoding="utf-8", check=True, stdin=subprocess.DEVNULL).stdout
    assert [name for name in ("git-sync", "review") if f"would remove {name} (" in out] == removed


def test_gemini_checkpoint_is_replaced_by_the_session_summary(env):
    env.init()
    env.install("--target", "gemini,antigravity")
    gemini = env.home / ".gemini"
    assert "client" not in (gemini / "commands" / "log.toml").read_text(encoding="utf-8")
    assert "`agent: antigravity`" in (gemini / "config" / "plugins" / "midgard" / "skills" / "midgard-log" / "SKILL.md").read_text(encoding="utf-8")
    ctx = env.midgard("session-start", "--agent", "gemini",
                      stdin=json.dumps({"session_id": "g-check", "cwd": str(env.tmp)})).stdout
    path = env.midgard("thread-path", "--agent", "gemini", "--session-id", "g-check").stdout.strip()
    assert Path(path).name[4:] in ctx            # the names start with the time, which may tick over
    t = env.transcript([user("fix login", "2026-03-02T14:00:00Z"), user("thanks", "2026-03-02T14:05:00Z")])
    checkpoint = env.vault / "Daily" / "2026-03-02" / "early.md"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_text("---\ntype: thread\nagent: gemini\nsession_id: g-check\n---\nearly\n")
    job = env.tmp / "job.json"
    job.write_text(json.dumps({"session_id": "g-check", "agent": "gemini", "cwd": str(env.tmp), "transcript_path": str(t)}))
    env.midgard("summarize", str(job), "--backend", "gemini", "--cli", str(env.tmp / "none"))
    [entry] = checkpoint.parent.glob("*.md")
    assert 'agent: "gemini"' in entry.read_text() and "early" not in entry.read_text()


def test_codex_checkpoints_started_together_get_their_own_files(env):
    """Codex session ids start with a timestamp, so sessions started close together share their first characters."""
    m = load_module(env)
    start = m.dt.datetime(2026, 3, 2, 14, 16)
    ids = ("019cb0f2-1111-7000-8000-000000000001", "019cb0f2-2222-7000-8000-000000000002")
    paths = {m.session_thread_path(start, "app", "codex", sid).name for sid in ids}
    assert len(paths) == 2 and all(name.startswith("1416-app-codex-") for name in paths)
    assert m.session_thread_path(start, "app", "claude", "s2abcdef-99").name == "1416-app-s2abcdef.md"


def test_sessions_ending_together_with_the_same_title_keep_their_own_entries(env):
    env.init()
    t = env.transcript([user("fix login", "2026-03-02T14:00:00Z"), user("thanks", "2026-03-02T14:05:00Z")])
    jobs = []
    for n in range(6):
        job = env.tmp / f"job{n}.json"
        job.write_text(json.dumps({"session_id": f"same-title-{n}", "cwd": str(env.tmp), "transcript_path": str(t)}))
        jobs.append(job)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda job: env.midgard("summarize", str(job), "--claude", str(env.tmp / "none")), jobs))
    entries = list((env.vault / "Daily" / "2026-03-02").glob("*.md"))
    assert sorted(p.name for p in entries) == ["1400-general-fix-login-v2.md", "1400-general-fix-login-v3.md",
        "1400-general-fix-login-v4.md", "1400-general-fix-login-v5.md", "1400-general-fix-login-v6.md",
        "1400-general-fix-login.md"]
    assert len({m.group() for p in entries if (m := re.search("same-title-[0-9]", p.read_text()))}) == 6
