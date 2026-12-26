<!-- midgard:start -->
## Midgard memory
{{OWNER}} keeps long-term agent memory in the private repo `{{MEMORY_REPO}}` (an Obsidian vault). In cloud or remote sessions (Antigravity, Gemini CLI, Codex, etc.), `.agents/midgard-start.sh` uses the attached vault at `~/{{MEMORY_REPO}}` (or clones it to `~/.midgard-vault`) and loads global `Memory.md`, this project's `Memory.md`, and recent decisions and open items.

- If the Midgard context is missing, attach `{{MEMORY_REPO}}` to the session with push access (or clone it to `~/.midgard-vault`) and read `Memory.md` and this project's `Projects/<project>/Memory.md` (mapped in `Projects/_registry.md`).
- Before your final message for each substantial task (or when asked to `/log`), write or update this session's thread entry. Use the path given in the Midgard context (or run `python3 <vault>/_system/midgard.py thread-path --agent <agent>`) and follow `<vault>/_system/templates/thread.md`. Set `logged_by: cloud` (or `logged_by: manual` locally) and `agent: <agent>`, and fill every section.
- In cloud/remote sessions, publish only your thread file with `python3 <vault>/_system/midgard.py publish <file>` — never edit `Daily/YYYY-MM-DD.md` directly (the local sync computer rebuilds daily notes so parallel agents never conflict).
- Never edit any `Memory.md`. Durable rules go under "Tenet candidates" for {{OWNER}}'s weekly review.
- Secret names are fine. Secret values never go in the vault.
<!-- midgard:end -->
