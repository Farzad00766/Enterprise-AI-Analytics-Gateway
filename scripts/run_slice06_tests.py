"""Offline Slice06 audit runner. Discovery may list DB tests; execution never enables them."""

import argparse
import io
import json
import os
import platform
import re
import sys
import unittest
from pathlib import Path
from typing import Any

from run_slice051_tests import DATABASE, OFFLINE, leaves

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ["audit"]
AUDIT_DB = ["integration/audit"]
POSTGRESQL_DIRS = DATABASE + ["integration/policy"] + AUDIT_DB


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=(
            "baseline",
            "offline",
            "audit",
            "architecture",
            "parity",
            "all",
            "postgresql",
            "integration",
        ),
        default="audit",
    )
    parser.add_argument("--discover-only", action="store_true")
    parser.add_argument("--postgresql", action="store_true")
    parser.add_argument("--authorize-fixtures", action="store_true")
    parser.add_argument("--reviewed", help="Reviewed Slice06.2 post-migration verification tag")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if output.parent != ROOT / "docs" or not output.name.startswith("slice-06-"):
        parser.error("Fresh docs/slice-06-*.json required")
    benchmark = output.with_name(output.stem + "-password-benchmark.json")
    if output.exists() or benchmark.exists():
        parser.error("Evidence already exists")
    if args.postgresql and args.suite not in {"all", "postgresql", "integration"}:
        parser.error("Database opt-in applies only to explicit user database suites")
    if (
        args.suite in {"postgresql", "integration"}
        and not args.postgresql
        and not args.discover_only
    ):
        parser.error("Explicit --postgresql required")
    for key in list(os.environ):
        if key.startswith("EAAG_SLICE") and key.endswith("_RUN_POSTGRESQL"):
            os.environ.pop(key)
    if args.postgresql and not args.discover_only:
        if not args.authorize_fixtures:
            parser.error("Explicit synthetic fixture mutation authorization required")
        from audit_validation import fingerprints

        if args.reviewed is None or re.fullmatch(r"[a-z][a-z0-9-]{0,47}", args.reviewed) is None:
            parser.error("Reviewed post-migration evidence required")
        prior = json.loads((ROOT / f"docs/slice-06-2-user-{args.reviewed}.json").read_text())
        if (
            not prior.get("passed")
            or prior.get("stage") != "verify"
            or prior.get("sources") != fingerprints()
        ):
            parser.error("Database evidence/source mismatch; stop for review")
        for prefix in ("02", "03", "04", "041", "051", "0521", "06"):
            os.environ[f"EAAG_SLICE{prefix}_RUN_POSTGRESQL"] = "1"
        os.environ["EAAG_AUDIT_FIXTURES_AUTHORIZED"] = "1"
        counter = ROOT / ".slice02-test/run-counter"
        number = int(counter.read_text()) + 1
        counter.write_text(str(number))
        os.environ["EAAG_SLICE02_RUN_ID"] = str(number)
    else:
        os.environ.pop("EAAG_AUDIT_FIXTURES_AUTHORIZED", None)
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = benchmark.relative_to(ROOT).as_posix()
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
            "tests/integration/policy",
        )
    ]
    paths = {
        "baseline": OFFLINE + ["policy"],
        "offline": OFFLINE + ["policy"] + AUDIT,
        "audit": AUDIT,
        "architecture": ["architecture"],
        "parity": ["contract", "parity", "policy", "audit"],
        "all": OFFLINE + ["policy"] + AUDIT,
        "postgresql": POSTGRESQL_DIRS,
        "integration": AUDIT_DB,
    }[args.suite]
    if (
        args.discover_only
        and args.suite in {"baseline", "offline", "all"}
        or (args.postgresql and args.suite == "all")
    ):
        paths = paths + POSTGRESQL_DIRS
    tests = list(
        leaves(
            unittest.TestSuite(
                unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in paths
            )
        )
    )
    ids = [t.id() for t in tests]
    if len(ids) != len(set(ids)) or any(i.startswith("unittest.loader._FailedTest") for i in ids):
        parser.error("Duplicate IDs or import failure; inspect locally")
    if args.discover_only:
        report: dict[str, Any] = {
            "testsRun": 0,
            "discoveredTestIds": ids,
            "scope": "Discovery only; no fixtures or DB execution",
        }
        code = 0
    else:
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
        code = int(not result.wasSuccessful())
        report = {
            "testsRun": result.testsRun,
            "testsPassed": max(0, result.testsRun - len(failed & set(ids)) - len(result.skipped)),
            "discoveredTestIds": ids,
            "failures": [
                (safe_id(t), "Assertion failed; inspect locally") for t, _ in result.failures
            ],
            "errors": [(safe_id(t), "Execution error; inspect locally") for t, _ in result.errors],
            "skipped": [(safe_id(t), "Skipped; inspect locally") for t, _ in result.skipped],
            "safeDiagnostics": result.records if isinstance(result, DiagnosticResult) else [],
            "exitCode": code,
            "scope": "Isolated audit foundation; user PostgreSQL opt-in=" + str(args.postgresql),
        }
    report.update(
        command="scripts/" + Path(sys.argv[0]).name + " " + " ".join(sys.argv[1:]),
        environment={"python": platform.python_version(), "platform": sys.platform},
    )
    if args.postgresql and not args.discover_only:
        report["sources"] = fingerprints()
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps({k: report[k] for k in ("testsRun", "testsPassed", "exitCode") if k in report})
    )
    return code


if __name__ == "__main__":
    sys.exit(main())
