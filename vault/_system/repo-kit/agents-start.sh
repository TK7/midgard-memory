#!/bin/bash
# Copy to <repo>/.agents/midgard-start.sh
# Midgard memory for Antigravity, Gemini CLI, and other agents in cloud/project sessions.
# Local sessions with a user-level Midgard hook/plugin exit here to avoid double-loading.
AGENT="${1:-antigravity}"
if [ "$AGENT" = "antigravity" ] && [ -f "$HOME/.gemini/config/plugins/midgard/hooks.json" ] && [ -z "$MIDGARD_CLOUD" ]; then
  exit 0
fi
if [ "$AGENT" = "gemini" ] && [ -z "$MIDGARD_CLOUD" ] && [ -f "$HOME/.gemini/settings.json" ] && grep -q "midgard.py" "$HOME/.gemini/settings.json" 2>/dev/null; then
  exit 0
fi
ATTACHED="$HOME/{{MEMORY_REPO}}"
V="$HOME/.midgard-vault"
REPO="https://github.com/{{MEMORY_REPO}}.git"
if [ -f "$ATTACHED/_system/midgard.py" ]; then
  V="$ATTACHED"
  git -C "$V" pull -q --rebase --autostash >/dev/null 2>&1 || true
elif [ -d "$V/.git" ]; then
  git -C "$V" pull -q --rebase --autostash >/dev/null 2>&1 || true
elif ! git clone -q "$REPO" "$V" >/dev/null 2>&1; then
  exit 0
fi
export MIDGARD_CLOUD=1
exec python3 "$V/_system/midgard.py" session-start --agent "$AGENT"
