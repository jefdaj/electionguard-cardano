#!/usr/bin/env bash
set -euo pipefail

SESSION="demo3pc3"

export REPO_ROOT=$(git rev-parse --show-toplevel)
export EXAMPLE_DIR="${REPO_ROOT}/examples/demo-3-computers"

SCRIPT_MAIN="${EXAMPLE_DIR}/pc3-verifier1/verifier1.sh"

# Build the command for a pane: run the script, tee its output to a log, then keep a shell open
pane_cmd() {
  local delay="$1" # keep all the nix develop shells from trying at once
  local script="$2"
  local log="$(dirname "$script")/script.log"
  printf "sleep $delay; nix develop --offline --quiet '%s' --command bash '%s' 2>&1 | tee -i -a '%s'; exec bash" \
    "$REPO_ROOT" "$script" "$log"
}

# Remove any existing session with the same name
tmux kill-session -t "$SESSION" 2>/dev/null || true

# Create the session. The first pane is the left one.
MAIN=$(tmux new-session -d -s "$SESSION" -c "$REPO_ROOT" -P -F '#{pane_id}' \
  "$(pane_cmd 0 "$SCRIPT_MAIN")")

tmux select-pane -t "$MAIN"

if [ -n "${TMUX:-}" ]; then
  # Already inside tmux: switch this client to the new session
  tmux switch-client -t "$SESSION"
else
  # Not inside tmux: attach normally
  tmux attach-session -t "$SESSION"
fi
