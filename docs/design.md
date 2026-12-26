# Design decisions

Why Midgard works the way it does, for anyone adapting it.

## Obsidian for Claude's memory; a tracker for shared records

Plain Markdown in a local folder is the best format for an agent's working memory. Claude Code reads it directly, with no API calls and no verbose page formats eating context. It's searchable, diffable and durable.

A tool like Notion is better for **structured, shared records**: decisions with statuses, to-dos with owners, assumptions with review dates, roadmaps that other people work in. So the recommended split is:

- **Midgard**: tenets, project context, session log. Single-user, append-mostly.
- **A tracker** (optional, per project): the records people collaborate on.
- **The repo's CLAUDE.md**: code rules, versioned with the code.

Midgard links to a tracker and never copies it, because copies drift.

## Tenets change only through reviews

An agent that writes its own long-term memory accumulates noise: one-off facts, stale status, rules you never agreed to. Midgard separates *noticing* (tenet candidates in each entry) from *deciding* (you tick a box in a review). Retired tenets are archived with a reason, not deleted, so "why did we stop doing X?" stays answerable.

## One file per session

Each session writes its own file, named by start time, project and title so it's easy to find in Obsidian. Later checkpoints update the same file, and the final summary replaces it. Midgard matches them by the agent and session ID in the file's properties. A separate generated index for each day lists the thread files. With several computers, one can be designated to maintain it. The daily note embeds that index alongside handwritten notes.

## Global vs project, with explicit overrides

Global tenets are loaded in every session; project tenets only in that project. When a project departs from a global tenet, it says so explicitly (`Overrides global:`). An unmarked contradiction is a bug that the quarterly review flags.

## Caps

Every session loads Memory files, so each line has a recurring cost. Caps (200 global, 150 per project) keep context cheap and force pruning.

## Summaries happen after the session, in the background

End-of-session hooks have very little time. The hook just queues a job, and a detached process summarizes the transcript with the originating agent's CLI. Claude uses `claude -p` and Codex uses `codex exec`, both with hooks disabled; Kimi uses `kimi -p --stdin` and Mistral's Vibe `vibe -p`, with a child-environment guard, so summaries can't trigger themselves. If the call fails, a basic entry is still written. Resumed sessions are dated by their latest stretch of work: resuming on a later day moves the entry to that day.

## Small host adapters around one shared core

Claude and Kimi have different configuration and transcript formats, but the memory system should not fork. The installer therefore has independent host adapters: Claude keeps JSON settings and command files, while Kimi gets a marked TOML block, `AGENTS.md`, and directory-form skills. Both use the same registry, thread schema, redaction, daily notes, reviews, and GitHub bridge.

Kimi supplies `transcript_path` on Stop rather than documenting it for SessionEnd, so Midgard caches the main agent's path and ignores subagent events. SessionEnd can fall back to the official `agents/main/wire.jsonl` layout. A dedicated wire parser keeps visible conversation and tool activity while dropping reasoning, injected messages, bookkeeping, and subagent records. Both parsers share finalization, including the latest-work window.

Model selection stays host-specific. Claude retains its configured `sonnet` default; Kimi receives `--model` only when the owner explicitly sets one. Remote Kimi targets are out of scope because the hooks run on the local carrier, not inside the remote target.

## Cloud sessions log as they go

A cloud sandbox can stop without warning, so sessions can publish a checkpoint while work is in progress. Publishing uses an isolated Git worktree and commits the intended session path. If another session wins the push race, Midgard fetches and rebases its own commit. If Git can't merge a conflict on the same session file, the local checkpoint is still available for review and retry.

## Git data outside the vault, one sync computer

Sync services that copy files one by one can corrupt a `.git` folder. Keeping git data in `~/.midgard/git`, with only one computer syncing with GitHub, makes the GitHub bridge safe whatever moves the vault between computers.

## Standard library only

No dependencies to install or break. That matters on Windows and inside hooks, which run with whatever Python they find.
