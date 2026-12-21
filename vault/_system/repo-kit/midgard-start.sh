#!/bin/bash
# Copy to <repo>/.claude/midgard-start.sh
# Midgard memory for cloud Claude Code sessions (Claude Code on the web).
# Local sessions get Midgard from the user-level hook that install.py sets up, so this exits there.
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
V="$HOME/.midgard-vault"
REPO="https://github.com/{{MEMORY_REPO}}.git"
if [ -d "$V/.git" ]; then
  git -C "$V" pull -q --rebase --autostash >/dev/null 2>&1
elif ! git clone -q "$REPO" "$V" >/dev/null 2>&1; then
  echo "Midgard memory is not loaded: the {{MEMORY_REPO}} repo could not be cloned into $V. It can be attached to this session with push access and cloned there; the repo CLAUDE.md describes the Midgard steps."
  exit 0
fi
exec python3 "$V/_system/midgard.py" session-start
