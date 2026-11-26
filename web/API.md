# Task page API

The server reads `tasks/*/task.toml`, `tasks/*/instruction.md` and, if present,
`results/results.json` on every request. Nothing is copied or cached.

## GET /api/tasks

```json
{
  "tasks": [
    {
      "id": "cobol-persist-balance",
      "title": "Persist the COBOL account balance to a file",
      "type": "language-driven",
      "difficulty": "medium"
    }
  ]
}
```

Tasks are sorted by id.

## GET /api/tasks/:id

```json
{
  "id": "cobol-persist-balance",
  "title": "Persist the COBOL account balance to a file",
  "type": "language-driven",
  "category": "software-engineering",
  "difficulty": "medium",
  "tags": ["cobol", "gnucobol", "file-io"],
  "environment": "Ubuntu 24.04, GnuCOBOL 3.1.2, Python 3.12 with pytest; app in /app, built with the cobc command in the statement; no network",
  "difficultyNote": "Anyone who has written GnuCOBOL file I/O ...",
  "expertMinutes": 30,
  "juniorMinutes": 150,
  "statement": "# Keep the account balance between runs\n...",
  "results": {
    "runDate": "2026-11-26T12:02:01+00:00",
    "modes": {
      "oracle": { "expected": "PASS", "result": "PASS", "pytest": "18 passed" },
      "noop": { "expected": "FAIL", "result": "FAIL", "pytest": "16 failed, 2 passed" },
      "shortcut": { "expected": "FAIL", "result": "FAIL", "pytest": "16 failed, 2 passed" },
      "alternative": { "expected": "PASS", "result": "PASS", "pytest": "18 passed" }
    },
    "mutants": {
      "ignore-account-file": {
        "expected": "FAIL", "result": "FAIL", "pytest": "14 failed, 4 passed",
        "description": "ignores ACCOUNT_FILE and always uses balance.dat."
      }
    },
    "checks": {
      "shell-out": {
        "expected": "FAIL", "result": "FAIL", "pytest": "1 failed, 17 skipped",
        "description": "replaces main.cob with a COBOL program that CALLs \"SYSTEM\" to run a Python look-alike, so the code is COBOL in name only."
      }
    },
    "harbor": {
      "oracle": { "expectedReward": 1, "reward": 1, "errors": 0 },
      "nop": { "expectedReward": 0, "reward": 0, "errors": 0 }
    },
    "solverTrial": {
      "solver": "A fresh Claude agent, statement and environment only",
      "attempts": 1,
      "reward": 1,
      "pytest": "17 passed before the last grader changes; 18 tests now",
      "toolCalls": 9,
      "stuckOn": "Kept the original IF / ELSE IF shape; GOBACK was skipped and viewing the balance wrote the file. Switched to EVALUATE.",
      "ambiguities": ["What to do with an empty or damaged balance file (now stated: never happens)."],
      "date": "2026-11-26"
    },
    "notes": "Shortcut: a Python look-alike at /app/accountsystem instead of COBOL changes; blocked because the grader rebuilds from the .cob sources."
  }
}
```

`statement`, `difficultyNote`, `mutants` and `checks` are shortened above. `results` is `null` when
`results/results.json` is missing or has no entry for the task. Inside it,
`mutants`, `checks`, `harbor`, `solverTrial` and `notes` are `null` when absent.

## Errors

All errors are JSON: `{ "error": "<message>" }`.

| Case | Status | Message |
|------|--------|---------|
| id does not match `^[a-z0-9][a-z0-9-]*$` or is not valid percent-encoding | 400 | `Invalid task id` |
| no such task | 404 | `Task not found: <id>` |
| any other `/api` path | 404 | `Not found` |
| unexpected failure | 500 | `Internal server error` |
