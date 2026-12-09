"""Fresh Slice05.1 evidence; no database suite runs without explicit user opt-in."""

import argparse
import io
import json
import os
import platform
import sys
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OFFLINE = [
    "unit",
    "architecture",
    "parity",
    "contract",
    "persistence",
    "repository",
    "identity",
    "access",
    "coordination",
    "context",
]
DATABASE = [
    "integration/persistence",
    "integration/identity",
    "integration/access",
    "integration/coordination",
    "integration/context",
]


def leaves(group: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for item in group:
        if isinstance(item, unittest.TestSuite):
            yield from leaves(item)
        elif isinstance(item, unittest.TestCase):
            yield item


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=("offline", "context", "postgresql", "all", "architecture", "parity"),
        default="context",
    )
    parser.add_argument("--postgresql", action="store_true")
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument(
        "--diagnostics", action="store_true", help="Opt-in allowlisted test diagnostics"
    )
    parser.add_argument("--test", action="append", default=[])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if (
        output.parent != ROOT / "docs"
        or not output.name.startswith("slice-05-1-")
        or output.exists()
    ):
        parser.error("Choose a fresh docs/slice-05-1-*.json output")
    if args.suite == "postgresql" and not args.postgresql and not args.discover_only:
        parser.error("PostgreSQL suite requires explicit --postgresql")
    if args.postgresql and args.suite not in {"postgresql", "all"}:
        parser.error("Database opt-in applies only to postgresql/all suites")
    for key in (
        "EAAG_SLICE02_RUN_POSTGRESQL",
        "EAAG_SLICE03_RUN_POSTGRESQL",
        "EAAG_SLICE04_RUN_POSTGRESQL",
        "EAAG_SLICE041_RUN_POSTGRESQL",
        "EAAG_SLICE051_RUN_POSTGRESQL",
    ):
        os.environ.pop(key, None)
        if args.postgresql:
            os.environ[key] = "1"
    benchmark = output.with_name(output.stem + "-password-benchmark.json")
    if benchmark.exists():
        parser.error("Benchmark exists; use fresh output")
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = benchmark.relative_to(ROOT).as_posix()
    if args.postgresql and not args.discover_only:
        counter = ROOT / ".slice02-test/run-counter"
        number = int(counter.read_text()) + 1
        counter.write_text(str(number))
        os.environ["EAAG_SLICE02_RUN_ID"] = str(number)
    sys.path[:0] = [
        str(ROOT / "tests/unit"),
        str(ROOT / "tests/repository"),
        str(ROOT / "tests/integration/coordination"),
        str(ROOT / "tests/integration/context"),
    ]
    paths = {
        "offline": OFFLINE,
        "context": ["context"],
        "postgresql": ["integration/context"],
        "all": OFFLINE + (DATABASE if args.postgresql or args.discover_only else []),
        "architecture": ["architecture"],
        "parity": ["parity", "context"],
    }[args.suite]
    tests = list(
        leaves(
            unittest.TestSuite(
                unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in paths
            )
        )
    )
    if args.test:
        tests = [test for test in tests if test.id().rsplit(".", 1)[-1] in args.test]
        if {test.id().rsplit(".", 1)[-1] for test in tests} != set(args.test):
            parser.error("Test not discovered")
    ids = [test.id() for test in tests]
    if len(ids) != len(set(ids)):
        parser.error("Duplicate test IDs")
    if any(test.id().startswith("unittest.loader._FailedTest.") for test in tests):
        parser.error("Test import failed; inspect imports locally before execution")
    if args.discover_only:
        output.write_text(
            json.dumps(
                {
                    "scope": "Discovery only; no tests, fixtures or DB connections executed",
                    "discoveredTestIds": ids,
                    "testsRun": 0,
                    "postgresqlValidation": "pending",
                },
                indent=2,
            )
            + "\n"
        )
        print(f"Discovered {len(ids)} tests; executed zero")
        return 0
    stream = io.StringIO()
    diagnostic_result = None
    if args.diagnostics:
        from slice051_diagnostics import DiagnosticResult

        def result_factory(stream: Any, descriptions: bool, verbosity: int) -> DiagnosticResult:
            return DiagnosticResult(stream, descriptions, verbosity, known_ids=set(ids))

        diagnostic_result = unittest.TextTestRunner(
            stream=stream, verbosity=2, resultclass=result_factory
        ).run(unittest.TestSuite(tests))
        result = diagnostic_result
    else:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.TestSuite(tests))

    def safe_id(test: unittest.TestCase) -> str:
        candidate = getattr(test, "test_case", None)
        parent = candidate if isinstance(candidate, unittest.TestCase) else test
        value = parent.id()
        return value if value in ids else "class-fixture-or-unclassified-test"

    failed = {safe_id(test) for test, _ in [*result.errors, *result.failures]}
    report: dict[str, object] = {
        "command": str(Path(sys.executable))
        + " scripts/run_slice051_tests.py "
        + " ".join(sys.argv[1:]),
        "environment": {"python": platform.python_version(), "platform": sys.platform},
        "testsRun": result.testsRun,
        "testsPassed": max(0, result.testsRun - len(failed & set(ids)) - len(result.skipped)),
        "discoveredTestIds": ids,
        "failures": [(safe_id(t), "Assertion failed; inspect locally") for t, _ in result.failures],
        "errors": [(safe_id(t), "Execution error; inspect locally") for t, _ in result.errors],
        "skipped": [(safe_id(t), "Skipped; inspect locally") for t, _ in result.skipped],
        "exitCode": int(not result.wasSuccessful()),
        "output": (
            "Raw traceback output withheld: driver diagnostics may contain credential bindings. "
            "See test identifiers and sanitized failure categories."
        ),
        "scope": "Isolated context inputs only; no policy Allow or production authorization",
    }
    if args.diagnostics and isinstance(diagnostic_result, DiagnosticResult):
        report["safeDiagnostics"] = diagnostic_result.records
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"Ran {result.testsRun}; passed {report['testsPassed']}; "
        f"failed {len(failed)}; skipped {len(result.skipped)}"
    )
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
