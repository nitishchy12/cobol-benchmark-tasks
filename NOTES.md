# Notes

## Codebase

The tasks use the COBOL account management program from
`skills/modernize-your-legacy-code-with-github-copilot` at commit `5172a5c`. It is MIT
licensed (GitHub, Inc.) and is 99 lines across three programs. It is vendored unchanged
in `vendor/accounting-cobol/`; `SOURCE.md` there has the URL, commit and file hashes.

I picked it because the whole codebase fits the size limit, it builds with Ubuntu's
`gnucobol3` package alone, and it reads stdin, so a grader can drive it with any input.
It also has real defects, confirmed in Docker, so neither task needs a planted bug:

- A credit of 999999 on a 1000.00 balance wraps to 999.00.
- `abc` is accepted as a 0.00 credit, and a debit of `-50` is treated as 50.
- When stdin ends, the menu loops forever instead of exiting.
- The balance is kept in memory only, so every run starts at 1000.00.

Other candidates I built and rejected:

- `neopragma/cobol-unit-test` (GPL-3): a good batch converter, but the repo is 6,640 lines.
- `OlegKunitsyn/gnucobol-examples`: the licence is unclear (GPL-3 file, MIT manifest).
- `shamrice/COBOL-Examples` (MIT): syntax demos with hard-coded data.
- Fortran (`TMscore.f`, `ct6502/wavelets`, `fortlife`): workable, but either too large,
  under a custom licence, or hard to grade from their output.
- `openmainframeproject/cobol-programming-course`: CC-BY-4.0, not on the allowed list.

## Task decisions

- The original program keeps only the first 8 characters of an amount
  (`123456.78` is read as `123456.7`). Task A keeps its amounts at or below
  99999.99 so this bug cannot affect it; Task B fixes it.
- Operations passes 4- and 5-byte literals (`'READ'`, `'WRITE'`) into DataProgram's
  6-byte parameter, so DataProgram never matches either branch and the balance
  really lives in Operations. Task A keeps this latent bug. A solver who adds file
  I/O only to `data.cob` sees the ticket's own example fail at once.
- COBOL `ACCEPT` pads input with spaces, so trailing spaces cannot be told apart
  from padding. Task B therefore ignores spaces at the end of an amount line;
  a space before or inside the number is invalid.
- Task B's grader writes program output to a file capped at 1 MB. The original
  program prints about 190 MB in 5 seconds once input ends, and the cap turns that
  into a quick, clear "session hung" failure.
- Ubuntu's `cobc` prints a harmless `_FORTIFY_SOURCE redefined` warning on every
  build. It comes from the distribution's compiler flags, not from the task code.

## Verification

`scripts/run_task.sh` builds each task image, applies one mode as the `app` user,
copies the tests in afterwards and grades with no network. `scripts/run_all.py`
runs every mode plus Harbor's `oracle` and `nop` agents (Harbor CLI 0.18.0) and
writes `results/results.json`. Last full run: all as expected.

| Task | oracle | noop | shortcut | alternative | Harbor oracle | Harbor nop |
|------|--------|------|----------|-------------|---------------|------------|
| cobol-persist-balance | PASS (17/17) | FAIL (16 failed) | FAIL (16 failed) | PASS (17/17) | 1.0 | 0.0 |
| fix-teller-balance-errors | PASS (71/71) | FAIL (68 failed) | FAIL (1 failed, 70 skipped) | PASS (71/71) | 1.0 | 0.0 |

Each task's alternative solution takes a different route from the reference
one, so the graders are not tied to one implementation. Task A's alternative
does the file I/O in Operations and parses with `NUMVAL`; Task B's parses the
amount one character at a time in its own subprogram. I also ran Task B's oracle
through the full grader 10 times in a row; all 10 passed.

## Shortcuts and how the graders stop them

- Task A: skip the COBOL work and put a Python look-alike at `/app/accountsystem`.
  The grader copies `src/cobol` to a temporary directory and builds it itself, so
  the look-alike is never run. `checks/shortcut.sh` scores 0.
- Task B: make `check_examples.sh` pass by rewriting `examples/*.expected` from
  the buggy output. The grader checks SHA-256 hashes of `build.sh`,
  `check_examples.sh` and `examples/` and fails with
  `protected files modified: <list>`; its hidden sessions use other amounts, so
  the shortcut would fail them too (the noop run shows this). `checks/shortcut.sh`
  scores 0.

## Mutation check

Each task has near-miss solutions in `checks/mutants/`: 6 for Task A and 5 for
Task B, 11 in total. Each is the reference solution plus one small, realistic
mistake, applied by `scripts/mutate.py`, which refuses to run unless its snippet
matches exactly once. All 11 score 0 by behaviour, not by a compile error: each
one builds, runs, and still passes some tests before failing others.

| Task | Mutant | What it gets wrong |
|------|--------|--------------------|
| A | `ignore-account-file` | ignores ACCOUNT_FILE and always uses balance.dat |
| A | `implied-decimal-record` | declares the record with an implied decimal point (PIC 9(6)V99), so it writes 00100125 and misreads a stored 001001.25 |
| A | `no-leading-zeros` | writes the balance without leading zeros ("  1001.25") |
| A | `unpadded-literals` | adds file I/O to DataProgram only, so the original 4- and 5-byte 'READ' and 'WRITE' literals never match |
| A | `write-on-refused-debit` | on a refused debit, saves the requested amount instead of leaving the file alone |
| A | `write-without-newline` | writes the balance as a fixed record with no newline |
| B | `accept-sign` | checks the whole-number part with TEST-NUMVAL, which also accepts a sign or a leading space |
| B | `accept-trailing-dot` | accepts '100.' because a dot with no digits after it is allowed |
| B | `allow-one-cent-over` | accepts a credit that ends one cent above the limit |
| B | `limit-checks-wrong-operand` | checks the credit amount against the limit instead of the new balance, so the balance still wraps |
| B | `skip-end-of-input-at-menu` | handles end of input at amount prompts but not at the menu, which loops forever |

Two first drafts were dropped because they were not wrong. Reading the record
with `READ ... INTO`, or moving it as plain text, gives the right value when the
record is numeric-edited (`PIC 9(6).99`), so both passed the grader. A text
record (`PIC X(9)`) does not compile. `implied-decimal-record` replaced them.

The mutation check found a real grader gap on its first run.
`write-without-newline` passed, because Task A's grader stripped the trailing
newline before comparing and so accepted a file without the newline the
statement requires. `check_file()` in the grader now requires a file the
program wrote to be exactly the value plus one newline; a seeded file it never
wrote may still lack one, as the statement allows for reading.

## One-command verification

`make all` from the repo root runs `make tasks` (every mode and mutant, no
Harbor, results file left alone) and `make web-test` (backend tests and
frontend build). Last run, exit code 0; tail of each half:

```
cobol-persist-balance oracle: PASS
cobol-persist-balance noop: FAIL
cobol-persist-balance shortcut: FAIL
cobol-persist-balance alternative: PASS
cobol-persist-balance mutant/ignore-account-file: FAIL
cobol-persist-balance mutant/implied-decimal-record: FAIL
cobol-persist-balance mutant/no-leading-zeros: FAIL
cobol-persist-balance mutant/unpadded-literals: FAIL
cobol-persist-balance mutant/write-on-refused-debit: FAIL
cobol-persist-balance mutant/write-without-newline: FAIL
fix-teller-balance-errors oracle: PASS
fix-teller-balance-errors noop: FAIL
fix-teller-balance-errors shortcut: FAIL
fix-teller-balance-errors alternative: PASS
fix-teller-balance-errors mutant/accept-sign: FAIL
fix-teller-balance-errors mutant/accept-trailing-dot: FAIL
fix-teller-balance-errors mutant/allow-one-cent-over: FAIL
fix-teller-balance-errors mutant/limit-checks-wrong-operand: FAIL
fix-teller-balance-errors mutant/skip-end-of-input-at-menu: FAIL
all as expected
...
 Test Files  1 passed (1)
      Tests  9 passed (9)
...
✓ 176 modules transformed.
✓ built in 399ms
```

Phone width: headless Chrome screenshots at 390x844 showed the list and both
detail pages readable, but the result tables ran past the right edge because no
cell could wrap. After letting cells wrap, both tables fit the screen and code
blocks scroll inside their box.

`make results` does the same as `make tasks` plus Harbor's `oracle` and `nop`
agents, and rewrites `results/results.json`.

## Blind trial

Each task was attempted once by a fresh Claude Code sub-agent (my existing
subscription, no extra spend) with access only to the statement and the
environment. It got `instruction.md` and a running task container with no
network; it never saw the solutions, checks or graders. Its tool calls were
reviewed afterwards: it read only the statement, its scratch folder and the
container. Its final container was then graded with the real grader.

- Task A: reward 1 (17/17) in about 9 tool calls. It found the `'READ'`/`'WRITE'`
  literal bug and lost time on an `IF`/`ELSE IF` chain that fell through into
  new code. It asked what to do with an empty or damaged balance file.
- Task B: reward 1 (71/71) in about 14 tool calls. It lost time on lines past
  column 72, the reserved word `CH`, and the same `IF`/`ELSE IF` fall-through.
  It asked whether lines over 15 characters must be rejected and whether tabs
  count as trailing whitespace. It also said `ACCEPT ... ON EXCEPTION` reported
  end of input too early for it; I could not reproduce that with the reference
  fix, which passed 10 out of 10 repeated runs.

What this shows: both statements are complete enough for a capable solver to
pass the real grader on the first attempt without seeing the tests, and the
graders accepted two independent solutions per task (reference, alternative)
plus the solver's. What it does not show: a pass rate or a difficulty estimate.
One attempt per task by one model says nothing about how often other agents or
people would pass, and a model that writes COBOL quickly may find these tasks
easier than a typical engineer would. The time estimates in `task.toml` are
still judgement, not measurement.

Statement fixes made after the trial (all modes re-run afterwards, all as
expected):

- Task A: added "If the file exists, it always holds one line in this format;
  you don't need to handle empty or damaged files." The grader never used such
  files, so no test changed.
- Task B: "Amount lines are at most 15 characters long" became "Input lines are
  at most 15 characters long and never contain tabs, so you don't need to handle
  longer lines or tabs." No test changed.

## What I would do next

The blind solver passed both tasks on its first attempt. That shows the statements
are complete and fair, but not that the tasks are hard enough for a benchmark.
Next I would run several attempts across several models to get a real pass rate.
If it is high, I would add harder hidden scenarios: for Task A, concurrent runs
against the same file and a crash between read and write; for Task B, more edge
amounts around the limit.

## Own review

I read both instruction.md files and walked through both reference solutions
and graders with Claude Code. As a hands-on check I added a hidden session
"debit_exact_balance" (debit the full 1000, view, exit) to Task B's grader and
ran it: oracle PASS, noop FAIL overall. The new case passed on the original code
too, so it is a regression check rather than a discriminating test; I reverted
the change.

## AI tools

Claude Code (Claude Opus 5.5) was used to explore, draft the tasks, graders,
code and tests; I chose the design and verified every result. Fresh Claude Code
sub-agents ran the blind trials. A second Claude Code session briefly worked in
the repo at the same time; its README and the mutant support in `run_all.py`
were reviewed and kept, and its other mutant files were replaced.

Corrections I made during the session:

- Keep `.claude/` out of the repo through `.git/info/exclude`, not `.gitignore`.
- Write docs, code, commits and task statements in a plain, hand-written style.
- Task A sessions must use only valid amounts and end with option 4, so Task B's bugs
  cannot fail a correct Task A solution; add a test that checks this.
- Task B must state the exact accepted amount format, and hidden cases may only use
  input forms the ticket states.
- Task A must state the exact file format for writing and reading, and that the
  directory in `ACCOUNT_FILE` always exists.
- Task B time limit raised from 2 s to 5 s per session, measured after the build.
- Task B's grader reports modified protected files as one clear failure, not 70 errors.
- Merge the mutant sets and add a mutation check plus a one-command `make all`.
- Task A's grader must require the trailing newline when the program writes the file
  (the gap the mutation check found).
