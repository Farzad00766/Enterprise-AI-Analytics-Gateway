"""Final current evidence without replacing historical Slice 01/02 outputs."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgresql", action="store_true")
    args = parser.parse_args()
    commands = [
        ["-m", "pip", "check"],
        ["scripts/check_import_boundaries.py"],
        ["-m", "ruff", "check", "."],
        ["-m", "ruff", "format", "--check", "."],
        ["-m", "mypy"],
    ]
    for suite in ("identity", "postgresql", "all"):
        command = [
            "scripts/run_slice03_tests.py",
            "--suite",
            suite,
            "--output",
            f"docs/slice-03-{suite}-results.json",
        ]
        if args.postgresql and suite != "identity":
            command.append("--postgresql")
        commands.append(command)
    results = []
    for command in commands:
        process = subprocess.run(
            [sys.executable, *command],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=180,
            check=False,
        )
        results.append(
            {
                "command": "python " + " ".join(command),
                "exitCode": process.returncode,
                "stdout": process.stdout,
                "stderr": process.stderr,
            }
        )
        print(f"exit={process.returncode} python {' '.join(command)}")
    (ROOT / "docs/slice-03-check-results.json").write_text(
        json.dumps(
            {
                "scope": "Isolated candidate validation only",
                "results": results,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return int(any(item["exitCode"] for item in results))


if __name__ == "__main__":
    sys.exit(main())
