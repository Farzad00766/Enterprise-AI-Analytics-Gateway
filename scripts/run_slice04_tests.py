"""Current Slice 04 evidence without overwriting historical test reports."""

import argparse
import io
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgresql", action="store_true")
    parser.add_argument("--suite", choices=("all", "access", "postgresql"), default="access")
    parser.add_argument("--output", default="docs/slice-04-test-results.json")
    args = parser.parse_args()
    for key in (
        "EAAG_SLICE02_RUN_POSTGRESQL",
        "EAAG_SLICE03_RUN_POSTGRESQL",
        "EAAG_SLICE04_RUN_POSTGRESQL",
    ):
        os.environ.pop(key, None)
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = (
        "docs/slice-04-password-regression-benchmark.json"
    )
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith("slice-04-"):
        parser.error("Separate Slice04 evidence required")
    if args.postgresql:
        for key in (
            "EAAG_SLICE02_RUN_POSTGRESQL",
            "EAAG_SLICE03_RUN_POSTGRESQL",
            "EAAG_SLICE04_RUN_POSTGRESQL",
        ):
            os.environ[key] = "1"
        counter = ROOT / ".slice02-test/run-counter"
        number = int(counter.read_text()) + 1
        counter.write_text(str(number))
        os.environ["EAAG_SLICE02_RUN_ID"] = str(number)
    sys.path[:0] = [str(ROOT / "tests/unit"), str(ROOT / "tests/repository")]
    paths = ["access"] if args.suite == "access" else ["integration/access"]
    if args.suite == "all":
        paths = [
            "unit",
            "architecture",
            "parity",
            "contract",
            "persistence",
            "repository",
            "identity",
            "integration/persistence",
            "integration/identity",
            "access",
            "integration/access",
        ]
    suite = unittest.TestSuite(
        unittest.TestLoader().discover(str(ROOT / "tests" / path)) for path in paths
    )
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    failed = {getattr(t, "test_case", t).id() for t, _ in [*result.errors, *result.failures]}
    data = {
        "command": "python scripts/run_slice04_tests.py " + " ".join(sys.argv[1:]),
        "scope": "Isolated candidates, not final authorization",
        "testsRun": result.testsRun,
        "testsPassed": result.testsRun - len(failed) - len(result.skipped),
        "failures": [(str(t), e) for t, e in result.failures],
        "errors": [(str(t), e) for t, e in result.errors],
        "skipped": [(str(t), r) for t, r in result.skipped],
        "exitCode": int(not result.wasSuccessful()),
        "output": stream.getvalue(),
    }
    output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(
        f"Ran {result.testsRun}; passed {data['testsPassed']}; "
        f"failed methods {len(failed)}; skipped {len(result.skipped)}"
    )
    if failed:
        print("\n".join(sorted(failed)))
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
