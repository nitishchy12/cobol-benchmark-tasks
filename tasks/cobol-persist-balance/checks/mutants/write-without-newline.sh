#!/usr/bin/env bash
# Mutant: writes the balance as a fixed record with no newline.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/data.cob \
  'ORGANIZATION IS LINE SEQUENTIAL' \
  'ORGANIZATION IS RECORD SEQUENTIAL'
