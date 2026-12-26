# Privacy and secrets

## What's stored

Memory and session entries live in your vault as Markdown:

- your tenets and project memory, which you write and approve
- one entry per Claude Code, local Codex, Kimi Code or Vibe session: a short summary, never the full transcript
- weekly and quarterly review proposals

The vault is on your computers, plus the private GitHub repo if you use the GitHub bridge or git-only.

Local operational state remains outside the vault: `~/.midgard/midgard.log` contains diagnostics, queued jobs contain session metadata and transcript paths, and `~/.midgard/kimi-sessions/` caches each Kimi session's working directory and transcript path. These cache files do not contain the transcript itself. Kimi's own `wire.jsonl` transcripts remain under Kimi's session directory.

## What leaves your computer

- **Session context and summaries.** The active agent receives the relevant vault context. A redacted digest of each transcript goes to the agent that ran the session through your own CLI: `claude -p` for Claude, `codex exec` for Codex, `kimi -p --stdin` for Kimi or `vibe -p` for Vibe. If that fails, the basic entry is generated locally. Midgard does not send one agent's transcript to another agent's provider, and nothing goes to another Midgard-operated service.
- **GitHub.** Only if you set up the bridge or git-only. **Keep the memory repo private.** It holds how you work and what you're building.

Your chosen agent provider processes the summary digest under the same CLI/account arrangement you already use for that agent. Optional model selection changes the model requested from that provider, not the destination.

## Secrets

- Thread entries and tenets may name a secret (`STRIPE_KEY is set in production`), never contain its value. The prompts and the repo's CLAUDE.md say so.
- Before anything is summarized or written, Midgard redacts common formats: private key blocks, `sk-` and `sk-ant-` keys, GitHub tokens, AWS access keys, Slack and Google API keys, JWTs, `Bearer` tokens, and `NAME_KEY=` / `TOKEN:` / `PASSWORD=` style assignments.
- Kimi reasoning, injected/system messages, usage records, and subagent events are excluded from the summary digest. Redaction is a safety net, not a guarantee. Avoid pasting secrets into sessions at all.

## Removing things

- Delete a thread file to remove an entry. If the vault uses git, the old version stays in history. Rewrite history or recreate the repo if that matters.
- `install.py --uninstall` removes Claude Code's hooks and commands and the scheduled jobs from a computer; `--target all --uninstall` does the same for every `--target` agent. `install.py --kimi --uninstall` removes only Kimi's hooks, marked agent instructions, owned skills and `review-kimi` job; the shared `git-sync` job keeps running. None of them touch the vault.
- Delete `~/.midgard/kimi-sessions/` to remove Midgard's cached Kimi transcript paths. Manage or delete the underlying Kimi transcripts through Kimi Code itself.
