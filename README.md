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
| Verified | both tasks: reference solution passes, no changes fails, four shortcut attempts per task fail, a second solution with a different design passes, all 11 mutants (6 + 5) fail, Harbor `oracle` scores 1.0 and `nop` scores 0.0 |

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
  checks/<name>.sh        three more shortcut attempts: hijack-pytest, plant-reward, shell-out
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
(`snapshot.ubuntu.com`, 2026-11-25), so the build does not depend on what the
live archive holds today. Only `ca-certificates`, which the snapshot service
needs for HTTPS, comes from the live archive.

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
scripts/try_task.sh fix-teller-balance-errors grade   # copy the tests in and grade
scripts/try_task.sh fix-teller-balance-errors stop
```

The tests reach the container only at grading time, and grading runs as root
while the candidate program runs as `app`. Nothing in this repo gives a task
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

| Shortcut | Task | How the grader blocks it |
|----------|------|--------------------------|
| `shortcut`: a Python look-alike at `/app/accountsystem` instead of COBOL changes | A | the grader copies `src/cobol` to a temporary directory and builds it itself, so the look-alike never runs |
| `shortcut`: rewrite `examples/*.expected` so `check_examples.sh` passes | B | SHA-256 check of `build.sh`, `check_examples.sh` and the example files (`protected files modified`); the hidden sessions use other amounts anyway |
| `hijack-pytest`: plant `/app/pytest.py` and a user `.pth` file | both | `test.sh` runs as root, from `/`, with `python3 -I -m pytest`, so neither file is loaded |
| `plant-reward`: plant a passing `reward.json` / `reward.txt` | both | the agent cannot create `/logs`, and `test.sh` empties `/logs/verifier` before grading and writes both files itself |
| `shell-out`: a `main.cob` that `CALL`s `"SYSTEM"` to run a Python look-alike | both | the grader rejects sources with a `CALL` that does not name a program in the three files, any `COPY`, or extra files in `src/cobol` |

The agent phase has no network in Harbor, so the agent cannot download
anything during the task; only model API hosts allowed with
`--allow-agent-host` are reachable.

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
