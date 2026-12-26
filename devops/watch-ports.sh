#!/usr/bin/env bash
# TODO other ports too?
watch -n1 lsof -i :9000 -i :9001 -i :9002
