#!/usr/bin/env bash

echo "digraph test_script {";
echo "rankdir=LR"
grep extends * | sort | grep -v test_script_deps | while read l; do
  dst=$(echo "$l" | cut -d'.' -f1)
  src=$(echo "$l" | cut -d'"' -f2- | cut -d'.' -f1)
  echo "\"$src\" -> \"$dst\""
done
echo "}"
