# One-command checks. All targets work from a fresh clone.
#
#   make tasks     every mode, mutant and shortcut check for both tasks (needs Docker)
#   make web-test  backend tests and frontend build (needs Node.js and npm)
#   make all       both of the above
#   make results   like make tasks, plus Harbor's oracle and nop agents if the
#                  harbor CLI is installed; rewrites results/results.json

.PHONY: all tasks web-test results

all: tasks web-test

tasks:
	python3 scripts/run_all.py --no-harbor --no-write

web-test:
	cd web && npm run setup && npm test

results:
	python3 scripts/run_all.py
