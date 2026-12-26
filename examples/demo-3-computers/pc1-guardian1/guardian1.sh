#!/usr/bin/env bash


### setup vars ###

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

export EGC="python -m egc_app.cli --server-port $EGC_SERVER_PORT"
source "${REPO_ROOT}/examples/shared.sh"

set -Eeuo pipefail
# PS4='+ admin $(date "+%H:%M:%S") '


### functions to run on shutdown ###

summary() {
  echo "summary here"
}

cleanup() {
  # export any functions or variables used here,
  # since they will be called via bash -c
  echo "cleanup here"
}

report() {
  echo "report here"
}

# run cleanup + report before exiting
export -f cleanup
on_exit() {
  local return_code=$?
  trap '' INT TERM # a second Ctrl-C shouldn't cut cleanup short
  trap - EXIT
  set +e           # a failed step must not abort the handler
  summary

  # TERM after 1200s; KILL 10s later if still alive
  # (long timeout to burn tokens + return/recover collateral)
  timeout --kill-after=10s 1200s bash -c cleanup
  (( $? != 0 )) && echo "cleanup failed" >&2

  report
  stop_server_by_pids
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

request_election_role() {
  # Request a channel from admin via qrcode.
  # TODO use --request-save-png instead if you want to automate it:
  # --request-save-png request-${EGC_NODE_NAME}.png \
  echo "Scan and show QR to admin now:"
  $EGC channel request \
    --request-show-qr \
    --role $EGC_NODE_ROLE

  # Wait to be authorized to post.
  $EGC collateral await
}


### main ###

main() {

  # idempotent section ok to run when resuming an election
  cd "$NODE_PRIVATE_DIR"
  start_server
  create_or_load_wallet
  $EGC node await # wait for cardano + ipfs to stabilize
  $EGC node status
  subscribe_or_resume_election
  $EGC phase await --phase config_onboarding


  request_election_role

  # TODO handle being given a different role index than expected
  CH_STR=$($EGC channel await --role $EGC_NODE_ROLE)

  # No ipfs post here because this node shares ipfs with admin anyway.

  # Key ceremony
  $EGC phase await --phase config_ceremony_round1; $EGC ceremony round1
  $EGC phase await --phase config_ceremony_round2; $EGC ceremony round2
  $EGC phase await --phase config_ceremony_round3; $EGC ceremony round3
  $EGC phase await --phase config_ceremony_done # automatic
  $EGC phase await --phase config_finalize      # done by admin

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
