{% extends "08_admin_batch.sh" %}

{% block body %}
{{ super() }}
max_per_tx=4
declare -A paths_posted
n_posted=0

# Reduce verboseness for this section
set +x

create_channels() {
  # Create a batch of subchannels:
  # - authorize publishers to post (add them to the admin STT)
  # - send 20 ADA to each subchannel STT for tx fees
  # - send 5 ADA to the publisher for collateral (automatic)
  # If this is the last batch, also advance phase with --done-onboarding.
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

# Create subchannels in batches of up to max_per_tx each,
# using request qrcodes saved by the subchannel nodes.
# TODO what's an actual safe max_per_tx on mainnet? or better size calculation
while (( n_posted < N_SUBS )); do
  # sleep 10
  batch=()
  for path in qrcodes/channel-*.png; do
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

# Wait for phase to advance from onboarding -> ceremony round1.
# Should be immediate after the last batch with --done-onboarding.
egc phase await --phase config_ceremony_round1
{% endblock %}

{% block report %}
egc election events
[[ $n_posted == $N_SUBS ]] && echo "all subchannels added"
{% endblock %}
