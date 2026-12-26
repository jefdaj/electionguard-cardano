#!/usr/bin/env bash


### setup vars ###

# export EGC='uv run egc'
source "${REPO_ROOT}/examples/shared.sh"

# TODO remove? should be set by nix develop
# REPO_ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
NODE_PRIVATE_DIR="$(cd "$(dirname "$0")" && pwd)"

# TODO rename to indicate it's for the ipfs addr hints
# TODO fill this one in manually if possible, or leave blank to let ipfs code guess hints
# This sometimes works as a fallback but may come up empty:
# export EGC_HOST_IP="$(curl -s https://api.ipify.org)"
export EGC_HOST_IP=""

export EGC_NODE_ROLE=guardian
export EGC_NODE_INDEX=1
export EGC_NODE_NAME="${EGC_NODE_ROLE}${EGC_NODE_INDEX}"
export EGC_SERVER_PORT=9001

export EGC_CARDANO_DIR="${REPO_ROOT}/cardano"
export EGC_DOCKER_IMAGE='electionguard-cardano:0.7.0' # TODO remove?
export EGC_NETWORK_MODE='preview'
export EGC_PLUTUS_DIR='/nix/store/x374g7p9amhcl7bx5clcxpg3bz2hih2d-egc-plutus-blueprints-0.7.0'
export EGC_PLUTUS_MODE='burntesttokens-compact'
export EGC_WALLET_DIR="${REPO_ROOT}/keys"
export EGC_WALLET_MODE='scripted'

set -Eeuo pipefail
# PS4='+ admin $(date "+%H:%M:%S") '


### functions to run on shutdown ###

summary() {
  echo "summary here"
  # post summary
  # timeout 300 $EGC records await
  # $EGC summary post
}

cleanup() {
  echo "cleanup here"
  # Send our 5 ADA collateral back to the funder addr.
  # This is good practice but can't be enforced on chain.
  # $EGC collateral return
  # $EGC node stop # TODO is this not working? remove nohup stuff and just kill on exit
}

report() {
  # TODO remove?
  echo "report here"
  # $EGC election events
  # timeout 300 $EGC records await
  # find private -type f | sort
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

start_egc_server() {
  start_server $EGC_SERVER_PORT \
    $EGC node run --private-dir "$NODE_PRIVATE_DIR"
}

create_or_load_wallet() {
  sk="${NODE_PRIVATE_DIR}/wallet.sk"
  if [[ -f "$sk" ]]; then
    $EGC wallet load --wallet-load-json "$sk"
  else
    $EGC wallet create --description "$EGC_NODE_NAME"
  fi
}

subscribe_or_resume_election() {
  qr="${NODE_PRIVATE_DIR}/election.png"
  if [[ -f "$qr" ]]; then
    resume_election "$qr"
  else
    echo "Press ENTER when ready to scan election QR code."; read _dummy
    $EGC election subscribe --election-scan-qr
    $EGC election share --election-save-png "$qr"
  fi
}

main() {

  # idempotent section ok to run when resuming an election:
  cd "$NODE_PRIVATE_DIR"
  start_egc_server
  create_or_load_wallet
  $EGC node await # wait for cardano + ipfs to stabilize
  $EGC node status
  subscribe_or_resume_election

  $EGC phase await --phase config_onboarding

  # Request a channel from admin via qrcode.
  # TODO use --request-save-png instead if you want to automate it:
  # --request-save-png request-${EGC_NODE_NAME}.png \
  echo "Scan and show QR to admin now:"
  $EGC channel request \
    --request-show-qr \
    --role $EGC_NODE_ROLE

  # Wait to be authorized to post. Normally you wouldn't expect a particular
  # index here, but for the tests we want to make sure they line up with the
  # docker names etc.
  $EGC collateral await
  CH_STR=$($EGC channel await --role $EGC_NODE_ROLE)

  # No ipfs post here because this node shares ipfs with admin anyway.

  # Key ceremony
  $EGC phase await --phase config_ceremony_round1; $EGC ceremony round1
  $EGC phase await --phase config_ceremony_round2; $EGC ceremony round2
  $EGC phase await --phase config_ceremony_round3; $EGC ceremony round3
  $EGC phase await --phase config_ceremony_done # automatic
  $EGC phase await --phase config_finalize      # done by admin

  # TODO allow for multiple devices here
  await_file 'private/records/verified/1_config/4_devices/device_1.json'

  $EGC phase await --phase voting

  echo "time to draft device script"

# $EGC phase await --phase results_tally

# wait until all ballots + tally are accounted for
# $EGC phase await --phase results_decrypt_shares
# timeout 900 $EGC records await

# now we should be ready to post shares of everything at once
# $EGC tally   announce-share
# $EGC spoiled announce-shares
# $EGC records post --all

# $EGC phase await --phase verify

}

set -x
main
