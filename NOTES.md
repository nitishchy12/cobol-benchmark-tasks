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

To be recorded after Nitish reads both statements and walks through both
solutions.

## AI tools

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
