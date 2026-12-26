### shared settings ###

# TODO will this always pick up the .venv python correctly?
# seems to work as long as the `nix develop` shell hook includes `uv sync`:
export EGC='python -m egc_app.cli'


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

# Returns 0 if something is accepting connections on the port.
port_in_use() {
  local port=$1
  (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null
}

# Usage: start_server PORT COMMAND [ARGS...]
start_server() {
  local port=$1; shift

  # TODO use server.log? script.log?
  # local log="${LOG_FILE:-/tmp/server-$port.log}"

  if port_in_use "$port"; then
    echo "port $port already in use, not starting" >&2
    return 0
  fi

  # if command -v setsid >/dev/null 2>&1; then
  #   nohup setsid $@ </dev/null >>"$log" 2>&1 &
  # else
  #   nohup $@ </dev/null >>"$log" 2>&1 &
  # fi
  # local pid=$!
  # disown "$pid" 2>/dev/null || true

  setsid $@ 2>&1 &
  SERVER_PID=$?

  # Wait until the node answers, or the process dies, or we time out
  for i in {1..3}; do
    $EGC node status 2>/dev/null && return 0 || true
  done
  echo "timed out waiting for egc node on port $EGC_SERVER_PORT" >&2
  return 1
}

stop_server() {
  [[ -n "${SERVER_PID:-}" ]] || return 0
  kill -0 "$SERVER_PID" 2>/dev/null || { wait "$SERVER_PID" 2>/dev/null; return 0; }

  kill -TERM "$SERVER_PID" 2>/dev/null

  # uvicorn graceful shutdown set to 60s, so give 70 here
  for _ in $(seq 1 70); do
    kill -0 "$SERVER_PID" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$SERVER_PID" 2>/dev/null; then
    echo "server ignored SIGTERM, killing" >&2
    kill -KILL "$SERVER_PID" 2>/dev/null
  fi

  wait "$SERVER_PID" 2>/dev/null
}

resume_election() {
  qr="$1"
  $EGC election subscribe --election-load-png "$qr"
}
