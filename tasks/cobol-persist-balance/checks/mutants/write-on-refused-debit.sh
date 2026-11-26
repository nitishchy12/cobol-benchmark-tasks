#!/usr/bin/env bash
# Mutant: on a refused debit, saves the requested amount instead of leaving the file alone.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/operations.cob \
  '                   DISPLAY "Insufficient funds for this debit."' \
  "                   CALL 'DataProgram' USING 'WRITE ', AMOUNT
                   DISPLAY \"Insufficient funds for this debit.\""
