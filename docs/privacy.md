# Privacy and secrets

## What's stored

Everything lives in your vault as Markdown:

- your tenets and project memory, which you write and approve
- one entry per Claude Code session: a short summary, never the full transcript
- weekly and quarterly review proposals

The vault is on your computers, plus the private GitHub repo if you use the GitHub bridge or git-only.

## What leaves your computer

- **Session summaries.** A redacted digest of each transcript goes to Claude through your own `claude` CLI (`claude -p`), the same service the session already used. Nothing goes to any other service.
- **GitHub.** Only if you set up the bridge or git-only. **Keep the memory repo private.** It holds how you work and what you're building.

## Secrets

- Thread entries and tenets may name a secret (`STRIPE_KEY is set in production`), never contain its value. The prompts and the repo's CLAUDE.md say so.
- Before anything is summarized or written, Midgard redacts common formats: private key blocks, `sk-` and `sk-ant-` keys, GitHub tokens, AWS access keys, Slack and Google API keys, JWTs, `Bearer` tokens, and `NAME_KEY=` / `TOKEN:` / `PASSWORD=` style assignments.
- Redaction is a safety net, not a guarantee. Avoid pasting secrets into sessions at all.

## Removing things

- Delete a thread file to remove an entry. If the vault uses git, the old version stays in history. Rewrite history or recreate the repo if that matters.
- `install.py --uninstall` removes Claude Code's hooks and commands and the scheduled jobs from a computer; `--target all --uninstall` removes every agent's. It never touches the vault.
