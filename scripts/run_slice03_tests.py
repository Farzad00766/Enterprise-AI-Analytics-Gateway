"""Slice 03 test evidence; opt-in database execution and no credential diagnostics."""

import argparse
import io
import json
import os
import platform
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("all", "identity", "postgresql"), default="identity")
    parser.add_argument("--postgresql", action="store_true")
    parser.add_argument("--output", default="docs/slice-03-test-results.json")
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith("slice-03-"):
        parser.error("Evidence must be a separate docs/slice-03-* file")
    if args.postgresql:
        os.environ["EAAG_SLICE03_RUN_POSTGRESQL"] = "1"
        os.environ["EAAG_SLICE02_RUN_POSTGRESQL"] = "1"
        counter_file = ROOT / ".slice02-test/run-counter"
        counter = int(counter_file.read_text()) + 1
        counter_file.write_text(str(counter))
        os.environ["EAAG_SLICE02_RUN_ID"] = str(counter)
    else:
        os.environ.pop("EAAG_SLICE02_RUN_POSTGRESQL", None)
        os.environ.pop("EAAG_SLICE03_RUN_POSTGRESQL", None)
    sys.path[:0] = [str(ROOT / "tests/unit"), str(ROOT / "tests/repository")]
    paths = ["identity"] if args.suite == "identity" else ["integration/identity"]
    if args.suite == "all":
        paths = [
            "unit",
            "architecture",
            "parity",
            "contract",
            "persistence",
            "repository",
            "integration/persistence",
            "identity",
            "integration/identity",
        ]
    suite = unittest.TestSuite(
        unittest.TestLoader().discover(str(ROOT / "tests" / path)) for path in paths
    )
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    failed = {
        getattr(test, "test_case", test).id() for test, _ in [*result.errors, *result.failures]
    }
    data = {
        "scope": "Synthetic identity validation, no production security approval",
        "command": "python scripts/run_slice03_tests.py " + " ".join(sys.argv[1:]),
        "python": platform.python_version(),
        "platform": sys.platform,
        "testsRun": result.testsRun,
        "testsPassed": max(0, result.testsRun - len(failed) - len(result.skipped)),
        "failures": [(str(t), e) for t, e in result.failures],
        "errors": [(str(t), e) for t, e in result.errors],
        "skipped": [(str(t), r) for t, r in result.skipped],
        "passed": result.wasSuccessful(),
        "exitCode": int(not result.wasSuccessful()),
        "output": stream.getvalue(),
    }
    output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(
        f"Ran {result.testsRun}; passed {data['testsPassed']}; "
        f"failed methods {len(failed)}; skipped {len(result.skipped)}"
    )
    if failed:
        # Full sanitized trace is in the evidence; avoid unnecessary console token use.
        print("Failures: " + ", ".join(sorted(failed)))
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
