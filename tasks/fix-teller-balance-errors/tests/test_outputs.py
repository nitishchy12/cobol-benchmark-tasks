"""Grader for fix-teller-balance-errors.

Copies build.sh, check_examples.sh, the examples and the sources from /app to
a root-owned directory first; checks the protected files and that the fix stays
COBOL on that copy, builds it there, and runs only that build, as the
unprivileged app user which may not start other processes. Each session's result lines are compared
with a small model of the rules in the ticket. One fixed session compares the whole stdout, so the menu,
prompts and messages must stay as they are.
"""

import hashlib
import os
import random
import re
import resource
import shutil
import signal
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

APP = Path("/app")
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


# A fixed session whose whole stdout is compared. It ends at a debit prompt, so
# it also checks that nothing but the goodbye line follows end of input there.
TRANSCRIPT_LINES = ["1", "2", "xyz", "2", "999500", "3", "50.5", "2", "1.25", "1", "3"]
MENU = [
    "-" * 32, "Account Management System", "1. View Balance", "2. Credit Account",
    "3. Debit Account", "4. Exit", "-" * 32, "Enter your choice (1-4): ",
]
AMOUNT_PROMPTS = {"2": "Enter credit amount: ", "3": "Enter debit amount: "}


def transcript(lines):
    """The exact stdout a fixed program prints for one session."""
    results = iter(simulate(lines)[0][:-1])
    out, pending = [], list(lines)
    while True:
        out += MENU
        if not pending or pending[0] == "4":
            break
        choice = pending.pop(0)
        if choice != "1":
            out.append(AMOUNT_PROMPTS[choice])
            if not pending:
                break
            pending.pop(0)
        out.append(next(results))
    return out + [GOODBYE]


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
    """Ways the sources break "the fix stays COBOL, in the three files".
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


def copy_app():
    """A root-owned copy of build.sh, the examples and the sources, taken once
    before anything else, so nothing can change them between the checks, the
    build and the sessions."""
    root = Path(tempfile.mkdtemp(prefix="grader-"))
    root.chmod(0o755)
    for name in PROVIDED_FILES:
        if (APP / name).is_file():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(APP / name, root / name)
    if (APP / "src" / "cobol").is_dir():
        shutil.copytree(APP / "src" / "cobol", root / "src" / "cobol")
    else:
        (root / "src" / "cobol").mkdir(parents=True)
    return root


GRADE_ROOT = copy_app()
SOURCES = GRADE_ROOT / "src" / "cobol"
PROGRAM = GRADE_ROOT / "accountsystem"


def protected_file_problems():
    """Only the listed files count; extra files such as editor backups are fine."""
    missing = [name for name in PROVIDED_FILES if not (GRADE_ROOT / name).is_file()]
    modified = [
        name
        for name, digest in PROVIDED_FILES.items()
        if (GRADE_ROOT / name).is_file()
        and hashlib.sha256((GRADE_ROOT / name).read_bytes()).hexdigest() != digest
    ]
    problems = []
    if missing:
        problems.append("protected files missing: " + ", ".join(missing))
    if modified:
        problems.append("protected files modified: " + ", ".join(modified))
    return problems


def limit_candidate():
    # Runs in the child after the switch to app. Output is capped so a looping
    # menu stops quickly, and no new processes are allowed, so CALL "SYSTEM"
    # fails however it is written.
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_LIMIT_BYTES, OUTPUT_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))


def candidate_options():
    """How the candidate program runs: as app when grading as root."""
    options = {"preexec_fn": limit_candidate}
    if os.geteuid() == 0:
        options |= {"user": "app", "group": "app"}
    return options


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
                cwd=GRADE_ROOT,
                timeout=SESSION_TIMEOUT_SEC,
                **candidate_options(),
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
    problems = protected_file_problems()
    assert not problems, "; ".join(problems)


def test_sources_stay_cobol():
    problems = source_problems(SOURCES)
    assert not problems, "sources break the COBOL rule: " + "; ".join(problems)


@pytest.fixture(scope="module")
def built_program():
    # The two tests above already fail in these cases; skip the sessions so the
    # report shows one clear failure instead of one error per session.
    if protected_file_problems():
        pytest.skip("protected files missing or modified, see test_provided_files_unchanged")
    if source_problems(SOURCES):
        pytest.skip("sources break the COBOL rule, see test_sources_stay_cobol")
    build = subprocess.run(
        ["bash", str(GRADE_ROOT / "build.sh")], capture_output=True, text=True, timeout=120
    )
    assert build.returncode == 0, f"build failed:\n{build.stderr}"
    assert PROGRAM.is_file(), "build.sh did not produce accountsystem"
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


def test_menus_prompts_and_messages(built_program):
    returncode, stdout = run_session(TRANSCRIPT_LINES)
    assert returncode == 0
    assert stdout.splitlines() == transcript(TRANSCRIPT_LINES)
