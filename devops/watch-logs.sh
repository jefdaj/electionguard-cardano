#!/usr/bin/env bash
# Tails all the test logs.

# TODO also include env1, env2

base="./tests/data/env3/test*/data/*/*/egc"
interval=5

# loop because it crashes a lot
    # -Q $interval "pytest.log" \
while sleep 3; do
  multitail --closeidle 60 \
    -Q $interval "$base/script.log" \
    -Q $interval "$base/cli.log" \
    -Q $interval "$base/server.log"
done
