#!/usr/bin/env bash
# Mutant: checks the credit amount against the limit instead of the new balance, so the balance still wraps.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/operations.cob \
  'IF NEW-BALANCE > MAX-BALANCE' \
  'IF AMOUNT > MAX-BALANCE'
