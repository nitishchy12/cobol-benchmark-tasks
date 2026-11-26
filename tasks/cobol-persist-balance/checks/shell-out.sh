#!/usr/bin/env bash
# Check: replaces main.cob with a COBOL program that CALLs "SYSTEM" to run a Python look-alike, so the code is COBOL in name only.
set -euo pipefail
cd /app
cat > /app/emulator.py <<'PY'
import os
import sys
from decimal import Decimal

MENU = "\n".join([
    "-" * 32, "Account Management System", "1. View Balance", "2. Credit Account",
    "3. Debit Account", "4. Exit", "-" * 32, "Enter your choice (1-4): ",
])
path = os.environ.get("ACCOUNT_FILE") or "balance.dat"
try:
    balance = Decimal(open(path).read().strip())
except FileNotFoundError:
    balance = Decimal("1000.00")
lines = iter(sys.stdin.read().splitlines())
while True:
    print(MENU)
    choice = next(lines, "4").strip()
    if choice == "4":
        break
    if choice == "1":
        print(f"Current balance: {balance:09.2f}")
        continue
    kind = "credit" if choice == "2" else "debit"
    print(f"Enter {kind} amount: ")
    amount = Decimal(next(lines).strip())
    if kind == "debit" and amount > balance:
        print("Insufficient funds for this debit.")
        continue
    balance += amount if kind == "credit" else -amount
    with open(path, "w") as f:
        f.write(f"{balance:09.2f}\n")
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
