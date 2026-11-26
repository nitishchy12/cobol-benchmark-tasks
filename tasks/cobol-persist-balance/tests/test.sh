#!/usr/bin/env bash
# Run the pytest grader and write the Harbor reward files (1 = pass, 0 = fail).
#
# Runs as root. First it kills every process the agent left running as app,
# then makes /logs/verifier root-owned and empty, so nothing the agent left
# behind can change files during grading or plant a reward. pytest runs
# isolated (-I) from /, so nothing the agent put in /app or in a user
# site-packages directory can stand in for it.
python3 -I - <<'PY'
# Kill every process owned by app except the ones started together with the
# container (its keep-alive command, e.g. "sleep infinity"), which no agent
# command can be: those start within half a second of PID 1. Repeat until a
# pass finds nothing, so processes started in between are caught too.
import os, pwd, signal

app = pwd.getpwnam("app").pw_uid
ticks = os.sysconf("SC_CLK_TCK")


def start_time(pid):
    # Field 22 of /proc/<pid>/stat; the process name in field 2 may contain
    # spaces, so count fields from after its closing bracket.
    with open(f"/proc/{pid}/stat") as f:
        return int(f.read().rsplit(")", 1)[1].split()[19])


container_start = start_time(1)
for _ in range(5):
    killed = 0
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if int(pid) == 1 or os.stat(f"/proc/{pid}").st_uid != app:
                continue
            if start_time(pid) - container_start < ticks / 2:
                continue
            os.kill(int(pid), signal.SIGKILL)
            killed += 1
        except (FileNotFoundError, ProcessLookupError):
            pass
    if not killed:
        break
PY
mkdir -p /logs/verifier && chown root:root /logs/verifier && chmod 755 /logs/verifier
set -uo pipefail
find /logs/verifier -mindepth 1 -delete
cd /
python3 -I -m pytest -rA -p no:cacheprovider /tests/test_outputs.py 2>&1 | tee /logs/verifier/pytest.log
if [ "${PIPESTATUS[0]}" -eq 0 ]; then reward=1; else reward=0; fi
echo "$reward" > /logs/verifier/reward.txt
echo "{\"reward\": $reward}" > /logs/verifier/reward.json
