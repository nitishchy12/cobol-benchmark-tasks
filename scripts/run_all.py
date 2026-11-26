#!/usr/bin/env python3
"""Run every mode, every mutant and every extra shortcut check for every task,
plus Harbor's oracle and nop agents, and write the outcome to
results/results.json.

Usage: python3 scripts/run_all.py [--no-harbor] [--no-write]

--no-write checks everything but leaves results/results.json alone.

Hand-written fields in results.json ("solver_trial", "notes") are kept, and so
are the last Harbor results when Harbor is not run this time.
"""

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "results.json"
EXPECTED = {"oracle": "PASS", "noop": "FAIL", "shortcut": "FAIL", "alternative": "PASS"}
HARBOR_AGENTS = {"oracle": 1.0, "nop": 0.0}
KEPT_FIELDS = ("solver_trial", "notes")


def mutant_names(task_id):
    mutants = ROOT / "tasks" / task_id / "checks" / "mutants"
    return sorted(p.stem for p in mutants.glob("*.sh")) if mutants.is_dir() else []


def check_names(task_id):
    """Extra shortcut attempts: checks/*.sh other than the two fixed modes."""
    checks = ROOT / "tasks" / task_id / "checks"
    return sorted(p.stem for p in checks.glob("*.sh") if p.stem not in EXPECTED)


def describe(script):
    # Second line of a mutant or check script: "# Mutant: ..." or "# Check: ...".
    for line in script.read_text().splitlines()[1:3]:
        if line.startswith("#"):
            text = line.lstrip("# ")
            return text.removeprefix("Mutant: ").removeprefix("Check: ").strip()
    return ""


def run_mode(task_id, mode, expected=None):
    proc = subprocess.run(
        [str(ROOT / "scripts" / "run_task.sh"), task_id, mode],
        capture_output=True, text=True,
    )
    if proc.returncode == 2:
        # Usage or Docker error: never count it as an expected FAIL.
        sys.exit(f"run_task.sh {task_id} {mode} failed to run:\n{proc.stderr}")
    lines = proc.stdout.strip().splitlines()
    result = "PASS" if lines and lines[-1].endswith("PASS (reward 1)") else "FAIL"
    log = ROOT / "runs" / task_id / mode / "pytest.log"
    summary = pytest_summary(log.read_text()) if log.exists() else "no pytest log"
    return {"expected": expected or EXPECTED[mode], "result": result, "pytest": summary}


def pytest_summary(log_text):
    # Last line looks like "==== 16 failed, 1 passed in 0.46s ====".
    match = re.search(r"=+ (.+?) in [\d.]+s =+\s*$", log_text)
    return match.group(1) if match else "unknown"


def run_harbor(task_id, agent):
    job = f"{task_id}-{agent}"
    jobs_dir = ROOT / "runs" / "harbor"
    shutil.rmtree(jobs_dir / job, ignore_errors=True)
    subprocess.run(
        ["harbor", "run", "-p", str(ROOT / "tasks" / task_id), "-a", agent,
         "-o", str(jobs_dir), "--job-name", job, "-y", "-q"],
        capture_output=True, text=True,
    )
    result_file = jobs_dir / job / "result.json"
    if not result_file.exists():
        return {"expected_reward": HARBOR_AGENTS[agent], "reward": None, "errors": None}
    stats = json.loads(result_file.read_text())["stats"]
    rewards = [
        float(value)
        for evaluation in stats["evals"].values()
        for value in evaluation["reward_stats"].get("reward", {})
    ]
    return {
        "expected_reward": HARBOR_AGENTS[agent],
        "reward": rewards[0] if rewards else None,
        "errors": stats["n_errored_trials"],
    }


def main():
    use_harbor = "--no-harbor" not in sys.argv and shutil.which("harbor")
    previous = {}
    if RESULTS.exists():
        previous = {t["id"]: t for t in json.loads(RESULTS.read_text())["tasks"]}

    tasks = []
    for task_dir in sorted((ROOT / "tasks").iterdir()):
        task_id = task_dir.name
        entry = {"id": task_id, "modes": {}}
        for mode in EXPECTED:
            entry["modes"][mode] = run_mode(task_id, mode)
            print(f"{task_id} {mode}: {entry['modes'][mode]['result']}")
        entry["mutants"] = {}
        for name in mutant_names(task_id):
            outcome = run_mode(task_id, f"mutant/{name}", expected="FAIL")
            outcome["description"] = describe(
                ROOT / "tasks" / task_id / "checks" / "mutants" / f"{name}.sh"
            )
            entry["mutants"][name] = outcome
            print(f"{task_id} mutant/{name}: {outcome['result']}")
        entry["checks"] = {}
        for name in check_names(task_id):
            outcome = run_mode(task_id, name, expected="FAIL")
            outcome["description"] = describe(ROOT / "tasks" / task_id / "checks" / f"{name}.sh")
            entry["checks"][name] = outcome
            print(f"{task_id} {name}: {outcome['result']}")
        if use_harbor:
            entry["harbor"] = {agent: run_harbor(task_id, agent) for agent in HARBOR_AGENTS}
            for agent, outcome in entry["harbor"].items():
                print(f"{task_id} harbor {agent}: reward {outcome['reward']}")
        elif "harbor" in previous.get(task_id, {}):
            entry["harbor"] = previous[task_id]["harbor"]
        for field in KEPT_FIELDS:
            if field in previous.get(task_id, {}):
                entry[field] = previous[task_id][field]
        tasks.append(entry)

    if "--no-write" not in sys.argv:
        RESULTS.parent.mkdir(exist_ok=True)
        run_date = datetime.now(timezone.utc).isoformat(timespec="seconds")
        RESULTS.write_text(json.dumps({"run_date": run_date, "tasks": tasks}, indent=2) + "\n")

    all_ok = all(
        m["result"] == m["expected"]
        for t in tasks
        for group in ("modes", "mutants", "checks")
        for m in t.get(group, {}).values()
    ) and (not use_harbor or all(
        h["reward"] == h["expected_reward"] and h["errors"] == 0
        for t in tasks for h in t.get("harbor", {}).values()
    ))
    print("all as expected" if all_ok else "MISMATCH")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
