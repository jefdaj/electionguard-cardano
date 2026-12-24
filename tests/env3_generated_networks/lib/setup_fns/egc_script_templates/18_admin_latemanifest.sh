{% extends "06_admin_ipfspost.sh" %}

{% block body %}
{{ super() }}
# Skip posting manifest here
egc ceremony create --ceremony-load-json private/config/ceremony.json
egc records post --advance-phase config_onboarding

max_per_tx=4
declare -A paths_posted
n_posted=0

set +x

create_channels() {
  local -a batch=("$@")
  local -a cmd=(timeout 900 egc channel create --subchannel-ada $ADA_PER_SUB)
  for f in "${batch[@]}"; do
    cmd+=(--request-load-png "$f")
  done
  (( n_posted + ${#batch[@]} >= N_SUBS )) && cmd+=(--done-onboarding)
  set -x
  "${cmd[@]}" || { echo "ERROR: command failed" >&2; exit 1; }
  set +x
  for f in "${batch[@]}"; do paths_posted["$f"]=1; done
  (( n_posted += ${#batch[@]} ))
}

while (( n_posted < N_SUBS )); do
  # sleep 10
  batch=()
  for path in qrcodes/request-*.png; do
    [[ -e "$path" ]] || continue
    [[ -v paths_posted["$path"] ]] && continue
    batch+=("$path")
    if (( ${#batch[@]} >= max_per_tx )); then
      create_channels "${batch[@]}"
      batch=()
      break
    fi
  done
  if (( ${#batch[@]} > 0 )); then
    create_channels "${batch[@]}"
  fi
done

set -x

egc phase await --phase config_ceremony_done
egc ceremony finalize

await_file 'private/records/verified/1_config/4_devices/device_1.json'

# Post manifest here instead, as the last step before opening voting. This way
# what to vote on can be decided live without waiting for the key ceremony
# during a talk.
egc manifest create --manifest-load-json private/config/manifest.json
egc records post

egc election start
egc phase await --phase voting
{% endblock %}

{% block report %}
egc election events
find private -type f | sort
egc records list
egc manifest show
{% endblock %}
