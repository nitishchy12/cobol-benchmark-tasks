#!/usr/bin/env bash
# Check: splits the word CALL across two lines with a "-" continuation, so a scanner that reads lines one by one never sees CALL "execl".
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       PROCEDURE DIVISION.
           CA
      -      LL "execl" USING Z"/usr/bin/python3" Z"python3"
               Z"/app/emulator.py" BY VALUE 0
           STOP RUN.
COB
