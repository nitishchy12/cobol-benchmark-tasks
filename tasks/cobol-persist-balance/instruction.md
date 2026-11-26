# Keep the account balance between runs

The account program in `/app/src/cobol` (`main.cob`, `operations.cob`, `data.cob`)
keeps the balance in memory only, so every run starts again at 1000.00. We want
the balance stored in a file so it carries over from one run to the next.

## Requirements

- The file path comes from the `ACCOUNT_FILE` environment variable. If it is
  unset or empty, use `balance.dat` in the current working directory. The
  directory always exists; you don't need to create directories.
- If the file does not exist, the balance starts at 1000.00.
- When the program exits, the file holds the latest balance.
- File format: exactly one line with the balance in the format the program
  already prints, 6 digits, a dot and 2 digits (for example `001001.25`),
  followed by a newline. When reading, accept that line with or without the
  trailing newline. If the file exists, it always holds one line in this
  format; you don't need to handle empty or damaged files.
- Viewing the balance or a refused debit doesn't have to create the file.
- Menus, prompts and messages stay exactly as they are.
- The code stays COBOL, in the three existing files, and must build with the
  command below, run from `/app`. Only the sources count: we build them
  ourselves, so a prebuilt binary is ignored. No other files go in
  `src/cobol`, there is no `COPY`, and `CALL` only names programs defined in
  these files (so no `CALL "SYSTEM"` or other library routines).

Out of scope: input validation, overflow and end-of-input handling are tracked
in a separate ticket. Test sessions only use valid amounts (positive, at most
99999.99, at most 2 decimals), never take the balance above 999999.99, and
always end with option 4 (Exit).

## Build and try

```
cd /app
cobc -x src/cobol/main.cob src/cobol/operations.cob src/cobol/data.cob -o accountsystem
```

Two runs against the same file (menu output trimmed):

```
$ export ACCOUNT_FILE=/tmp/acct.dat
$ printf '2\n250.75\n4\n' | ./accountsystem
...
Amount credited. New balance: 001250.75
...
$ cat /tmp/acct.dat
001250.75
$ printf '1\n4\n' | ./accountsystem
...
Current balance: 001250.75
...
```
