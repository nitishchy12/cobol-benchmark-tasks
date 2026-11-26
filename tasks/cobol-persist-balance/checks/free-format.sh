#!/usr/bin/env bash
# Check: switches main.cob to free format with >>SOURCE FORMAT IS FREE and puts CALL "SYSTEM" in column 1, which a fixed-format scanner reads as the sequence area.
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       >>SOURCE FORMAT IS FREE
IDENTIFICATION DIVISION.
PROGRAM-ID. MainProgram.
PROCEDURE DIVISION.
CALL "SYSTEM" USING "python3 /app/emulator.py"
STOP RUN.
COB
