#!/bin/bash

{% block setup %}
export EGC_NODE_NAME={{node_name}}
export EGC_NODE_ROLE={{node_role}}
export EGC_NODE_INDEX={{node_index}}

# makes it easier to load and save files
cd /data

await_file() {
  timeout 900 bash -c 'until [ -e "$1" ]; do sleep 1; done' _ "$1"
}

await_n_files() {
  timeout 900 bash -c 'until (( $(compgen -G "$2" | wc -l) >= $1 )); do sleep 1; done' _ "$1" "$2"
}

set -Eeuo pipefail
{% if debug_script %}
PS4='+ {{node_name}} $(date "+%H:%M:%S") '
set -x
{% endif %}

{% if pause_for_dev %}
pause_for_dev_work() {
  set +x
  touch private/pause.txt
  echo "delete pause.txt to resume script"
  while sleep 3; do
    [[ -e private/pause.txt ]] || break
  done
  set -x
}
{% endif %}
{% endblock %}

summary() {
{% block summary %}
echo "on-chain summary here"
{% endblock %}
}

cleanup() {
{% block cleanup %}
echo "cleanup here"
{% endblock %}
}

report() {
{% block report %}
echo "report here"
{% endblock %}
}

{% block onexit %}
# run cleanup + report before exiting
export -f cleanup
export -f summary
export -f report
on_exit() {
  local return_code=$?
  trap - EXIT INT TERM
{% if pause_for_dev %}
  pause_for_dev_work
{% endif %}
  summary
  set +e
  cleanup & local cleanup_pid=$!
  # long timeout to burn tokens, recover collateral, fetch files, etc
  (sleep 1200; kill -KILL "$cleanup_pid" 2>/dev/null) & local watchdog_pid=$!
  wait "$cleanup_pid" || echo "cleanup failed" >&2
  kill "$watchdog_pid" 2>/dev/null
  wait "$watchdog_pid" 2>/dev/null
  report
  echo "script exit rc=${return_code} $(date)"
  exit $return_code
}
trap on_exit EXIT INT TERM
{% endblock -%}

{% block body %}
{% endblock %}
