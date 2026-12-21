# Onboard a repo to Midgard (run inside a Claude Code on the web session)

{{OWNER}} starts a cloud session on the project repo and says something like:
"Set up Midgard for this repo as project <name>. The steps are in {{MEMORY_REPO}}: _system/prompts/onboard-repo.md."

Steps for Claude:

1. If `~/.midgard-vault` doesn't exist, attach `{{MEMORY_REPO}}` to this session with push access and clone it there:
   `git clone https://github.com/{{MEMORY_REPO}}.git ~/.midgard-vault`
2. From the project repo's root, run:
   `python3 ~/.midgard-vault/_system/midgard.py onboard <name> --repo .`
   This does three things:
   - maps the repo's GitHub remote to the project in `Projects/_registry.md` (names are lowercase; an existing mapping is updated)
   - creates `Projects/<name>/Memory.md` from the template if it's missing, and pushes both vault changes to `{{MEMORY_REPO}}`
   - adds the kit to this repo: `.claude/midgard-start.sh`, the SessionStart hook in `.claude/settings.json`, and the Midgard section in `CLAUDE.md`
3. Commit the three kit files in the project repo and get them into the branch {{OWNER}}'s cloud sessions start from. Follow the repo's own rules: if CONTRIBUTING or AGENTS.md requires pull requests or an integration branch (for example a `develop` branch), open a PR to it. Otherwise open a PR to the default branch.
4. Tell {{OWNER}} the project name, the vault commit, and the PR link. From their next session on that branch, Midgard loads automatically.

If the project already appears in `Projects/_registry.md`, step 2 still works: it reports the existing mapping and only adds the kit.
