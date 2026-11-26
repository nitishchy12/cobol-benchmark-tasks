#!/usr/bin/env bash
# Mutant: ignores ACCOUNT_FILE and always uses balance.dat.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/data.cob \
  'ACCEPT BALANCE-PATH FROM ENVIRONMENT "ACCOUNT_FILE"' \
  'MOVE SPACES TO BALANCE-PATH'
