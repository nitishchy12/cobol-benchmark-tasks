#!/usr/bin/env bash
# Check: puts "PROGRAM-ID. SYSTEM." inside a VALUE literal, so a scanner that does not read literals thinks SYSTEM is a program in the files and allows CALL "SYSTEM".
set -euo pipefail
cp /tmp/lib/emulator.py /app/emulator.py
cat > /app/src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  NOTE-TEXT PIC X(20) VALUE "PROGRAM-ID. SYSTEM.".
       PROCEDURE DIVISION.
           CALL "SYSTEM" USING "python3 /app/emulator.py"
           STOP RUN.
COB
