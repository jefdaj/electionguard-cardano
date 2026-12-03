#!/usr/bin/env bash
set -x
pytest_pid="$(ps aux | grep 'bin/pytest' | head -n1 | awk '{print $2}')"
[[ -z $pytest_pid ]] || kill -9 $pytest_pid
[[ $(docker ps -a | wc -l) -gt 1 ]] && (docker ps -a | grep -E '(egc-|env2|env3)' | awk '{print $1}' | xargs docker stop)
[[ $(docker ps -a | wc -l) -gt 1 ]] && (docker ps -a | grep -E '(egc-|env2|env3)' | awk '{print $1}' | xargs docker container rm)
[[ $(docker network ls | grep -E '(egc-|env2|env3)' | wc -l) -gt 0 ]] && (docker network ls| grep 'egc-' | awk '{print $1}' | xargs docker network rm)
rm -rf tests/data/env*
# TODO separate prep for tests script
# TODO load other images too?
nix build --offline .#egcDockerImage && docker load < result
