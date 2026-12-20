---
description: Map this repo to a Midgard project
argument-hint: "<project-name>"
---
<!-- midgard -->
Register the current repo with Midgard under the project "$ARGUMENTS".

1. If "$ARGUMENTS" is empty, list the folders in `{{VAULT}}/Projects/` and ask which project this repo belongs to. Project names are lowercase with hyphens.
2. Run `"{{PYTHON}}" "{{VAULT}}/_system/midgard.py" register $ARGUMENTS` from the repo root. It adds the repo's git remote to `Projects/_registry.md` and creates `Projects/<name>/Memory.md` from the template if it doesn't exist yet.
3. Reply with the script's one-line output. The mapping takes effect from the next session.
