"""Owner-only A/B/C handoff. Import is inert; the agent must not execute this file."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import fp005_bootstrap

ROOT = fp005_bootstrap.ROOT
OUTPUT = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-owner-repair-evidence"
MANIFEST = (
    Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/eaag-englab-fp005-s06"
    / "capability-fixture-owned.json"
)
EXPECTED_CLUSTER = "7720300443366457382"
FOUNDATION_TEMP_RELATIVE = ".tools/fp005-owner-validation"
FOUNDATION_OUTPUT_FILENAME = "foundation-results.json"
FOUNDATION_HISTORICAL_OUTPUTS = frozenset({
    "docs/validation-results.json",
    "docs/initialization-report.md",
})
FOCUSED_SOURCE_TESTS = (
    "tests/fp005/test_candidate_migration_repair.py",
    "tests/fp005/test_h02_r02_migration_diagnostics.py",
    "tests/fp005/test_s06_capability_contract.py",
    "tests/fp005/test_s06_management_runtime.py",
    "tests/fp005/test_s06_management_composition.py",
    "tests/fp005/test_s06_management_execution_source.py",
    "tests/fp005/test_fp005_capability_fixture_cleanup.py",
    "tests/fp005/test_owner_validation_foundation.py",
    "tests/fp005/test_owner_validation_resume.py",
    "tests/fp005/test_fp005_final_lab_harness.py",
    "tests/fp005/test_fp005_capacity_contract.py",
    "tests/fp005/test_fp004_final_target_contract.py",
    "tests/fp005/test_fp005_h03_evidence.py",
    "tests/fp005/test_fp005_h04_capacity_architecture.py",
    "tests/fp005/test_fp005_h04_evidence.py",
    "tests/fp005/test_fp005_h04_bootstrap.py",
    "tests/fp005/test_fp005_h04_r02_diagnostics.py",
    "tests/fp005/test_fp005_h04_r03_evidence.py",
    "tests/fp005/test_fp005_h04_r04_static_quality.py",
    "tests/fp005/test_fp005_historical_lint.py",
    "tests/audit/test_audit_lease_hardening.py",
)


class StagePrerequisiteFailure(RuntimeError):
    pass


def stage_c_prerequisite(stage_a, candidate_sha256):
    if not isinstance(stage_a, dict) or stage_a.get("status") != "OWNER_STAGE_A_PASSED":
        raise StagePrerequisiteFailure("STAGE_A_NOT_PASSED")
    if stage_a.get("candidateSha256") != candidate_sha256:
        raise StagePrerequisiteFailure("STAGE_A_CANDIDATE_MISMATCH")


def check_expected_ledger(ledger, explicit=None):
    permitted = [[explicit]] if explicit else [
        ["fp005_003"], ["fp005_006"], ["fp005_007"], ["fp005_008"],
    ]
    if ledger not in permitted or ledger not in [
        ["fp005_003"], ["fp005_004"], ["fp005_005"], ["fp005_006"],
        ["fp005_007"], ["fp005_008"],
    ]:
        raise StagePrerequisiteFailure("UNEXPECTED_LEDGER_EXPLICIT_REVIEW_REQUIRED")


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def source_integrity():
    """Read-only check; never regenerate or bless changed candidate bindings."""
    manifest = ROOT / "docs/fp005-publication-candidate.json"
    expected = (ROOT / "docs/fp005-publication-candidate.sha256").read_text().split()[0]
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == expected
    data = json.loads(manifest.read_bytes())
    for row in data["proposedPublication"]:
        if row.get("sha256"):
            assert digest(row["path"]) == row["sha256"], "Candidate source mismatch"
    for row in data["protectedPreservationBindings"]:
        assert digest(row["path"]) == (row.get("workingSha256") or row.get("sha256"))
    for row in data["exclusions"]:
        assert digest(row["path"]) == row["sha256"]
    assert not subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=ROOT)
    repair = json.loads((ROOT / "docs/migration-repairs/fp005_004/repair-record.json").read_bytes())
    assert digest(repair["originalSql"]) == repair["sqlBeforeSha256"]
    assert digest(repair["sqlPath"]) == repair["sqlAfterSha256"]
    repair_005 = json.loads(
        (ROOT / "docs/migration-repairs/fp005_005/repair-record.json").read_bytes(),
    )
    assert digest(repair_005["originalSql"]) == repair_005["sqlBeforeSha256"]
    assert digest(repair_005["sqlPath"]) == repair_005["sqlAfterSha256"]
    return expected


class FoundationOutputBoundaryError(RuntimeError):
    pass


def _is_link(path):
    return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())


def validate_foundation_output_path(root, output):
    """Validate caller output path against the Foundation boundary contract."""
    root = Path(root).resolve()
    candidate = Path(output)
    if (
        candidate.is_absolute() or candidate.drive
        or any(part in {"..", ""} for part in candidate.parts)
        or not candidate.parts
    ):
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_PATH_REJECTED")
    normalized = candidate.as_posix()
    if normalized in FOUNDATION_HISTORICAL_OUTPUTS:
        raise FoundationOutputBoundaryError("FOUNDATION_HISTORICAL_OUTPUT_REJECTED")
    lexical = root / candidate
    try:
        relative = lexical.relative_to(root)
    except ValueError:
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_PATH_REJECTED") from None
    if relative.as_posix() in FOUNDATION_HISTORICAL_OUTPUTS:
        raise FoundationOutputBoundaryError("FOUNDATION_HISTORICAL_OUTPUT_REJECTED")
    if (
        len(relative.parts) != 4
        or relative.parts[0] != ".tools"
        or relative.parts[1] != "fp005-owner-validation"
        or not relative.parts[2].startswith("foundation-")
        or relative.parts[3] != FOUNDATION_OUTPUT_FILENAME
    ):
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_PATH_REJECTED")
    current = root
    for part in relative.parts:
        current = current / part
        if _is_link(current):
            raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_SYMLINK_REJECTED")
    resolved = lexical.resolve(strict=False)
    if not resolved.is_relative_to(root):
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_PATH_REJECTED")
    historical = (root / "docs/validation-results.json").resolve()
    if resolved == historical:
        raise FoundationOutputBoundaryError("FOUNDATION_HISTORICAL_OUTPUT_REJECTED")
    base = (root / FOUNDATION_TEMP_RELATIVE).resolve()
    if not resolved.is_relative_to(base) or resolved == base:
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_PATH_REJECTED")
    if resolved.exists():
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_EXISTS")
    return resolved


def prepare_foundation_temp_output(root=ROOT):
    """Create unique non-historical repository-local Foundation output path."""
    root = Path(root).resolve()
    tools = root / ".tools"
    base = root / FOUNDATION_TEMP_RELATIVE
    if _is_link(tools) or _is_link(base):
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_SYMLINK_REJECTED")
    created = []
    for directory in (tools, base):
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
            created.append(directory)
        if _is_link(directory) or not directory.resolve().is_relative_to(root):
            raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_SYMLINK_REJECTED")
    invocation = base / ("foundation-" + uuid4().hex)
    invocation.mkdir(mode=0o700, exist_ok=False)
    output = invocation / FOUNDATION_OUTPUT_FILENAME
    validate_foundation_output_path(root, output.relative_to(root).as_posix())
    return output, tuple(created)


def cleanup_foundation_temp_output(root, output_path, created_directories=()):
    """Remove only the unique temporary output directory created by this run."""
    root = Path(root).resolve()
    output = Path(output_path)
    invocation = output.parent
    base = root / FOUNDATION_TEMP_RELATIVE
    if (
        output.name != FOUNDATION_OUTPUT_FILENAME
        or _is_link(output) or _is_link(invocation)
        or invocation.resolve().parent != base.resolve()
        or not invocation.resolve().is_relative_to(base.resolve())
    ):
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_CLEANUP_REJECTED")
    if output.exists():
        if _is_link(output) or not output.is_file():
            raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_CLEANUP_REJECTED")
        output.unlink()
    if invocation.exists():
        try:
            invocation.rmdir()
        except OSError:
            raise FoundationOutputBoundaryError(
                "FOUNDATION_OUTPUT_CLEANUP_BLOCKED"
            ) from None
    for directory in reversed(tuple(created_directories)):
        try:
            if Path(directory).exists():
                Path(directory).rmdir()
        except OSError:
            pass


def copy_foundation_evidence(root, output_path, output_dir, exit_code):
    """Verify generated Foundation JSON and copy exact bytes to external evidence."""
    root = Path(root).resolve()
    output = Path(output_path)
    resolved = output.resolve()
    base = (root / FOUNDATION_TEMP_RELATIVE).resolve()
    if (
        _is_link(output) or not resolved.is_relative_to(base)
        or not resolved.is_file()
    ):
        raise FoundationOutputBoundaryError("FOUNDATION_EVIDENCE_REJECTED")
    raw = resolved.read_bytes()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise FoundationOutputBoundaryError("FOUNDATION_EVIDENCE_INVALID") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("passed"), bool):
        raise FoundationOutputBoundaryError("FOUNDATION_EVIDENCE_INVALID")
    if payload["passed"] is not (exit_code == 0):
        raise FoundationOutputBoundaryError("FOUNDATION_EVIDENCE_EXIT_MISMATCH")
    destination_dir = Path(output_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / FOUNDATION_OUTPUT_FILENAME
    if _is_link(destination):
        raise FoundationOutputBoundaryError("FOUNDATION_OUTPUT_SYMLINK_REJECTED")
    if destination.exists():
        destination.rename(destination_dir / f"foundation-results-{uuid4().hex}.json")
    destination.write_bytes(raw)
    return {
        "path": str(destination),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }


def run_foundation_gate(
    *, root, env, arguments, output_dir, python=sys.executable,
    runner=subprocess.run, integrity_check=None, timeout=300,
):
    """Run Foundation with guarded temp output, copy evidence and clean only own artifact."""
    root = Path(root).resolve()
    check = source_integrity if integrity_check is None else integrity_check
    check()
    output, created_directories = prepare_foundation_temp_output(root)
    try:
        relative = output.relative_to(root).as_posix()
        command = [python, "-B", *arguments, "--output", relative]
        result = runner(
            command, cwd=root, env=env, capture_output=True, text=True,
            timeout=timeout, check=False,
        )
        check()
        evidence = None
        if output.exists():
            evidence = copy_foundation_evidence(root, output, output_dir, result.returncode)
        return {
            "label": "foundation",
            "command": command,
            "cwd": str(root),
            "exitCode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "foundationEvidenceFile": evidence["path"] if evidence else None,
            "foundationEvidenceSha256": evidence["sha256"] if evidence else None,
        }
    finally:
        cleanup_foundation_temp_output(root, output, created_directories)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage",
                        choices=["A", "B", "C", "CAP", "PREFLIGHT", "SECURITY"],
                        required=True)
    parser.add_argument("--reconstruct", action="store_true")
    parser.add_argument("--confirm")
    parser.add_argument(
        "--expected-ledger",
        choices=["fp005_003", "fp005_004", "fp005_005", "fp005_006",
                 "fp005_007", "fp005_008"],
    )
    args = parser.parse_args()
    assert not args.reconstruct or args.stage == "A", "Reconstruction is Stage A only"
    fp005_bootstrap.bootstrap()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {
        "stage": args.stage, "status": "RUNNING_OWNER_EXECUTION",
        "newResults": [], "productionAllowed": False, "formalS07S08Acceptance": False,
    }
    env = fp005_bootstrap.child_environment(extra={
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "EAAG_FP004_RUN_POSTGRESQL": "0",
        "EAAG_ENG_LAB_RUN": "owned-fp005-s06",
    })

    def run(label, arguments):
        command = fp005_bootstrap.python_command(*arguments)
        result = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=300, check=False,
        )
        report["newResults"].append({
            "label": label, "command": command, "cwd": str(ROOT),
            "exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
        })
        if result.returncode:
            if label == "repaired-004-then-005":
                report["failureCategory"] = "MIGRATION_EXECUTION_FAILURE"
                try:
                    emitted = json.loads(result.stdout.strip())
                    report["migrationDiagnostic"] = emitted.get("diagnostic")
                    report["failureCategory"] = emitted.get("category", report["failureCategory"])
                except (ValueError, TypeError):
                    report["migrationDiagnostic"] = {
                        "unavailable": "Child output not structured JSON",
                    }
                try:
                    report["labAfterFailure"] = lab_snapshot()
                except Exception as inspection_error:
                    report["labAfterFailure"] = {
                        "inspectionFailureType": type(inspection_error).__name__,
                    }
            raise RuntimeError("Owner validation command failed; stop and return evidence")

    def lab_snapshot():
        from fp005_development_lab import engine, verify_db, verify_docker
        from sqlalchemy import text

        verify_docker()
        e = engine()
        try:
            with e.connect() as c:
                verify_db(c)
                return {
                    "clusterId": c.execute(text(
                        "SELECT system_identifier::text FROM pg_control_system()"
                    )).scalar_one(),
                    "ledger": c.execute(text(
                        "SELECT version_num FROM s02_migrations.alembic_version"
                    )).scalars().all(),
                    "session": list(c.execute(text(
                        "SELECT session_user,current_user,current_database()"
                    )).one()),
                }
        finally:
            e.dispose()

    def audit_snapshot(max_sequence=None):
        from fp005_audit_evidence import snapshot
        from fp005_development_lab import engine, verify_db
        from sqlalchemy import text

        engine_value = engine()
        try:
            with engine_value.connect().execution_options(
                isolation_level="REPEATABLE READ",
            ) as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                verify_db(connection)
                value = snapshot(connection.execute, text, max_sequence=max_sequence)
                connection.rollback()
                return value
        finally:
            engine_value.dispose()

    def verify_audit_preserved(baseline, *, exact):
        current = audit_snapshot(None if exact else baseline["maxSequence"])
        for key in ("eventsCount", "maxSequence", "eventsSha256",
                    "outboxCount", "outboxSha256"):
            if current[key] != baseline[key]:
                raise RuntimeError(
                    "Historical canonical Audit or outbox rows changed: " + key
                )
        return current

    def graph():
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        config = Config()
        config.set_main_option("script_location", str(ROOT / "infrastructure/database/migrations"))
        script = ScriptDirectory.from_config(config)
        heads = sorted(script.get_heads())
        # Authorized FP005 head is now fp005_006. Exact graph regression below
        # remains the authority for all historical predecessors.
        assert heads == ["fp004_002", "fp005_008"]
        report["sourceHeads"] = heads
        report["branchExecution"] = "FP005 only; FP004 wrappers not run on FP005 marker"

    def archive_evidence(filename, payload):
        path = OUTPUT / filename
        if path.exists():
            import uuid

            path.rename(OUTPUT / f"{path.stem}-{uuid.uuid4().hex}.json")
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        return str(path)

    code = 0
    try:
        report["candidateSha256"] = source_integrity()
        if args.stage == "PREFLIGHT":
            graph()
            before = lab_snapshot()
            report["labBefore"] = before
            assert before["clusterId"] == EXPECTED_CLUSTER, "Unexpected lab cluster identity"
            expected_ledger = (
                [args.expected_ledger] if args.expected_ledger else ["fp005_007"]
            )
            check_expected_ledger(before["ledger"], args.expected_ledger)
            if before["ledger"] != expected_ledger:
                raise StagePrerequisiteFailure("EXPECTED_LEDGER_REQUIRED")
            from fp005_capability_fixture import (
                recover_fixture_manifest,
                verify_constraint_contract,
            )
            from fp005_development_lab import CONFIG, engine

            manifest = MANIFEST
            e = engine()
            try:
                try:
                    with e.connect() as connection:
                        catalog = verify_constraint_contract(connection)
                        connection.rollback()
                except Exception as error:
                    archive_evidence("preflight-results.json", {
                        "status": "PREFLIGHT_FAILED",
                        "candidateSha256": report["candidateSha256"],
                        "labBefore": before,
                        "errorType": type(error).__name__,
                        "diagnostic": (
                            str(error) if type(error).__name__ ==
                            "FixtureConstraintContractError" else None
                        ),
                    })
                    raise
                preflight_file = archive_evidence("preflight-results.json", {
                    "status": "CONSTRAINT_CATALOG_VERIFIED",
                    "candidateSha256": report["candidateSha256"],
                    "labBefore": before,
                    "constraints": catalog,
                })
                manifest_before = manifest.exists()
                try:
                    if manifest_before:
                        recovery = recover_fixture_manifest(
                            e, manifest, cluster_id=before["clusterId"],
                            database=CONFIG["database"], marker=CONFIG["marker"],
                        )
                        recovery.update({
                            "status": "FIXTURE_RECOVERY_COMMITTED",
                            "manifestPresentBefore": True,
                            "manifestPresentAfter": manifest.exists(),
                            "labAfter": lab_snapshot(),
                        })
                    else:
                        recovery = {
                            "status": "NO_RECOVERY_REQUIRED",
                            "manifestPresentBefore": False,
                            "manifestPresentAfter": manifest.exists(),
                            "labAfter": lab_snapshot(),
                        }
                    if manifest.exists():
                        raise RuntimeError("Fixture manifest remains after recovery")
                except Exception as error:
                    archive_evidence("recovery-results.json", {
                        "status": "FIXTURE_RECOVERY_FAILED",
                        "candidateSha256": report["candidateSha256"],
                        "manifestPresentBefore": manifest_before,
                        "manifestPresentAfter": manifest.exists(),
                        "errorType": type(error).__name__,
                        "diagnostic": (
                            str(error) if type(error).__name__ in {
                                "FixtureOwnershipError",
                                "FixtureConstraintContractError",
                            } else None
                        ),
                        "manifestPreserved": manifest.exists(),
                    })
                    raise
                recovery_file = archive_evidence("recovery-results.json", recovery)
            finally:
                e.dispose()
            report["preflightEvidenceFile"] = preflight_file
            report["recoveryEvidenceFile"] = recovery_file
            report["labAfter"] = lab_snapshot()
            assert report["labAfter"]["clusterId"] == EXPECTED_CLUSTER
            assert report["labAfter"]["ledger"] == expected_ledger
            report["manifestPresentAfter"] = manifest.exists()
            assert report["manifestPresentAfter"] is False
            report["status"] = "OWNER_PREFLIGHT_AND_FIXTURE_RECOVERY_PASSED"
        elif args.stage == "CAP":
            graph()
            before = lab_snapshot()
            report["labBefore"] = before
            assert before["clusterId"] == EXPECTED_CLUSTER, "Unexpected lab cluster identity"
            expected_ledger = (
                [args.expected_ledger] if args.expected_ledger else ["fp005_007"]
            )
            check_expected_ledger(before["ledger"], args.expected_ledger)
            if before["ledger"] != expected_ledger:
                raise StagePrerequisiteFailure("EXPECTED_LEDGER_REQUIRED")
            manifest = MANIFEST
            if manifest.exists():
                raise StagePrerequisiteFailure("FIXTURE_RECOVERY_PREFLIGHT_REQUIRED")
            report["fixtureManifestBefore"] = False
            report["capabilityEvidenceFiles"] = []

            def run_capability_once(label, filename):
                command = fp005_bootstrap.python_command(
                    "-m", "pytest", "-p", "no:cacheprovider",
                    "tests/eng_lab/test_fp005_lab_capability.py", "-q",
                )
                manifest_before = manifest.exists()
                result = subprocess.run(
                    command, cwd=ROOT, env=env, capture_output=True, text=True,
                    timeout=300, check=False,
                )
                manifest_after = manifest.exists()
                try:
                    after = lab_snapshot()
                except Exception as inspection_error:
                    after = {"inspectionFailureType": type(inspection_error).__name__}
                child = {
                    "label": label,
                    "candidateSha256": report["candidateSha256"],
                    "command": command,
                    "cwd": str(ROOT),
                    "exitCode": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "labBefore": before,
                    "labAfter": after,
                    "fixtureManifestBefore": manifest_before,
                    "fixtureManifestAfter": manifest_after,
                }
                report["newResults"].append(child)
                path = OUTPUT / filename
                if path.exists():
                    import uuid

                    path.rename(OUTPUT / f"{path.stem}-{uuid.uuid4().hex}.json")
                path.write_text(json.dumps(child, indent=2, ensure_ascii=False) + "\n",
                                encoding="utf-8")
                report["capabilityEvidenceFiles"].append(str(path))
                if result.returncode:
                    raise RuntimeError(
                        f"{label} failed exit={result.returncode}; stop and return evidence"
                    )
                if manifest_after:
                    raise RuntimeError(
                        "Fixture cleanup manifest remained after successful CAP run"
                    )

            run_capability_once("capability-repeat-1", "capability-run-1-results.json")
            run_capability_once("capability-repeat-2", "capability-run-2-results.json")
            report["labAfter"] = lab_snapshot()
            assert report["labAfter"]["clusterId"] == EXPECTED_CLUSTER
            assert report["labAfter"]["ledger"] == expected_ledger
            report["fixtureManifestAfter"] = manifest.exists()
            assert report["fixtureManifestAfter"] is False
            report["status"] = "OWNER_CAPABILITY_REPEATABILITY_PASSED"
        elif args.stage == "SECURITY":
            graph()
            before = lab_snapshot()
            report["labBefore"] = before
            assert before["clusterId"] == EXPECTED_CLUSTER, "Unexpected lab cluster identity"
            expected_ledger = (
                [args.expected_ledger] if args.expected_ledger else ["fp005_007"]
            )
            check_expected_ledger(before["ledger"], args.expected_ledger)
            if before["ledger"] != expected_ledger:
                raise StagePrerequisiteFailure("EXPECTED_LEDGER_REQUIRED")
            if MANIFEST.exists():
                raise StagePrerequisiteFailure("FIXTURE_RECOVERY_PREFLIGHT_REQUIRED")
            from fp005_capability_fixture import verify_constraint_contract
            from fp005_development_lab import engine, verify_db

            engine_value = engine()
            try:
                with engine_value.connect() as connection:
                    verify_db(connection)
                    catalog = verify_constraint_contract(connection)
                    connection.rollback()
            finally:
                engine_value.dispose()
            preflight_file = archive_evidence("security-preflight-results.json", {
                "status": "CANDIDATE_LAB_AND_CONSTRAINT_CATALOG_VERIFIED",
                "candidateSha256": report["candidateSha256"],
                "labBefore": before,
                "constraints": catalog,
                "fixtureManifestPresent": False,
            })
            report["securityPreflightEvidenceFile"] = preflight_file
            report["fixtureManifestBefore"] = False
            audit_baseline = audit_snapshot()
            report["auditBaseline"] = audit_baseline
            report["auditBeforeFull"] = dict(audit_baseline)
            report["snapshotSemanticsVersion"] = 2
            report["securityEvidenceFiles"] = []
            report["labEvidenceFiles"] = []

            def run_evidence_once(label, filename, arguments, *, exact_audit):
                if MANIFEST.exists():
                    raise RuntimeError(
                        "Fixture cleanup manifest present before " + label
                    )
                try:
                    child_before = lab_snapshot()
                except Exception as inspection_error:
                    child_before = {
                        "inspectionFailureType": type(inspection_error).__name__,
                    }
                manifest_before = MANIFEST.exists()
                child_audit_before = audit_snapshot()
                command = fp005_bootstrap.python_command(*arguments)
                result = subprocess.run(
                    command, cwd=ROOT, env=env, capture_output=True, text=True,
                    timeout=300, check=False,
                )
                manifest_after = MANIFEST.exists()
                try:
                    child_after = lab_snapshot()
                except Exception as inspection_error:
                    child_after = {
                        "inspectionFailureType": type(inspection_error).__name__,
                    }
                audit_after = None
                full_after = None
                preserved = False
                audit_error = None
                try:
                    audit_after = verify_audit_preserved(
                        audit_baseline, exact=exact_audit,
                    )
                    full_after = audit_snapshot()
                    preserved = True
                except Exception as error:
                    audit_error = type(error).__name__
                child = {
                    "label": label,
                    "candidateSha256": report["candidateSha256"],
                    "command": command,
                    "cwd": str(ROOT),
                    "exitCode": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "labBefore": child_before,
                    "labAfter": child_after,
                    "fixtureManifestBefore": manifest_before,
                    "fixtureManifestAfter": manifest_after,
                    "auditBaselinePreserved": preserved,
                    "auditPreservationErrorType": audit_error,
                    "auditBeforeFull": child_audit_before,
                    "auditAfterFull": full_after,
                    "auditAfter": full_after,
                    "historicalPrefixAfter": audit_after,
                    "historicalPrefixUpperSequence": audit_baseline["maxSequence"],
                    "snapshotSemanticsVersion": 2,
                }
                report["newResults"].append(child)
                path = archive_evidence(filename, child)
                target = (
                    "securityEvidenceFiles" if filename == "security-results.json"
                    else "labEvidenceFiles"
                )
                report[target].append(path)
                if result.returncode:
                    raise RuntimeError(
                        f"{label} failed exit={result.returncode}; stop and return evidence"
                    )
                if manifest_after:
                    raise RuntimeError(
                        "Fixture cleanup manifest remained after " + label
                    )
                if not preserved:
                    raise RuntimeError(
                        "Historical canonical Audit/outbox preservation failed after "
                        + label
                    )

            run_evidence_once(
                "focused-security-suite", "security-results.json",
                ["-m", "pytest", "-p", "no:cacheprovider",
                 "tests/eng_lab/test_fp005_lab_security.py", "-q"],
                exact_audit=True,
            )
            for repeat in (1, 2):
                run_evidence_once(
                    f"engineering-lab-repeat-{repeat}",
                    f"lab-run-{repeat}-results.json",
                    ["-m", "pytest", "-p", "no:cacheprovider", "tests/eng_lab", "-q"],
                    exact_audit=False,
                )
            report["labAfter"] = lab_snapshot()
            assert report["labAfter"]["clusterId"] == EXPECTED_CLUSTER
            assert report["labAfter"]["ledger"] == expected_ledger
            report["fixtureManifestAfter"] = MANIFEST.exists()
            assert report["fixtureManifestAfter"] is False
            report["historicalPrefixAfter"] = verify_audit_preserved(
                audit_baseline, exact=False,
            )
            report["auditAfter"] = audit_snapshot()
            report["auditAfterFull"] = report["auditAfter"]
            report["status"] = "OWNER_SECURITY_AND_RETAINED_LAB_REPEATABILITY_PASSED"
        elif args.stage == "A":
            graph()
            before = lab_snapshot()  # Positive verification BEFORE writes/reset.
            report["labBefore"] = before
            prior_a = OUTPUT / "stage-a-results.json"
            accepted_clusters = {EXPECTED_CLUSTER}
            if prior_a.exists():
                previous = json.loads(prior_a.read_bytes())
                if previous.get("status") == "OWNER_STAGE_A_PASSED":
                    accepted_clusters.add(previous["labAfter"]["clusterId"])
            assert before["clusterId"] in accepted_clusters, "Unexpected lab cluster identity"
            check_expected_ledger(before["ledger"], args.expected_ledger)
            report["explicitExpectedLedger"] = args.expected_ledger
            if args.reconstruct:
                assert args.confirm == "RECONSTRUCT-OWNED-ENG-LAB-001"
                run("destroy-verified-owned-lab", [
                    "scripts/fp005_development_lab.py", "destroy",
                    "--confirm", "DESTROY-OWNED-ENG-LAB-001",
                ])
                run("create-new-owned-lab", ["scripts/fp005_development_lab.py", "start"])
                # Bound readiness uses the container's pg_isready only, no
                # retained targets. Failure stops, never reconfigures Docker.
                import time

                from fp005_development_lab import CONFIG

                for attempt in range(30):
                    ready = subprocess.run(
                        ["docker", "exec", CONFIG["container"], "pg_isready",
                         "-U", CONFIG["provisioner"], "-d", CONFIG["database"], "-t", "2"],
                        capture_output=True, text=True, timeout=5, check=False,
                    )
                    if ready.returncode == 0:
                        break
                    if attempt < 29:
                        time.sleep(1)
                report["readinessExitCode"] = ready.returncode
                assert ready.returncode == 0, "New lab not ready; stop, do not reset again"
                run("empty-db-baseline", ["scripts/fp005_development_lab.py", "initialize"])
            current = lab_snapshot()
            if current["ledger"] in [["fp005_003"], ["fp005_004"], ["fp005_005"], ["fp005_006"]]:
                run("advance-to-fp005-007", [
                    "scripts/fp005_development_lab.py", "advance",
                    "--expected-ledger", current["ledger"][0],
                ])
            if MANIFEST.exists():
                raise StagePrerequisiteFailure("FIXTURE_RECOVERY_PREFLIGHT_REQUIRED")
            audit_stage_baseline = audit_snapshot()
            report["auditBaseline"] = audit_stage_baseline
            report["auditBeforeFull"] = dict(audit_stage_baseline)
            report["snapshotSemanticsVersion"] = 2
            report["fixtureManifestBefore"] = False
            run("focused-source-migration-and-contract", [
                "-m", "pytest", "-p", "no:cacheprovider",
                *FOCUSED_SOURCE_TESTS, "-q",
            ])
            run("focused-postgresql-capability", [
                "-m", "pytest", "-p", "no:cacheprovider",
                "tests/eng_lab/test_fp005_lab_capability.py", "-q",
            ])
            run("actual-lab-repair-and-negative-controls", [
                "-m", "pytest", "-p", "no:cacheprovider", "tests/eng_lab", "-q",
            ])
            report["historicalPrefixAfter"] = verify_audit_preserved(
                audit_stage_baseline, exact=False,
            )
            report["auditAfter"] = audit_snapshot()
            report["auditAfterFull"] = report["auditAfter"]
            report["fixtureManifestAfter"] = MANIFEST.exists()
            assert report["fixtureManifestAfter"] is False
            expected_ledger = (
                [args.expected_ledger] if args.expected_ledger else ["fp005_007"]
            )
            report["labAfter"] = lab_snapshot()
            assert report["labAfter"]["ledger"] == expected_ledger
            report["freshReconstructionExecuted"] = args.reconstruct
            report["status"] = "OWNER_STAGE_A_PASSED"
        elif args.stage == "B":
            # Deliberately no artificial test success. H02 source is incomplete.
            report["status"] = "NOT_READY_H02_S06_SOURCE_INCOMPLETE"
            report["remaining"] = [
                "Owner Stage A/C execution for fp005_006 and fp005_007",
                "formal S07/S08/production activation remains NOT_STARTED",
            ]
            code = 3
        else:
            prerequisite = OUTPUT / "stage-a-results.json"
            if not prerequisite.exists():
                raise StagePrerequisiteFailure("STAGE_A_EVIDENCE_MISSING")
            stage_a = json.loads(prerequisite.read_bytes())
            stage_c_prerequisite(stage_a, report["candidateSha256"])
            run("offline-preservation-full", [
                "-m", "pytest", "-p", "no:cacheprovider", "tests/fp005",
                "tests/parity/test_organization_workspace_contracts.py",
                "tests/context/test_context_resolution.py",
                "tests/context/test_context_migration.py",
                "tests/context/test_scope_aware_continuity.py", "tests/policy", "tests/fp004",
                "tests/audit", "tests/architecture", "-q",
            ])
            if MANIFEST.exists():
                raise StagePrerequisiteFailure("FIXTURE_RECOVERY_PREFLIGHT_REQUIRED")
            expected_ledger = (
                [args.expected_ledger] if args.expected_ledger else ["fp005_007"]
            )
            current_lab = lab_snapshot()
            check_expected_ledger(current_lab["ledger"], args.expected_ledger)
            if current_lab["ledger"] != expected_ledger:
                raise StagePrerequisiteFailure("EXPECTED_LEDGER_REQUIRED")
            audit_stage_c_baseline = audit_snapshot()
            report["auditBaseline"] = audit_stage_c_baseline
            report["auditBeforeFull"] = dict(audit_stage_c_baseline)
            report["snapshotSemanticsVersion"] = 2
            report["fixtureManifestBefore"] = False
            run("actual-lab-baseline", [
                "-m", "pytest", "-p", "no:cacheprovider", "tests/eng_lab", "-q",
            ])
            report["historicalPrefixAfter"] = verify_audit_preserved(
                audit_stage_c_baseline, exact=False,
            )
            report["auditAfter"] = audit_snapshot()
            report["auditAfterFull"] = report["auditAfter"]
            report["fixtureManifestAfter"] = MANIFEST.exists()
            assert report["fixtureManifestAfter"] is False
            from fp005_historical_lint import run_gate

            lint = run_gate(env=env, output_dir=OUTPUT)
            report["newResults"].append({"label": "ruff-all-candidate-python", **lint})
            if lint["exitCode"]:
                raise RuntimeError("Raw Ruff or historical exception verification failed")
            run("architecture", ["scripts/check_import_boundaries.py"])
            foundation_child = run_foundation_gate(
                root=ROOT, env=env,
                arguments=[
                    "scripts/validate_foundation.py",
                    "--require-jsonschema", "--require-openapi",
                ],
                output_dir=OUTPUT,
            )
            report["newResults"].append(foundation_child)
            report["foundationEvidenceFile"] = foundation_child["foundationEvidenceFile"]
            if foundation_child["exitCode"]:
                raise RuntimeError(
                    "Owner validation command failed; stop and return evidence"
                )
            run("pip-check", ["-m", "pip", "check"])
            graph()
            source_integrity()
            report["status"] = "OWNER_STAGE_C_REPAIR_REGRESSION_PASSED_NOT_S06_ACCEPTANCE"
    except Exception as error:
        if isinstance(error, StagePrerequisiteFailure):
            report["status"] = "OWNER_STAGE_PREREQUISITE_BLOCKED"
            report["prerequisiteReason"] = str(error)
            report["testsExecuted"] = False
            code = 2
        else:
            report["status"] = (
                "OWNER_MIGRATION_FAILED_STOP"
                if report.get("failureCategory") == "MIGRATION_EXECUTION_FAILURE"
                else "OWNER_EXECUTION_FAILED_STOP"
            )
            code = 1
        report["errorType"] = type(error).__name__
        # No raw DSN/SQL exception/configuration/credentials in summary.
        state = getattr(getattr(error, "orig", None), "sqlstate", None)
        report["sqlstate"] = state if state in {"42703", "42601", "42501", "23514"} else None
    finally:
        if "auditBaseline" in report:
            from fp005_audit_evidence import snapshot_views

            try:
                report["stageExitSnapshots"] = snapshot_views(
                    audit_snapshot, report["auditBaseline"],
                )
                if not report["stageExitSnapshots"]["historicalPrefixPreserved"]:
                    report["status"] = "OWNER_EXECUTION_FAILED_STOP"
                    code = code or 1
            except Exception as snapshot_error:
                report["stageExitSnapshotErrorType"] = type(snapshot_error).__name__
                report["status"] = "OWNER_EXECUTION_FAILED_STOP"
                code = code or 1
        path = OUTPUT / ("stage-" + args.stage.lower() + "-results.json")
        # Preserve every unsuccessful/previous execution as a separate immutable
        # local artifact; do not overwrite historical repo evidence.
        report["exitCode"] = code
        if path.exists():
            import uuid

            path.rename(OUTPUT / f"{path.stem}-{uuid.uuid4().hex}.json")
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "evidence": str(path), "exitCode": code}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
