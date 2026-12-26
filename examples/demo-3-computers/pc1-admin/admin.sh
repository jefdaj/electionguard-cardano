#!/usr/bin/env bash


### setup vars ###

# TODO remove? should be set by nix develop
# REPO_ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
NODE_PRIVATE_DIR="$(cd "$(dirname "$0")" && pwd)"

export COMPOSE_FILE="${REPO_ROOT}/compose.deps.yaml"

# TODO rename to indicate it's for the ipfs addr hints
# TODO fill this one in manually if possible, or leave blank to let ipfs code guess hints
# This sometimes works as a fallback but may come up empty:
export EGC_HOST_IP="$(curl -s https://api.ipify.org)"
# export EGC_HOST_IP=""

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

# TODO will this always pick up the .venv python correctly?
# seems to work as long as the `nix develop` shell hook includes `uv sync`:
# export EGC='python -m egc_app.cli'
export EGC="python -m egc_app.cli --server-port $EGC_SERVER_PORT"
source "${REPO_ROOT}/examples/shared.sh"

set -Eeuo pipefail
# PS4='+ admin $(date "+%H:%M:%S") '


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
  # trap - EXIT INT TERM
  trap '' INT TERM      # a second Ctrl-C shouldn't cut cleanup short
  trap - EXIT
  set +e                # a failed step must not abort the handler
  summary
  cleanup & local cleanup_pid=$!
  # long timeout to burn tokens, recover collateral, fetch files, etc
  (sleep 1200; kill -KILL "$cleanup_pid" 2>/dev/null) & local watchdog_pid=$!
  wait "$cleanup_pid" || echo "cleanup failed" >&2
  kill "$watchdog_pid" 2>/dev/null
  wait "$watchdog_pid" 2>/dev/null
  report
  stop_server
  exit $return_code
}
trap on_exit EXIT INT TERM


### election commands ###

start_docker_deps() {
  docker compose -f "$COMPOSE_FILE" up -d
  # sleep 5 # TODO remove?
}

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

create_or_resume_election() {
  # TODO read context.json instead?
  qr="${NODE_PRIVATE_DIR}/election.png"
  if [[ -f "$qr" ]]; then
    resume_election "$qr"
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
  set +x
  echo "Press ENTER when ready to scan 2 subchannel request codes."
  read _dummy
  cmd=($EGC channel create --subchannel-ada $ADA_PER_SUB)
  # TODO seq to N_SUBS once all work
  for n in $(seq 1 2); do
    cmd+=(--request-scan-qr)
  done
  cmd+=(--done-onboarding)
  set -x
  "${cmd[@]}"
}


### main ###

main() {

  ### idempotent section ok to run when resuming an election ###

  cd "$NODE_PRIVATE_DIR"
  start_docker_deps
  start_server
  create_or_load_wallet
  $EGC node await # wait for cardano + ipfs to stabilize
  $EGC node status
  create_or_resume_election
  $EGC collateral await
  CH_STR=$($EGC channel await --role admin)


  ### comment these when resuming to avoid duplicate posts ###

  # Post ipfs peer_id + 8 addr hints on chain.
  # !!WARNING!! By default this will post your current home IP address on chain.
  # That should be fine for election officials, but may be surprising if you're
  # just checking out a demo to see how it works.
  $EGC ipfs post

  post_ceremony_details

  add_subchannels

  # no! already done via --done-onboarding
  # TODO contract should reject same phase, and so should python code?
  # $EGC phase advance --phase config_ceremony_round1

  # Wait for guardians to complete the key ceremony,
  # then publish joint key and advance phase.
  $EGC phase await --phase config_ceremony_done
  $EGC ceremony finalize

  echo "time to draft device script"
  # TODO allow for multiple devices here
  # await_file 'records/verified/1_config/4_devices/device_1.json'

  echo "time to draft manifest repl/click command"
  $EGC manifest create --manifest-load-json config/manifest.json
  $EGC records post

  $EGC election start
  $EGC phase await --phase voting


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

set -x
main
