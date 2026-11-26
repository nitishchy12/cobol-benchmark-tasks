"""Grader for cobol-persist-balance.

Checks that the sources stay COBOL, builds the program from /app/src/cobol
(never a binary found in /app), drives it through stdin as the unprivileged app
user and compares its output and the account file with a small Decimal model.
"""

import os
import random
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pytest

SOURCE_DIR = Path("/app/src/cobol")
BUILD_CMD = [
    "cobc", "-x",
    "src/cobol/main.cob", "src/cobol/operations.cob", "src/cobol/data.cob",
    "-o", "accountsystem",
]
TIMEOUT_SEC = 10

START_BALANCE = Decimal("1000.00")
MAX_BALANCE = Decimal("999999.99")
MAX_AMOUNT = Decimal("99999.99")
AMOUNT_RE = re.compile(r"^\d{1,5}(\.\d{1,2})?$")
RESULT_RE = re.compile(
    r"^(Current balance|Amount credited\. New balance|Amount debited\. New balance)"
    r": \d{6}\.\d{2}$"
    r"|^Insufficient funds for this debit\.$"
)
MENU_KEYS = {"view": "1", "credit": "2", "debit": "3"}


def display(value):
    return f"{value:09.2f}"


# ---------------------------------------------------------------- model

def session_input(ops):
    lines = []
    for kind, amount in ops:
        lines.append(MENU_KEYS[kind])
        if amount is not None:
            lines.append(amount)
    lines.append("4")
    return "\n".join(lines) + "\n"


def apply_session(balance, ops):
    """Return (expected result lines, new balance, whether the file was written)."""
    expected, wrote = [], False
    for kind, amount in ops:
        if kind == "view":
            expected.append(f"Current balance: {display(balance)}")
        elif kind == "credit":
            balance += Decimal(amount)
            wrote = True
            expected.append(f"Amount credited. New balance: {display(balance)}")
        elif Decimal(amount) <= balance:
            balance -= Decimal(amount)
            wrote = True
            expected.append(f"Amount debited. New balance: {display(balance)}")
        else:
            expected.append("Insufficient funds for this debit.")
    return expected, balance, wrote


# ---------------------------------------------------------------- scenarios

def view():
    return ("view", None)


def credit(amount):
    return ("credit", amount)


def debit(amount):
    return ("debit", amount)


@dataclass
class Scenario:
    name: str
    seeds: dict   # file key -> initial file text, or None for a missing file
    runs: list    # (file key, ops) per program run


def random_amount(rng, limit=MAX_AMOUNT):
    """A valid amount string between 0.01 and limit, in mixed styles (7, 0.5, 12.30)."""
    top = int(min(limit, MAX_AMOUNT) * 100)
    cents = rng.randint(1, min(top, 10 ** rng.randint(3, 7) - 1))
    if cents >= 100 and rng.random() < 0.3:
        cents -= cents % 100
    text = f"{Decimal(cents) / 100:.2f}"
    if text.endswith(".00") and rng.random() < 0.7:
        return text[:-3]
    if text.endswith("0") and rng.random() < 0.5:
        return text[:-1]
    return text


def random_session(rng, balance, n_ops):
    """Random ops that keep the model balance at or below MAX_BALANCE."""
    ops = []
    for _ in range(n_ops):
        kind = rng.choice(["view", "credit", "debit", "debit"])
        if kind == "credit" and MAX_BALANCE - balance < 1:
            kind = "debit"
        if kind == "view":
            ops.append(view())
            continue
        if kind == "credit":
            op = credit(random_amount(rng, MAX_BALANCE - balance))
        elif balance >= Decimal("0.01") and rng.random() < 0.75:
            op = debit(random_amount(rng, balance))
        else:
            op = debit(random_amount(rng))  # usually refused
        ops.append(op)
        _, balance, _ = apply_session(balance, [op])
    return ops


def random_seed_text(rng, newline):
    balance = Decimal(rng.randint(0, 90000000)) / 100
    return display(balance) + ("\n" if newline else "")


def random_runs(rng, seeds, n_runs, max_ops):
    balances = {
        key: START_BALANCE if text is None else Decimal(text.strip())
        for key, text in seeds.items()
    }
    runs = []
    for _ in range(n_runs):
        key = rng.choice(sorted(seeds))
        ops = random_session(rng, balances[key], rng.randint(1, max_ops))
        _, balances[key], _ = apply_session(balances[key], ops)
        runs.append((key, ops))
    return runs


def build_scenarios():
    scenarios = [
        Scenario("missing_file_starts_at_1000", {"a": None}, [
            ("a", [view(), credit("1.25"), view()]),
            ("a", [view()]),
        ]),
        Scenario("refused_debit_keeps_file", {"a": "000050.00"}, [
            ("a", [debit("50.01"), view()]),
            ("a", [debit("60"), credit("0.5"), debit("50.50"), view()]),
        ]),
        Scenario("refused_debit_on_missing_file", {"a": None}, [
            ("a", [debit("1000.01"), view()]),
            ("a", [debit("1000"), view()]),
            ("a", [view(), credit("0.05")]),
        ]),
        Scenario("two_files_independent", {"a": None, "b": "123456.78\n"}, [
            ("a", [credit("7")]),
            ("b", [debit("23456.78"), view()]),
            ("a", [view(), debit("1007")]),
            ("b", [view(), credit("12.30")]),
        ]),
        Scenario("near_maximum_balance", {"a": "900000.00\n"}, [
            ("a", [credit("99999.99"), view()]),
            ("a", [debit("99999"), view()]),
        ]),
    ]

    rng = random.Random(4417)
    for i in range(3):
        for newline in (True, False):
            seeds = {"a": random_seed_text(rng, newline)}
            label = "newline" if newline else "no_newline"
            scenarios.append(Scenario(
                f"seeded_{label}_{i}", seeds, random_runs(rng, seeds, 3, 4)))
    seeds = {"a": random_seed_text(rng, True)}
    scenarios.append(Scenario("many_ops_one_run", seeds, random_runs(rng, seeds, 1, 20)))
    seeds = {"a": None}
    scenarios.append(Scenario("long_run_sequence", seeds, random_runs(rng, seeds, 8, 3)))
    seeds = {"a": random_seed_text(rng, False), "b": random_seed_text(rng, True)}
    scenarios.append(Scenario("two_files_random", seeds, random_runs(rng, seeds, 6, 3)))
    return scenarios


SCENARIOS = build_scenarios()

# Runs used by the default-path test, all against balance.dat in the cwd.
DEFAULT_PATH_RUNS = [
    [view(), credit("12.34")],
    [debit("0.34"), view()],
]


# A fixed session whose whole stdout is compared, so the rule that menus,
# prompts and messages stay as they are is graded too.
TRANSCRIPT_OPS = [view(), credit("250.75"), debit("50"), debit("5000"), view()]


def check_sessions_in_scope():
    """Input validation, overflow and end of input belong to another ticket, so
    every session uses valid amounts, stays under the limit and ends with 4."""
    sessions = [(START_BALANCE, ops) for ops in DEFAULT_PATH_RUNS + [TRANSCRIPT_OPS]]
    for scenario in SCENARIOS:
        balances = {}
        for key, text in scenario.seeds.items():
            if text is not None:
                assert re.fullmatch(r"\d{6}\.\d{2}\n?", text), text
            balances[key] = START_BALANCE if text is None else Decimal(text.strip())
        for key, ops in scenario.runs:
            sessions.append((balances[key], ops))
            _, balances[key], _ = apply_session(balances[key], ops)

    for balance, ops in sessions:
        assert session_input(ops).endswith("4\n")
        for kind, amount in ops:
            if kind != "view":
                assert AMOUNT_RE.match(amount), amount
                assert Decimal("0") < Decimal(amount) <= MAX_AMOUNT, amount
            _, balance, _ = apply_session(balance, [(kind, amount)])
            assert balance <= MAX_BALANCE


# Runs at import, so a broken session list stops grading instead of counting
# as a passed test.
check_sessions_in_scope()


# ---------------------------------------------------------------- source rules

SOURCE_FILES = {"main.cob", "operations.cob", "data.cob"}


def code_lines(text):
    """The fixed-format code area (columns 8-72) of each non-comment line."""
    for line in text.splitlines():
        if len(line) > 6 and line[6] in "*/":
            continue
        yield line[7:72].split("*>")[0]


def source_problems(source_dir):
    """Ways the sources break "the code stays COBOL, in the three files"."""
    names = {path.name for path in source_dir.iterdir()}
    problems = [f"unexpected file in src/cobol: {name}" for name in sorted(names - SOURCE_FILES)]
    problems += [f"missing file in src/cobol: {name}" for name in sorted(SOURCE_FILES - names)]
    code = "\n".join(
        line
        for name in sorted(names & SOURCE_FILES)
        for line in code_lines((source_dir / name).read_text(errors="replace"))
    )
    programs = {name.upper() for name in re.findall(r"PROGRAM-ID\.\s*([\w-]+)", code, re.I)}
    if re.search(r"(?<![\w-])COPY(?![\w-])", code, re.I):
        problems.append("COPY is not allowed")
    # Only literal calls to programs defined in these files: no "SYSTEM",
    # "C$..." or "CBL_..." library routines and no dynamic CALL.
    for target in re.findall(r"(?<![\w-])CALL\s+(\S+)", code, re.I):
        if target[0] not in "'\"" or target.strip("'\"").upper() not in programs:
            problems.append(f"CALL {target} does not name a program in these files")
    return problems


# ---------------------------------------------------------------- helpers

def give_to_app(path):
    """Let the candidate program, which runs as app, write to path."""
    if os.geteuid() == 0:
        shutil.chown(path, "app", "app")


def run_as_app():
    """When grading as root, run the candidate program as the app user."""
    return {"user": "app", "group": "app"} if os.geteuid() == 0 else {}


@pytest.fixture
def workspace():
    """A temporary directory the app user can enter (pytest's own is root-only)."""
    path = Path(tempfile.mkdtemp(prefix="grader-"))
    path.chmod(0o755)
    yield path
    shutil.rmtree(path, ignore_errors=True)


def app_dir(path):
    path.mkdir()
    give_to_app(path)
    return path


@pytest.fixture(scope="module")
def program():
    if source_problems(SOURCE_DIR):
        pytest.skip("sources break the COBOL rule, see test_sources_stay_cobol")
    root = Path(tempfile.mkdtemp(prefix="grader-build-"))
    root.chmod(0o755)
    shutil.copytree(SOURCE_DIR, root / "src" / "cobol")
    result = subprocess.run(BUILD_CMD, cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, f"cobc failed:\n{result.stderr}"
    yield root / "accountsystem"
    shutil.rmtree(root, ignore_errors=True)


def run_program(program, ops, cwd, account_file=None):
    """Run one session and return its stdout. account_file=None unsets the variable."""
    env = dict(os.environ)
    env.pop("ACCOUNT_FILE", None)
    if account_file is not None:
        env["ACCOUNT_FILE"] = str(account_file)
    try:
        result = subprocess.run(
            [str(program)], input=session_input(ops), cwd=cwd, env=env,
            capture_output=True, text=True, timeout=TIMEOUT_SEC, **run_as_app(),
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"program did not finish within {TIMEOUT_SEC}s for ops {ops}")
    assert result.returncode == 0, f"exit code {result.returncode}:\n{result.stderr}"
    return result.stdout


def result_lines(stdout):
    lines = (line.strip() for line in stdout.splitlines())
    return [line for line in lines if RESULT_RE.match(line)]


def transcript(ops, balance):
    """The exact stdout of the unchanged menu program for one session."""
    menu = [
        "-" * 32, "Account Management System", "1. View Balance",
        "2. Credit Account", "3. Debit Account", "4. Exit", "-" * 32,
        "Enter your choice (1-4): ",
    ]
    lines = []
    for op in ops:
        kind = op[0]
        lines += menu
        if kind != "view":
            lines.append(f"Enter {kind} amount: ")
        results, balance, _ = apply_session(balance, [op])
        lines += results
    return lines + menu + ["Exiting the program. Goodbye!"]


def check_file(path, balance, written):
    """A file the program wrote must be exactly the value plus one newline.
    A seeded file it never wrote may still lack the newline (see the ticket)."""
    text = path.read_text()
    if written:
        assert text == display(balance) + "\n", f"{path.name} holds {text!r}"
    else:
        assert text.removesuffix("\n") == display(balance), f"{path.name} holds {text!r}"


# ---------------------------------------------------------------- tests

def test_sources_stay_cobol():
    problems = source_problems(SOURCE_DIR)
    assert not problems, "sources break the COBOL rule: " + "; ".join(problems)


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.name)
def test_balance_persists(program, workspace, scenario):
    cwd = app_dir(workspace / "cwd")
    data = app_dir(workspace / "data")
    paths = {key: data / f"{key}.dat" for key in scenario.seeds}
    balances, exists, written = {}, {}, {}
    for key, text in scenario.seeds.items():
        exists[key] = text is not None
        written[key] = False
        balances[key] = START_BALANCE if text is None else Decimal(text.strip())
        if text is not None:
            paths[key].write_text(text)
            give_to_app(paths[key])

    for number, (key, ops) in enumerate(scenario.runs, start=1):
        expected, balances[key], wrote = apply_session(balances[key], ops)
        actual = result_lines(run_program(program, ops, cwd, account_file=paths[key]))
        assert actual == expected, f"run {number} on file {key}, ops {ops}"
        exists[key] = exists[key] or wrote
        written[key] = written[key] or wrote
        for other, path in paths.items():
            if exists[other]:
                check_file(path, balances[other], written[other])


@pytest.mark.parametrize("env_value", [None, ""], ids=["unset", "empty"])
def test_default_file_in_cwd(program, workspace, env_value):
    cwd = app_dir(workspace / "cwd")
    balance = START_BALANCE
    for ops in DEFAULT_PATH_RUNS:
        expected, balance, _ = apply_session(balance, ops)
        assert result_lines(run_program(program, ops, cwd, account_file=env_value)) == expected
        check_file(cwd / "balance.dat", balance, written=True)


def test_menus_and_messages_unchanged(program, workspace):
    data = app_dir(workspace / "data")
    stdout = run_program(program, TRANSCRIPT_OPS, data, account_file=data / "a.dat")
    assert stdout.splitlines() == transcript(TRANSCRIPT_OPS, START_BALANCE)
