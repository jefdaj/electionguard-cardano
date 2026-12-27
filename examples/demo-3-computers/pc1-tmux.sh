#!/usr/bin/env bash

cd "$(dirname "$0")"
./pc1-admin/admin.sh 2>&1 | tee -i -a pc1-admin/script.log
