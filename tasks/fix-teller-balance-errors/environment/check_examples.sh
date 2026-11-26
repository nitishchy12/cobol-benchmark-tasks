#!/usr/bin/env bash
# Build the program, run each examples/*.in and compare stdout with the .expected file.
set -uo pipefail
cd "$(dirname "$0")"
./build.sh || { echo "build failed"; exit 1; }

out_dir="$(mktemp -d)"
trap 'rm -rf "$out_dir"' EXIT

failed=0
for input in examples/*.in; do
  name="$(basename "$input" .in)"
  actual="$out_dir/$name.out"
  timeout 5 ./accountsystem < "$input" > "$actual"
  status=$?
  if [ "$status" -eq 0 ] && diff -u "examples/$name.expected" "$actual" > "$out_dir/$name.diff"; then
    echo "PASS $name"
  else
    echo "FAIL $name (exit status $status)"
    cat "$out_dir/$name.diff" 2>/dev/null
    failed=1
  fi
done
exit "$failed"
