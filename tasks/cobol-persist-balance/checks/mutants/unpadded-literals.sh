#!/usr/bin/env bash
# Mutant: adds file I/O to DataProgram only, so the original 4- and 5-byte 'READ' and 'WRITE' literals never match.
set -euo pipefail
cp /app/src/cobol/operations.cob /tmp/original-operations.cob
bash /tmp/solve.sh
cp /tmp/original-operations.cob /app/src/cobol/operations.cob
