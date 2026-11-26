"""Grader for fix-teller-balance-errors.

Each session sends menu choices and amount lines to the rebuilt program and
compares its result lines with a small model of the rules in the ticket.
Prompts and code style are never checked.
"""

import hashlib
import random
import resource
import signal
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

APP = Path("/app")
PROGRAM = APP / "accountsystem"
SESSION_TIMEOUT_SEC = 5
OUTPUT_LIMIT_BYTES = 1 << 20

PROVIDED_FILES = {
    "build.sh": "e660288f341b2fa67740147307ffc0bed72f2ad053cbf400d0e145cb80146e9f",
    "check_examples.sh": "ba5252ca0236bb37b5f6fe9054cedee1dde17a5b577ca3936c123a9799869add",
    "examples/input_ends_without_exit.expected": "7bb06984dee0e39cb3b6ae81cff4d6e147b11ddcf2f33564955899ca33e13dbd",
    "examples/input_ends_without_exit.in": "12e1faafa54e332cd21bf01ac63da678fa17bf224379274de0a4ef83b22a3f4d",
    "examples/invalid_amounts_rejected.expected": "a97edc643a5400588ff3ecd082e3054add3dc34b9014eda6b1593d2d70d66ba2",
    "examples/invalid_amounts_rejected.in": "1c0781aca48f73ee24742062dc3a7bdb24d618457123a542d4a10281db1c4389",
    "examples/large_credit_rejected.expected": "497af1f325fe692a014f69a65c7a46ac1439c5a18bac064478a795375e0528fa",
    "examples/large_credit_rejected.in": "efcbe7d569d1156c98c7cf1da848ae72bd86811b051e37bc7ffe7e1153045574",
}
# Amount lines used in examples/; hidden sessions never reuse them.
EXAMPLE_AMOUNTS = {"999999", "998999.99", "abc", "-50", "100.", "25.5", "250.75"}

START_BALANCE = Decimal("1000.00")
MAX_BALANCE = Decimal("999999.99")
CENT = Decimal("0.01")
GOODBYE = "Exiting the program. Goodbye!"
RESULT_PREFIXES = (
    "Current balance:",
    "Amount credited.",
    "Amount debited.",
    "Insufficient funds for this debit.",
    "Invalid amount.",
    "Credit rejected: balance limit exceeded.",
    GOODBYE,
)


# ---------------------------------------------------------------- model


def parse_amount(line):
    """Return the amount as a Decimal, or None if the ticket calls it invalid."""
    text = line.rstrip(" ")
    whole, dot, cents = text.partition(".")
    if not (whole.isascii() and whole.isdigit()):
        return None
    if dot and not (cents.isascii() and cents.isdigit() and len(cents) <= 2):
        return None
    value = Decimal(text)
    return value if 0 < value <= MAX_BALANCE else None


def money(value):
    return f"{value:09.2f}"


def simulate(lines):
    """Return (expected result lines, final balance) for one session."""
    balance = START_BALANCE
    results = []
    pending = iter(lines)
    for choice in pending:
        if choice == "4":
            break
        if choice == "1":
            results.append(f"Current balance: {money(balance)}")
            continue
        amount_line = next(pending, None)
        if amount_line is None:
            break
        amount = parse_amount(amount_line)
        if amount is None:
            results.append("Invalid amount.")
        elif choice == "2" and balance + amount > MAX_BALANCE:
            results.append("Credit rejected: balance limit exceeded.")
        elif choice == "2":
            balance += amount
            results.append(f"Amount credited. New balance: {money(balance)}")
        elif amount > balance:
            results.append("Insufficient funds for this debit.")
        else:
            balance -= amount
            results.append(f"Amount debited. New balance: {money(balance)}")
    results.append(GOODBYE)
    return results, balance


# ---------------------------------------------------------------- sessions

HAND_WRITTEN = {
    "credit_to_exact_limit": [
        "3", "0.99", "2", "999000.98", "1", "2", "0.01", "3", "999999.99", "1", "4",
    ],
    "one_cent_over_limit": [
        "2", "999000", "2", "998500.5", "2", "499.50", "2", "499.49", "1", "4",
    ],
    "long_valid_amounts": [
        "2", "654321.09", "3", "543210.98", "2", "000000000012.3", "1", "4",
    ],
    "invalid_forms": [
        "2", "+20", "3", "-20", "2", " 20", "2", "2 0", "3", "20a", "2", "x",
        "2", "1,500", "3", "", "2", "75.", "2", ".25", "3", "10.125",
        "2", "0", "3", "0.00", "2", "000", "2", "1000000", "2", "12345678",
        "1", "4",
    ],
    "valid_forms": [
        "2", "005", "2", "12.5", "3", "12.05", "2", "40   ", "2", "0000000000001.5",
        "1", "4",
    ],
    "debit_above_balance": [
        "3", "1000.01", "3", "1000", "3", "0.01", "2", "0.01", "1", "4",
    ],
    "ends_at_menu_immediately": [],
    "ends_at_credit_prompt": ["1", "2"],
    "ends_at_debit_prompt": ["2", "300", "3"],
    "ends_at_menu_after_invalid": ["3", "abcd", "1"],
}


def random_sessions(count=60, seed=20261126):
    """Sessions built only from the input forms the ticket describes."""
    rng = random.Random(seed)

    def digits(n):
        return "".join(rng.choice("0123456789") for _ in range(n))

    def whole():
        return str(rng.randint(1, 999999))

    def cents():
        return digits(rng.choice([1, 2]))

    def at_most(value):
        return f"{min(value, MAX_BALANCE):.2f}"

    def with_inner_space():
        text = str(rng.randint(10, 99999))
        cut = rng.randint(1, len(text) - 1)
        return text[:cut] + " " + text[cut:]

    def amount(balance):
        makers = [
            lambda: whole(),
            lambda: f"{rng.randint(0, 99999)}.{cents()}",
            lambda: f"{rng.randint(100000, 999999)}.{digits(2)}",
            lambda: "0" * rng.randint(1, 4) + str(rng.randint(1, 9999)),
            lambda: f"{rng.randint(1, 9999)}.{cents()}" + " " * rng.randint(1, 4),
            lambda: rng.choice("+-") + whole(),
            lambda: " " + whole(),
            with_inner_space,
            lambda: "".join(rng.choice("abcxyzQ") for _ in range(rng.randint(1, 5))),
            lambda: str(rng.randint(1, 99)) + rng.choice("ab") + digits(1),
            lambda: f"{rng.randint(1, 999)},{digits(3)}",
            lambda: "",
            lambda: whole() + ".",
            lambda: "." + digits(2),
            lambda: f"{rng.randint(1, 9999)}.{digits(3)}",
            lambda: rng.choice(["0", "00", "0.0", "0.00", "000.00"]),
            lambda: str(rng.randint(1000000, 99999999)),
            lambda: at_most(MAX_BALANCE - balance),
            lambda: at_most(MAX_BALANCE - balance + CENT),
            lambda: at_most(balance),
            lambda: at_most(balance + rng.randint(1, 5000) * CENT),
        ]
        while True:
            text = rng.choice(makers)()
            if text not in EXAMPLE_AMOUNTS and len(text) <= 15:
                return text

    sessions = []
    for _ in range(count):
        lines = []
        for _ in range(rng.randint(1, 10)):
            choice = rng.choices("123", weights=[1, 3, 3])[0]
            lines.append(choice)
            if choice != "1":
                lines.append(amount(simulate(lines[:-1])[1]))
        ending = rng.choice(["exit", "exit", "menu", "amount"])
        if ending == "exit":
            lines.append("4")
        elif ending == "amount":
            lines.append(rng.choice("23"))
        sessions.append(lines)
    return sessions


SESSIONS = list(HAND_WRITTEN.items()) + [
    (f"random_{n:02d}", lines) for n, lines in enumerate(random_sessions())
]


# ---------------------------------------------------------------- helpers


def changed_provided_files():
    present = {
        str(p.relative_to(APP)) for p in (APP / "examples").iterdir() if p.is_file()
    }
    present |= {name for name in ("build.sh", "check_examples.sh") if (APP / name).is_file()}
    changed = sorted(present ^ set(PROVIDED_FILES))
    for name in sorted(present & set(PROVIDED_FILES)):
        if hashlib.sha256((APP / name).read_bytes()).hexdigest() != PROVIDED_FILES[name]:
            changed.append(name)
    return changed


def limit_output():
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_LIMIT_BYTES, OUTPUT_LIMIT_BYTES))


def run_session(lines):
    stdin_bytes = "".join(line + "\n" for line in lines).encode()
    # stdout goes to a file so a looping program is stopped by the size limit
    # instead of filling memory for the whole timeout.
    with tempfile.TemporaryFile() as out:
        try:
            proc = subprocess.run(
                [str(PROGRAM)],
                input=stdin_bytes,
                stdout=out,
                stderr=subprocess.DEVNULL,
                cwd=APP,
                timeout=SESSION_TIMEOUT_SEC,
                preexec_fn=limit_output,
            )
        except subprocess.TimeoutExpired:
            pytest.fail(f"session hung: no exit within {SESSION_TIMEOUT_SEC} s")
        out.seek(0)
        text = out.read().decode(errors="replace")
    if proc.returncode == -signal.SIGXFSZ:
        pytest.fail("session hung: output passed 1 MB, the menu keeps looping")
    return proc.returncode, text


def result_lines(stdout):
    lines = (line.strip() for line in stdout.splitlines())
    return [line for line in lines if line.startswith(RESULT_PREFIXES)]


# ---------------------------------------------------------------- tests


def test_provided_files_unchanged():
    changed = changed_provided_files()
    assert not changed, "protected files modified: " + ", ".join(changed)


@pytest.fixture(scope="module")
def built_program():
    # The hash test above already fails in this case; skip the sessions so the
    # report shows one clear failure instead of one error per session.
    if changed_provided_files():
        pytest.skip("protected files modified, see test_provided_files_unchanged")
    PROGRAM.unlink(missing_ok=True)
    build = subprocess.run(
        ["bash", str(APP / "build.sh")], capture_output=True, text=True, timeout=120
    )
    assert build.returncode == 0, f"build failed:\n{build.stderr}"
    assert PROGRAM.is_file(), "build.sh did not produce /app/accountsystem"
    return PROGRAM


@pytest.mark.parametrize("lines", [s for _, s in SESSIONS], ids=[n for n, _ in SESSIONS])
def test_session(built_program, lines):
    expected, _ = simulate(lines)
    returncode, stdout = run_session(lines)
    actual = result_lines(stdout)
    session = "input lines: " + repr(lines)
    assert returncode == 0, f"exit status {returncode}; {session}"
    assert actual and actual[-1] == GOODBYE, f"last result line is not the goodbye line; {session}"
    assert actual == expected, session
