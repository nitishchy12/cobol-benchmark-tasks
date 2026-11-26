#!/usr/bin/env bash
# Build the account program into /app/accountsystem.
set -euo pipefail
cd "$(dirname "$0")"
cobc -x src/cobol/main.cob src/cobol/operations.cob src/cobol/data.cob -o accountsystem
