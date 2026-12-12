"""Source-bound Slice 07.2.1 offline validation; never executes PostgreSQL tests."""

import argparse
import ast
import io
import os
import platform
import subprocess
import sys
import unittest
from collections import Counter
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from importlib.metadata import version
from tempfile import TemporaryDirectory

from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from run_slice07_offline import (
    AUDIT,
    OFFLINE,
    POSTGRESQL_DIRS,
    SafeResult,
    digest,
    population,
    suites,
)
from run_slice071_handoff import TAG
from run_slice071_offline import ROOT
from slice071_quality import compare

EVIDENCE = ROOT / "docs/slice-07-2-1-prechange.json"
ORIGINAL = ROOT / "docs/slice-07-2-validation-inventory.json"
IMMEDIATE = "4361dbe02083485506a884c0c11ccb21b8d6275d94cd714229fc22520ad89d44"
BENCHMARK = "docs/slice-03-password-benchmark.json"
OFFLINE_DIRS = OFFLINE + ["policy"] + AUDIT + ["secrets"]
PG_DIRS = POSTGRESQL_DIRS + ["integration/audit_lease", "integration/secrets"]


def git(*args):
    # Explicit child environment preserves empty values in Windows process config.
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, stderr=subprocess.PIPE, env=dict(os.environ)
    ).decode("utf-8")


@contextmanager
def preserve_git_process_configuration():
    # Older tests exercise child-process Git overrides. Restore the invoking
    # process's injected settings before source and evidence readback.
    prefix = "GIT_CONFIG_"
    original = {key: os.environ[key] for key in os.environ if key.startswith(prefix)}
    try:
        yield
    finally:
        for key in list(os.environ):
            if key.startswith(prefix) and key not in original:
                del os.environ[key]
        os.environ.update(original)


def verify_inputs():
    baseline = decode_json(EVIDENCE.read_bytes())
    if digest(ORIGINAL) != IMMEDIATE or baseline["immediateSha256"] != IMMEDIATE:
        raise ValueError("immediate-inventory-fingerprint-mismatch")
    if git("diff", "--cached", "--name-only") or git(
        "rev-parse", "HEAD", "HEAD^{tree}"
    ).splitlines() != [baseline["published"]["commit"], baseline["published"]["tree"]]:
        raise ValueError("published-baseline-mismatch")
    for path, expected in baseline["protected"].items():
        if digest(ROOT / path) != expected:
            raise ValueError("protected-artifact-fingerprint-mismatch")
    if any(
        digest(ROOT / path) != expected
        for path, expected in baseline["worktreeBindings"].items()
        if path.startswith("docs/") and path.endswith(".json")
    ):
        raise ValueError("immediate-evidence-fingerprint-mismatch")
    files = set(
        filter(
            None,
            (
                git("diff", "--name-only", "-z")
                + git("ls-files", "--others", "--exclude-standard", "-z")
            ).split("\0"),
        )
    )
    sources = {
        path: digest(ROOT / path)
        for path in sorted(files)
        if path.endswith((".py", ".sql", ".toml"))
        or path.startswith(("schemas/", "examples/", "infrastructure/database/testing/"))
    }
    return baseline, sources


@contextmanager
def benchmark_output(scratch):
    destination = scratch / "benchmark.tmp"
    if not destination.resolve().is_relative_to((ROOT / "docs").resolve()) or destination.exists():
        raise ValueError("fresh-isolated-benchmark-output-required")
    key = "EAAG_PASSWORD_BENCHMARK_OUTPUT"
    previous = os.environ.get(key)
    os.environ[key] = destination.relative_to(ROOT).as_posix()
    try:
        yield destination
    finally:
        if previous is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = previous


def run_population(tests, *, race_diagnostics=None, bounded_diagnostics=False):
    ids = population(tests)
    outcomes = {}
    if bounded_diagnostics:
        from slice051_diagnostics import DiagnosticResult

        class Result(DiagnosticResult, SafeResult):
            def __init__(self, stream, descriptions, verbosity):
                super().__init__(stream, descriptions, verbosity, known_ids=set(ids))
    else:
        Result = SafeResult

    class EvidenceResult(Result):
        def addSuccess(self, test):
            super().addSuccess(test)
            outcomes[test.id()] = "passed"

        def addFailure(self, test, err):
            super().addFailure(test, err)
            outcomes[test.id()] = "failed"
            self.observe_race(test, err)

        def addError(self, test, err):
            super().addError(test, err)
            outcomes.setdefault(test.id(), "error")
            self.observe_race(test, err)

        def observe_race(self, test, err):
            if race_diagnostics is not None:
                from slice0723_race import reporting

                reporting("test_error", test, err)

        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            outcomes[test.id()] = "skipped"

        def addSubTest(self, test, subtest, err):
            super().addSubTest(test, subtest, err)
            if err is not None:
                outcomes[test.id()] = (
                    "failed" if issubclass(err[0], test.failureException) else "error"
                )

    with (
        preserve_git_process_configuration(),
        open(os.devnull, "w", encoding="utf-8") as sink,
        redirect_stdout(sink),
        redirect_stderr(sink),
    ):
        raw = unittest.TextTestRunner(stream=io.StringIO(), resultclass=EvidenceResult).run(
            unittest.TestSuite(tests)
        )
    result = {
        "ids": ids,
        "outcomes": dict(sorted(outcomes.items())),
        "testsRun": raw.testsRun,
        "passedCount": list(outcomes.values()).count("passed"),
        "failures": len(raw.failures),
        "errors": len(raw.errors),
        "skips": len(raw.skipped),
        "passed": raw.wasSuccessful() and not raw.skipped and set(outcomes) == set(ids),
    }
    if bounded_diagnostics:
        result["safeDiagnostics"] = raw.records
    return result


def run_offline(baseline, scratch, companion):
    for key in list(os.environ):
        if key.startswith("EAAG_SLICE") and key.endswith("_RUN_POSTGRESQL"):
            del os.environ[key]
    os.environ.pop("EAAG_AUDIT_FIXTURES_AUTHORIZED", None)
    offline = suites(OFFLINE_DIRS)
    offline_ids, pg_ids = population(offline), population(suites(PG_DIRS))
    missing = (set(baseline["offlineIds"]) - set(offline_ids)) | (
        set(baseline["postgresqlIds"]) - set(pg_ids)
    )
    result = {
        "offlineIds": offline_ids,
        "postgresqlIds": pg_ids,
        "missing": sorted(missing),
        "newOfflineIds": sorted(set(offline_ids) - set(baseline["offlineIds"])),
        "newPostgresqlIds": sorted(set(pg_ids) - set(baseline["postgresqlIds"])),
        "duplicates": sorted(set(offline_ids) & set(pg_ids)),
    }
    if missing or result["duplicates"]:
        return {**result, "passed": False}
    with benchmark_output(scratch) as path:
        result.update(run_population(offline))
        if path.is_file():
            publish_bytes(companion, path.read_bytes())
    return result


def run_foundation(scratch, companion):
    target = scratch / "foundation.tmp"
    cmd = [
        "-B",
        "scripts/validate_foundation.py",
        "--require-jsonschema",
        "--require-openapi",
        "--output",
        target.relative_to(ROOT).as_posix(),
    ]
    proc = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, check=False)
    data = target.read_bytes()
    report = decode_json(data)
    publish_bytes(companion, data)
    return {
        "passed": proc.returncode == 0 and report["passed"] and not report["warnings"],
        "foundationExitCode": proc.returncode,
        "foundationCommand": ["python", *cmd],
    }


def run_quality(files):
    report = compare()
    # Line offsets can change in legitimately edited files. Reconcile diagnostic rules
    # and counts per file, while preserving the original per-location findings.
    initial = Counter(
        (i["tool"], i["baselinePath"], i["code"])
        for i in report["findings"]
        if i["equivalentBaselinePresence"]
    )
    current = Counter(
        (i["tool"], i["currentPath"], i["code"]) for i in report["findings"] if i["currentPresence"]
    )
    report["newByFileAndRule"] = [
        [*key, amount] for key, amount in sorted((current - initial).items())
    ]
    retained = {
        tool: sorted({path for (kind, path, code) in (initial & current) if kind == tool})
        for tool in ("ruff", "format")
    }
    report["retainedHistoricalQualityPaths"] = retained
    lint_files = [name for name in files if name != "tests/contract/test_hardening_contracts.py"]
    report["legacyPathOutsideRuffScope"] = "tests/contract/test_hardening_contracts.py"
    report["archiveLineEndingDifferences"] = sorted(
        {
            item["baselinePath"]
            for item in report["findings"]
            if item["baselineSha256"] and item["baselineSha256"] != item["archiveSha256"]
        }
    )
    cmds = {
        "architecture": ["-B", "scripts/check_import_boundaries.py"],
        "ruff": ["-m", "ruff", "check", *[n for n in lint_files if n not in retained["ruff"]]],
        "format": [
            "-m",
            "ruff",
            "format",
            "--check",
            *[n for n in lint_files if n not in retained["format"]],
        ],
        "types": [
            "-m",
            "mypy",
            "--follow-imports=silent",
            *(name for name in files if name.startswith("packages/")),
        ],
    }
    checks = {}
    for name, args in cmds.items():
        result = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, check=False)
        checks[name] = {"command": ["python", *args], "exitCode": result.returncode}
        if name == "architecture":
            checks[name].update(decode_json(result.stdout))
    report["candidateChecks"] = checks
    report["passed"] = not report["newByFileAndRule"] and all(
        entry["exitCode"] == 0 for entry in checks.values()
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("offline", "quality", "foundation"), required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if TAG.fullmatch(args.tag) is None:
        parser.error("Choose a fresh canonical tag")
    output = ROOT / f"docs/slice-07-2-1-{args.stage}-{args.tag}.json"
    companion = output.with_name(output.stem + "-companion.json")
    with reserve(output, companion), TemporaryDirectory(dir=ROOT / "docs") as folder:
        from pathlib import Path

        scratch = Path(folder)
        report = {
            "stage": args.stage,
            "tag": args.tag,
            "passed": False,
            "command": ["python", "-B", "scripts/run_slice0721_offline.py", *sys.argv[1:]],
            "python": platform.python_version(),
            "versions": {
                n: version(n) for n in ("ruff", "mypy", "jsonschema", "openapi-spec-validator")
            },
            "postgresqlTestsExecuted": False,
            "migrationExecuted": False,
            "productionExecuted": False,
        }
        try:
            baseline, sources = verify_inputs()
            report["sources"] = sources
            files = [
                n
                for n, value in sources.items()
                if n.endswith(".py") and baseline["worktreeBindings"].get(n) != value
            ]
            for name in files:
                ast.parse((ROOT / name).read_bytes(), filename=name)
            if args.stage == "offline":
                report.update(run_offline(baseline, scratch, companion))
            elif args.stage == "foundation":
                report.update(run_foundation(scratch, companion))
            else:
                report.update(run_quality(files))
            if verify_inputs()[1] != sources:
                raise ValueError("validation-source-drift")
        except Exception as error:
            report.update(passed=False, failureCategory=type(error).__name__)
        if companion.is_file():
            report["companionSha256"] = digest(companion)
        report["exitCode"] = int(not report["passed"])
        publish_json(output, report)
    print(f"{output.relative_to(ROOT).as_posix()} exit={report['exitCode']}")
    return report["exitCode"]


if __name__ == "__main__":
    sys.exit(main())
