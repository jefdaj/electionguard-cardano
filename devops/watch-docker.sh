#!/usr/bin/env bash
# Docker networks + containers by name.

cmd="echo 'containers:'; docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}' | grep -v NAME | sort -k 1 -h"
cmd="$cmd; echo; echo 'networks:'; docker network ls | grep -v NAME"
watch -t -n5 "$cmd"
