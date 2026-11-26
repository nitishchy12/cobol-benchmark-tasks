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
