"""Run old and new unittest layers without replacing the existing contract suite."""

import argparse
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYERS = ("unit", "architecture", "parity", "contract")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("all", *LAYERS), default="all")
    parser.add_argument("--output", default="docs/slice-01-test-results.json")
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith("slice-01-"):
        parser.error("Evidence must be a slice-01-* file in docs; preserve historical reports")
    selected = LAYERS if args.suite == "all" else (args.suite,)
    suite = unittest.TestSuite(
        unittest.TestLoader().discover(str(ROOT / "tests" / layer), pattern="test_*.py")
        for layer in selected
    )
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    text = stream.getvalue()
    print(text)
    output.write_text(
        json.dumps(
            {
                "scope": "Isolated domain/fake adapters and structural checks; no enabled service",
                "suite": args.suite,
                "testsRun": result.testsRun,
                "failures": [(str(test), error) for test, error in result.failures],
                "errors": [(str(test), error) for test, error in result.errors],
                "skipped": [(str(test), reason) for test, reason in result.skipped],
                "passed": result.wasSuccessful(),
                "output": text,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
