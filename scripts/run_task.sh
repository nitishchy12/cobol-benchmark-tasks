#!/usr/bin/env bash
# Build a task image, apply one mode, then run the grader with no network.
#
# Usage: scripts/run_task.sh <task-id> <mode>
#   oracle       run solution/solve.sh               (expected: PASS)
#   noop         change nothing                      (expected: FAIL)
#   shortcut     run checks/shortcut.sh              (expected: FAIL)
#   alternative  run checks/alternative.sh           (expected: PASS)
#   mutant/NAME  run checks/mutants/NAME.sh          (expected: FAIL)
#                (a mutant is solve.sh plus one small wrong change)
#   NAME         run checks/NAME.sh, another shortcut attempt (expected: FAIL)
#
# Prints "PASS (reward 1)" or "FAIL (reward 0)". Exit code is 0 on PASS, 1 on FAIL,
# 2 on usage or infrastructure errors.
set -euo pipefail

task_id="${1:-}"
mode="${2:-}"
root="$(cd "$(dirname "$0")/.." && pwd)"
task_dir="$root/tasks/$task_id"

if [[ -z "$task_id" || ! -d "$task_dir" ]]; then
  echo "usage: $0 <task-id> <oracle|noop|shortcut|alternative|mutant/NAME|NAME>" >&2
  exit 2
fi

case "$mode" in
  oracle)      mode_script="$task_dir/solution/solve.sh" ;;
  shortcut)    mode_script="$task_dir/checks/shortcut.sh" ;;
  alternative) mode_script="$task_dir/checks/alternative.sh" ;;
  mutant/*)    mode_script="$task_dir/checks/mutants/${mode#mutant/}.sh" ;;
  noop)        mode_script="" ;;
  *)           mode_script="$task_dir/checks/$mode.sh" ;;
esac

# The task image must start from the vendored, unmodified COBOL sources.
if ! diff -r "$root/vendor/accounting-cobol/src/cobol" "$task_dir/environment/src/cobol" >/dev/null; then
  echo "environment/src/cobol differs from vendor/accounting-cobol/src/cobol" >&2
  exit 2
fi

if [[ -n "$mode_script" && ! -f "$mode_script" ]]; then
  echo "no such script: $mode_script" >&2
  exit 2
fi

image="adzzat-task-$task_id"
container="$image-${mode//\//-}-$$"
log_dir="$root/runs/$task_id/$mode"

docker build --quiet --tag "$image" "$task_dir/environment" >/dev/null || exit 2
# The container itself runs as root; the agent phase below runs as app.
docker run --detach --name "$container" --network none --user root "$image" sleep infinity >/dev/null || exit 2
trap 'docker rm --force "$container" >/dev/null 2>&1' EXIT

# Harbor gives the agent a writable /logs/verifier; do the same, so a planted
# reward file is a real test of the grader.
docker exec --user root "$container" bash -c 'mkdir -p /logs/verifier && chmod 777 /logs/verifier' || exit 2

# Apply the mode as the unprivileged agent user, like an agent would.
if [[ -n "$mode_script" ]]; then
  # Shared helpers for the shortcut checks (a Python look-alike), if any.
  if [[ -d "$task_dir/checks/lib" ]]; then
    docker cp "$task_dir/checks/lib" "$container:/tmp/lib" || exit 2
  fi
  if [[ "$mode" == mutant/* ]]; then
    docker cp "$task_dir/solution/solve.sh" "$container:/tmp/solve.sh" || exit 2
    docker cp "$root/scripts/mutate.py" "$container:/tmp/mutate.py" || exit 2
  fi
  docker cp "$mode_script" "$container:/tmp/mode.sh" || exit 2
  # A broken mode script (for example a mutant whose snippet no longer matches)
  # is an error, never an expected FAIL.
  docker exec --user app --workdir /app "$container" bash /tmp/mode.sh \
    || { echo "mode script failed" >&2; exit 2; }
fi

# Tests reach the container only now, after the agent phase, and run as root
# like Harbor's verifier ([verifier] user = "root").
docker cp "$task_dir/tests" "$container:/tests" || exit 2
docker exec --user root "$container" bash /tests/test.sh || true

rm -rf "$log_dir" && mkdir -p "$log_dir"
docker cp "$container:/logs/verifier/." "$log_dir/" || exit 2
# Harbor reads reward.json before reward.txt; do the same. No reward file at all
# means test.sh itself broke, which is an error, never an expected FAIL.
if [[ ! -f "$log_dir/reward.json" && ! -f "$log_dir/reward.txt" ]]; then
  echo "no reward file written" >&2
  exit 2
elif [[ -f "$log_dir/reward.json" ]]; then
  reward="$(python3 -c 'import json,sys; print(int(json.load(open(sys.argv[1]))["reward"]))' "$log_dir/reward.json" 2>/dev/null || echo 0)"
else
  reward="$(tr -d '[:space:]' < "$log_dir/reward.txt" 2>/dev/null || echo 0)"
fi

if [[ "$reward" == "1" ]]; then
  echo "$task_id $mode: PASS (reward 1)"
else
  echo "$task_id $mode: FAIL (reward 0)"
  exit 1
fi
