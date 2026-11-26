#!/usr/bin/env bash
# Mutant: checks the whole-number part with TEST-NUMVAL, which also accepts a sign or a leading space.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/operations.cob \
  'IF AMOUNT-TEXT(1:INT-LEN) IS NOT NUMERIC' \
  'IF FUNCTION TEST-NUMVAL(AMOUNT-TEXT(1:INT-LEN)) NOT = 0'
