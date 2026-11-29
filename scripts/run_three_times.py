"""Run the whole suite three consecutive times and record each run.

AC1 asks for three consecutive green runs in the test environment. This
script performs exactly that: three separate pytest processes, each starting
its own stub on its own port with its own database, with the stdout of every
run written to docs/checks/<label>run-{n}.log and a machine-readable verdict in
docs/checks/<label>three-consecutive-runs.json.

The label also selects the file prefix, so the SQLite evidence and the
PostgreSQL evidence never overwrite each other:

    python scripts/run_three_times.py            -> docs/checks/run-{n}.log
    python scripts/run_three_times.py --label pg16
                                                 -> docs/checks/pg16-run-{n}.log

The backend of a run is whatever CRM_E2E_TEST_DATABASE_URL says (SQLite
temporary file when unset); the value is recorded in the JSON so the log
cannot be read as if it were a different database than it was.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "docs" / "checks"
RUNS = 3

SUMMARY_RE = re.compile(r"(\d+) passed(?:, (\d+) failed)?")


#: Cases that read or write rows. Everything else inspects source files (the
#: hygiene and contract checks) and is backend-neutral by construction. The
#: split is stated here, once, because "40 passed" alone would claim that every
#: case exercises PostgreSQL - which is not true, and the reviewer was right to
#: call that out.
DATABASE_BACKED_DIRS = ("tests/e2e", "tests/api")
STATIC_DIRS = ("tests/meta",)


def _backend_label() -> str:
    """Describe the backend without leaking a host, port or password.

    The JSON lands in a public repository, so a connection string is recorded
    by dialect and database name only: enough to prove which engine produced
    the log, not enough to be a credential.
    """
    raw = os.environ.get("CRM_E2E_TEST_DATABASE_URL", "").strip()
    if not raw:
        return "sqlite (temporary file)"
    dialect = raw.split("://", 1)[0]
    database = raw.rsplit("/", 1)[-1] or "?"
    return "%s (database=%s)" % (dialect, database)


def _label() -> str:
    for index, value in enumerate(sys.argv):
        if value == "--label" and index + 1 < len(sys.argv):
            return sys.argv[index + 1].strip("-_") + "-"
    return ""


def _counts(output: str) -> tuple[int, int, int]:
    """Read "38 passed, 2 skipped" style summaries without guessing."""
    match = SUMMARY_RE.search(output)
    passed = int(match.group(1)) if match else 0
    failed = int(match.group(2)) if match and match.group(2) else 0
    skipped_match = re.search(r"(\d+) skipped", output)
    skipped = int(skipped_match.group(1)) if skipped_match else 0
    return passed, failed, skipped


def _backend_facts() -> dict:
    """Split the suite by what actually depends on the database backend."""
    import subprocess as sp

    def collect(args: list[str]) -> str:
        done = sp.run([sys.executable, "-m", "pytest", *args, "-q", "--collect-only"],
                      cwd=str(ROOT), capture_output=True, text=True,
                      encoding="utf-8", errors="replace")
        return (done.stdout or "") + (done.stderr or "")

    def count(output: str) -> int:
        match = re.search(r"(\d+)(?:/\d+)? tests? collected", output) or re.search(r"collecting \.\.\. (\d+) items", output)
        if match:
            return int(match.group(1))
        return len([line for line in output.splitlines() if "::" in line and "test" in line])

    total = count(collect(["tests"]))
    database_backed = sum(count(collect([path])) for path in DATABASE_BACKED_DIRS)
    static = sum(count(collect([path])) for path in STATIC_DIRS)
    return {
        "total_cases": total,
        "database_backed_cases": database_backed,
        "database_backed_dirs": list(DATABASE_BACKED_DIRS),
        "static_cases": static,
        "static_dirs": list(STATIC_DIRS),
        "note": "database-backed cases read and write rows through the stub, so they "
                "exercise whatever engine CRM_E2E_TEST_DATABASE_URL names; the static "
                "cases inspect source files and cannot tell the backends apart",
    }


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    label = _label()
    backend = _backend_label()
    facts = _backend_facts()
    verdicts = []
    for run_no in range(1, RUNS + 1):
        started = time.time()
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        duration = round(time.time() - started, 2)
        output = (completed.stdout or "") + (completed.stderr or "")
        log_name = "%srun-%d.log" % (label, run_no)
        (CHECKS / log_name).write_text(output, encoding="utf-8")
        passed, failed, skipped = _counts(output)
        verdicts.append(
            {
                "run": run_no,
                "exit_code": completed.returncode,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "duration_seconds": duration,
                "log": "docs/checks/" + log_name,
            }
        )
        print("run %d: exit=%d passed=%d failed=%d in %.2fs" % (
            run_no, completed.returncode, passed, failed, duration
        ))
        if completed.returncode != 0:
            print("stopping: run %d was not green" % run_no)
            break

    payload = {
        "command": "pytest -q",
        "backend": backend,
        "backend_facts": facts,
        "runs_requested": RUNS,
        "runs_completed": len(verdicts),
        "all_green": all(item["exit_code"] == 0 for item in verdicts) and len(verdicts) == RUNS,
        "runs": verdicts,
    }
    (CHECKS / ("%sthree-consecutive-runs.json" % label)).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["all_green"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
