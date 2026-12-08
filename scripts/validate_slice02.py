"""Offline final checks with concise console output and full separate evidence."""

import json
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    commands = [
        ["-m", "pip", "check"],
        ["scripts/check_import_boundaries.py"],
        ["-m", "ruff", "check", "."],
        ["-m", "ruff", "format", "--check", "."],
        ["-m", "mypy"],
    ]
    for suite in ("unit", "architecture", "parity", "contract", "persistence", "repository", "all"):
        commands.append(
            [
                "scripts/run_slice02_tests.py",
                "--suite",
                suite,
                "--output",
                f"docs/slice-02-{suite}-results.json",
            ]
        )
    results = []
    environment = dict(os.environ)
    environment.pop("EAAG_SLICE02_RUN_POSTGRESQL", None)
    for arguments in commands:
        result = subprocess.run(
            [sys.executable, *arguments],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
            env=environment,
        )
        results.append(
            {
                "command": "python " + " ".join(arguments),
                "exitCode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        )
        print(f"exit={result.returncode} python {' '.join(arguments)}")
    passed = all(item["exitCode"] == 0 for item in results)
    (ROOT / "docs/slice-02-check-results.json").write_text(
        json.dumps(
            {
                "scope": "Offline validation; PostgreSQL execution left to user",
                "python": platform.python_version(),
                "platform": sys.platform,
                "passed": passed,
                "results": results,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return int(not passed)


if __name__ == "__main__":
    sys.exit(main())
