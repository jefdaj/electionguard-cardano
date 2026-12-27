#!/usr/bin/env bash
export REPO_ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
export NODE_PRIVATE_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$NODE_PRIVATE_DIR"
touch server.log
tail -f server.log | grep 'verifier\.utils'
