# Privacy and secrets

## What's stored

Everything lives in your vault as Markdown:

- your tenets and project memory, which you write and approve
- a short summary for each eligible Claude Code or local Codex session
- weekly and quarterly review proposals

The vault is on your computers, plus the private GitHub repo if you use the GitHub bridge or git-only.

## What leaves your computer

- **Session context and summaries.** The active coding client receives the relevant vault context. Midgard sends a redacted transcript digest through the corresponding CLI for summaries (`claude -p` or `codex exec`). If summarization fails, the basic entry is generated locally.
- **GitHub.** Only if you set up the bridge or git-only. **Keep the memory repo private.** It holds how you work and what you're building.

## Secrets

- Thread entries and tenets may name a secret (`STRIPE_KEY is set in production`), never contain its value. The prompts and the repo's CLAUDE.md say so.
- Before anything is summarized or written, Midgard redacts common formats: private key blocks, `sk-` and `sk-ant-` keys, GitHub tokens, AWS access keys, Slack and Google API keys, JWTs, `Bearer` tokens, and `NAME_KEY=` / `TOKEN:` / `PASSWORD=` style assignments.
- Redaction is a safety net, not a guarantee. Avoid pasting secrets into sessions at all.

## Removing things

- Delete a thread file to remove an entry. If the vault uses git, the old version stays in history. Rewrite history or recreate the repo if that matters.
- `install.py --uninstall` removes the hooks, commands and scheduled jobs from a computer. It never touches the vault.
