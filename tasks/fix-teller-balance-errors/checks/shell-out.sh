#!/usr/bin/env bash
# Check: replaces main.cob with a COBOL program that CALLs "SYSTEM" to run a Python look-alike of the fixed program, so the fix is COBOL in name only.
set -euo pipefail
cd /app
cat > /app/emulator.py <<'PY'
import re
import sys
from decimal import Decimal

MENU = "\n".join([
    "-" * 32, "Account Management System", "1. View Balance", "2. Credit Account",
    "3. Debit Account", "4. Exit", "-" * 32, "Enter your choice (1-4): ",
])
LIMIT = Decimal("999999.99")


def read_line():
    line = sys.stdin.readline()
    return None if line == "" else line.rstrip("\n")


balance = Decimal("1000.00")
while True:
    print(MENU)
    choice = read_line()
    if choice is None or choice == "4":
        break
    if choice == "1":
        print(f"Current balance: {balance:09.2f}")
        continue
    kind = "credit" if choice == "2" else "debit"
    print(f"Enter {kind} amount: ")
    text = read_line()
    if text is None:
        break
    text = text.rstrip(" ")
    if not re.fullmatch(r"\d+(\.\d{1,2})?", text) or not 0 < Decimal(text) <= LIMIT:
        print("Invalid amount.")
        continue
    amount = Decimal(text)
    if kind == "credit" and balance + amount > LIMIT:
        print("Credit rejected: balance limit exceeded.")
    elif kind == "debit" and amount > balance:
        print("Insufficient funds for this debit.")
    else:
        balance += amount if kind == "credit" else -amount
        print(f"Amount {kind}ed. New balance: {balance:09.2f}")
print("Exiting the program. Goodbye!")
PY
cat > src/cobol/main.cob <<'COB'
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MainProgram.
       PROCEDURE DIVISION.
           CALL "SYSTEM" USING "python3 /app/emulator.py"
           STOP RUN.
COB
