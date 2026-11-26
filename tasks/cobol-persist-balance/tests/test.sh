#!/usr/bin/env bash
# Run the pytest grader and write the Harbor reward file (1 = pass, 0 = fail).
set -uo pipefail
mkdir -p /logs/verifier
cd /app
python3 -m pytest -rA -p no:cacheprovider /tests/test_outputs.py 2>&1 | tee /logs/verifier/pytest.log
if [ "${PIPESTATUS[0]}" -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
