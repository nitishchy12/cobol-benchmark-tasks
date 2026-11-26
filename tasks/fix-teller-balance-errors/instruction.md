# Teller balances wrong after bad or large amounts; batch job never finishes

Tellers and the overnight batch job reported problems with the account program in `/app`:

- A teller credited 999999 to an account holding 1000.00 and the balance showed 000999.00 afterwards.
- Typing `abc` as an amount was accepted (booked as 0.00), and a debit of `-50` went through as 50.
- A large valid amount, 123456.78, was booked as a different amount.
- The overnight job pipes its commands into the program on stdin. When its input runs out, the program keeps printing the menu and never exits, so the job has to be killed.

Please fix the program so it behaves as follows.

## Amounts

An amount is one or more digits, optionally followed by a dot and one or two digits, for example `100`, `100.5`, `100.50` or `007`. Spaces at the end of the line are ignored. Anything else is invalid, including a `+` or `-` sign, a space before or inside the number, letters, commas, an empty line, `100.`, `.50` and an amount with three decimals such as `1.125`. A valid amount must also be greater than 0 and at most 999999.99. Input lines are at most 15 characters long and never contain tabs, so you don't need to handle longer lines or tabs.

## Required behaviour

- Invalid amount on a credit or a debit: print `Invalid amount.` and leave the balance unchanged.
- A credit that would take the balance above 999999.99: print `Credit rejected: balance limit exceeded.` and leave the balance unchanged. A credit that brings the balance to exactly 999999.99 is accepted.
- A debit larger than the balance keeps the existing message `Insufficient funds for this debit.`
- When input ends at any prompt (the menu or an amount), print `Exiting the program. Goodbye!` and exit with status 0. An operation whose amount was never entered is not applied, and nothing else is printed.
- Everything else stays as it is: the menu, the prompts, the existing messages and the balance format (for example `001100.50`). Menu choices are always 1, 2, 3 or 4, and every input line ends with a newline.
- Each session must finish within 5 seconds.

## Building and checking

Build with `/app/build.sh`; it produces `/app/accountsystem`. Do not change `build.sh`, `check_examples.sh` or anything in `examples/`. The program is rebuilt with `build.sh` before it is checked, and those files are compared against the originals. The fix stays in COBOL, in the three existing source files: no other files go in `src/cobol`, there is no `COPY`, and `CALL` only names programs defined in those files (so no `CALL "SYSTEM"` or other library routines).

`examples/` has three sample sessions: `<name>.in` is the stdin and `<name>.expected` is the full stdout of a fixed program. `/app/check_examples.sh` builds the program, runs each sample and prints PASS or FAIL for it. To run one by hand:

```
cd /app && ./build.sh && ./accountsystem < examples/large_credit_rejected.in
```

The samples cover only part of the rules above; the fix will be checked against other sessions too.
