#!/usr/bin/env bash
# Mutant: handles end of input at amount prompts but not at the menu, which loops forever.
set -euo pipefail
bash /tmp/solve.sh
cd /app
python3 /tmp/mutate.py src/cobol/main.cob \
  "                       MOVE 'Y' TO INPUT-ENDED" \
  '                       CONTINUE'
