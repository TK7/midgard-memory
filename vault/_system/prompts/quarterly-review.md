# Quarterly review procedure

Runs on the first Sunday of January, April, July and October, as part of the weekly review. Run every command from the vault root.

1. Run `python3 _system/midgard.py review-data --days 90`.
2. Read `Memory.md` and every `Projects/*/Memory.md`.
3. Check four things, proposing a fix for each finding as an unticked checkbox:
   a. **Contradictions** between the global file and a project, or between two projects. A project line written `Overrides global: …` is deliberate and not a finding; an unmarked conflict is. Propose an Override line or an Edit.
   b. **Unused tenets**: nothing in the last 90 days of threads (decisions, files, discussion) touches them. Propose Retire or Keep, and say which you lean toward and why. Don't assume unused means wrong.
   c. **Duplicates across projects**: propose one global tenet plus Retire for the project copies.
   d. **Overtaken tenets**: a recent decision contradicts them. Propose Edit or Retire and link the thread.
4. Cap report: lines per file against its cap (global 200, project 150).
5. Write `Reviews/<YYYY>-Q<n>.md` from `_system/templates/review.md` with `kind: quarterly`.
6. Don't edit any Memory.md. {{OWNER}} applies approved items with `/promote`.
