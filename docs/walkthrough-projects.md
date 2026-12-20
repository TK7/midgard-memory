# Walkthrough: adding projects

A **project** is a long-running piece of work, usually one repo but sometimes several (a site plus its backend). Short-lived work doesn't need one: unregistered repos log under `_general`.

## Register a repo

From the repo, on any computer with the vault:

```
python3 <vault>/_system/midgard.py onboard my-app --repo .
```

| Step | Result |
| --- | --- |
| Registry | Adds `github.com/you/my-app → my-app` to `Projects/_registry.md`, or updates an existing row. Names are lowercased. |
| Project memory | Creates `Projects/my-app/Memory.md` from the template if it doesn't exist. |
| Publish | If the vault uses git, commits and pushes both changes. |
| Repo kit | Adds the [cloud kit](walkthrough-cloud.md#3-the-repo-kit). Commit it and merge. |

Other options:

- **Local only:** `midgard.py register my-app` (or `/register-project my-app` in local Claude Code) adds the registry row and memory file without the kit.
- **From a cloud session:** see [the cloud walkthrough](walkthrough-cloud.md#3-the-repo-kit).
- **By hand:** add a row to the registry table. Matching ignores case and `.git`, and works with proxied remotes.

## Several repos, one project

Register each repo under the same name:

```
midgard.py onboard portfolio --repo ~/code/site
midgard.py onboard portfolio --repo ~/code/site-api
```

## Writing project memory

`Projects/<name>/Memory.md` has five sections:

- **Purpose**: what it is and who it's for, in two or three lines
- **Tenets**: rules for this project only
- **Architecture snapshot**: the current shape, kept short. Code rules belong in the repo's CLAUDE.md.
- **Links**: the repo, plus a tracker (Notion, Linear, GitHub Projects) if you use one
- **Glossary**: names and terms Claude would otherwise guess at

Write the Purpose yourself. Let the rest grow through [reviews](walkthrough-reviews.md).
