"""Separate Slice 02 evidence; database absence is skipped, never an integration pass."""

import argparse
import io
import json
import os
import platform
import sys
import unittest
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYERS = {
    "unit": "unit",
    "architecture": "architecture",
    "parity": "parity",
    "contract": "contract",
    "persistence": "persistence",
    "repository": "repository",
    "postgresql": "integration/persistence",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("all", "offline", *LAYERS), default="offline")
    parser.add_argument("--output", default="docs/slice-02-test-results.json")
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith("slice-02-"):
        parser.error("Evidence must be a docs/slice-02-* file")
    selected = list(LAYERS) if args.suite in {"all", "offline"} else [args.suite]
    if args.suite == "offline":
        selected.remove("postgresql")
    sys.path[:0] = [str(ROOT / "tests/unit"), str(ROOT / "tests/repository")]
    if "postgresql" in selected and os.environ.get("EAAG_SLICE02_RUN_POSTGRESQL") == "1":
        # Sequential synthetic fixture namespaces permit repeat runs without DELETE.
        counter_file = ROOT / ".slice02-test/run-counter"
        if counter_file.parent.exists():
            counter = int(counter_file.read_text()) + 1 if counter_file.exists() else 1
            counter_file.write_text(str(counter))
            os.environ["EAAG_SLICE02_RUN_ID"] = str(counter)
    suite = unittest.TestSuite(
        unittest.TestLoader().discover(str(ROOT / "tests" / LAYERS[layer]), pattern="test_*.py")
        for layer in selected
    )
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    print(stream.getvalue())
    failed_methods = {
        getattr(test, "test_case", test).id() for test, _ in [*result.failures, *result.errors]
    }
    evidence = {
        "scope": "Synthetic persistence and existing core; no protected runtime",
        "command": "python scripts/run_slice02_tests.py " + " ".join(sys.argv[1:]),
        "suite": args.suite,
        "python": platform.python_version(),
        "platform": sys.platform,
        "versions": {name: version(name) for name in ("SQLAlchemy", "alembic", "psycopg")},
        "testsRun": result.testsRun,
        "testsPassed": max(0, result.testsRun - len(failed_methods) - len(result.skipped)),
        "failedTestMethods": sorted(failed_methods),
        "failures": [(str(test), error) for test, error in result.failures],
        "errors": [(str(test), error) for test, error in result.errors],
        "skipped": [(str(test), reason) for test, reason in result.skipped],
        "successful": result.wasSuccessful(),
        "postgresqlReadiness": "Not evaluated"
        if "postgresql" not in selected or result.skipped
        else ("Integration suite executed" if result.wasSuccessful() else "Blocked"),
        "exitCode": 0 if result.wasSuccessful() else 1,
        "output": stream.getvalue(),
    }
    output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
