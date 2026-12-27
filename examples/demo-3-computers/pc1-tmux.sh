#!/usr/bin/env bash
set -euo pipefail

# TODO check that we're inside a nix develop shell first

SESSION="demo3pc1"

export REPO_ROOT=$(git rev-parse --show-toplevel)
export EXAMPLE_DIR="${REPO_ROOT}/examples/demo-3-computers"

SCRIPT_LEFT="${EXAMPLE_DIR}/pc1-admin/admin.sh"
SCRIPT_TOP_RIGHT="${EXAMPLE_DIR}/pc1-guardian1/guardian1.sh"
SCRIPT_BOTTOM_RIGHT="${EXAMPLE_DIR}/pc1-guardian2/guardian2.sh"

# Build the command for a pane: run the script, tee its output to a log, then keep a shell open
pane_cmd() {
  local delay="$1" # keep all the nix develop shells from trying at once
  local script="$2"
  local log="$(dirname "$script")/script.log"
  printf "sleep $delay; nix develop --quiet '%s' --command bash '%s' 2>&1 | tee -i -a '%s'; exec bash" \
    "$REPO_ROOT" "$script" "$log"
}

# Remove any existing session with the same name
tmux kill-session -t "$SESSION" 2>/dev/null || true

# Create the session. The first pane is the left one.
LEFT=$(tmux new-session -d -s "$SESSION" -c "$REPO_ROOT" -P -F '#{pane_id}' \
  "$(pane_cmd 0 "$SCRIPT_LEFT")")

# Split the window vertically (side by side). The new pane on the right gets 50% of the width.
RIGHT=$(tmux split-window -h -t "$LEFT" -c "$REPO_ROOT" -P -F '#{pane_id}' \
  "$(pane_cmd 30 "$SCRIPT_TOP_RIGHT")")

# Split the right pane horizontally (top and bottom)
tmux split-window -v -t "$RIGHT" -c "$REPO_ROOT" \
  "$(pane_cmd 60 "$SCRIPT_BOTTOM_RIGHT")"

tmux select-pane -t "$LEFT"

if [ -n "${TMUX:-}" ]; then
  # Already inside tmux: switch this client to the new session
  tmux switch-client -t "$SESSION"
else
  # Not inside tmux: attach normally
  tmux attach-session -t "$SESSION"
fi
