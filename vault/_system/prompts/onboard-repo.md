# Onboard a repo to Midgard (run inside a cloud/remote agent session)

{{OWNER}} starts a cloud or remote session (Claude Code, Antigravity, Gemini CLI, etc.) on the project repo and says something like:
"Set up Midgard for this repo as project <name>. The steps are in {{MEMORY_REPO}}: _system/prompts/onboard-repo.md."

Steps for the agent:

1. Locate the Midgard vault:
   - If `~/{{MEMORY_REPO}}/_system/midgard.py` exists (attached as a project resource), use `VAULT=~/{{MEMORY_REPO}}`.
   - Otherwise, if `~/.midgard-vault` doesn't exist, attach `{{MEMORY_REPO}}` to this session with push access and clone it there:
     `git clone https://github.com/{{MEMORY_REPO}}.git ~/.midgard-vault`
     and use `VAULT=~/.midgard-vault`.
2. From the project repo's root, run:
   `python3 "$VAULT/_system/midgard.py" onboard <name> --repo .`
   This adds the kit for Claude Code only. If {{OWNER}} also uses other agents in this repo, add them with `--agents`, for example `--agents claude,antigravity,gemini` (or `--agents all`).
   (Project names must be lowercase letters, digits and hyphens — no dots or spaces.)
   This does three things:
   - maps the repo's GitHub remote to the project in `Projects/_registry.md` (an existing mapping is updated)
   - creates `Projects/<name>/Memory.md` from the template if it's missing, and pushes both vault changes to `{{MEMORY_REPO}}`
   - adds the repo kit for the chosen agents:
     - Claude Code (default): `.claude/midgard-start.sh`, `.claude/settings.json`, `CLAUDE.md`
     - Antigravity / cross-agent: `.agents/midgard-start.sh`, `.agents/hooks.json`, `AGENTS.md`
     - Gemini CLI: `.gemini/settings.json`
3. Commit the kit files in the project repo and get them into the branch {{OWNER}}'s sessions start from. Follow the repo's own rules: if CONTRIBUTING or AGENTS.md requires pull requests or an integration branch (for example a `develop` branch), open a PR to it. Otherwise open a PR to the default branch.
4. Tell {{OWNER}} the project name, the vault commit, and the PR link. From their next session on that branch, Midgard loads automatically.

If the project already appears in `Projects/_registry.md`, step 2 still works: it reports the existing mapping and only adds the kit.
