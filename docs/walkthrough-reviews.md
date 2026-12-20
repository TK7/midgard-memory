# Walkthrough: reviews and `/promote`

Memory that grows on its own turns into noise. Midgard keeps it curated: Claude proposes, and you decide.

## Tenets and tenet candidates

- **Global tenets** (`Memory.md`) are preferences that hold for *every new project*: "Prefer small PRs", "Never commit secrets".
- **Project tenets** (`Projects/<name>/Memory.md`) hold for one project. To depart from a global tenet, a project says so explicitly: `Overrides global: <tenet> → <project rule>`.
- **Tenet candidates** are what Claude notices during a session: a rule you stated or agreed to that might be durable. They go at the end of each thread entry, never into Memory files directly.

## The weekly review

Pick one way to run it:

- **Scheduler**: `python3 _system/install.py --reviews` runs `midgard.py review` at `review_day` / `review_time` from the config (default Sunday 18:40), using launchd, Task Scheduler or cron. That starts `claude -p` in the vault with `_system/prompts/weekly-review.md`, limited to reading, editing and running `midgard.py`.
- **Claude app scheduled task**: if you use the Claude desktop app, create a weekly scheduled task with access to the vault folder and the prompt: *"Read _system/prompts/weekly-review.md in the Midgard vault and follow it exactly."*

The review:

1. Runs `midgard.py review-data --days 7`: a cap report, plus the week's decisions and tenet candidates.
2. Writes `Reviews/2026-W10.md` with one checkbox per proposal, each linking to the thread it came from:

```markdown
## Proposals
- [ ] **Promote** → `Memory.md` · "Prefer HTTP-only cookies for session tokens" · from [[Daily/2026-03-02/1416-my-app-login-fix]]
- [ ] **Retire** → `Projects/my-app/Memory.md` · "Use REST for the admin API" · reason: replaced by the GraphQL decision on 03-04
```

3. Archives daily notes older than 90 days.

It never edits a Memory file.

## Approving: `/promote`

Open the review in Obsidian and tick what you agree with. Then, in any local Claude Code session:

```
/promote
```

It applies only the ticked items. Retired tenets move to `Archive/retired-tenets.md` with the date and reason. It respects the caps: if a change would push a file over its limit, it stops and tells you. Then it marks the review `status: applied`.

## The quarterly review

On the first weekly run of January, April, July and October, the review also checks:

- **contradictions** between global and project tenets, or between projects (marked overrides don't count)
- **unused tenets** that nothing in 90 days of threads touched
- **duplicates** across projects, which could become one global tenet
- **overtaken tenets** that a recent decision contradicts

It writes `Reviews/2026-Q2.md`, applied the same way.

## Caps

`global_cap` (200 lines) and `project_cap` (150) live in the config. Every session loads these files, so a cap keeps context cheap and forces the question "is this still worth saying?"
