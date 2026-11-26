"""Grader for cobol-persist-balance.

Copies /app/src/cobol to a root-owned directory first, then checks that copy
stays COBOL, builds it (never a binary found in /app) and runs the build as the
unprivileged app user, which may not start other processes. Output and the
account file are compared with a small Decimal model.
"""

import os
import random
import re
import resource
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
LITERAL = re.compile(r"@L(\d+)@")


def take_literals(area, literals, quote=None, current=None):
    """Replace each string literal in area by @Ln@ (its index in literals).
    quote and current carry a literal still open from the previous line.
    Returns (code, quote, current)."""
    out, current, index = [], current or [], 0
    while index < len(area):
        char = area[index]
        if quote:
            if char == quote and area[index + 1:index + 2] == quote:
                current.append(char)  # a doubled quote inside the literal
                index += 1
            elif char == quote:
                out.append(f"@L{len(literals)}@")
                literals.append("".join(current))
                quote, current = None, []
            else:
                current.append(char)
        elif char in "'\"":
            quote, current = char, []
        else:
            out.append(char)
        index += 1
    return "".join(out), quote, current


def scan_fixed_format(text):
    """Read fixed-format COBOL as written. Returns (problems, code, literals):
    the code area of each line with every string literal, continued ones
    included, replaced by @Ln@, so nothing inside a literal can pass for a
    comment, a CALL, a COPY or a PROGRAM-ID."""
    problems, code, literals = [], [], []
    quote, current = None, []
    for number, line in enumerate(text.splitlines(), start=1):
        if "\t" in line:
            problems.append(f"line {number}: tab character")
        if line[72:].strip():
            problems.append(f"line {number}: text past column 72")
        if line[:6].strip() and not line[:6].strip().isdigit():
            problems.append(f"line {number}: text in columns 1-6")
        indicator, area = line[6:7], line[7:72]
        if indicator in ("*", "/"):
            continue
        if indicator in ("D", "d"):
            problems.append(f"line {number}: debugging lines (D in column 7) are not allowed")
            continue
        if indicator not in ("", " ", "-"):
            problems.append(f"line {number}: unexpected {indicator!r} in column 7")
            continue
        if indicator == "-":
            if not quote:
                problems.append(f"line {number}: continuation that does not continue a literal")
                continue
            # A continued literal resumes after its opening quote on this line.
            rest = area.lstrip()
            area = rest[1:] if rest[:1] == quote else rest
        elif quote:
            literals.append("".join(current))
            quote, current = None, []
        line_code, quote, current = take_literals(area, literals, quote, current)
        code.append(line_code)
    if quote:
        problems.append("unterminated literal at end of file")
    return problems, code, literals


def scan_preprocessed(text):
    """The output of cobc -E: REPLACE applied, debugging lines resolved and
    continuations joined. Returns (code, literals) like scan_fixed_format."""
    code, literals = [], []
    for line in text.splitlines():
        if not line.startswith("#"):
            line_code, quote, current = take_literals(line, literals)
            if quote:
                literals.append("".join(current))
            code.append(line_code)
    return code, literals


def preprocess(path):
    """cobc -E on one file, run as app when grading as root."""
    options = {"user": "app", "group": "app"} if os.geteuid() == 0 else {}
    result = subprocess.run(
        ["cobc", "-E", path.name], cwd=path.parent, capture_output=True,
        text=True, timeout=60, **options,
    )
    return result.stdout if result.returncode == 0 else None


def rule_problems(name, code, literals):
    """COPY, REPLACE and debugging mode, plus the PROGRAM-IDs and CALLs found."""
    text = "\n".join(line.split("*>")[0] for line in code)

    def value(token):
        match = LITERAL.fullmatch(token)
        return literals[int(match.group(1))] if match else None

    problems = []
    if ">>" in text or re.search(r"(?m)^\s*\$", text):
        problems.append(f"{name}: compiler directives are not allowed")
    for word in ("COPY", "REPLACE", "DEBUGGING"):
        if re.search(rf"(?<![\w-]){word}(?![\w-])", text, re.I):
            problems.append(f"{name}: {word} is not allowed")
    programs = {
        (value(token) or token).upper()
        for token in re.findall(r"PROGRAM-ID\.\s*([\w-]+|@L\d+@)", text, re.I)
    }
    calls = [(token, value(token)) for token in re.findall(r"(?<![\w-])CALL\s+(\S+)", text, re.I)]
    return problems, programs, calls


def source_problems(source_dir):
    """Ways the sources break "the code stays COBOL, in the three files".
    Each file is checked as written and again after cobc -E, so REPLACE,
    debugging lines or continuations cannot hide a CALL."""
    names = {path.name for path in source_dir.iterdir()}
    problems = [f"unexpected file in src/cobol: {name}" for name in sorted(names - SOURCE_FILES)]
    problems += [f"missing file in src/cobol: {name}" for name in sorted(SOURCE_FILES - names)]
    programs, calls = set(), []
    for name in sorted(names & SOURCE_FILES):
        path = source_dir / name
        found, code, literals = scan_fixed_format(path.read_text(errors="replace"))
        problems += [f"{name}: {problem}" for problem in found]
        raw_problems, raw_programs, raw_calls = rule_problems(name, code, literals)
        problems += raw_problems
        programs |= raw_programs
        calls += raw_calls
        preprocessed = preprocess(path)
        if preprocessed is None:
            problems.append(f"{name}: cobc -E failed")
            continue
        _, _, pre_calls = rule_problems(name, *scan_preprocessed(preprocessed))
        calls += pre_calls
    # Only literal calls to programs defined in these files: no "SYSTEM",
    # "execl", "C$..." or "CBL_..." library routines and no dynamic CALL.
    for token, literal in calls:
        if literal is None or literal.upper() not in programs:
            shown = token if literal is None else f'"{literal}"'
            problems.append(f"CALL {shown} does not name a program in these files")
    return sorted(set(problems), key=problems.index)


# ---------------------------------------------------------------- helpers

def give_to_app(path):
    """Let the candidate program, which runs as app, write to path."""
    if os.geteuid() == 0:
        shutil.chown(path, "app", "app")


def no_new_processes():
    # Runs in the child after the switch to app, so the candidate program cannot
    # fork or exec anything (CALL "SYSTEM" fails however it is written).
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))


def candidate_options():
    """How the candidate program runs: as app when grading as root, never forking."""
    options = {"preexec_fn": no_new_processes}
    if os.geteuid() == 0:
        options |= {"user": "app", "group": "app"}
    return options


def copy_sources():
    """A root-owned copy of the sources, taken once before anything else, so
    nothing can change them between the check, the build and the runs."""
    root = Path(tempfile.mkdtemp(prefix="grader-"))
    root.chmod(0o755)
    shutil.copytree(SOURCE_DIR, root / "src" / "cobol")
    return root


GRADE_ROOT = copy_sources()
SOURCES = GRADE_ROOT / "src" / "cobol"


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
    if source_problems(SOURCES):
        pytest.skip("sources break the COBOL rule, see test_sources_stay_cobol")
    result = subprocess.run(BUILD_CMD, cwd=GRADE_ROOT, capture_output=True, text=True)
    assert result.returncode == 0, f"cobc failed:\n{result.stderr}"
    return GRADE_ROOT / "accountsystem"


def run_program(program, ops, cwd, account_file=None):
    """Run one session and return its stdout. account_file=None unsets the variable."""
    env = dict(os.environ)
    env.pop("ACCOUNT_FILE", None)
    if account_file is not None:
        env["ACCOUNT_FILE"] = str(account_file)
    try:
        result = subprocess.run(
            [str(program)], input=session_input(ops), cwd=cwd, env=env,
            capture_output=True, text=True, timeout=TIMEOUT_SEC, **candidate_options(),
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
    problems = source_problems(SOURCES)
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
