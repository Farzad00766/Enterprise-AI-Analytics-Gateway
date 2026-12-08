"""Separate Slice04.1 evidence; database execution requires explicit user opt-in."""

import argparse
import io
import json
import os
import sys
import unittest
from collections.abc import Iterator
from contextlib import nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgresql", action="store_true")
    parser.add_argument("--suite", choices=("unit", "postgresql", "all"), default="unit")
    parser.add_argument("--output", default="docs/slice-04-1-unit-results.json")
    parser.add_argument(
        "--test",
        action="append",
        default=[],
        help="Select discovered test method names; repeat for several methods",
    )
    parser.add_argument(
        "--diagnostics",
        action="store_true",
        help="Opt-in allowlisted SQLSTATE/category facts, never raw driver errors",
    )
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith("slice-04-1-"):
        parser.error("Separate Slice04.1 evidence required")
    if output.exists():
        parser.error("Evidence already exists; choose a fresh --output path")
    for key in (
        "EAAG_SLICE02_RUN_POSTGRESQL",
        "EAAG_SLICE03_RUN_POSTGRESQL",
        "EAAG_SLICE04_RUN_POSTGRESQL",
        "EAAG_SLICE041_RUN_POSTGRESQL",
    ):
        os.environ.pop(key, None)
        if args.postgresql:
            os.environ[key] = "1"
    benchmark = output.with_name(output.stem + "-password-benchmark.json")
    if benchmark.exists():
        parser.error("Benchmark evidence already exists; choose a fresh --output path")
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = benchmark.relative_to(ROOT).as_posix()
    if args.postgresql:
        counter = ROOT / ".slice02-test/run-counter"
        number = int(counter.read_text()) + 1
        counter.write_text(str(number))
        os.environ["EAAG_SLICE02_RUN_ID"] = str(number)
    sys.path[:0] = [str(ROOT / "tests/unit"), str(ROOT / "tests/repository")]
    paths = ["coordination"]
    if args.suite == "postgresql":
        paths = ["integration/coordination"]
    elif args.suite == "all":
        paths = [
            "unit",
            "architecture",
            "parity",
            "contract",
            "persistence",
            "repository",
            "identity",
            "access",
            "coordination",
        ]
        if args.postgresql:
            paths += [
                "integration/persistence",
                "integration/identity",
                "integration/access",
                "integration/coordination",
            ]
    suite = unittest.TestSuite(
        unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in paths
    )
    if args.test:

        def leaf_tests(group: unittest.TestSuite) -> Iterator[unittest.TestCase]:
            for item in group:
                if isinstance(item, unittest.TestSuite):
                    yield from leaf_tests(item)
                elif isinstance(item, unittest.TestCase):
                    yield item

        selected = [test for test in leaf_tests(suite) if test.id().rsplit(".", 1)[-1] in args.test]
        if {test.id().rsplit(".", 1)[-1] for test in selected} != set(args.test):
            parser.error("Requested test method not discovered; no tests executed")
        suite = unittest.TestSuite(selected)
    stream = io.StringIO()
    from eaag_persistence.diagnostics import capture_test_failures

    with capture_test_failures() if args.diagnostics else nullcontext([]) as diagnostics:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    failed = {getattr(t, "test_case", t).id() for t, _ in [*result.errors, *result.failures]}
    data = {
        "command": "python scripts/run_slice041_tests.py " + " ".join(sys.argv[1:]),
        "testsRun": result.testsRun,
        "testsPassed": result.testsRun - len(failed) - len(result.skipped),
        "failures": [(str(t), e) for t, e in result.failures],
        "errors": [(str(t), e) for t, e in result.errors],
        "skipped": [(str(t), r) for t, r in result.skipped],
        "exitCode": int(not result.wasSuccessful()),
        "output": stream.getvalue(),
        "scope": "Isolated evidence; not production authorization",
        "safeDatabaseDiagnostics": diagnostics,
    }
    output.write_text(json.dumps(data, indent=2) + "\n")
    print(
        f"Ran {result.testsRun}; passed {data['testsPassed']}; "
        f"failed {len(failed)}; skipped {len(result.skipped)}"
    )
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
