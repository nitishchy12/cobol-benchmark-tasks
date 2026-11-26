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

## AI tools

Corrections I made during the session:

- Keep `.claude/` out of the repo through `.git/info/exclude`, not `.gitignore`.
- Write docs, code, commits and task statements in a plain, hand-written style.
