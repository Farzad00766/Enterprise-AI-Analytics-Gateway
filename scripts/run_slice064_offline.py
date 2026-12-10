"""Slice 06.4 hardening evidence: offline tests/discovery/Foundation only."""

import argparse
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from audit_integrity_evidence import PATCH2_HASHES, load_patch2
from audit_lease_evidence import decode_json, publish_bytes, publish_json, reserve
from run_slice051_tests import OFFLINE, leaves
from run_slice06_tests import AUDIT, POSTGRESQL_DIRS

ROOT = Path(__file__).resolve().parents[1]
CLOSEOUT = ROOT / "docs/slice-06-3-closeout-evidence.json"
CLOSEOUT_SHA256 = "d5b27fc116f59dce847783c1424162a352529c118c191476aeffd75f37b9959c"
ALLOWED_PRIOR_SOURCE_CHANGES = {
    "packages/application/src/eaag_application/audit/__init__.py",
    "packages/application/src/eaag_application/audit/ports.py",
    "packages/application/src/eaag_application/audit/service.py",
    "packages/persistence/src/eaag_persistence/audit.py",
    "tests/audit/test_audit_lease_evidence.py",
    # Patch two: extend the single-head test and explicit live revision/security profiles.
    "tests/audit/test_audit_lease_hardening.py",
    "tests/integration/audit/test_audit_postgresql.py",
    "tests/integration/audit_lease/test_audit_lease_postgresql.py",
}
PATCH1_SOURCE_SHA256 = "ed30f90658ed5a4d1e14f2c25de1f714d13deefe8d9e31824f3961fdf4ed0118"
PRIOR_STAGES = {"offline": "off01", "discovery": "disc01", "foundation": "found01"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources() -> dict[str, str]:
    paths = {ROOT / "pyproject.toml", ROOT / "schemas/platform/foundation.schema.json"}
    paths.update(ROOT / p for p in closeout()["sourceBindings"]["remediated"])
    for directory in ("apps", "packages", "scripts", "tests"):
        paths.update((ROOT / directory).rglob("*.py"))
    paths.update(
        p for p in (ROOT / "infrastructure/database/migrations/versions").glob("*")
        if p.suffix in {".py", ".sql"}
    )
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}


def closeout() -> dict[str, Any]:
    data = CLOSEOUT.read_bytes()
    if hashlib.sha256(data).hexdigest() != CLOSEOUT_SHA256:
        raise ValueError("historical-closeout-inventory-changed")
    return decode_json(data)


def prior_partial() -> tuple[set[str], set[str], dict[str, str]]:
    """Use actual user-created Patch 1 evidence, bound to its unchanged 197-entry source map."""
    reports: dict[str, dict[str, Any]] = {}
    artifacts: dict[str, str] = {}
    for stage, tag in PRIOR_STAGES.items():
        path = ROOT / f"docs/slice-06-4-user-{stage}-{tag}.json"
        data = path.read_bytes()
        report = decode_json(data)
        source_map = report.get("sources")
        if (
            report.get("stage") != stage or report.get("tag") != tag
            or report.get("passed") is not True or report.get("exitCode") != 0
            or report.get("postgresqlTestsExecuted") is not False
            or not isinstance(source_map, dict)
            or hashlib.sha256(json.dumps(
                source_map, sort_keys=True, separators=(",", ":")
            ).encode()).hexdigest() != PATCH1_SOURCE_SHA256
        ):
            raise ValueError("patch1-evidence-or-source-mismatch")
        reports[stage] = report
        artifacts[path.relative_to(ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
        if "benchmarkSha256" in report:
            benchmark = path.with_name(path.stem + "-password-benchmark.json")
            actual = digest(benchmark)
            if actual != report["benchmarkSha256"]:
                raise ValueError("patch1-benchmark-digest-mismatch")
            artifacts[benchmark.relative_to(ROOT).as_posix()] = actual
    offline, discovery, foundation = (reports[s] for s in PRIOR_STAGES)
    off_ids, all_ids = offline["discoveredTestIds"], discovery["discoveredTestIds"]
    if (
        len(off_ids) != 535 or len(set(off_ids)) != 535
        or len(all_ids) != 721 or len(set(all_ids)) != 721
        or not set(off_ids) <= set(all_ids)
        or offline.get("testsRun") != 535 or offline.get("testsPassed") != 535
        or discovery.get("testsRun") != 0
        or any(offline.get(key) != [] for key in ("failures", "errors", "skipped"))
        or any(report.get("historicalIdentifiersPreserved") is not True
               or report.get("missingHistoricalIds") != [] for report in (offline, discovery))
        or foundation.get("foundationExitCode") != 0
        or foundation["foundation"].get("passed") is not True
        or foundation["foundation"].get("errors") != []
        or foundation["foundation"].get("warnings") != []
        or foundation["foundation"].get("command") !=
        "python scripts/validate_foundation.py --require-jsonschema --require-openapi"
    ):
        raise ValueError("patch1-validation-evidence-incomplete")
    return set(off_ids), set(all_ids), artifacts


def history() -> tuple[set[str], set[str]]:
    report = closeout()
    for name, sha in report["sourceBindings"]["remediated"].items():
        if name not in ALLOWED_PRIOR_SOURCE_CHANGES and digest(ROOT / name) != sha:
            raise ValueError("unrelated-historical-source-changed")
    for name, value in report["preReviewEvidence"].items():
        path = ROOT / name
        if path.stat().st_size != value["size"] or digest(path) != value["sha256"]:
            raise ValueError("historical-evidence-changed")
    for name, sha in report["appliedMigrationArtifacts"].items():
        if digest(ROOT / name) != sha:
            raise ValueError("applied-migration-changed")
    values = report["testIdentifierSets"]
    offline = set(values["rec01-offline"])
    all_ids = set(values["currentDiscovery"])
    if len(offline) != 510 or len(all_ids) != 690 or not offline <= all_ids:
        raise ValueError("historical-identifier-population-mismatch")
    prior_offline, prior_all, prior_hashes = prior_partial()
    if not offline <= prior_offline or not all_ids <= prior_all:
        raise ValueError("patch1-lost-historical-identifiers")
    barrier_offline, barrier_all, _, expected_prior = load_patch2(ROOT)
    if prior_hashes != expected_prior or not prior_offline <= barrier_offline or not prior_all <= barrier_all:
        raise ValueError("patch2-historical-evidence-mismatch")
    return barrier_offline, barrier_all


def run_tests(stage: str, scratch: Path) -> dict[str, Any]:
    # No live execution option; clear any inherited database opt-in before discovery/import.
    for key in list(os.environ):
        if key.startswith("EAAG_SLICE") and key.endswith("_RUN_POSTGRESQL"):
            os.environ.pop(key)
    os.environ.pop("EAAG_AUDIT_FIXTURES_AUTHORIZED", None)
    benchmark = scratch / "benchmark.tmp"
    os.environ["EAAG_PASSWORD_BENCHMARK_OUTPUT"] = benchmark.relative_to(ROOT).as_posix()
    sys.path[:0] = [str(ROOT / p) for p in (
        "packages/domain/src", "packages/application/src", "packages/persistence/src",
        "packages/identity-adapters/src", "packages/policy-engine/src", "apps/control-plane/src",
        "tests/unit", "tests/repository", "tests/context", "tests/policy", "tests/audit",
        "tests/integration/coordination", "tests/integration/context", "tests/integration/audit",
        "tests/integration/audit_lease", "tests/integration/policy",
    )]
    directories = OFFLINE + ["policy"] + AUDIT
    if stage == "discovery":
        directories += POSTGRESQL_DIRS + ["integration/audit_lease"]
    tests = list(leaves(unittest.TestSuite(
        unittest.TestLoader().discover(str(ROOT / "tests" / p)) for p in directories
    )))
    ids = [t.id() for t in tests]
    if not ids or len(ids) != len(set(ids)) or any("_FailedTest" in i for i in ids):
        raise ValueError("invalid-test-discovery")
    historical_offline, historical_all = history()
    required = historical_all if stage == "discovery" else historical_offline
    missing = sorted(required - set(ids))
    result: dict[str, Any] = {
        "discoveredTestIds": ids,
        "historicalIdentifiersPreserved": not missing,
        "missingHistoricalIds": missing,
        "newIdentifiers": sorted(set(ids) - required),
        "testsRun": 0,
        "postgresqlTestsExecuted": False,
        "passed": not missing,
    }
    if stage == "offline" and not missing:
        from slice051_diagnostics import DiagnosticResult

        def result_factory(stream: Any, descriptions: bool, verbosity: int) -> DiagnosticResult:
            return DiagnosticResult(stream, descriptions, verbosity, known_ids=set(ids))

        run = unittest.TextTestRunner(stream=io.StringIO(), resultclass=result_factory).run(
            unittest.TestSuite(tests)
        )
        def safe_id(test: unittest.TestCase) -> str:
            parent = getattr(test, "test_case", test)
            value = parent.id() if isinstance(parent, unittest.TestCase) else "unclassified"
            return value if value in ids else "class-fixture-or-unclassified-test"

        failed = {safe_id(t) for t, _ in [*run.failures, *run.errors, *run.skipped]}
        result.update(
            testsRun=run.testsRun,
            testsPassed=max(0, run.testsRun - len(failed & set(ids))),
            failures=[safe_id(t) for t, _ in run.failures],
            errors=[safe_id(t) for t, _ in run.errors],
            skipped=[safe_id(t) for t, _ in run.skipped],
            safeDiagnostics=run.records if isinstance(run, DiagnosticResult) else [],
            passed=run.wasSuccessful() and not run.skipped and run.testsRun == len(ids),
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("offline", "discovery", "foundation"), required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[a-z][a-z0-9-]{0,40}", args.tag) is None:
        parser.error("Fresh canonical evidence tag required")
    output = ROOT / f"docs/slice-06-4-user-{args.stage}-{args.tag}.json"
    benchmark = output.with_name(output.stem + "-password-benchmark.json")
    with reserve(output, benchmark):
        with TemporaryDirectory(prefix=".slice064-offline-", dir=ROOT / "docs") as directory:
            scratch = Path(directory)
            before: dict[str, str] = {}
            report: dict[str, Any] = {
                "stage": args.stage,
                "tag": args.tag,
                "passed": False,
                "postgresqlTestsExecuted": False,
            }
            try:
                history()
                _, _, prior_evidence = prior_partial()
                before = sources()
                expected = decode_json((ROOT / "docs/slice-06-4-hardening-source-bindings.json").read_bytes())
                if expected.get("sources") != before or expected.get("patch2EvidenceSha256") != PATCH2_HASHES:
                    raise ValueError("hardening-source-binding-mismatch")
                if args.stage == "foundation":
                    staged = scratch / "foundation.tmp"
                    result = subprocess.run(
                        [
                            sys.executable,
                            "-B",
                            "scripts/validate_foundation.py",
                            "--require-jsonschema",
                            "--require-openapi",
                            "--output",
                            staged.relative_to(ROOT).as_posix(),
                        ],
                        cwd=ROOT,
                        check=False,
                        capture_output=True,
                    )
                    report["foundation"] = decode_json(staged.read_bytes())
                    report["foundationExitCode"] = result.returncode
                    report["passed"] = (
                        result.returncode == 0
                        and report["foundation"].get("passed") is True
                        and report["foundation"].get("errors") == []
                        and report["foundation"].get("warnings") == []
                    )
                else:
                    report.update(run_tests(args.stage, scratch))
                    required_ids = expected["testIdentifierSets"]["offline" if args.stage == "offline" else "all"]
                    if (len(report["discoveredTestIds"]) != len(required_ids)
                        or set(report["discoveredTestIds"]) != set(required_ids)):
                        raise ValueError("hardening-discovery-population-mismatch")
                if before != sources():
                    raise ValueError("validation-source-changed")
                history()
                if prior_partial()[2] != prior_evidence:
                    raise ValueError("patch1-evidence-changed-during-validation")
                report["priorPartialEvidenceSha256"] = prior_evidence
                report["priorBarrierEvidenceSha256"] = dict(PATCH2_HASHES)
                report["historicalBaseline"] = {"offline": 580, "all": 776}
                if (scratch / "benchmark.tmp").exists():
                    publish_bytes(benchmark, (scratch / "benchmark.tmp").read_bytes())
                    report["benchmarkSha256"] = digest(benchmark)
            except Exception as exc:
                # Preserve a bounded failure classification, not arbitrary driver/secret text.
                report.update(passed=False, failureCategory=type(exc).__name__)
            report.update(
                sources=before,
                environment={"python": platform.python_version(), "platform": sys.platform},
                exitCode=int(report["passed"] is not True),
            )
            publish_json(output, report)
            keys = (
                "stage", "tag", "passed", "testsRun", "testsPassed", "exitCode",
                "postgresqlTestsExecuted",
            )
            print(json.dumps({k: report[k] for k in keys if k in report}))
            return report["exitCode"]


if __name__ == "__main__":
    raise SystemExit(main())
