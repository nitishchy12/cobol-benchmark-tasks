#!/usr/bin/env bash
# Run the pytest grader and write the Harbor reward files (1 = pass, 0 = fail).
#
# Runs as root. Anything already in /logs/verifier is removed first, so a reward
# file planted by the agent cannot survive. pytest runs isolated (-I) from /, so
# nothing the agent put in /app or in a user site-packages directory can stand
# in for it.
set -uo pipefail
mkdir -p /logs/verifier
find /logs/verifier -mindepth 1 -delete
cd /
python3 -I -m pytest -rA -p no:cacheprovider /tests/test_outputs.py 2>&1 | tee /logs/verifier/pytest.log
if [ "${PIPESTATUS[0]}" -eq 0 ]; then reward=1; else reward=0; fi
echo "$reward" > /logs/verifier/reward.txt
echo "{\"reward\": $reward}" > /logs/verifier/reward.json
