---
type: memory
scope: global
cap: 200
updated:
---
# Memory · global tenets

Preferences that hold for **every new project**. Claude Code loads this file at the start of every session. Project rules live in `Projects/<name>/Memory.md`; a project departs from a tenet here only with an explicit `Overrides global:` line. Changes come through the weekly and quarterly reviews ([[_system/SPEC|how this works]]).

## About {{OWNER}}
<!-- Facts that help in every project: the machines you work on, where personal versus work things go, accessibility needs. Keep each one short. -->
- 

## How {{OWNER}} works
<!-- Working patterns: where code rules live, how projects are tracked, what you never want done without asking. -->
- Code rules (stack, branching, conventions) live in each repo's CLAUDE.md.

## Tenets
<!-- Durable preferences. Examples:
- Decisions get superseded, not deleted: keep the record and mark what replaced it.
- Prefer small, reviewable pull requests.
-->
- Secret names may be written down; secret values never are.

## Memory rules
- Claude proposes changes to any Memory.md as tenet candidates; {{OWNER}} approves them in a review and `/promote` applies them.
- Retired tenets move to [[Archive/retired-tenets]] with the date and reason.
