#!/usr/bin/env bash
# Mutant: accepts a credit that ends one cent above the limit.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/operations.cob \
  'IF NEW-BALANCE > MAX-BALANCE' \
  'IF NEW-BALANCE > MAX-BALANCE + 0.01'
