### shared variables ###
# TODO .env or similar instead?

export COMPOSE_FILE="${REPO_ROOT}/compose.deps.yaml"

export EGC_CARDANO_DIR="${REPO_ROOT}/cardano"
export EGC_DOCKER_IMAGE='electionguard-cardano:0.7.0' # TODO remove?
export EGC_NETWORK_MODE='preview'
export EGC_PLUTUS_DIR='/nix/store/zvfzxab6qnp3i3y1gpyqjh8s69ryfhs9-egc-plutus-blueprints-0.7.0'
export EGC_PLUTUS_MODE='burntesttokens-compact'
export EGC_WALLET_DIR="${REPO_ROOT}/keys"
export EGC_WALLET_MODE='scripted'


### shared util functions ###

await_file() {
  timeout 900 bash \
    -c 'until [ -e "$1" ]; do sleep 1; done' \
    _ "$1"
}

await_n_files() {
  timeout 900 bash \
    -c 'until (( $(compgen -G "$2" | wc -l) >= $1 )); do sleep 1; done' \
    _ "$1" "$2"
}

start_docker_deps() {
  docker compose -f "$COMPOSE_FILE" up -d
  # sleep 5 # TODO remove?
}

# Returns 0 if something is accepting connections on the port.
# port_in_use() {
#   # local port=$1
#   # TODO host variable
#   (exec 3<>"/dev/tcp/127.0.0.1/$EGC_SERVER_PORT") 2>/dev/null
# }

# stop_server_by_pids() {
#   local pids
#   pids="$@"
#   if [[ -z $pids ]]; then
#     [[ -z "$EGC_SERVER_PID" ]] && return 0
#     pids="$EGC_SERVER_PID"
#   fi
#   if kill -0 $pids 2>/dev/null; then
#     echo "PID(s) $pids are still running"
#   else
#     echo "PID(s) $pids have exited"
#     return 0
#   fi
#   kill -TERM $pids 2>/dev/null || true
#   # Wait for the port to be released, up to 70s (a bit longer than the 60s graceful timeout)
#   echo "Waiting up to 70s for PID(s) $pids to exit gracefully..." >&2
#   set +x
#   for _ in $(seq 70); do
#     lsof -ti tcp:"$EGC_SERVER_PORT" -sTCP:LISTEN >/dev/null 2>&1 || return 0
#     sleep 1
#   done
#   set -x
#   echo "PID(s) $pids didn't exit gracefully. Sending SIGKILL." >&2
#   kill -KILL $pids 2>/dev/null || true
#   sleep 1
# }

stop_server() {
  local pids
  pids=$(lsof -ti tcp:"$EGC_SERVER_PORT" -sTCP:LISTEN 2>/dev/null) || true
  [[ -z $pids ]] && return 0
  echo "Port $EGC_SERVER_PORT is held by PID(s): $pids. Stopping gracefully..." >&2
  $EGC node stop &
  echo "Waiting up to 70s for PID(s) $pids to exit gracefully..." >&2
  set +x
  for _ in $(seq 70); do
    lsof -ti tcp:"$EGC_SERVER_PORT" -sTCP:LISTEN >/dev/null 2>&1 || return 0
    sleep 1
  done
  set -x
  pids=$(lsof -ti tcp:"$EGC_SERVER_PORT" -sTCP:LISTEN 2>/dev/null) || true
  [[ -z $pids ]] && return 0
  echo "PID(s) $pids didn't exit gracefully. Sending SIGKILL." >&2
  kill -KILL $pids 2>/dev/null || true
  sleep 1
}

# Usage: start_server PORT COMMAND [ARGS...]
start_server() {
  stop_server # presumably a previous instance with unknown pid(s)

  # setsid puts the server in its own session, so Ctrl-C in the terminal
  # doesn't kill it before cleanup runs
  # TODO export EGC_SERVER_PID?
  setsid $EGC node run --private-dir "$NODE_PRIVATE_DIR" 2>&1 &
  EGC_SERVER_PID=$!

  # Wait until the node answers, or the process dies, or we time out
  for i in {1..3}; do
    sleep 1
    $EGC node status 2>/dev/null && return 0 || true
  done
  echo "timed out waiting for egc node on port $EGC_SERVER_PORT" >&2
  return 1
}

resume_election() {
  qr="$1"
  $EGC election subscribe --election-load-png "$qr"
}
