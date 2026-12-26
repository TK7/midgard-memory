# Kimi Code Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add full local Kimi Code CLI/Desktop support while preserving Claude Code behavior and one shared Obsidian vault.

**Architecture:** Extend `install.py` and `midgard.py` with small host-specific adapters around the existing shared registry, thread, redaction, daily-note, review, and GitHub bridge code. Use Kimi `SessionStart`, `Stop`, and `SessionEnd` hooks; parse `wire.jsonl`; invoke `kimi -p --stdin`; install directory-form Kimi skills.

**Tech Stack:** Python 3.10+ standard library, pytest, TOML hook configuration, Markdown Agent Skills, Kimi Code CLI/Desktop, Claude Code CLI.

## Global Constraints

- Keep Python 3.10 compatibility and add no runtime dependencies.
- Do not change the vault layout, registry, thread schema, redaction contract, or Claude defaults.
- `install.py --kimi` and `install.py --kimi --uninstall` must operate independently of Claude.
- Never send Claude's `sonnet` default to Kimi; emit a Kimi model flag only when configured.
- Ignore Kimi reasoning, injected messages, usage records, and subagent events.
- Modify only the cloned repository; do not modify the local Obsidian vault or live agent configuration.
- Remote Kimi targets are out of scope.
- Work on `feat/kimi-code-integration`; push that branch to GitHub after verification, with no merge or PR.

---

### Task 1: Kimi installer and skills

**Files:**
- Modify: `vault/_system/install.py`
- Create: `vault/_system/kimi-skills/midgard-log/SKILL.md`
- Create: `vault/_system/kimi-skills/midgard-promote/SKILL.md`
- Create: `vault/_system/kimi-skills/midgard-register-project/SKILL.md`
- Modify: `tests/conftest.py`
- Create: `tests/test_kimi.py`

**Interfaces:**
- Produces: `update_kimi_config(kimi_dir: Path, kimi_cli, model: str, dry: bool, remove: bool) -> None`
- Produces: `update_agents_md(kimi_dir: Path, dry: bool, remove: bool) -> None`
- Produces: `update_kimi_skills(kimi_dir: Path, dry: bool, remove: bool) -> None`
- Produces: installer flags `--kimi`, `--kimi-cli`, `--kimi-dir`, and `--kimi-model`.

- [ ] **Step 1: Write failing installer tests**

Add an `Env.kimi` helper that invokes `install.py --kimi` with `--kimi-dir <test-home>/.kimi-code --no-schedule`. Add tests equivalent to:

```python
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
```

- [ ] **Step 2: Run the tests and verify failure**

Run: `python -m pytest tests/test_kimi.py -v`
Expected: failure because `--kimi` is an unrecognized installer argument.

- [ ] **Step 3: Implement managed TOML, AGENTS.md, and skill installation**

Add TOML markers and a block stripper:

```python
TOML_START, TOML_END = "# midgard:start", "# midgard:end"


def strip_toml_block(text: str) -> str:
    if TOML_START in text and TOML_END in text:
        pre, rest = text.split(TOML_START, 1)
        text = pre.rstrip() + "\n" + rest.split(TOML_END, 1)[1].lstrip()
    return text.rstrip() + "\n" if text.strip() else ""


def toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)
```

Build exactly three hooks using full Python and script paths. Include `--kimi <path>` and `--model <model>` only when supplied. Append the managed block, using `write()` for backup and idempotence:

```python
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
```

Generalize the existing marked Markdown updater so `update_claude_md()` remains unchanged and `update_agents_md()` writes `AGENTS.md` with text explaining that hooks load the vault, Memory files are review-controlled, and the three `/skill:` commands are available. Copy each `kimi-skills/*/SKILL.md`, substituting `{{VAULT}}` and `{{PYTHON}}`; skip unowned collisions and remove only owned files.

Wire `--kimi` in `main()` so Claude discovery/wiring is skipped in Kimi mode, while `--git-sync`, `--git-only`, scheduling, and `--reviews` remain available. In Kimi mode schedule `review --agent kimi`, passing `--kimi` and an optional model.

Create each skill with valid frontmatter (`name`, `description`, `type: prompt`, `disableModelInvocation: true`), `<!-- midgard -->`, the corresponding existing Claude command instructions, and Kimi `/skill:` usage. Use `$ARGUMENTS` for the optional log title and review path.

- [ ] **Step 4: Run installer tests and the original installer test**

Run: `python -m pytest tests/test_kimi.py tests/test_midgard.py::test_install_wires_claude_and_uninstalls -v`
Expected: all pass; the Claude test remains unchanged.

- [ ] **Step 5: Commit**

```bash
git add vault/_system/install.py vault/_system/kimi-skills tests/conftest.py tests/test_kimi.py
git commit -m "feat: add Kimi installer and skills"
```

### Task 2: Kimi lifecycle hooks and transcript discovery

**Files:**
- Modify: `vault/_system/midgard.py`
- Modify: `tests/test_kimi.py`

**Interfaces:**
- Consumes: hook commands generated in Task 1.
- Produces: `build_context(cwd, sid: str, start: dt.datetime, agent: str = "claude") -> str`
- Produces: `cmd_session_stop(args) -> None`
- Produces: `kimi_transcript(payload: dict) -> Path | None`
- Produces: CLI subcommand `session-stop --agent kimi` and `--agent` on session start/end.

- [ ] **Step 1: Write failing lifecycle tests**

```python
def test_kimi_start_includes_global_memory_and_stop_saves_path(env):
    env.init()
    r = env.midgard("session-start", "--agent", "kimi", stdin=json.dumps({"session_id": "k1", "cwd": str(env.tmp)}))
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
    env.midgard("session-stop", "--agent", "kimi", stdin=payload.replace("agent-0", "main"), env={"MIDGARD_CHILD": "1"})
    assert not (env.home / ".midgard" / "kimi-sessions" / "k2.json").exists()


def test_kimi_end_discovers_official_wire_layout(env):
    env.init()
    wire = env.kimi_wire("k3", [kimi_prompt("first", 1), kimi_prompt("second", 2)])
    env.midgard("session-end", "--agent", "kimi", "--kimi", str(env.tmp / "none"),
                stdin=json.dumps({"session_id": "k3", "cwd": str(env.tmp)}),
                env={"KIMI_CODE_HOME": str(env.home / ".kimi-code")})
    assert env.wait_for("*/*-general-*.md")
```

`Env.kimi_wire(session_id, records)` must create `$KIMI_CODE_HOME/sessions/wd_test/<session-id>/agents/main/wire.jsonl`, prefix a metadata record, and return the path. Use unique timestamped destination patterns in the final assertion rather than a broad pattern if pytest platform behavior requires it.

- [ ] **Step 2: Run lifecycle tests and verify failure**

Run: `python -m pytest tests/test_kimi.py -k "start_includes or stop_ignores or discovers" -v`
Expected: failure because `--agent` and `session-stop` do not exist.

- [ ] **Step 3: Implement lifecycle handling**

Extend `build_context` with `agent="claude"` and include global memory when `IS_CLOUD or agent == "kimi"`. Pass `args.agent` from `cmd_session_start`.

Add safe per-session cache functions using a filename sanitized to `[A-Za-z0-9_.-]`:

```python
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
```

In `cmd_session_end`, call `kimi_transcript()` when `args.agent == "kimi"`, assign `payload["agent"]`, choose the Kimi CLI/model, and spawn `summarize --agent kimi --kimi ...`. Keep the existing Claude branch byte-for-byte in behavior. Register `session-stop` in argparse, the handler map, and the fail-safe hook wrapper.

- [ ] **Step 4: Run lifecycle and Claude hook tests**

Run: `python -m pytest tests/test_kimi.py tests/test_midgard.py -k "session_start or child_guard or session_end or kimi" -v`
Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```bash
git add vault/_system/midgard.py tests/test_kimi.py
git commit -m "feat: wire Kimi session lifecycle"
```

### Task 3: Kimi wire journal parser

**Files:**
- Modify: `vault/_system/midgard.py`
- Modify: `tests/test_kimi.py`

**Interfaces:**
- Consumes: transcript paths resolved in Task 2.
- Produces: `parse_kimi_transcript(path: Path) -> dict` with the same keys as `parse_transcript()`.
- Produces: `parse_transcript(path: Path)` dispatching `wire.jsonl` to the Kimi parser while retaining Claude parsing for other paths.

- [ ] **Step 1: Write failing parser tests**

```python
def test_parse_kimi_wire_filters_noise_and_collects_files(env):
    env.init()
    m = load_module(env)
    wire = env.tmp / "wire.jsonl"
    records = [
        {"type": "metadata", "protocol_version": "1.5", "created_at": 1760000000000},
        {"type": "turn.prompt", "time": 1772431200000, "input": [{"type": "text", "text": "Fix login"}],
         "origin": {"kind": "user"}},
        {"type": "context.append_message", "time": 1772431200001,
         "message": {"role": "user", "content": [{"type": "text", "text": "Fix login"}], "origin": {"kind": "user"}}},
        {"type": "turn.prompt", "time": 1772431200002, "input": [{"type": "text", "text": "injected"}],
         "origin": {"kind": "injection"}},
        {"type": "context.append_loop_event", "time": 1772431201000,
         "event": {"type": "content.part", "part": {"type": "think", "think": "private reasoning"}}},
        {"type": "context.append_loop_event", "time": 1772431202000,
         "event": {"type": "content.part", "part": {"type": "text", "text": "I found the redirect loop."}}},
        {"type": "context.append_loop_event", "time": 1772431203000,
         "event": {"type": "tool.call", "name": "Edit", "args": {"file_path": "src/login.ts"}}},
        {"type": "turn.prompt", "time": 1772431204000, "input": [{"type": "text", "text": "Add a test"}],
         "origin": {"kind": "user"}},
    ]
    wire.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    data = m.parse_transcript(wire)
    assert data["user_turns"] == 2 and data["first_user"] == "Fix login"
    assert data["files"] == ["src/login.ts"]
    digest = m.build_digest(data["turns"])
    assert "redirect loop" in digest and "private reasoning" not in digest and "injected" not in digest
```

Add a latest-stretch test using two old prompts and two new prompts separated by more than six hours; assert old content is omitted and the new start time is used.

- [ ] **Step 2: Run parser tests and verify failure**

Run: `python -m pytest tests/test_kimi.py -k "parse_kimi or kimi_latest" -v`
Expected: failure because Claude parsing ignores Kimi event shapes.

- [ ] **Step 3: Implement the parser and shared finalization**

Factor the existing raw-record filtering into a helper used by both parsers:

```python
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
        elif kind in ("claude", "kimi"):
            out["turns"].append((kind.upper(), payload[:2000]))
        elif kind == "file":
            if payload not in out["files"]:
                out["files"].append(payload)
        else:
            out["turns"].append(("TOOL", payload))
    out["start"] = start
    out["end"] = max(out["stamps"]) if out["stamps"] else None
    return out
```

Implement a text-part extractor for strings and lists of `{type: "text", text: ...}` parts, an epoch milliseconds/seconds parser, prompt deduplication by normalized text, origin filtering, visible assistant extraction, and tool-call extraction. Use `args` for Kimi tool inputs and accept `file_path`, `notebook_path`, or `path`. Recognize `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, and `ApplyPatch` as file mutations. Dispatch on `path.name == "wire.jsonl"`.

- [ ] **Step 4: Run parser and existing transcript tests**

Run: `python -m pytest tests/test_kimi.py tests/test_midgard.py -k "parse or resumed or short_session or checkpoint" -v`
Expected: all selected tests pass.

- [ ] **Step 5: Commit**

```bash
git add vault/_system/midgard.py tests/test_kimi.py
git commit -m "feat: parse Kimi wire transcripts"
```

### Task 4: Kimi summaries and scheduled reviews

**Files:**
- Modify: `vault/_system/midgard.py`
- Modify: `tests/test_kimi.py`

**Interfaces:**
- Consumes: `payload["agent"]` from Task 2 and parsed Kimi data from Task 3.
- Produces: `call_kimi(kimi, model: str, project: str, files: list, digest: str) -> tuple | None`
- Produces: `parse_kimi_output(out: str) -> tuple | None`
- Produces: `review --agent {claude,kimi} --kimi PATH` and matching optional installer scheduling.

- [ ] **Step 1: Write failing summary tests**

```python
@pytest.mark.skipif(not POSIX, reason="shell stub for the kimi CLI")
def test_summary_from_kimi_cli(env):
    env.init()
    stub = env.tmp / "kimi"
    stub.write_text("#!/bin/sh\ncat >/dev/null\nprintf '• TITLE: Login fix\\nSLUG: login fix\\n---BODY---\\n"
                    "## Goal\\nFix login.\\n\\n## Decisions\\n- Use PKCE\\n'\n")
    stub.chmod(0o755)
    wire = env.kimi_wire("k4", [kimi_prompt("fix login", 1772431200000), kimi_prompt("thanks", 1772431201000)])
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
```

- [ ] **Step 2: Run summary tests and verify failure**

Run: `python -m pytest tests/test_kimi.py -k "summary_from_kimi or output_parser" -v`
Expected: failure because Kimi CLI arguments are unsupported.

- [ ] **Step 3: Implement Kimi CLI calls and review selection**

Normalize only paragraph bullets and reuse the existing strict output parser:

```python
def parse_kimi_output(out: str):
    normalized = re.sub(r"(?m)^•\s?", "", out)
    return parse_claude_output(normalized)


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
```

In `cmd_summarize`, select the payload/CLI agent, call `call_kimi()` for Kimi, and retain `call_claude()` otherwise. Add `--agent`, `--kimi`, and optional model arguments to `session-end`, `summarize`, and `review`. In `cmd_review`, use `kimi -p <prompt> --output-format text`, adding `--model` only when nonempty; keep Claude's existing permission flags. Do not pass Claude's `--allowedTools` or `--permission-mode` to Kimi.

- [ ] **Step 4: Run all tests**

Run: `python -m pytest -v`
Expected: the complete existing and new suite passes.

- [ ] **Step 5: Commit**

```bash
git add vault/_system/midgard.py tests/test_kimi.py
git commit -m "feat: summarize and review with Kimi"
```

### Task 5: Documentation, final verification, and GitHub branch

**Files:**
- Modify: `README.md`
- Modify: `CHANGELOG.md`
- Modify: `docs/quickstart.md`
- Modify: `docs/design.md`
- Modify: `docs/privacy.md`
- Modify: `docs/troubleshooting.md`
- Create: `docs/walkthrough-kimi.md`
- Modify: `vault/_system/SPEC.md`

**Interfaces:**
- Consumes: final CLI flags and `/skill:` names from Tasks 1–4.
- Produces: user-facing installation and troubleshooting instructions matching actual behavior.

- [ ] **Step 1: Update user and vault documentation**

Document these exact commands:

```bash
python _system/install.py                 # Claude, unchanged
python _system/install.py --kimi          # Kimi
python _system/install.py --kimi --reviews
python _system/install.py --kimi --uninstall
```

Document `/skill:midgard-log`, `/skill:midgard-promote`, and `/skill:midgard-register-project`, the three Kimi hooks, `wire.jsonl` parsing, local CLI/Desktop scope, optional model selection, `~/.midgard/midgard.log`, and the fact that no remote-target support is claimed. Add a `0.2.0` changelog entry for Kimi support.

- [ ] **Step 2: Check documentation against implementation**

Run: `git diff --check`
Expected: no output and exit code 0.

Run: `python vault/_system/install.py --help` and `python vault/_system/midgard.py --help`
Expected: both exit 0; installer help shows `--kimi`, and midgard help shows `session-stop`.

- [ ] **Step 3: Run the complete suite and syntax checks**

Run: `python -m pytest -v`
Expected: all tests pass with no unexpected skips beyond platform-specific CLI stub tests.

Run: `python -m py_compile vault/_system/install.py vault/_system/midgard.py tests/test_kimi.py`
Expected: no output and exit code 0.

- [ ] **Step 4: Review the final diff**

Run: `git diff main --stat` and `git diff main -- vault/_system/install.py vault/_system/midgard.py`
Expected: only the approved installer, lifecycle, parser, summary/review adapters, tests, specs, and documentation changed; no live vault files or credentials are present.

- [ ] **Step 5: Commit documentation**

```bash
git add README.md CHANGELOG.md docs vault/_system/SPEC.md
git commit -m "docs: add Kimi Code integration guide"
```

- [ ] **Step 6: Push the requested GitHub branch**

```bash
git push -u origin feat/kimi-code-integration
```

Expected: GitHub reports the new branch URL. Do not open a pull request or merge into `main`.

## Plan self-review

- Spec coverage: Tasks 1–4 implement every approved runtime requirement; Task 5 covers every documentation and rollout requirement.
- Placeholder scan: no TBD/TODO or deferred implementation steps.
- Type consistency: `--agent kimi`, `--kimi`, `session-stop`, `call_kimi()`, `parse_kimi_output()`, and the shared transcript dictionary use the same names throughout.
- Live verification boundary: deterministic tests and stubs are required; absence of an authenticated live Kimi run must be disclosed in handoff.
