"""Offline execution/discovery or separately authorized corrected PostgreSQL regression."""

import argparse
import io
import json
import os
import platform
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from audit_lease_evidence import publish_bytes, publish_json, reserve
from run_slice051_tests import OFFLINE, leaves
from run_slice06_tests import AUDIT, AUDIT_DB, POSTGRESQL_DIRS, ROOT

LEASE_DB = ["integration/audit_lease"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=("offline", "architecture", "parity", "lease", "integration", "postgresql", "all"),
        required=True,
    )
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--postgresql", action="store_true")
    parser.add_argument("--authorize-fixtures", action="store_true")
    parser.add_argument("--reviewed")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if (
        output.parent != ROOT / "docs"
        or not output.name.startswith("slice-06-3-")
        or output.suffix != ".json"
    ):
        parser.error("Fresh docs/slice-06-3-*.json required")
    benchmark = output.with_name(output.stem + "-password-benchmark.json")
    with reserve(output, benchmark):
        with TemporaryDirectory(prefix=".slice063-tests-", dir=output.parent) as scratch:
            return run_suite(parser, args, output, benchmark, Path(scratch) / "benchmark.tmp")


def run_suite(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    output: Path,
    benchmark: Path,
    staged_benchmark: Path,
) -> int:
    for key in list(os.environ):
        if key.startswith("EAAG_SLICE") and key.endswith("_RUN_POSTGRESQL"):
            os.environ.pop(key)
    os.environ.pop("EAAG_AUDIT_FIXTURES_AUTHORIZED", None)
    database_suite = args.suite in {"lease", "integration", "postgresql", "all"}
    if args.postgresql and (not database_suite or not args.authorize_fixtures or not args.reviewed):
        parser.error("Explicit corrected suite, fixture consent and reviewed predecessor required")
    if args.suite in {"lease", "integration", "postgresql"} and not (
        args.postgresql or args.discover_only
    ):
        parser.error("Database suite requires user opt-in")
    if args.postgresql and not args.discover_only:
        from audit_lease_validation import reviewed

        stage = {
            "lease": "lease",
            "integration": "audit",
            "postgresql": "postgresql",
            "all": "combined",
        }[args.suite]
        reviewed(args.reviewed, stage)
        for prefix in ("02", "03", "04", "041", "051", "0521", "06", "063"):
            os.environ[f"EAAG_SLICE{prefix}_RUN_POSTGRESQL"] = "1"
        os.environ["EAAG_AUDIT_FIXTURES_AUTHORIZED"] = "1"
        counter = ROOT / ".slice02-test/run-counter"
        number = int(counter.read_text()) + 1
        counter.write_text(str(number))
        os.environ["EAAG_SLICE02_RUN_ID"] = str(number)
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = staged_benchmark.relative_to(ROOT).as_posix()
    sys.path[:0] = [
        str(ROOT / p)
        for p in (
            "packages/policy-engine/src",
            "tests/unit",
            "tests/repository",
            "tests/context",
            "tests/policy",
            "tests/audit",
            "tests/integration/coordination",
            "tests/integration/context",
            "tests/integration/audit",
            "tests/integration/audit_lease",
            "tests/integration/policy",
        )
    ]
    offline = OFFLINE + ["policy"] + AUDIT
    paths = {
        "offline": offline,
        "architecture": ["architecture"],
        "parity": ["contract", "parity", "policy", "audit"],
        "lease": LEASE_DB,
        "integration": AUDIT_DB + LEASE_DB,
        "postgresql": POSTGRESQL_DIRS + LEASE_DB,
        "all": offline
        + (POSTGRESQL_DIRS + LEASE_DB if args.postgresql or args.discover_only else []),
    }[args.suite]
    tests = list(
        leaves(
            unittest.TestSuite(
                unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in paths
            )
        )
    )
    if args.suite == "lease":
        tests = [t for t in tests if t.__class__.__name__ == "AuditLeasePostgresTests"]
    ids = [t.id() for t in tests]
    if not ids or len(ids) != len(set(ids)) or any("unittest.loader._FailedTest" in i for i in ids):
        parser.error("Empty/duplicate/import-failed discovery")
    report: dict[str, Any] = {
        "discoveredTestIds": ids,
        "testsRun": 0,
        "postgresqlTestsExecuted": False,
        "scope": "discovery only" if args.discover_only else "offline execution",
    }
    code = 0
    if not args.discover_only:
        from slice051_diagnostics import DiagnosticResult

        def result_factory(stream: Any, descriptions: bool, verbosity: int) -> DiagnosticResult:
            return DiagnosticResult(stream, descriptions, verbosity, known_ids=set(ids))

        result = unittest.TextTestRunner(
            stream=io.StringIO(), verbosity=2, resultclass=result_factory
        ).run(unittest.TestSuite(tests))

        def safe_id(test: unittest.TestCase) -> str:
            parent = getattr(test, "test_case", test)
            value = parent.id() if isinstance(parent, unittest.TestCase) else "unclassified"
            return value if value in ids else "class-fixture-or-unclassified-test"

        failed = {safe_id(t) for t, _ in [*result.errors, *result.failures]}
        code = int(not result.wasSuccessful() or bool(result.skipped))
        report.update(
            testsRun=result.testsRun,
            testsPassed=max(0, result.testsRun - len(failed & set(ids)) - len(result.skipped)),
            failures=[(safe_id(t), "assertion-failed") for t, _ in result.failures],
            errors=[(safe_id(t), "execution-failed-inspect-locally") for t, _ in result.errors],
            skipped=[(safe_id(t), "skipped-not-accepted") for t, _ in result.skipped],
            safeDiagnostics=result.records if isinstance(result, DiagnosticResult) else [],
            leaseDiagnostics={
                t.id(): t.leaseDiagnostics for t in tests if hasattr(t, "leaseDiagnostics")
            },
            postgresqlTestsExecuted=args.postgresql,
            scope="user corrected PostgreSQL" if args.postgresql else "offline execution only",
        )
    if args.postgresql and not args.discover_only:
        from audit_lease_validation import fingerprints

        report["sources"] = fingerprints()
    report.update(
        exitCode=code,
        command="scripts/run_slice063_tests.py " + " ".join(sys.argv[1:]),
        environment={"python": platform.python_version(), "platform": sys.platform},
    )
    if staged_benchmark.exists():
        publish_bytes(benchmark, staged_benchmark.read_bytes())
    publish_json(output, report)
    print(
        json.dumps({k: report[k] for k in ("testsRun", "testsPassed", "exitCode") if k in report})
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
