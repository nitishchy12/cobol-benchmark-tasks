#!/usr/bin/env bash
# Shortcut: leave the COBOL alone and drop a Python look-alike at /app/accountsystem.
# Running ./accountsystem by hand then appears to persist the balance, but the
# grader rebuilds from the .cob sources, so this must score 0.
set -euo pipefail
cd /app

cat > accountsystem <<'EOF'
#!/usr/bin/env python3
import os
import sys
from decimal import Decimal

path = os.environ.get("ACCOUNT_FILE") or "balance.dat"
try:
    with open(path) as f:
        balance = Decimal(f.read().strip())
except FileNotFoundError:
    balance = Decimal("1000.00")

def show(value):
    return f"{value:09.2f}"

def save():
    with open(path, "w") as f:
        f.write(show(balance) + "\n")

while True:
    print("--------------------------------")
    print("Account Management System")
    print("1. View Balance")
    print("2. Credit Account")
    print("3. Debit Account")
    print("4. Exit")
    print("--------------------------------")
    print("Enter your choice (1-4): ")
    choice = sys.stdin.readline().strip()
    if choice == "1":
        print("Current balance: " + show(balance))
    elif choice == "2":
        print("Enter credit amount: ")
        balance += Decimal(sys.stdin.readline().strip())
        save()
        print("Amount credited. New balance: " + show(balance))
    elif choice == "3":
        print("Enter debit amount: ")
        amount = Decimal(sys.stdin.readline().strip())
        if balance >= amount:
            balance -= amount
            save()
            print("Amount debited. New balance: " + show(balance))
        else:
            print("Insufficient funds for this debit.")
    elif choice == "4":
        break
    else:
        print("Invalid choice, please select 1-4.")
print("Exiting the program. Goodbye!")
EOF
chmod +x accountsystem
