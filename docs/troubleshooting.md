# Troubleshooting

Start with the log on the computer in question: `~/.midgard/midgard.log`. Scheduled jobs also log to `~/.midgard/git-sync.log` and `~/.midgard/review.log` (`review-mistral.log` for Vibe).

## Claude doesn't know the project

- Run `python3 <vault>/_system/midgard.py context` in the repo. If it says `_general`, the remote isn't in `Projects/_registry.md`. Run `onboard` or `register`.
- Check the hooks are installed: `~/.claude/settings.json` should mention `midgard.py`. If not, rerun `install.py`.
- Hooks load when a session starts. Start a new session after changing anything.

## No entry appeared after a session

- Sessions with fewer than 2 prompts and no file edits are skipped on purpose.
- Summaries run in the background and take up to a minute or two.
- If the log says `claude CLI not found`, rerun `install.py --claude /path/to/claude`. For Vibe, `vibe CLI not found` means rerun `install.py --mistral --vibe-cli /path/to/vibe`. Hooks may not see your shell's PATH.
- An entry marked `logged_by: "auto-fallback"` means the agent CLI call failed. The log has the reason.
- Vibe only: check `~/.vibe/hooks.toml` mentions `midgard.py` and that `$VIBE_HOME/logs/session/unified/` has a folder for the session. Midgard reads the format of Vibe 3.2. Rerun `install.py --mistral` if the hooks are missing.

## Cloud session: "Midgard memory is not loaded"

The sandbox couldn't clone your memory repo. Add the memory repo to the session and say "load Midgard". Also check that the repo kit is on the branch the session started from.

## Cloud entries don't show up in Obsidian

- Is the sync computer awake? It pulls every 5 minutes.
- Check `~/.midgard/git-sync.log` on the sync computer. Run `python3 <vault>/_system/midgard.py git-sync` by hand to see errors.
- "not the sync computer": `sync_host` in the config names another computer. Run `install.py --git-sync <url> --force` on the one that should do the job.
- A failed pull means a real conflict, which is rare. The sync stops and leaves the files alone. Resolve it with git, using `git --git-dir ~/.midgard/git --work-tree <vault> status`.

## Git push fails during `--git-sync`

Git on that computer can't sign in to GitHub. Set up credentials (for example `gh auth setup-git`), then rerun.

## Windows

- `python3` isn't a command: use `python`.
- Timezone errors: `pip install tzdata`.
- Task Scheduler limits a task's command to about 260 characters. If scheduling fails with very long paths, move the vault to a shorter path.
