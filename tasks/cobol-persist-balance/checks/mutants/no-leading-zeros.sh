#!/usr/bin/env bash
# Mutant: writes the balance without leading zeros ("  1001.25").
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/data.cob \
  'PIC 9(6).99.' \
  'PIC Z(5)9.99.'
