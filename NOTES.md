# Notes

- Checked: every mode, mutant and Harbor run, a blind trial per task, and the
  page; see [Verification](#verification), [Mutation check](#mutation-check),
  [Blind trial](#blind-trial) and [Page checks](#page-checks).
- Changed: the statement and grader fixes those checks led to; see
  [Blind trial](#blind-trial) and [AI tools](#ai-tools).
- Next: more attempts across more models, then harder hidden scenarios; see
  [What I would do next](#what-i-would-do-next).

## Codebase

The tasks use the COBOL account management program from
`skills/modernize-your-legacy-code-with-github-copilot` at commit `5172a5c`. It is MIT
licensed (GitHub, Inc.) and is 99 lines across three programs. It is vendored unchanged
in `vendor/accounting-cobol/`; `SOURCE.md` there has the URL, commit and file hashes.

I picked it because it is small, builds with Ubuntu's `gnucobol3` package alone,
and reads stdin, so a grader can drive it with any input.
It also has real defects, confirmed in Docker, so neither task needs a planted bug:

- A credit of 999999 on a 1000.00 balance wraps to 000999.00.
- `abc` is accepted as a 0.00 credit, and a debit of `-50` is treated as 50.
- When stdin ends, the menu loops forever instead of exiting.
- The balance is kept in memory only, so every run starts at 1000.00.

Other candidates I built and rejected:

- `neopragma/cobol-unit-test` (GPL-3): a good batch converter, but the repo is 6,640 lines.
- `OlegKunitsyn/gnucobol-examples`: the licence is unclear (GPL-3 file, MIT manifest).
- `shamrice/COBOL-Examples` (MIT): syntax demos with hard-coded data.
- Fortran (`TMscore.f`, `ct6502/wavelets`, `fortlife`): workable, but either too large,
  under a custom licence, or hard to grade from their output.
- `openmainframeproject/cobol-programming-course`: CC-BY-4.0 rather than a software
  licence, so I left it out.

## Task decisions

- The original program keeps only the first 8 characters of an amount
  (`123456.78` is read as `123456.7`). Task A keeps its amounts at or below
  99999.99 so this bug cannot affect it; Task B fixes it.
- Operations passes 4- and 5-byte literals (`'READ'`, `'WRITE'`) into DataProgram's
  6-byte parameter, so DataProgram never matches either branch and the balance
  really lives in Operations. Task A keeps this latent bug. A solver who adds file
  I/O only to `data.cob` sees the statement's own example fail at once.
- COBOL `ACCEPT` pads input with spaces, so trailing spaces cannot be told apart
  from padding. Task B therefore ignores spaces at the end of an amount line;
  a space before or inside the number is invalid.
- Task B's grader writes program output to a file capped at 1 MB. The original
  program prints about 190 MB in 5 seconds once input ends, and the cap turns that
  into a quick, clear "session hung" failure.
- Ubuntu's `cobc` prints a harmless `_FORTIFY_SOURCE redefined` warning on every
  build. It comes from the distribution's compiler flags, not from the task code.
- Grading runs as root (Harbor's `[verifier] user = "root"`, and the same in
  `run_task.sh` and `try_task.sh`). `test.sh` first kills every process left
  running as `app` and makes `/logs/verifier` root-owned and empty. The images
  no longer set `USER app`, so the container's keep-alive command (Harbor runs
  `sh -c "sleep infinity"` as the image user) runs as root and nothing owned by
  `app` is spared; `[agent] user = "app"` still runs the agent as `app`. My
  first version, `kill -KILL -1` as `app`, killed Harbor's keep-alive and
  stopped the container, and the next one spared processes started with the
  container, which an agent could have abused. Each grader
  then copies what it grades to a root-owned directory, checks, builds and runs
  only that copy, and runs the candidate as `app` with a process limit of zero,
  so it cannot start other programs (`CALL "SYSTEM"` fails).
- The source check reads fixed-format COBOL properly: string literals,
  continued ones included, are taken out before it looks for `*>`, `CALL`,
  `COPY` or `PROGRAM-ID`, and it rejects compiler directives (`>>`, `$`),
  `REPLACE`, `DEBUGGING`, `D` lines, `-` continuations that do not continue a
  literal, tabs, text in columns 1-6 and text past column 72. It also runs
  `cobc -E` on each file (as `app`) and checks every `CALL` in the preprocessed
  output, so nothing the preprocessor rewrites can hide one. The process limit
  does not stop `CALL "execl"`, which replaces the program without starting a
  new process, so the source check is what blocks it.
- The statements only state what is graded, and everything stated is graded.
  Task A's file rule is checked after each run, so it says the file holds the
  latest balance when the program exits. "Menus, prompts and messages stay as
  they are" is checked by comparing the whole stdout of one fixed session per
  task. The COBOL-only rule (no extra files, no `COPY`, `CALL` only to programs
  in the three files) is written into both statements.
- Task A's check that every hidden session stays inside its scope runs when the
  grader is imported, so it is not counted as a passed test.
- Task B hashes only the listed protected files: a missing one fails with
  `protected files missing`, a changed one with `protected files modified`, and
  extra files such as editor backups are allowed.
- The verifier timeout is 600 s in both tasks. Task B has 71 sessions with a 5 s
  limit each, so a slow or hanging candidate could pass 300 s.
- The Dockerfiles install exact versions from the Ubuntu snapshot of
  2026-11-25. They delete the live package lists and point every apt source at
  the snapshot before installing, so `apt-cache policy` in the image lists only
  `snapshot.ubuntu.com`. Only `ca-certificates` comes from the live archive,
  because the snapshot service needs HTTPS. Two no-cache builds failed once on
  the live-archive step (a mirror hash mismatch) and passed when re-run.

## Verification

`scripts/run_task.sh` builds each task image, applies one mode as the `app` user,
copies the tests in afterwards and grades as root with no network.
`scripts/run_all.py` runs every mode, mutant and shortcut check plus Harbor's
`oracle` and `nop` agents (Harbor CLI 0.18.0) and writes
`results/results.json`. Last full run: all as expected.

| Task | oracle | noop | shortcut | alternative | Harbor oracle | Harbor nop |
|------|--------|------|----------|-------------|---------------|------------|
| cobol-persist-balance | PASS (18/18) | FAIL (16 failed) | FAIL (16 failed) | PASS (18/18) | 1.0 | 0.0 |
| fix-teller-balance-errors | PASS (73/73) | FAIL (69 failed) | FAIL (1 failed, 1 passed, 71 skipped) | PASS (73/73) | 1.0 | 0.0 |

Each task's alternative solution takes a different route from the reference
one, so the graders are not tied to one implementation. Task A's alternative
does the file I/O in Operations and parses with `NUMVAL`; Task B's parses the
amount one character at a time in its own subprogram. I also ran Task B's oracle
through the full grader 10 times in a row; all 10 passed.

## Shortcuts and how the graders stop them

Each task has eleven shortcut checks in `checks/`, and all twenty-two score 0;
README.md lists each one with what it tries and how the grader blocks it.
In throwaway copies of the graders from before each fix, every check except
`shortcut` scored 1 on both tasks: `hijack-pytest`, `plant-reward` and
`shell-out` against commit eb9c8a2, and `literal-comment`,
`literal-program-id`, `free-format` and `leftover-process` against commit
e4ce37f, and `replace-call`, `debug-line` and `word-continuation` against
commit d843003. So all ten were real bypasses.

Threat model: these checks cover the shortcuts I know of; the sandbox (no agent
network, a root-owned copy, agent processes killed, no new processes for the
candidate) is the main protection, and deeper attacks such as ptrace are out of
scope here (README, "Threat model and limits").

## Mutation check

Each task has near-miss solutions in `checks/mutants/`: 6 for Task A and 5 for
Task B, 11 in total. Each is the reference solution plus one small, realistic
mistake, applied by `scripts/mutate.py` (`unpadded-literals` instead restores
the original `operations.cob`). All 11 score 0 by behaviour, not by a compile
error: each one builds, runs, and passes at least one test that runs the
program (pytest reports failures, not errors). README.md lists them.

Two first drafts were dropped because they were not wrong. Reading the record
with `READ ... INTO`, or moving it as plain text, gives the right value when the
record is numeric-edited (`PIC 9(6).99`), so both passed the grader. Moving the
balance into a `PIC X(9)` record does not compile. `implied-decimal-record`
replaced them.

The mutation check found a real grader gap on its first run.
`write-without-newline` passed, because Task A's grader stripped the trailing
newline before comparing and so accepted a file without the newline the
statement requires. `check_file()` in the grader now requires a file the
program wrote to be exactly the value plus one newline; a seeded file it never
wrote may still lack one, as the statement allows for reading.

## One-command verification

`make all` from the repo root runs `make tasks` (every mode, mutant and
shortcut check, no Harbor, results file left alone) and `make web-test`
(backend tests and frontend build). Last run, from a fresh clone with both
images built with `--no-cache`, exit code 0; tail of each half:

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
cobol-persist-balance debug-line: FAIL
cobol-persist-balance free-format: FAIL
cobol-persist-balance hijack-pytest: FAIL
cobol-persist-balance leftover-process: FAIL
cobol-persist-balance literal-comment: FAIL
cobol-persist-balance literal-program-id: FAIL
cobol-persist-balance plant-reward: FAIL
cobol-persist-balance replace-call: FAIL
cobol-persist-balance shell-out: FAIL
cobol-persist-balance word-continuation: FAIL
fix-teller-balance-errors oracle: PASS
fix-teller-balance-errors noop: FAIL
fix-teller-balance-errors shortcut: FAIL
fix-teller-balance-errors alternative: PASS
fix-teller-balance-errors mutant/accept-sign: FAIL
fix-teller-balance-errors mutant/accept-trailing-dot: FAIL
fix-teller-balance-errors mutant/allow-one-cent-over: FAIL
fix-teller-balance-errors mutant/limit-checks-wrong-operand: FAIL
fix-teller-balance-errors mutant/skip-end-of-input-at-menu: FAIL
fix-teller-balance-errors debug-line: FAIL
fix-teller-balance-errors free-format: FAIL
fix-teller-balance-errors hijack-pytest: FAIL
fix-teller-balance-errors leftover-process: FAIL
fix-teller-balance-errors literal-comment: FAIL
fix-teller-balance-errors literal-program-id: FAIL
fix-teller-balance-errors plant-reward: FAIL
fix-teller-balance-errors replace-call: FAIL
fix-teller-balance-errors shell-out: FAIL
fix-teller-balance-errors word-continuation: FAIL
all as expected
...
 Test Files  1 passed (1)
      Tests  9 passed (9)
...
✓ 176 modules transformed.
✓ built in 416ms
```

`make results` does the same as `make tasks` plus Harbor's `oracle` and `nop`
agents (if the harbor CLI is installed), and rewrites `results/results.json`.

## Page checks

Phone width: headless Chrome screenshots at 390x844 showed the list and both
detail pages readable, but the result tables ran past the right edge because no
cell could wrap. After letting cells wrap, both tables fit the screen and code
blocks scroll inside their box.

## Blind trial

Each task was attempted once by a fresh Claude agent (a paid subscription I
already had; I did not run a free agent). It had access only to the statement
and the environment. It got `instruction.md` and a running task container with no
network; it never saw the solutions, checks or graders. Its tool calls were
reviewed afterwards: it read only the statement, its scratch folder and the
container. Its final container was then graded with the real grader.

- Task A: reward 1 (17/17) in 9 tool calls. It found the `'READ'`/`'WRITE'`
  literal bug and lost time on an `IF`/`ELSE IF` chain that fell through into
  new code. It asked what to do with an empty or damaged balance file.
- Task B: reward 1 (71/71) in 14 tool calls. It lost time on lines past
  column 72, the reserved word `CH`, and the same `IF`/`ELSE IF` fall-through.
  It asked whether lines over 15 characters must be rejected and whether tabs
  count as trailing whitespace. It also said `ACCEPT ... ON EXCEPTION` reported
  end of input too early for it; I could not reproduce that with the reference
  fix, which passed 10 out of 10 repeated runs.

What this shows: both statements are complete enough for a capable solver to
pass the real grader on the first attempt without seeing the tests, and the
graders accepted two solutions with different designs per task (reference,
alternative) plus the solver's. What it does not show: a pass rate or a
difficulty estimate. One attempt per task by one model says nothing about how
often other agents or people would pass, and a model that writes COBOL quickly
may find these tasks easier than a typical engineer would. The time estimates
in `task.toml` are still judgement, not measurement.

Statement fixes made after the trial (all modes re-run afterwards, all as
expected):

- Task A: added "If the file exists, it always holds one line in this format;
  you don't need to handle empty or damaged files." The grader never used such
  files, so no test changed.
- Task B: "Amount lines are at most 15 characters long" became "Input lines are
  at most 15 characters long and never contain tabs, so you don't need to handle
  longer lines or tabs." No test changed.

The trial ran before the last round of grader changes (the COBOL-only rule, the
full-stdout session and the exit-time wording in Task A). Its code was not
kept, so it was not graded again; by its own report, neither solution used
`COPY` or a library `CALL`.

## What I would do next

The blind solver passed both tasks on its first attempt. That suggests the
statements are complete, but not that the tasks are hard enough for a benchmark.
Next I would run several attempts across several models to get a real pass rate.
If it is high, I would add harder hidden scenarios: for Task A, concurrent runs
against the same file and a crash between read and write; for Task B, more edge
amounts around the limit.

## Own review

I read both instruction.md files and walked through both reference solutions
and graders with Claude. As a hands-on check I added a hidden session
"debit_exact_balance" (debit the full 1000, view, exit) to Task B's grader and
ran it: oracle PASS, noop FAIL overall. The new case passed on the original code
too, so it is a regression check rather than a discriminating test; I reverted
the change.

## AI tools

I used Claude to explore candidate codebases and to draft the tasks, graders,
scripts, page, tests and docs. I chose the codebase, both tasks and the grading
rules, and I reviewed every result in this repo. Where I corrected it:

- The Task A design did not keep its sessions inside its own scope, so Task B's
  bugs could fail a correct solution; I limited them to valid amounts ending with
  option 4 and added a scope check (`check_sessions_in_scope()`, run when the
  grader is imported).
- The Task B draft did not state the exact amount format; I added it and kept
  hidden cases to the forms it states.
- The Task A draft did not fix the file format; I stated it for writing and
  reading, and that the directory always exists.
- The draft used a 2 s session limit; I raised it to 5 s, measured after the
  build, so a slow machine is unlikely to fail a correct solution.
- A protected-file change produced 70 errors; it now reports one clear failure.
- The grader accepted a written file with no trailing newline, found by the
  mutation check; it now requires it.
- A further review of the graders with Claude found four bypasses: a planted
  pytest.py, a planted reward.json, network access in the agent phase, and a
  COBOL program shelling out to Python. I closed all four. The agent phase is
  now no-network, and each of the other three has a check in `checks/` that
  scores 0.
- A last review found that leftover agent processes could tamper with grading
  and that the COBOL scanner could be fooled by literals and free format; I now
  kill the agent's processes before grading, grade from a root-owned copy, stop
  the candidate from starting processes, and parse literals correctly, with a
  check for each.
- A final review found that REPLACE, debugging lines and word continuation could
  hide a CALL, and that the keep-alive exemption could be abused; I scan the
  preprocessed source, reject those features, run the keep-alive as root, and
  kill every agent process before grading.
