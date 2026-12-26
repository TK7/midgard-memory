---
name: midgard-register-project
description: Map this repo to a Midgard project
user-invocable: true
disable-model-invocation: true
---
<!-- midgard -->
Usage: `/midgard-register-project <project-name>`

Register the current repo with Midgard under the project name given after `/midgard-register-project`.

1. If no name was given, list the folders in `{{VAULT}}/Projects/` and ask which project this repo belongs to. Project names are lowercase with hyphens.
2. Run `"{{PYTHON}}" "{{VAULT}}/_system/midgard.py" register <project-name>` from the repo root. It adds the repo's git remote to `Projects/_registry.md` and creates `Projects/<name>/Memory.md` from the template if it doesn't exist yet.
3. Reply with the script's one-line output. The mapping takes effect from the next session.
