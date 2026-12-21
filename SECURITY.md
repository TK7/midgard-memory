# Security policy

## Reporting a vulnerability

Please **don't open a public issue** for security problems. Report them privately through GitHub: go to the **Security** tab of this repo and choose **Report a vulnerability**.

Include what you found, how to reproduce it, and what it could affect. Expect an acknowledgement within a week.

## In scope

- `vault/_system/midgard.py` and `install.py`, including hooks, the GitHub sync and the repo kit
- Secret redaction missing a common credential format
- Anything that could expose a vault's contents, or a user's credentials, beyond what [docs/privacy.md](docs/privacy.md) describes

## Out of scope

- Secrets that a user deliberately writes into their own vault
- Claude Code, Obsidian, GitHub or sync services themselves. Report those to their vendors.

## Supported versions

Only the latest release gets fixes.
