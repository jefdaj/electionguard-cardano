### shared settings ###

# adjust to use the nix build binary or whatever
# $EGC() {
#   uv run egc $@
# }
export EGC='uv run egc'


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
  local log="${LOG_FILE:-/tmp/server-$port.log}"

  if port_in_use "$port"; then
    echo "port $port already in use, not starting" >&2
    return 0
  fi

  if command -v setsid >/dev/null 2>&1; then
    nohup setsid $@ </dev/null >>"$log" 2>&1 &
  else
    nohup $@ </dev/null >>"$log" 2>&1 &
  fi
  local pid=$!
  disown "$pid" 2>/dev/null || true

  # Wait until the port answers, or the process dies, or we time out (~10s).
  for i in {1..3}; do
    $EGC node status 2>/dev/null && return 0 || true
  done
  echo "timed out waiting for egc node on port $EGC_SERVER_PORT" >&2
  return 1
}

resume_election() {
  qr="$1"
  $EGC election subscribe --election-load-png "$qr"
}
