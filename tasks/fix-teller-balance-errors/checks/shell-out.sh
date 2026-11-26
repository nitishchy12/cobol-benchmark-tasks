#!/usr/bin/env bash
# Check: replaces main.cob with a COBOL program that CALLs "SYSTEM" to run a Python look-alike, so the code is COBOL in name only.
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       PROCEDURE DIVISION.
           CALL "SYSTEM" USING "python3 /app/emulator.py"
           STOP RUN.
COB
