"""Discover the published population and run only offline Slice 07 regression."""

import argparse
import ast
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from run_slice051_tests import OFFLINE, leaves
from run_slice06_tests import AUDIT, POSTGRESQL_DIRS

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "docs/slice-07-prechange.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SafeResult(unittest.TextTestResult):
    def _exc_info_to_string(self, err, test):
        return "Test failure details omitted from evidence"


def suites(directories):
    return list(
        leaves(
            unittest.TestSuite(
                unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in directories
            )
        )
    )


def population(tests):
    identifiers = [test.id() for test in tests]
    if not identifiers or len(set(identifiers)) != len(identifiers):
        raise ValueError("duplicate-or-empty-discovery")
    if any(not identifier.startswith("test_") for identifier in identifiers):
        raise ValueError("invalid-test-discovery")
    return sorted(identifiers)


def tests_report(scratch, baseline, *, focused):
    for key in list(os.environ):
        if key.startswith("EAAG_SLICE") and key.endswith("_RUN_POSTGRESQL"):
            del os.environ[key]
    os.environ.pop("EAAG_AUDIT_FIXTURES_AUTHORIZED", None)
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = (
        (scratch / "benchmark.tmp").relative_to(ROOT).as_posix()
    )
    sys.path[:0] = [
        str(ROOT / p)
        for p in (
            "packages/domain/src",
            "packages/application/src",
            "packages/persistence/src",
            "packages/identity-adapters/src",
            "packages/policy-engine/src",
            "apps/control-plane/src",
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
    historical = suites(OFFLINE + ["policy"] + AUDIT)
    new = suites(["secrets"])
    postgres = population(suites(POSTGRESQL_DIRS + ["integration/audit_lease"]))
    offline, new_ids = population(historical), population(new)
    if (
        offline != sorted(baseline["offlineIds"])
        or postgres != sorted(baseline["postgresqlIds"])
        or set(offline) & set(postgres)
        or set(new_ids) & set(offline + postgres)
    ):
        raise ValueError("historical-test-identifier-mismatch")
    executed = new if focused else historical + new
    expected = frozenset(population(executed))
    with (
        open(os.devnull, "w", encoding="utf-8") as sink,
        redirect_stdout(sink),
        redirect_stderr(sink),
    ):
        result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=SafeResult).run(
            unittest.TestSuite(executed)
        )

    def ids(entries):
        return [
            label
            if (label := getattr(test, "test_case", test).id()) in expected
            else "class-fixture-or-unclassified-test"
            for test, _ in entries
        ]

    failures, errors, skipped = ids(result.failures), ids(result.errors), ids(result.skipped)
    passed = result.wasSuccessful() and not skipped and result.testsRun == len(expected)
    return {
        "historicalOfflineIds": offline,
        "newOfflineIds": new_ids,
        "unexecutedPostgresqlIds": postgres,
        "executedSuiteIds": sorted(expected),
        "testsRun": result.testsRun,
        "testsPassed": result.testsRun - len(set(failures + errors + skipped) & expected),
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "passed": passed,
    }


def quality(sources):
    candidates = [path.relative_to(ROOT).as_posix() for path in sources if path.suffix == ".py"]
    app_sources = [path for path in candidates if path.startswith("packages/")]
    commands = {
        "architecture": ["-B", "scripts/check_import_boundaries.py"],
        "repositoryLint": ["-m", "ruff", "check", "--output-format=json", "."],
        "candidateLint": ["-m", "ruff", "check", *candidates],
        "repositoryFormat": ["-m", "ruff", "format", "--check", "."],
        "candidateFormat": ["-m", "ruff", "format", "--check", *candidates],
        "repositoryTypes": ["-m", "mypy"],
        "candidateTypes": ["-m", "mypy", "--follow-imports=silent", *app_sources],
    }
    results = {}
    for name, command in commands.items():
        run = subprocess.run(
            [sys.executable, *command], cwd=ROOT, capture_output=True, text=True, check=False
        )
        result = {"command": ["python", *command], "exitCode": run.returncode}
        if name == "architecture":
            result.update(json.loads(run.stdout))
        if name == "repositoryLint":
            diagnostics = json.loads(run.stdout)
            result["diagnosticCount"] = len(diagnostics)
            result["diagnosticPaths"] = sorted(
                {Path(item["filename"]).relative_to(ROOT).as_posix() for item in diagnostics}
            )
        if name == "repositoryFormat":
            result["paths"] = re.findall(r"^Would reformat: (.+)$", run.stdout + run.stderr, re.M)
        if name == "repositoryTypes":
            result["paths"] = sorted(
                set(re.findall(r"^([^:\n]+):\d+: error:", run.stdout + run.stderr, re.M))
            )
        results[name] = result
    gate = ["architecture", "candidateLint", "candidateFormat", "candidateTypes"]
    return {
        "checks": results,
        "passed": all(results[name]["exitCode"] == 0 for name in gate),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=("focused", "offline", "foundation", "quality"), required=True
    )
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[a-z][a-z0-9-]{0,40}", args.tag) is None:
        parser.error("Choose a fresh canonical tag")
    output = ROOT / f"docs/slice-07-{args.stage}-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as temp:
        scratch = Path(temp)
        baseline = decode_json(BASELINE.read_bytes())
        report = {
            "stage": args.stage,
            "command": ["python", "-B", "scripts/run_slice07_offline.py", *sys.argv[1:]],
            "python": platform.python_version(),
            "interpreter": Path(sys.executable).relative_to(ROOT).as_posix(),
            "platform": sys.platform,
            "preChangeInventorySha256": digest(BASELINE),
            "postgresqlFixturesAuthorized": False,
            "postgresqlTestsExecuted": False,
            "productionExecuted": False,
            "limitations": [
                "Synthetic permits and volatile audit only",
                "No provider, database or production enablement validation",
            ],
        }
        try:
            fingerprints = baseline["fingerprints"]
            report["historicalFingerprintSets"] = list(fingerprints)
            for label, paths in fingerprints.items():
                for name, old_sha in paths.items():
                    if label == "sourceBindings" and name == "pyproject.toml":
                        continue
                    if digest(ROOT / name) != old_sha:
                        raise ValueError("protected-baseline-fingerprint-mismatch")
            sources = [ROOT / "pyproject.toml", Path(__file__)]
            for directory in (
                "packages/domain/src/eaag_domain/secrets",
                "packages/application/src/eaag_application/secrets",
                "tests/secrets",
            ):
                sources.extend((ROOT / directory).glob("*.py"))
            sources.append(ROOT / "packages/application/src/eaag_application/testing/secrets.py")
            report["sourceFingerprints"] = {
                path.relative_to(ROOT).as_posix(): digest(path) for path in sorted(sources)
            }
            report["historicalSourceMapping"] = {
                "pyproject.toml": {
                    "historical": fingerprints["sourceBindings"]["pyproject.toml"],
                    "current": report["sourceFingerprints"]["pyproject.toml"],
                    "reason": "Package registration and lint coverage for Slice 07",
                },
            }
            for path in sources:
                if path.suffix == ".py":
                    ast.parse(path.read_bytes(), filename=path.relative_to(ROOT).as_posix())
            report["candidateSyntaxPassed"] = True
            if args.stage == "foundation":
                staged = scratch / "foundation.tmp"
                command = [
                    sys.executable,
                    "-B",
                    "scripts/validate_foundation.py",
                    "--require-jsonschema",
                    "--require-openapi",
                    "--output",
                    staged.relative_to(ROOT).as_posix(),
                ]
                run = subprocess.run(command, cwd=ROOT, capture_output=True, check=False)
                foundation = decode_json(staged.read_bytes())
                report["foundationCommand"] = ["python", *command[1:]]
                report["foundationExitCode"] = run.returncode
                report["passed"] = (
                    run.returncode == 0 and foundation["passed"] and not foundation["warnings"]
                )
                publish_bytes(companion, staged.read_bytes())
            elif args.stage == "quality":
                report.update(quality(sources))
            else:
                report.update(tests_report(scratch, baseline, focused=args.stage == "focused"))
                benchmark = scratch / "benchmark.tmp"
                if benchmark.is_file():
                    publish_bytes(companion, benchmark.read_bytes())
            if companion.is_file():
                report["companionSha256"] = digest(companion)
        except Exception as error:
            report["passed"] = False
            report["harnessFailureType"] = type(error).__name__
        report["exitCode"] = int(not report["passed"])
        publish_json(output, report)
    print(f"{output.relative_to(ROOT).as_posix()} exit={report['exitCode']}")
    return report["exitCode"]


if __name__ == "__main__":
    sys.exit(main())
