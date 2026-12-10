"""Case-specific recovery checks for the preserved all01 validation failure."""

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from audit_lease_evidence import decode_json

RECOVERY_STAGE = "recover-combined"
RECOVERY_OUTCOME = "combined-evidence-recovered"
FOUNDATION_COMMAND = "python scripts/validate_foundation.py --require-jsonschema --require-openapi"
HISTORICAL = {
    "slice-06-3-user-all01.json": (
        "aaba7e938b4407b44978f36516e56bd4751f6a83f057c052e181f7710ff59d99"
    ),
    "slice-06-3-user-all01-tests.json": (
        "d842219bae81fc22ba5d6fdbb723c86a5b0816292418a95e613466c8efa006d3"
    ),
    "slice-06-3-user-all01-foundation.json": (
        "db1eb6bf0cd802014ee3d381f0e481465d213f7422f9de299a07e59e773e78bc"
    ),
    "slice-06-3-user-all01-tests-password-benchmark.json": (
        "83e8346950e04500e9ba786ffe569703ecda0548b7a94a59f9eede058f91f70c"
    ),
    "slice-06-3-user-pg01.json": "a210bbe9625203f7b26ef8a0f8ec826a342f8189a520dae47ff0397a2f6deed5",
    "slice-06-3-user-pg01-tests.json": (
        "1f9e1d8b5d5b3007049145ea314e5f72f254221251301c2fa6578080385a4975"
    ),
    "slice-06-3-historical-test-parity.json": (
        "ff9bce293899ebf58eb6eb8c2334eb7b6d76e5b8dd3955f85373cf3bf68a8c3d"
    ),
    "slice-06-2-user-all01.json": (
        "0290c6cdfc72bf3aefec7a7b5a489797cef15e09726482cdc9ecf4908699ffd6"
    ),
    "slice-06-3-prechange-inventory.json": (
        "ad74cdde2026361f3048826eab3d9a0bda34a8e2af3f0a087f55b6c3abd71434"
    ),
}
CHANGED_HARNESS = {
    "scripts/audit_lease_validation.py",
    "scripts/run_audit_lease_validation.ps1",
    "scripts/run_slice063_tests.py",
}
ADDED_HARNESS = {"scripts/audit_lease_evidence.py", "scripts/audit_lease_recovery.py"}
ADDED_TEST = "tests/audit/test_audit_lease_evidence.py"
ADAPTED_TEST = "tests/audit/test_audit_lease_hardening.py"
# The historical Preflight test now uses a real temporary evidence directory.
# Its assertions and all product/PG tests are outside the allowed source delta.
ADAPTED_TEST_SHA256 = "be70d48c4d5061a390bf9e0f67aa0fed032fab5bf9d17da405a22b53c1046002"
PRODUCT_DIRECTORIES = ("apps", "packages", "infrastructure", "schemas", "tooling")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_pinned(root: Path, name: str) -> dict[str, Any]:
    data = (root / "docs" / name).read_bytes()
    if digest(data) != HISTORICAL[name]:
        raise ValueError(f"historical-evidence-digest-mismatch: {name}")
    return decode_json(data)


def test_ids(record: Any, *, field: str = "discoveredTestIds") -> set[str]:
    ids = record.get(field)
    if (
        not isinstance(ids, list)
        or not ids
        or not all(isinstance(item, str) and item for item in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("invalid-test-identifiers")
    return set(ids)


def require_success(report: Any, count: int, *, postgresql: bool) -> None:
    if (
        report.get("postgresqlTestsExecuted") is not postgresql
        or any(
            type(report.get(key)) is not int or report[key] != count
            for key in ("testsRun", "testsPassed")
        )
        or type(report.get("exitCode")) is not int
        or report["exitCode"] != 0
        or any(report.get(key) != [] for key in ("failures", "errors", "skipped"))
        or len(test_ids(report)) != count
    ):
        raise ValueError("unsuccessful-or-incomplete-test-evidence")


def require_clean_foundation(report: dict[str, Any]) -> None:
    counts = report.get("counts", {})
    if (
        report.get("command") != FOUNDATION_COMMAND
        or report.get("passed") is not True
        or report.get("errors") != []
        or report.get("warnings") != []
        or not all(
            type(counts.get(key)) is int and counts[key] > 0
            for key in ("positiveExamplesValidated", "openapiOperations", "jsonFilesParsed")
        )
    ):
        raise ValueError("foundation-not-clean")


def source_changes(old: dict[str, str], current: dict[str, str]) -> dict[str, Any]:
    changed = {path for path in old.keys() & current.keys() if old[path] != current[path]}
    added = current.keys() - old.keys()
    if (
        old.keys() - current.keys()
        or changed != CHANGED_HARNESS | {ADAPTED_TEST}
        or added != ADDED_HARNESS | {ADDED_TEST}
        or current.get(ADAPTED_TEST) != ADAPTED_TEST_SHA256
    ):
        raise ValueError("source-differences-outside-approved-remediation")
    return {
        "changedHarness": {
            path: {"original": old[path], "current": current[path]}
            for path in sorted(CHANGED_HARNESS)
        },
        "addedHarness": {path: current[path] for path in sorted(ADDED_HARNESS)},
        "adaptedOfflineHarnessTest": {
            ADAPTED_TEST: {"original": old[ADAPTED_TEST], "current": current[ADAPTED_TEST]}
        },
        "addedOfflineTest": {ADDED_TEST: current[ADDED_TEST]},
        "unchangedHistoricalSources": len(old) - len(changed),
    }


def verify_product_metadata(
    root: Path, inventory: dict[str, Any], historical_sources: dict[str, str]
) -> None:
    # Read Git's local file inventory only. Ignored build output and private state are excluded.
    listed = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            *PRODUCT_DIRECTORIES,
        ],
        cwd=root,
    )
    expected = {
        path
        for path in inventory.keys() | historical_sources.keys()
        if Path(path).parts[0] in PRODUCT_DIRECTORIES
    }
    if set(listed.decode("utf-8").split("\0")) - {""} != expected:
        raise ValueError("historical-product-paths-mismatch")
    for path in expected - historical_sources.keys():
        if digest((root / path).read_bytes()) != inventory[path]["sha256"]:
            raise ValueError(f"historical-product-metadata-mismatch: {path}")


def historical_execution(
    root: Path, reviewed_tag: str, current: dict[str, str]
) -> tuple[dict[str, Any], set[str], set[str]]:
    if reviewed_tag != "pg01":
        raise ValueError("recovery-requires-reviewed-pg01")
    records = {name: _read_pinned(root, name) for name in HISTORICAL}
    old = records["slice-06-3-user-all01.json"]
    execution = records["slice-06-3-user-all01-tests.json"]
    foundation = records["slice-06-3-user-all01-foundation.json"]
    pg = records["slice-06-3-user-pg01.json"]
    pg_execution = records["slice-06-3-user-pg01-tests.json"]
    for record, name, passed, outcome, raw in (
        (old, "combined", False, "stage-not-completed", "all01"),
        (pg, "postgresql", True, "regression-passed", "pg01"),
    ):
        if (
            record.get("stage") != name
            or record.get("passed") is not passed
            or record.get("outcome") != outcome
            or record.get("postgresqlTestsExecuted") is not True
            or record.get("rawResults") != f"docs/slice-06-3-user-{raw}-tests.json"
        ):
            raise ValueError("historical-stage-identity-mismatch")
    if old.get("reason") != "stage-failed-stop-preserve-evidence":
        raise ValueError("historical-stage-failure-mismatch")
    expected_error = (
        "Invalid JSON: docs/slice-06-3-user-all01.json: Expecting value: line 1 column 1 (char 0)"
    )
    errors = foundation.get("errors")
    if (
        foundation.get("command") != FOUNDATION_COMMAND
        or foundation.get("passed") is not False
        or foundation.get("warnings") != []
        or not isinstance(errors, list)
        or len(errors) != 1
        or errors[0].replace("\\", "/") != expected_error
    ):
        raise ValueError("unsupported-historical-foundation-failure")
    for report, suite, previous, tag, count in (
        (execution, "all", "pg01", "all01", 669),
        (pg_execution, "postgresql", "audit01", "pg01", 180),
    ):
        require_success(report, count, postgresql=True)
        command = (
            f"scripts/run_slice063_tests.py --suite {suite} --postgresql --authorize-fixtures "
            f"--reviewed {previous} --output docs/slice-06-3-user-{tag}-tests.json"
        )
        if report.get("command", "").replace("\\", "/") != command:
            raise ValueError("historical-reviewed-chain-mismatch")
        if report.get("sources") != old["sources"]:
            raise ValueError("historical-execution-source-mismatch")
    if pg.get("sources") != old["sources"]:
        raise ValueError("historical-postgresql-source-mismatch")
    ids = test_ids(execution)
    pg_ids = test_ids(pg_execution)
    baseline = test_ids(records["slice-06-2-user-all01.json"])
    parity = test_ids(records["slice-06-3-historical-test-parity.json"], field="identifiers")
    if len(baseline) != 624 or not baseline <= ids or ids != parity or not pg_ids <= ids:
        raise ValueError("historical-test-population-mismatch")
    changes = source_changes(old["sources"], current)

    # Check public product metadata outside the execution fingerprint against the prior inventory.
    inventory = records["slice-06-3-prechange-inventory.json"]["files"]
    verify_product_metadata(root, inventory, old["sources"])
    return (
        {
            "originalCombinedTag": "all01",
            "reviewedPostgresqlTag": reviewed_tag,
            "reusedTests": {"total": 669, "offline": 489, "postgresql": 180, "historicalIds": 624},
            "originalFoundationFailure": "reserved-combined-report-visible-as-empty-json",
            "historicalArtifactsSha256": {f"docs/{name}": sha for name, sha in HISTORICAL.items()},
            "originalSourcesSha256": digest(
                json.dumps(old["sources"], sort_keys=True, separators=(",", ":")).encode()
            ),
            "sourceChanges": changes,
        },
        ids - pg_ids,
        pg_ids,
    )


def recovery_outputs(output: Path) -> tuple[Path, Path, Path]:
    return (
        output.with_name(f"{output.stem}-discovery.json"),
        output.with_name(f"{output.stem}-offline.json"),
        output.with_name(f"{output.stem}-foundation.json"),
    )


def new_execution(
    root: Path, output: Path, historical_offline: set[str], historical_pg: set[str]
) -> dict[str, Any]:
    paths = recovery_outputs(output)
    payloads = [path.read_bytes() for path in paths]
    discovery, offline, foundation = map(decode_json, payloads)
    current_ids, offline_ids = test_ids(discovery), test_ids(offline)
    added = offline_ids - historical_offline
    if (
        not historical_offline <= offline_ids
        or offline_ids & historical_pg
        or current_ids != offline_ids | historical_pg
        or not added
        or not all(i.startswith("test_audit_lease_evidence.") for i in added)
        or discovery.get("scope") != "discovery only"
        or discovery.get("postgresqlTestsExecuted") is not False
        or discovery.get("testsRun") != 0
        or discovery.get("exitCode") != 0
    ):
        raise ValueError("current-test-population-mismatch")
    for record, path, suite in zip(
        (discovery, offline), paths[:2], ("all", "offline"), strict=True
    ):
        discover = " --discover-only" if suite == "all" else ""
        command = f"scripts/run_slice063_tests.py --suite {suite}{discover} --output "
        if (
            record.get("command", "").replace("\\", "/")
            != command + path.relative_to(root).as_posix()
        ):
            raise ValueError("current-execution-command-mismatch")
    require_success(offline, len(offline_ids), postgresql=False)
    require_clean_foundation(foundation)
    return {
        "offlineTestsPassed": len(offline_ids),
        "newRemediationTestsPassed": len(added),
        "discoveredTests": len(current_ids),
        "foundationPassed": True,
        "artifactsSha256": {
            path.relative_to(root).as_posix(): digest(data)
            for path, data in zip(paths, payloads, strict=True)
        },
    }
