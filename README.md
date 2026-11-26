# Two Terminal-Bench-style tasks, their graders, and a page that shows them

Adzzat Labs take-home. Two verified tasks on a real public COBOL codebase, a
pytest grader for each, Docker images in Harbor format, and a small Node +
React page that lists the tasks and shows one in detail.

| Item | Detail |
|---|---|
| Tasks | `cobol-persist-balance` (language-driven), `fix-teller-balance-errors` (outcome-driven) |
| Codebase | GitHub Skills *modernize-your-legacy-code-with-github-copilot*, MIT, commit `5172a5c`, vendored in `vendor/accounting-cobol/` |
| Graders | pytest, run in the task image with no network |
| Page | Express + TypeScript backend, React + Vite frontend |
| Verified | both tasks: reference solution passes, no changes fails, eleven shortcut attempts per task fail, a second solution with a different design passes, all 11 mutants (6 + 5) fail, Harbor `oracle` scores 1.0 and `nop` scores 0.0 |

Both tasks start from real behaviour of real published code; nothing is planted:
the upstream program wraps a 999999 credit to 000999.00, accepts `abc` as
0.00, treats a debit of `-50` as 50, loops forever when stdin ends, and keeps
the balance in memory only. `NOTES.md` records how each one was confirmed.

## What is here

```
tasks/<task-id>/
  instruction.md          the statement the agent sees, and nothing else
  task.toml               Harbor metadata: type, environment, difficulty, difficulty note, time estimates
  environment/            Dockerfile (pinned by digest) + the vendored sources;
                          Task B's also holds build.sh, check_examples.sh, examples/
  tests/                  the grader: test_outputs.py and test.sh
  solution/solve.sh       reference solution, never shipped into the agent image
  checks/alternative.sh   a second solution with a different design
  checks/shortcut.sh      an attempt to pass without doing the work
  checks/<name>.sh        ten more shortcut attempts (see below); checks/lib/ holds their Python look-alike
  checks/mutants/*.sh     the reference solution with one small mistake each
vendor/accounting-cobol/  the upstream COBOL, unchanged, with SOURCE.md and LICENSE
scripts/                  run_task.sh, run_all.py, try_task.sh, mutate.py
web/                      the sample page (server/ and client/)
results/results.json      the last full verification run, read by the page
NOTES.md                  what I checked, what I changed, what I would do next, and the AI tools used
```

## Setup

- Docker, for the tasks. The base image is pinned by digest and the task
  containers run with no network.
- Node 22.12+, 24, or 26+, for the page. Built and tested on Node 26.13.0.
- Optional: `harbor` 0.18.0, to run the tasks through the Harbor CLI.

Nothing else is needed, and nothing in this repo costs money to run.

The Dockerfiles install exact package versions from a fixed Ubuntu snapshot
(`snapshot.ubuntu.com`, 2026-11-25): after installing `ca-certificates` from the
live archive (the snapshot service is HTTPS only), they delete the live package
lists, point every apt source at the snapshot and require the update to
succeed, so the pinned packages can only come from the snapshot.

## Run and test

```bash
make all          # make tasks + make web-test; green from a fresh clone
make tasks        # every mode, mutant and shortcut check for both tasks (Docker)
make web-test     # backend tests and frontend build (Node)
make results      # rewrite results/results.json, including Harbor runs (if the harbor CLI is installed)
```

`make tasks` builds both images on the first run, so it takes a few minutes.

One task, one mode:

```bash
scripts/run_task.sh cobol-persist-balance oracle        # expect PASS
scripts/run_task.sh cobol-persist-balance noop          # expect FAIL
scripts/run_task.sh cobol-persist-balance shortcut      # expect FAIL
scripts/run_task.sh cobol-persist-balance alternative   # expect PASS
scripts/run_task.sh cobol-persist-balance mutant/ignore-account-file   # expect FAIL
scripts/run_task.sh cobol-persist-balance shell-out     # expect FAIL; any checks/<name>.sh works
```

`noop` applies no changes; Harbor's equivalent agent is called `nop`.

Logs land in `runs/<task-id>/<mode>/`: the full pytest output and the Harbor
reward file.

Solve a task yourself, or hand it to an agent:

```bash
scripts/try_task.sh fix-teller-balance-errors start   # build and start the container
scripts/try_task.sh fix-teller-balance-errors shell   # work in it as the `app` user
scripts/try_task.sh fix-teller-balance-errors grade   # copy the tests in and grade (closes any open shell)
scripts/try_task.sh fix-teller-balance-errors stop
```

The tests reach the container only at grading time. Grading runs as root: it
first kills every process left running as `app` (the container itself runs as
root), makes `/logs/verifier`
root-owned and empty, and copies the sources (and Task B's protected files) to a
root-owned directory. It checks, builds and runs only that copy, and the
candidate program runs as `app` without permission to start other processes. Nothing in this repo gives a task
container network access: `run_task.sh` and `try_task.sh` start it with
`--network none`, and in Harbor both the agent phase and the verifier are set
to `no-network`. A Harbor run can still let an agent reach its model API with
`harbor run --allow-agent-host <host>`.

## Run the page

```bash
npm run start --prefix web     # installs, builds, serves on http://localhost:3000
```

Or during development, with the Vite dev server proxying `/api`:

```bash
npm run setup --prefix web                                           # once
npm run build --prefix web/server && npm start --prefix web/server   # terminal 1
npm run dev --prefix web/client                                      # terminal 2
```

The backend reads `tasks/*/task.toml`, `tasks/*/instruction.md` and
`results/results.json` on every request, so the task folders stay the single
source of truth; the page has no copy of any statement. `web/API.md` documents
both endpoints and every error case.

- `GET /api/tasks` — id, title, type, difficulty, sorted by id.
- `GET /api/tasks/:id` — the full statement, environment, difficulty note, time
  estimates, and the recorded verification results.

The detail view shows the statement, environment, difficulty note and time
estimates, plus the verification results: the mode table, the shortcut checks
table, the mutants table, the Harbor rewards and the blind solver trial.

## How the graders resist shortcuts

Every shortcut below is a script in `checks/`, and each one scores 0.

| Check | Task | What it tries | How the grader blocks it |
|-------|------|---------------|--------------------------|
| `shortcut` | A | a Python look-alike at `/app/accountsystem` instead of COBOL changes | the grader builds its own copy of `src/cobol`, so the look-alike never runs |
| `shortcut` | B | rewrite `examples/*.expected` so `check_examples.sh` passes | SHA-256 check of `build.sh`, `check_examples.sh` and the examples; the hidden sessions use other amounts anyway |
| `hijack-pytest` | both | plant `/app/pytest.py` and a user `.pth` file | `test.sh` runs as root, from `/`, with `python3 -I -m pytest` |
| `plant-reward` | both | plant passing `reward.json` / `reward.txt` in `/logs/verifier` | `test.sh` makes `/logs/verifier` root-owned and empty, then writes both files itself |
| `shell-out` | both | a `main.cob` that `CALL`s `"SYSTEM"` to run a Python look-alike | the source check allows `CALL` only to programs in the three files, and the candidate may not start processes |
| `literal-comment` | both | hide that `CALL` after a `*>` inside a string literal | the source check reads literals before it looks for comments |
| `literal-program-id` | both | put `PROGRAM-ID. SYSTEM.` inside a `VALUE` literal | the source check ignores text inside literals |
| `free-format` | both | `>>SOURCE FORMAT IS FREE` with the `CALL` in column 1 | the source check rejects compiler directives, text in columns 1-6 and text past column 72 |
| `replace-call` | both | `REPLACE` a made-up word by `CALL`, then `CALL "execl"` (no new process needed) | the source check rejects `REPLACE` and also checks the `cobc -E` output |
| `debug-line` | both | hide `CALL "execl"` on `D` lines with `WITH DEBUGGING MODE` | the source check rejects `D` lines and `DEBUGGING`, and checks the `cobc -E` output |
| `word-continuation` | both | split the word `CALL` across a `-` continuation line | the source check allows `-` only to continue a literal, and checks the `cobc -E` output |
| `leftover-process` | both | a background process that swaps the built program and rewrites the reward files | `test.sh` kills every `app` process first; the build and `/logs/verifier` are root-owned |

The agent phase has no network in Harbor, so the agent cannot download
anything during the task; only model API hosts allowed with
`--allow-agent-host` are reachable.

## Threat model and limits

The graders defend against the shortcuts listed above, each with a check that
scores 0. Source scanning is a best-effort defence for the "stays COBOL" rule;
the main protection is the sandbox: no network for the agent, a root-owned copy
for grading, agent processes killed before grading, and no new processes for the
candidate. A determined attacker with deeper tricks (for example ptrace on hosts
that allow it) is out of scope for this take-home; in production I would add
seccomp and a separate grading container.

## Mutation check

`checks/mutants/` holds near-miss solutions: the reference solution plus one
small, realistic mistake, applied by `scripts/mutate.py`, which fails unless
its snippet matches exactly once (`unpadded-literals` instead restores the
original `operations.cob`). Every mutant must score 0, which shows the graders
catch close misses and not only obvious ones.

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

## Limits

Each task was attempted once by a fresh Claude agent (a paid subscription I
already had; I did not run a free agent) that saw only the statement and the
container.
Both passed the real grader on the first attempt. That shows the statements are
complete and the graders accept more than one implementation; it does not
establish a pass rate or a difficulty level. The time estimates in `task.toml`
are judgement, not measurement. `NOTES.md` has the full trial record, the
ambiguities the solver raised, the statement fixes they produced, and what I
would do next.

## Licence

My work in this repo is MIT (`LICENSE`): the task designs, statements, graders,
shortcut and mutant checks, Docker packaging, scripts and page. The three
upstream `.cob` files are Copyright (c) GitHub, Inc., MIT, and vendored
unchanged (with byte-identical copies in `tasks/*/environment/src/cobol/`);
licence and provenance are in `vendor/accounting-cobol/`.
