<!-- midgard:start -->
## Midgard memory
{{OWNER}} keeps Claude's long-term memory in the private repo `{{MEMORY_REPO}}` (an Obsidian vault). In cloud sessions, `.claude/midgard-start.sh` clones it to `~/.midgard-vault` at startup. It then loads the global Memory.md, this project's Memory.md, and recent decisions and open items.

- If the Midgard context is missing, attach `{{MEMORY_REPO}}` to the session with push access, clone it to `~/.midgard-vault`, and read `Memory.md` and this project's `Projects/<project>/Memory.md`. The project is listed in `Projects/_registry.md`.
- Before your final message for each task, write or overwrite this session's thread entry. Use the path given in the Midgard context and follow `~/.midgard-vault/_system/templates/thread.md`. Set `logged_by: cloud` and fill every section. Then run `python3 ~/.midgard-vault/_system/midgard.py publish <file>`.
- Use the same `session_id` for every checkpoint in this session. Publish only that thread file. The sync computer generates the daily index after it receives the thread.
- Never edit any Memory.md. Durable rules go under "Tenet candidates" for {{OWNER}}'s weekly review.
- Secret names are fine. Secret values never go in the vault.
<!-- midgard:end -->
