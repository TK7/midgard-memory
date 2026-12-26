# Walkthrough for local Codex

Use Codex on the computer that can read and write your Obsidian vault. Install Python 3.10 or newer and a current version of Codex with `SessionStart` and `SessionEnd` hooks. For model-generated summaries, the Codex CLI also needs to be available and signed in on that computer. [Codex hook documentation](https://developers.openai.com/codex/hooks)

## Connect an existing vault

From the `midgard-memory` checkout, point the installer at the folder that contains the vault's `Memory.md`. On Windows, run the following in PowerShell with your vault path. Install `tzdata` with `python -m pip install tzdata` if your vault uses a named timezone.

```powershell
$MidgardVault = 'D:\Obsidian\Midgard'
python .\vault\_system\install.py --client codex --vault $MidgardVault --dry-run
python .\vault\_system\install.py --client codex --vault $MidgardVault
```

On macOS and Linux, use `python3 vault/_system/install.py --client codex --vault "$HOME/Obsidian/Midgard"` with your path. For a new vault, follow the first two steps in the [quickstart](quickstart.md), then run `_system/install.py --client codex` from the vault. With no `--vault` argument, the installer uses the vault that contains the script.

The installer merges two hooks into `hooks.json` under `CODEX_HOME` or `~/.codex`. Keep the checkout in place because the hooks use its Python script. The vault supplies its notes, project registry, and optional `_system/config.json`; the installer leaves its existing scripts in place. Open a new local session and review and trust the hooks using `/hooks` in the CLI or **Settings → Hooks** in the desktop app.

## Check what Codex sees

From the checkout, point the context command at a project folder to inspect what Midgard would load.

```powershell
python .\vault\_system\midgard.py --vault $MidgardVault context --client codex --cwd 'D:\Code\my-app'
```

Codex receives the global `Memory.md`, the matching `Projects/<name>/Memory.md`, and recent decisions and open items. Project matching uses `Projects/_registry.md` and the repository's `origin`. If a repo appears as `_general`, pass `register my-app --path 'D:\Code\my-app'` to the same script with `--vault` before `register`. Use `register` for local setup. Existing vaults need the same registry and daily note layouts for their earlier project memory and logs to appear.

## Check a saved session

Open a local Codex session in a registered repo and ask which Midgard project it sees. Send two prompts or make an edit with `apply_patch`, then archive the conversation or close Codex normally. Switching threads doesn't immediately end a session. The hook queues a background summary under `Daily/YYYY-MM-DD/`. It's listed in the day's note right away, or by the index computer if you designated one. Both clients feed the same recent-thread context and review data. [Daily index ownership](sync-options.md#daily-index-ownership)

Midgard reads supported Codex JSONL transcripts, redacts a digest, and summarizes it in a separate, ephemeral `codex exec` session. It can pick up successful `apply_patch` edits. Files changed through shell commands may only be mentioned in the conversation. Sessions with no transcript, or with fewer than two prompts and no detected edits, can be skipped. If `codex exec` fails, Midgard saves a basic local entry for eligible sessions and records the failure in `~/.midgard/midgard.log`. Use `--codex <path>` if the CLI is outside your PATH, or `--model <name>` to choose a summary model. Summaries use standard Codex sign-in and the default provider.

## Publish a checkpoint from an attached vault

Attach the private vault repo to the project session with a writable checkout and permission to push to its upstream branch. Use the existing registration for the project. Have Codex pass the current project directory and write its checkpoint body using the headings in `_system/templates/thread.md`. This example reads that Markdown body from `checkpoint.md`.

```sh
python3 /path/to/midgard-memory/vault/_system/midgard.py --vault /path/to/attached-vault \
  checkpoint --cwd /path/to/project --title 'Progress on the project' --publish < checkpoint.md
```

The command uses `CODEX_THREAD_ID` if available. Otherwise, pass `--session-id <id>` and reuse that ID for each checkpoint in the conversation. The checkpoint is saved and redacted locally before the Git operation. `--publish` sends only that thread file from an isolated worktree and verifies its content on the remote. A failed publish leaves the original file available for a retry with `publish <file>`. The daily index updates on the sync computer after it pulls the new file. The attached checkout is brought up to date as well, so it can keep pulling.

## Remove the hooks

Run `python .\vault\_system\install.py --client codex --uninstall` from the checkout. If you installed into a custom Codex directory, supply the same `--codex-dir`. Claude Code's commands, GitHub repo kit, and scheduled reviews use their existing Claude Code setup. Use the attached checkout path in Codex Cloud and the Windows path in local Codex.
