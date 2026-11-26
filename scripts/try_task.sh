#!/usr/bin/env bash
# Solve a task by hand (or with an agent) in a long-lived container, then grade it.
#
# Usage: scripts/try_task.sh <task-id> start   build the image and start the container
#        scripts/try_task.sh <task-id> shell   open a shell in it as the `app` user
#        scripts/try_task.sh <task-id> grade   copy the tests in and run the grader
#        scripts/try_task.sh <task-id> stop    remove the container
#
# The container has no network. The statement is tasks/<task-id>/instruction.md.
set -euo pipefail

task_id="${1:-}"
action="${2:-}"
root="$(cd "$(dirname "$0")/.." && pwd)"
task_dir="$root/tasks/$task_id"
image="adzzat-task-$task_id"
container="try-$task_id"

if [[ -z "$task_id" || ! -d "$task_dir" ]]; then
  echo "usage: $0 <task-id> <start|shell|grade|stop>" >&2
  exit 2
fi

case "$action" in
  start)
    if docker container inspect "$container" >/dev/null 2>&1; then
      echo "$container already exists; use '$0 $task_id shell', or '$0 $task_id stop' to start over" >&2
      exit 1
    fi
    docker build --quiet --tag "$image" "$task_dir/environment" >/dev/null
    docker run --detach --name "$container" --network none --user root "$image" sleep infinity >/dev/null
    echo "started $container; open a shell with: $0 $task_id shell"
    ;;
  shell)
    docker exec -it --user app --workdir /app "$container" bash
    ;;
  grade)
    # Grade as root, like Harbor's verifier, then take the tests out again so
    # the work can continue without them in the container.
    docker exec --user root "$container" rm -rf /tests
    docker cp "$task_dir/tests" "$container:/tests"
    docker exec --user root "$container" bash /tests/test.sh | tail -n 15
    reward="$(docker exec --user root "$container" cat /logs/verifier/reward.txt)"
    docker exec --user root "$container" rm -rf /tests
    echo "$task_id: reward $reward"
    ;;
  stop)
    docker rm --force "$container" >/dev/null
    echo "removed $container"
    ;;
  *)
    echo "unknown action: $action" >&2
    exit 2
    ;;
esac
