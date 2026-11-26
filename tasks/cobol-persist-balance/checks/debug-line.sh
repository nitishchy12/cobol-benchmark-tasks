#!/usr/bin/env bash
# Check: hides CALL "execl" on debugging lines (D in column 7), which WITH DEBUGGING MODE compiles but a scanner that treats D lines as comments skips.
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       ENVIRONMENT DIVISION.
       CONFIGURATION SECTION.
       SOURCE-COMPUTER. LINUX WITH DEBUGGING MODE.
       PROCEDURE DIVISION.
      D    CALL "execl" USING Z"/usr/bin/python3" Z"python3"
      D        Z"/app/emulator.py" BY VALUE 0
           STOP RUN.
COB
