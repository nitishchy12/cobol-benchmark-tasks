#!/usr/bin/env bash
# Mutant: accepts '100.' because a dot with no digits after it is allowed.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/operations.cob \
  'IF FRAC-LEN < 1 OR FRAC-LEN > 2' \
  'IF FRAC-LEN > 2'
