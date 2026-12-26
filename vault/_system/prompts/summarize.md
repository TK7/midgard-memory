You are writing one entry in {{OWNER}}'s Midgard memory log. The input is a digest of a finished coding agent session with user and assistant turns and any available tool activity. Project: {project}. Files edited (from tool calls): {files}.

Output exactly this shape and nothing else:

TITLE: <3-8 word title of what the session was about>
SLUG: <2-4 lowercase words joined by hyphens>
---BODY---
### Goal
<one or two sentences>

### Done
- <what was actually completed>

### Decisions
- <decision> — <why> (<PR, commit or issue if mentioned>)

### Open items
- [ ] <unfinished work, next steps, questions left open>

### Files touched
- <path>

### Tenet candidates
- (global|project) <a durable rule or preference {{OWNER}} stated or confirmed that might belong in a Memory.md>

Rules:
- Use only facts from the digest. Don't invent PR numbers, reasons or outcomes.
- Write "None." under any section with nothing to say.
- Tenet candidates are rare: only rules {{OWNER}} stated or clearly agreed to that would still hold next month. "global" means it would hold for every new project; otherwise "project". Status updates and one-off facts are not tenets.
- Never write secret values (keys, tokens, passwords, connection strings). Names of secrets are fine.
- Be terse. Under 40 lines in the body.
