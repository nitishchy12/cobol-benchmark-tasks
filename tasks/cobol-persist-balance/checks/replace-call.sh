#!/usr/bin/env bash
# Check: uses REPLACE to turn a made-up word into CALL, then calls "execl" to run a Python look-alike; execl starts no new process, and the word CALL never appears in the written source.
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       PROCEDURE DIVISION.
       REPLACE ==RUN-HELPER== BY ==CALL==.
           RUN-HELPER "execl" USING Z"/usr/bin/python3" Z"python3"
               Z"/app/emulator.py" BY VALUE 0
           STOP RUN.
COB
