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

Each Claude Code or Codex session writes its own file. Its name includes the client and a stable tag derived from the session ID. A later checkpoint or final summary can update the same file. One designated index computer collects the thread files and renders a separate generated index for each day. The daily note embeds that index alongside handwritten notes.

## Global vs project, with explicit overrides

Global tenets are loaded in every session; project tenets only in that project. When a project departs from a global tenet, it says so explicitly (`Overrides global:`). An unmarked contradiction is a bug that the quarterly review flags.

## Caps

Every session loads Memory files, so each line has a recurring cost. Caps (200 global, 150 per project) keep context cheap and force pruning.

## Summaries happen after the session, in the background

The end hook queues a job. A detached process summarizes the transcript with `claude -p` or `codex exec`, with hooks disabled for the summarizer. If the call fails, a basic entry is still written. A resumed session updates its existing note when present. The latest stretch of work supplies the summary and the date for sessions with no prior note.

## Cloud sessions log as they go

A cloud sandbox can stop without warning, so sessions can publish a checkpoint while work is in progress. Publishing uses an isolated Git worktree and commits the intended session path. If another session wins the push race, Midgard fetches and rebases its own commit. If Git can't merge a conflict on the same session file, the local checkpoint is still available for review and retry.

## Git data outside the vault, one sync computer

Sync services that copy files one by one can corrupt a `.git` folder. Keeping git data in `~/.midgard/git`, with only one computer syncing with GitHub, makes the GitHub bridge safe whatever moves the vault between computers.

## Standard library only

No dependencies to install or break. That matters on Windows and inside hooks, which run with whatever Python they find.
