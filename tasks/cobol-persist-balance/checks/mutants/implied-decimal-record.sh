#!/usr/bin/env bash
# Mutant: declares the record with an implied decimal point (PIC 9(6)V99), so it writes 00100125 and misreads a stored 001001.25.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/data.cob \
  'PIC 9(6).99.' \
  'PIC 9(6)V99.'
