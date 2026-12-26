---
name: midgard-promote
description: Apply the items {{OWNER}} approved in a Midgard review
user-invocable: true
disable-model-invocation: true
---
<!-- midgard -->
Usage: `/midgard-promote [review file]`

Apply the approved items from a Midgard review in `{{VAULT}}/Reviews/`.

1. Use the review named after `/midgard-promote` if given. Otherwise use the newest review whose frontmatter has `status: open`. If none is open, say so and stop.
2. Apply only ticked items (`- [x]`). Leave unticked items alone.
   - **Promote**: add the tenet under `## Tenets` in the target Memory.md, worded as the review says.
   - **Edit** / **Merge**: change the named tenets as the review says.
   - **Retire**: remove the tenet from its Memory.md and append a line to `{{VAULT}}/Archive/retired-tenets.md`: `- YYYY-MM-DD · <file> · <tenet> — <reason>`.
   - **Override**: in a project Memory.md, write it as `Overrides global: <global tenet> → <project rule>`.
3. Keep the caps: `Memory.md` at most 200 lines, each `Projects/*/Memory.md` at most 150. If an approved change would break a cap, stop before writing it and tell {{OWNER}} which file and by how much.
4. Update the `updated:` date in the frontmatter of each Memory.md you changed.
5. In the review's frontmatter set `status: applied` and add `applied: YYYY-MM-DD`.
6. Reply with at most five lines: what changed, in which files.
