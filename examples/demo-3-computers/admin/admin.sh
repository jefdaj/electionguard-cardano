#!/bin/bash

export EGC_NODE_NAME=admin
export EGC_NODE_ROLE=admin
export EGC_NODE_INDEX=1

# makes it easier to load and save files
cd /data

await_file() {
  timeout 900 bash -c 'until [ -e "$1" ]; do sleep 1; done' _ "$1"
}

await_n_files() {
  timeout 900 bash -c 'until (( $(compgen -G "$2" | wc -l) >= $1 )); do sleep 1; done' _ "$1" "$2"
}

set -Eeuo pipefail
PS4='+ admin $(date "+%H:%M:%S") '
set -x

pause_for_dev_work() {
  set +x
  touch private/pause.txt
  echo "delete pause.txt to resume script"
  while sleep 3; do
    [[ -e private/pause.txt ]] || break
  done
  set -x
}

summary() {
# post final summary (not more important than the others, just last)
timeout 300 egc records await
egc summary post
}

cleanup() {
egc election burntesttokens
egc collateral return
egc records await
}

report() {
egc election events
timeout 300 egc records await
find private -type f | sort
}

# run cleanup + report before exiting
export -f cleanup
export -f summary
export -f report
on_exit() {
  local return_code=$?
  trap - EXIT INT TERM
  pause_for_dev_work
  summary
  set +e
  cleanup & local cleanup_pid=$!
  # long timeout to burn tokens, recover collateral, fetch files, etc
  (sleep 1200; kill -KILL "$cleanup_pid" 2>/dev/null) & local watchdog_pid=$!
  wait "$cleanup_pid" || echo "cleanup failed" >&2
  kill "$watchdog_pid" 2>/dev/null
  wait "$watchdog_pid" 2>/dev/null
  report
  exit $return_code
}
trap on_exit EXIT INT TERM

# create a wallet
egc wallet create --description 'admin'

# wait for cardano + ipfs to stabilize
egc node await

# This will be used for the number of qrcodes to expect later,
# and right away to estimate admin ada. Also to wait for verifications.
N_SUBS=$(< private/config/n_subs.txt)

# create an election using separate dev wallet as funder
# TODO more realistic formula for ADA needed including n votes, guardians, etc
ADA_PER_SUB=20
ADMIN_ADA=$(( 100 + 5*N_SUBS + ADA_PER_SUB*N_SUBS ))
egc election create --funder-load-json private/config/funder.sk --admin-ada $ADMIN_ADA
egc election share --election-save-png qrcodes/election.png

# become the admin of the new election
egc collateral await
CH_STR=$(egc channel await --role admin)

# Post ipfs peer_id + 8 addr hints on chain.
# !!WARNING!! By default this will post your current home IP address on chain.
# That should be fine for election officials, but may be surprising if you're
# just checking out a demo to see how it works.
egc ipfs post

# first proper batch: post 2 records and advance phase
egc manifest create --manifest-load-json private/config/manifest.json
egc ceremony create --ceremony-load-json private/config/ceremony.json
egc records list
egc records post --advance-phase config_onboarding
egc records await # should be immediate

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

# Wait for phase to advance from onboarding -> ceremony round1.
# Should be immediate after the last batch with --done-onboarding.
egc phase await --phase config_ceremony_round1

# Wait for guardians to complete the key ceremony,
# then publish joint key and advance phase.
egc phase await --phase config_ceremony_done
egc ceremony finalize

# TODO allow for multiple devices here
await_file 'private/records/verified/1_config/4_devices/device_1.json'

egc election start
egc phase await --phase voting

# wait until all ballots have been finalized
await_n_files 1 'private/records/verified/2_ballots/2_cast/ballot-*.json'
await_n_files 1 'private/records/verified/2_ballots/3_spoiled/ballot-*.json'
timeout 900 egc records await
n_ballots=$(ls private/records/verified/2_ballots/1_submitted | wc -l)
await_n_files $n_ballots 'private/records/verified/2_ballots/[23]_*/ballot-*.json'

# officially end voting
egc phase advance --phase results_tally

# homomorphically combine cast ballots into a tally,
# post it, and advance to decryption phase
egc tally create
egc records post --advance-phase results_decrypt_shares

# once guardians have posted shares:
# combine them, post final decrypted versions, advance
egc phase await --phase results_decrypt_combine
egc tally   combine-shares
egc spoiled combine-shares
egc records post --all --advance-phase verify
