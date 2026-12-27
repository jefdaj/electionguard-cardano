#!/usr/bin/env bash
set -euo pipefail

# TODO check that we're inside a nix develop shell first

SESSION="demo3pc1"

cd "$(dirname "$0")"

# Build the command for a pane: run the script, tee its output to a log, then keep a shell open
pane_cmd() {
  local script="$1"
  local log="$(dirname "$script")/$(basename "$script" .sh).log"
  printf "bash '%s' 2>&1 | tee -i -a '%s'; exec bash" "$script" "$log"
}

SCRIPT_LEFT="$PWD/pc1-admin/admin.sh"
SCRIPT_TOP_RIGHT="$PWD/pc1-guardian1/guardian1.sh"
SCRIPT_BOTTOM_RIGHT="$PWD/pc1-guardian2/guardian2.sh"

# Remove any existing session with the same name
tmux kill-session -t "$SESSION" 2>/dev/null || true

# Create the session. The first pane is the left one.
LEFT=$(tmux new-session -d -s "$SESSION" -P -F '#{pane_id}' \
  "$(pane_cmd "$SCRIPT_LEFT")")

# Split the window vertically (side by side). The new pane on the right gets 50% of the width.
RIGHT=$(tmux split-window -h -t "$LEFT" -P -F '#{pane_id}' \
  "$(pane_cmd "$SCRIPT_TOP_RIGHT")")

# Split the right pane horizontally (top and bottom)
tmux split-window -v -t "$RIGHT" \
  "$(pane_cmd "$SCRIPT_BOTTOM_RIGHT")"

tmux select-pane -t "$LEFT"

if [ -n "${TMUX:-}" ]; then
  # Already inside tmux: switch this client to the new session
  tmux switch-client -t "$SESSION"
else
  # Not inside tmux: attach normally
  tmux attach-session -t "$SESSION"
fi
