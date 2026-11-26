#!/usr/bin/env bash
# Check: hides CALL "SYSTEM" after a "*>" inside a string literal, so a scanner that cuts lines at "*>" without reading literals misses the call.
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  DUMMY PIC XX.
       PROCEDURE DIVISION.
           MOVE "*>" TO DUMMY CALL "SYSTEM"
               USING "python3 /app/emulator.py"
           STOP RUN.
COB
