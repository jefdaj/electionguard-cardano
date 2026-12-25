#!/usr/bin/env bash

# cd /data
# PS4='+ admin $(date "+%H:%M:%S") '

set -Eeuo pipefail
set -x

# adjust to use the nix build binary or whatever
export EGC='uv run egc'

### env var setup ###

REPO_ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
NODE_PRIVATE_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$NODE_PRIVATE_DIR"

export COMPOSE_FILE="${REPO_ROOT}/compose.deps.yaml"

# TODO rename to indicate it's for the ipfs addr hints
# TODO fill this one in manually if possible, or leave blank to let ipfs code guess hints
# This sometimes works as a fallback but may come up empty:
# export EGC_HOST_IP="$(curl -s https://api.ipify.org)"
export EGC_HOST_IP=""

export EGC_NODE_NAME='admin'
export EGC_NODE_ROLE='admin'
export EGC_NODE_INDEX=1
export EGC_CARDANO_DIR="${REPO_ROOT}/cardano"
export EGC_DOCKER_IMAGE='electionguard-cardano:0.7.0' # TODO remove?
export EGC_NETWORK_MODE='preview'
export EGC_PLUTUS_DIR='/nix/store/x374g7p9amhcl7bx5clcxpg3bz2hih2d-egc-plutus-blueprints-0.7.0'
export EGC_PLUTUS_MODE='burntesttokens-compact'
export EGC_SERVER_PORT=9000
export EGC_WALLET_DIR="${REPO_ROOT}/keys"
export EGC_WALLET_MODE='scripted'

export N_SUBS=4
export ADA_PER_SUB=20
export ADMIN_ADA=$(( 100 + 5*N_SUBS + ADA_PER_SUB*N_SUBS ))

### util functions ###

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
  local log="${LOG_FILE:-/tmp/server-$port.log}"

  if port_in_use "$port"; then
    echo "port $port already in use, not starting" >&2
    return 0
  fi

  if command -v setsid >/dev/null 2>&1; then
    nohup setsid "$@" </dev/null >>"$log" 2>&1 &
  else
    nohup "$@" </dev/null >>"$log" 2>&1 &
  fi
  local pid=$!
  disown "$pid" 2>/dev/null || true

  # Wait until the port answers, or the process dies, or we time out (~10s).
  # TODO use egc node status here? remove?
  # local i
  # for i in {1..50}; do
  #   if port_in_use "$port"; then
  #     echo "server started on port $port (pid $pid)"
  #     return 0
  #   fi
  #   if ! kill -0 "$pid" 2>/dev/null; then
  #     echo "server exited early, see $log" >&2
  #     return 1
  #   fi
  #   sleep 0.2
  # done
  # echo "timed out waiting for port $port, see $log" >&2
  # return 1
}

start_egc_server() {
  # start server
  # TODO private dir?
  start_server $EGC_SERVER_PORT \
    $EGC node run --private-dir "$NODE_PRIVATE_DIR" --port $EGC_SERVER_PORT
}

start_docker_deps() {
  docker compose -f "$COMPOSE_FILE" up -d
  # sleep 5 # TODO remove?
}


### functions to run on shutdown ###

summary() {
echo "summary here"
# post final summary (not more important than the others, just last)
# timeout 300 $EGC records await
# $EGC summary post
}

cleanup() {
echo "cleanup here"
# $EGC election burntesttokens
# $EGC collateral return
# $EGC records await
}

report() {
echo "report here"
# $EGC election events
# timeout 300 $EGC records await
# find . -type f | sort
}

# run cleanup + report before exiting
export -f cleanup
export -f summary
export -f report
on_exit() {
  local return_code=$?
  trap - EXIT INT TERM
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


### election commands ###

create_or_load_wallet() {
  sk="${NODE_PRIVATE_DIR}/wallet.sk"
  if [[ -f "$sk" ]]; then
    $EGC wallet load --wallet-load-json "$sk"
  else
    $EGC wallet create --description "$EGC_NODE_NAME"
  fi
}

create_election() {
  # create an election using separate dev wallet as funder
  # TODO more realistic formula for ADA needed including n votes, guardians, etc
  $EGC election create --funder-load-json "${EGC_WALLET_DIR}/dev.sk" --admin-ada $ADMIN_ADA
  qr="${NODE_PRIVATE_DIR}/election.png"
  $EGC election share --election-save-png "$qr"
  # TODO print exact cli commands for cam and str
  echo "subscribe to this election with:"
  $EGC election share --election-show-qr
}

create_or_subscribe_to_election() {
  qr="${NODE_PRIVATE_DIR}/election.png"
  if [[ -f "$qr" ]]; then
    $EGC election subscribe --election-load-png "$qr"
  else
    create_election
  fi
}

post_ceremony_details() {
  # first proper batch: post 2 records and advance phase
  # TODO late manifest if it works
  # $EGC manifest create --manifest-load-json config/manifest.json
  $EGC ceremony create --ceremony-load-json config/ceremony.json
  # $EGC records list
  $EGC records post --advance-phase config_onboarding
  $EGC records await # should be immediate
}

add_subchannels() {
  echo "ready to scan $N_SUBS subchannel request codes..."
  cmd=($EGC channel create --subchannel-ada $ADA_PER_SUB)
  # TODO why is N_SUBS not defined?
  for n in {1..4}; do
    cmd+=(--request-scan-qr)
  done
  cmd+=(--done-onboarding)
  "${cmd[@]}"
}

main() {
  start_docker_deps
  start_egc_server
  # create_or_load_wallet
  $EGC node await # wait for cardano + ipfs to stabilize
  $EGC node status
  # create_or_subscribe_to_election
  # $EGC collateral await
  # CH_STR=$($EGC channel await --role admin)

  # Post ipfs peer_id + 8 addr hints on chain.
  # !!WARNING!! By default this will post your current home IP address on chain.
  # That should be fine for election officials, but may be surprising if you're
  # just checking out a demo to see how it works.
  # $EGC ipfs post

  # post_ceremony_details
  # add_subchannels

  # Wait for phase to advance from onboarding -> ceremony round1.
  # Should be immediate after the last batch with --done-onboarding.
  # $EGC phase await --phase config_ceremony_round1

  # Wait for guardians to complete the key ceremony,
  # then publish joint key and advance phase.
  # $EGC phase await --phase config_ceremony_done
  # $EGC ceremony finalize

  # TODO allow for multiple devices here
  # await_file 'records/verified/1_config/4_devices/device_1.json'

  # $EGC election start
  # $EGC phase await --phase voting

  # wait until all ballots have been finalized
  # await_n_files 1 'records/verified/2_ballots/2_cast/ballot-*.json'
  # await_n_files 1 'records/verified/2_ballots/3_spoiled/ballot-*.json'
  # timeout 900 $EGC records await
  # n_ballots=$(ls records/verified/2_ballots/1_submitted | wc -l)
  # await_n_files $n_ballots 'records/verified/2_ballots/[23]_*/ballot-*.json'

  # officially end voting
  # $EGC phase advance --phase results_tally

  # homomorphically combine cast ballots into a tally,
  # post it, and advance to decryption phase
  # $EGC tally create
  # $EGC records post --advance-phase results_decrypt_shares

  # once guardians have posted shares:
  # combine them, post final decrypted versions, advance
  # $EGC phase await --phase results_decrypt_combine
  # $EGC tally   combine-shares
  # $EGC spoiled combine-shares
  # $EGC records post --all --advance-phase verify
}

main
