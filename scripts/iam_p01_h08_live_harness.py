"""Reusable Owner-only live PostgreSQL integration harness (not executed here).

Static planning validates pinned sources and safety boundaries without
importing Docker drivers, opening connections, reading credentials or touching
a target. Live execution delegates to the already audited isolated validator
(``iam_p01_postgresql_validation.py``), which reuses actual product services,
SQL functions, RLS/ACL checks and the synthetic-fixture journey on a newly
prepared, positively attested isolated target. Production and preserved failed
targets are refused before any Docker/SQL effect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "iam-p01-h08-live-integration-harness-v1"
TARGETED_SCHEMA_VERSION = "iam-p01-h08-targeted-postgresql-integration-v1"
TARGETED_ATTEMPT_FILENAME = "targeted-integration-attempt.json"
DIAGNOSTICS_FILENAME = "postgresql-validation-diagnostics.json"
TARGET_REVISION = "acc01_008"
TARGETED_SCENARIO_IDS = (
    "targeted.input-and-attestation",
    "targeted.output-and-source-contract",
    "targeted.engine-construction",
    "targeted.target-owner-verification",
    "targeted.authorization-body-and-capacity",
    "targeted.catalog-and-trigger-privileges",
    "targeted.fixture-provisioning",
    "targeted.fixture-seed",
    "targeted.enrollment-positive-authorization",
    "targeted.identity-create",
    "targeted.managed-subject-fixture",
    "targeted.subject-is-managed-root-execution",
    "targeted.identity-update-preferences",
    "targeted.negative-trigger-authorization",
    "targeted.negative-platform-authorization",
    "targeted.cross-tenant-denial",
    "targeted.audit-receipt-consistency",
    "targeted.transaction-atomicity",
    "targeted.platform-chain-and-outbox",
    "targeted.evidence-write",
)
PINNED_POSTGRESQL_IMAGE = (
    "postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd"
)
DIAGNOSTICS_SCHEMA = "iam-p01-pg-validation-diagnostics-v1"
VALIDATOR = ROOT / "scripts/iam_p01_postgresql_validation.py"
H08_016_DENYLISTED_RUNS = (
    "nexus-val-16756fc1113e4ac29e41eb43fcb8fe90",
    "nexus-val-74e789dd49884f4e964a03cb81fe2ac6",
    "nexus-val-945ffd4aec9e417393d6092456e339f5",
    "nexus-val-49398973d03144cf97312d6dd53da0a3",
)
SOURCE_MANIFEST = ROOT / "docs/acc01-iam-p01-source-delta.json"
MIGRATION_SOURCES = ROOT / "deployments/local/acc01/migration-sources.json"
AUTHORIZATION_SOURCES = ROOT / "deployments/local/acc01/iam-p01-authorization-sources.json"
SQL_008 = ROOT / (
    "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql"
)
FROZEN_HASHES = {
    "acc01_001_runtime_reads.sql": (
        "f35da44b2399558cbec0498bf67391644d6f8a39f159d1da012bc7e5e9e06a3f"
    ),
    "acc01_002_membership_execute.sql": (
        "77f4aa4144c335d4dd66408929c9ea2bc79b1a131dd6e35320e5f28964402486"
    ),
    "acc01_003_organization_hierarchy.sql": (
        "d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067"
    ),
    "acc01_004_workspace_initial_administration.sql": (
        "4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0"
    ),
    "acc01_005_principal_discovery.sql": (
        "dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d"
    ),
    "acc01_006_iam_p01_primitives.sql": (
        "62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1"
    ),
    "acc01_007_iam_p01_permission_boundary.sql": (
        "40bd174620eb59f9ccb6a4c19da973758734d4b1de78bbbfaaf7b90fbdfb8ceb"
    ),
}
MIGRATION_CHAIN = tuple(FROZEN_HASHES) + (
    "acc01_008_iam_p01_authorization_closure.sql",
)
# Each row maps product behavior to its authoritative live check ID and states
# whether offline models cover only the contract boundary or the full effect.
SCENARIOS = (
    {"id": "live.target-attestation", "checkIds": ("attestation.file-and-profile",
     "run.binding-and-reattest", "target.owner-verification"),
     "coverage": "live-required", "productEntryPoint": "isolated target attestation"},
    {"id": "live.audit-capacity", "checkIds": ("capacity.audit-admission",),
     "coverage": "live-required", "productEntryPoint": "audit capacity admission"},
    {"id": "live.authorization-negative", "checkIds": (
        "negative.receipt-select-denial", "negative.unauthenticated-root-denial"),
     "coverage": "live-required", "productEntryPoint": "RLS/ACL denied effects"},
    {"id": "live.identity-profile-update", "checkIds": (
        "application.identity-update-preferences",),
     "coverage": "offline-modeled-contract-plus-live-required",
     "productEntryPoint": "IdentityManagement identity.update -> governance.iam_p01_execute"},
    {"id": "live.identity-lifecycle", "checkIds": (
        "application.identity-create", "application.enrollment-platform-authority",
        "application.enrollment-rollback-regressions"),
     "coverage": "offline-modeled-contract-plus-live-required",
     "productEntryPoint": "identity.iam_p01_lifecycle / admission / receipt"},
    {"id": "live.membership-and-activity", "checkIds": (
        "application.workspace-eligibility", "application.foreign-tenant-denial"),
     "coverage": "offline-modeled-contract-plus-live-required",
     "productEntryPoint": "membership mutation, scoped Audit/outbox and activity read"},
    {"id": "live.durable-receipt", "checkIds": ("application.durable-receipt-reconcile",),
     "coverage": "offline-modeled-contract-plus-live-required",
     "productEntryPoint": "durable operation receipt reconciliation"},
    {"id": "live.fence-and-constraints", "checkIds": (
        "application.postgresql-constraint-writer-regressions",
        "application.postgresql-fence-regressions"),
     "coverage": "offline-modeled-contract-plus-live-required",
     "productEntryPoint": "008 integrity fence / constraint writers"},
)


def _require(condition, category):
    if not condition:
        raise ValueError(category)


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_static_contract(root=ROOT):
    """Validate pinned source, image and denylist contracts without side effects."""
    root = Path(root)
    sources = json.loads((root / MIGRATION_SOURCES.relative_to(ROOT)).read_text("utf-8"))
    source_hashes = {
        row.get("path"): row.get("sha256")
        for row in sources.get("files", [])
    }
    for name, digest in FROZEN_HASHES.items():
        relative = "deployments/local/acc01/migrations/" + name
        path = root / relative
        _require(path.is_file() and not path.is_symlink(), "harness-frozen-migration-path")
        _require(_sha256(path) == digest, "harness-frozen-migration-hash")
        _require(source_hashes.get(relative) == digest, "harness-migration-source-pin")
    sql_relative = "deployments/local/acc01/migrations/" + MIGRATION_CHAIN[-1]
    sql_path = root / sql_relative
    sql_sha = _sha256(sql_path)
    authorization = json.loads(
        (root / AUTHORIZATION_SOURCES.relative_to(ROOT)).read_text("utf-8")
    )
    _require(
        authorization.get("revision") == TARGET_REVISION
        and authorization.get("path") == sql_relative
        and authorization.get("sha256") == sql_sha
        and source_hashes.get(sql_relative) == sql_sha,
        "harness-008-source-pin",
    )
    sql = sql_path.read_text("utf-8")
    _require(
        "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s02_owner;" in sql
        and "OR (p_command->'preferences') - ARRAY['locale','timezone'] <> '{}'::jsonb" in sql
        and "GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO PUBLIC" not in sql,
        "harness-008-remediation-source",
    )
    manifest = json.loads(
        (root / SOURCE_MANIFEST.relative_to(ROOT)).read_text("utf-8")
    )
    candidate = _sha256(root / SOURCE_MANIFEST.relative_to(ROOT))
    _require(
        manifest.get("schemaVersion") == "iam-p01-h08-018-source-v1"
        and manifest.get("status")
        == "IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION"
        and manifest.get("runtimeValidationExecuted") is False
        and manifest.get("productionAllowed") is False,
        "harness-manifest-binding",
    )
    if str(root.resolve()) == str(ROOT.resolve()):
        scripts = str(root / "scripts")
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        from iam_p01_permission_successor import PRESERVED_RUNS
        for run_id in H08_016_DENYLISTED_RUNS:
            _require(run_id in PRESERVED_RUNS, "harness-preserved-run-denylist")
    return {
        "schemaVersion": SCHEMA_VERSION,
        "status": "static-validated",
        "liveExecuted": False,
        "productionAllowed": False,
        "engineeringAcceptanceGranted": False,
        "pinnedPostgresqlImage": PINNED_POSTGRESQL_IMAGE,
        "targetRevision": TARGET_REVISION,
        "migrationChain": list(MIGRATION_CHAIN),
        "authorizationBodies": "iam-p01-authorization-contracts-v1",
        "validator": "scripts/iam_p01_postgresql_validation.py",
        "diagnosticsSchema": DIAGNOSTICS_SCHEMA,
        "executionModes": ["static-only", "targeted", "full"],
        "liveExecutionModes": ["targeted", "full"],
        "targetedScenarioIds": list(TARGETED_SCENARIO_IDS),
        "targetedScenarioCount": len(TARGETED_SCENARIO_IDS),
        "scenarioCount": len(SCENARIOS),
        "scenarios": [dict(row) for row in SCENARIOS],
        "candidateSha256": candidate,
        "preservedTargetsRejected": list(
            sorted(_preserved_runs(root))
        ),
    }


def _preserved_runs(root):
    sys.path.insert(0, str(Path(root) / "scripts"))
    from iam_p01_authorization_successor import H08_FAILED_RUN
    from iam_p01_permission_successor import PRESERVED_RUNS
    return frozenset(PRESERVED_RUNS | {H08_FAILED_RUN})


def _regular_file(path, category):
    path = Path(path)
    _require(path.is_file() and not path.is_symlink(), category)
    return path


def _ensure_import_paths(root):
    root = Path(root)
    for relative in (
        "packages/domain/src", "packages/application/src",
        "packages/persistence/src", "packages/identity-adapters/src",
        "packages/policy-engine/src", "apps/control-plane/src", "scripts",
    ):
        path = str(root / relative)
        if path not in sys.path:
            sys.path.insert(0, path)


def _python_env(root):
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    paths = [
        str(Path(root) / relative) for relative in (
            "packages/domain/src", "packages/application/src",
            "packages/persistence/src", "packages/identity-adapters/src",
            "packages/policy-engine/src", "apps/control-plane/src", "scripts",
        )
    ]
    if existing:
        paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(paths)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    return env


def _approval_tokens(args):
    audit = str(getattr(args, "approved_audit_body_sha256", "") or "")
    authorization = str(
        getattr(args, "approved_authorization_bodies_sha256", "") or "",
    )
    raw_bound = getattr(args, "approved_max_database_bytes", 0)
    try:
        bound = int(raw_bound)
    except (TypeError, ValueError):
        bound = 0
    _require(
        re.fullmatch(r"[a-f0-9]{64}", audit) is not None
        and re.fullmatch(r"[a-f0-9]{64}", authorization) is not None
        and bound >= 1,
        "harness-explicit-owner-approvals-required",
    )
    return audit, authorization, bound


def _validate_owner_inputs(args, root=ROOT):
    """Validate fresh isolated target binding and fresh Owner evidence paths."""
    _require(bool(getattr(args, "owner_run", False)), "harness-owner-run-required")
    directory_value = getattr(args, "directory", None)
    _require(
        isinstance(directory_value, str) and bool(directory_value.strip()),
        "harness-directory-required",
    )
    directory = Path(directory_value).resolve()
    ownership = _ownership_for_owner(directory, root)
    attestation_path = _regular_file(
        directory / "attestation.json", "harness-attestation-required",
    )
    raw = json.loads(attestation_path.read_text("utf-8"))
    _require(
        isinstance(raw, dict)
        and raw.get("schemaVersion") == "iam-p01-isolated-attestation-v1"
        and raw.get("profile") == "nexus-isolated-validation-v1"
        and raw.get("taskId") == ownership.get("runId")
        and raw.get("database") == ownership.get("database")
        and raw.get("port") == ownership.get("port")
        and raw.get("clusterId") == ownership.get("clusterId")
        and raw.get("marker") == ownership.get("marker")
        and raw.get("candidateSha256") == ownership.get("candidateSha256")
        and raw.get("revision") == TARGET_REVISION
        and raw.get("productionAllowed") is False
        and raw.get("ownerRole") == "nexus_validation_owner"
        and raw.get("ownerSecret") == "bootstrap"
        and raw.get("runtimeRoles") == [
            "eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator",
        ],
        "harness-attestation-binding",
    )
    secrets_value = getattr(args, "secrets", None)
    secrets = (
        Path(secrets_value).resolve() if isinstance(secrets_value, str)
        and secrets_value.strip() else (directory / "credentials").resolve()
    )
    _require(
        secrets.is_dir() and not secrets.is_symlink()
        and secrets == (directory / "credentials").resolve(),
        "harness-owned-secret-directory",
    )
    for name in (
        "bootstrap", "eaag_s03_identity", "eaag_fp005_management",
        "eaag_fp005_operator", "fixture_coordination", "fixture_dispatch",
    ):
        _regular_file(secrets / name, "harness-credential-file")
    output_value = getattr(args, "output", None)
    _require(
        isinstance(output_value, str) and bool(output_value.strip()),
        "harness-output-required",
    )
    output = Path(output_value).absolute()
    _require(
        not output.exists() and not output.is_symlink()
        and output.parent.resolve().is_dir()
        and output.name != DIAGNOSTICS_FILENAME,
        "harness-fresh-output-required",
    )
    diagnostics = output.parent / DIAGNOSTICS_FILENAME
    _require(
        not diagnostics.exists() and not diagnostics.is_symlink(),
        "harness-fresh-diagnostics-required",
    )
    attempt = directory / TARGETED_ATTEMPT_FILENAME
    _require(
        not attempt.exists() and not attempt.is_symlink(),
        "harness-fresh-target-required",
    )
    audit, authorization, bound = _approval_tokens(args)
    return {
        "directory": directory,
        "ownership": ownership,
        "attestation": raw,
        "attestationPath": attestation_path,
        "secrets": secrets,
        "output": output,
        "diagnostics": diagnostics,
        "attemptPath": attempt,
        "approvedAuditBodySha256": audit,
        "approvedAuthorizationBodiesSha256": authorization,
        "approvedMaxDatabaseBytes": bound,
    }


def _ownership_for_owner(directory, root=ROOT):
    directory = Path(directory).resolve()
    ownership_path = _regular_file(directory / "ownership.json", "harness-ownership-file")
    value = json.loads(ownership_path.read_text("utf-8"))
    _require(isinstance(value, dict), "harness-ownership-object")
    run_id = value.get("runId")
    _require(
        isinstance(run_id, str)
        and re.fullmatch(r"nexus-val-[a-f0-9]{32}", run_id) is not None
        and run_id == directory.name,
        "harness-isolated-run-id",
    )
    _require(run_id not in _preserved_runs(root), "harness-preserved-target-refused")
    _require(value.get("revision") == TARGET_REVISION, "harness-008-target-required")
    _require(
        value.get("candidateSha256")
        == _sha256(Path(root) / "docs/acc01-iam-p01-source-delta.json"),
        "harness-current-candidate-required",
    )
    _require(
        value.get("image") == PINNED_POSTGRESQL_IMAGE
        and value.get("port") not in (None, 0, 5432),
        "harness-pinned-image-and-isolated-port",
    )
    return value


def build_owner_arguments(args, root=ROOT):
    """Validate explicit Owner inputs and return the audited full-validator argv."""
    inputs = _validate_owner_inputs(args, root)
    _regular_file(
        Path(root) / "scripts/iam_p01_postgresql_validation.py",
        "harness-validator-required",
    )
    return [
        sys.executable, "-B", str(Path(root) / "scripts/iam_p01_postgresql_validation.py"),
        "--owner-run", "--attestation", str(inputs["attestationPath"]),
        "--secrets", str(inputs["secrets"]), "--output", str(inputs["output"]),
        "--approved-audit-body-sha256", inputs["approvedAuditBodySha256"],
        "--approved-authorization-bodies-sha256",
        inputs["approvedAuthorizationBodiesSha256"],
        "--approved-max-database-bytes", str(inputs["approvedMaxDatabaseBytes"]),
    ]


def run_owner(args, root=ROOT):
    """Run the full audited validator against an explicit fresh isolated target."""
    argv = build_owner_arguments(args, root=root)
    completed = subprocess.run(
        argv, cwd=str(root), env=_python_env(root), check=False,
    )
    return int(completed.returncode)


def run_targeted(args, root=ROOT):
    """Execute the focused live PostgreSQL integration journey on a fresh 008 target.

    Requires explicit Owner approvals, pinned image, current candidate, fresh
    output/diagnostic paths and a prepared isolated target that has no prior
    targeted-attempt marker. No HTTP, Browser, runtime process or Docker
    mutation is started; existing Docker ownership verification is read-only.
    """
    _ensure_import_paths(root)
    from datetime import UTC, datetime
    from uuid import uuid4

    from acc01_iam_p01_upgrade import envelope, preservation_snapshot
    from acc01_migrate import _engine, read_secret
    from eaag_application.identity.management import (
        IdentityCommand,
        IdentityManagement,
    )
    from eaag_application.identity.service import PasswordPolicy
    from eaag_domain.errors import AuthorizationDenied, InvariantViolation
    from eaag_domain.governance import Scope
    from eaag_domain.identity import IdentityPreferences, SecretText
    from eaag_domain.values import (
        BusinessTimezone,
        ConcurrencyVersion,
        OrganizationId,
        ResourceName,
        WorkspaceId,
    )
    from eaag_identity_adapters.security import Argon2Passwords, OpaqueTokens
    from eaag_persistence.acc01_diagnostics import safe_sqlstate
    from eaag_persistence.iam_authorization_envelope import (
        verify_iam_authorization_envelope,
    )
    from eaag_persistence.iam_capacity import admit_iam_workload
    from eaag_persistence.iam_postgresql import PostgreSQLIdentityManagementStore
    from eaag_persistence.platform_history import (
        verify_platform_history_with_executor,
    )
    from eaag_policy_engine.reference import ReferenceEvaluator
    from iam_p01_008_validation import fixture_engines
    from iam_p01_authorization_contracts import authorization_body_review
    from iam_p01_authorization_successor import H08_FAILED_RUN
    from iam_p01_isolated_owner import IsolatedRun, p01_candidate_identity
    from iam_p01_permission_successor import PRESERVED_RUNS
    from iam_p01_pg_diagnostics import (
        PostgreSQLValidationDiagnostics,
        write_diagnostics_file,
    )
    from iam_p01_postgresql_validation import (
        IsolatedIamVerifier,
        _audit_digest,
        _enrollment_snapshot,
        _verify_isolated,
        workspace_fixture_plan,
    )
    from iam_p01_preparation import audit_executor
    from isolated_validation import require
    from isolated_validation_docker import verify_all
    from sqlalchemy import URL, text
    from sqlalchemy.exc import DBAPIError

    output_arg = getattr(args, "output", None)
    output_path = (
        Path(output_arg).absolute()
        if isinstance(output_arg, str) and output_arg.strip() else None
    )
    diag = PostgreSQLValidationDiagnostics(installed_revision=TARGET_REVISION)
    engines = []
    try:
        diag.begin(
            "targeted.input-and-attestation", phase="attestation",
            operation="target-verification", expected="accepted",
        )
        inputs = _validate_owner_inputs(args, root)
        ownership = inputs["ownership"]
        directory = inputs["directory"]
        attestation = inputs["attestation"]
        output = inputs["output"]
        diag.bind(
            run_id=ownership.get("runId"),
            candidate_sha256=ownership.get("candidateSha256"),
            installed_revision=TARGET_REVISION,
        )
        require(
            ownership["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN},
            "targeted-preserved-run-refused",
        )
        require(
            ownership["candidateSha256"] == p01_candidate_identity(),
            "targeted-current-candidate-required",
        )
        run = IsolatedRun(directory)
        require(
            run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN}
            and run.value["candidateSha256"] == p01_candidate_identity()
            and run.value.get("revision") == TARGET_REVISION
            and run.value.get("prepareCheckpoint")
            in {"artifacts-published", "upgraded-to-008"}
            and run.value.get("image") == PINNED_POSTGRESQL_IMAGE,
            "targeted-new-current-prepared-run-required",
        )
        verify_all(run.value)
        run.reattest()
        diag.complete()

        diag.begin(
            "targeted.output-and-source-contract", phase="target-verification",
            operation="read-model", expected="accepted",
        )
        static = validate_static_contract(root)
        require(
            static["candidateSha256"] == run.value["candidateSha256"]
            and static["targetRevision"] == TARGET_REVISION
            and run.value.get("revision") == TARGET_REVISION,
            "targeted-source-contract-binding",
        )
        require(
            run.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN},
            "targeted-preserved-run-refused",
        )
        diag.complete()

        diag.begin(
            "targeted.engine-construction", phase="engines",
            operation="engine-construction", expected="accepted",
        )
        secret_dir = inputs["secrets"]
        database = attestation["database"]
        port = attestation["port"]
        owner_engine = _engine(URL.create(
            "postgresql+psycopg", username="nexus_validation_owner",
            password=read_secret(secret_dir / "bootstrap"),
            host="127.0.0.1", port=port, database=database,
        ))
        engines.append(owner_engine)
        management_engine = _engine(URL.create(
            "postgresql+psycopg", username="eaag_fp005_management",
            password=read_secret(secret_dir / "eaag_fp005_management"),
            host="127.0.0.1", port=port, database=database,
        ))
        engines.append(management_engine)
        identity_engine = _engine(URL.create(
            "postgresql+psycopg", username="eaag_s03_identity",
            password=read_secret(secret_dir / "eaag_s03_identity"),
            host="127.0.0.1", port=port, database=database,
        ))
        engines.append(identity_engine)
        operator_engine = _engine(URL.create(
            "postgresql+psycopg", username="eaag_fp005_operator",
            password=read_secret(secret_dir / "eaag_fp005_operator"),
            host="127.0.0.1", port=port, database=database,
        ))
        engines.append(operator_engine)
        diag.mark_database_operations()
        diag.complete()

        diag.begin(
            "targeted.target-owner-verification", phase="target-verification",
            operation="target-verification", expected="accepted",
        )
        with owner_engine.connect() as connection:
            _verify_isolated(connection, attestation)
            before = preservation_snapshot(connection)
            envelope(connection)
            verify_iam_authorization_envelope(connection)
            require(
                preservation_snapshot(connection) == before,
                "targeted-target-preservation-unchanged",
            )
        diag.complete()

        diag.begin(
            "targeted.authorization-body-and-capacity", phase="target-verification",
            operation="read-model", expected="accepted",
        )
        with owner_engine.connect() as connection:
            require(
                authorization_body_review(connection)["authorizationBodiesSha256"]
                == inputs["approvedAuthorizationBodiesSha256"],
                "targeted-owner-body-review-required",
            )
            with identity_engine.connect() as history:
                history.exec_driver_sql("SET TRANSACTION READ ONLY")
                require(
                    tuple(history.exec_driver_sql(
                        "SELECT current_database(),session_user,current_user"
                    ).one())
                    == (database, "eaag_s03_identity", "eaag_s03_identity"),
                    "targeted-capacity-history-identity",
                )
                require(
                    history.exec_driver_sql(
                        "SELECT task_id,cluster_id FROM acc01_target.attestation()"
                    ).all() == [(attestation["taskId"], attestation["clusterId"])],
                    "targeted-capacity-history-target",
                )
                capacity = admit_iam_workload(
                    audit_executor(connection, history),
                    target_verified=True, planned_events=64,
                    approved_function_body_sha256=(
                        inputs["approvedAuditBodySha256"]
                    ),
                    approved_max_database_bytes=(
                        inputs["approvedMaxDatabaseBytes"]
                    ),
                )
        diag.complete()

        diag.begin(
            "targeted.catalog-and-trigger-privileges", phase="target-verification",
            operation="read-model", expected="accepted",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            trigger = connection.execute(text(
                "SELECT t.tgenabled,p.prosecdef,p.proconfig,p.prosrc "
                "FROM pg_trigger t JOIN pg_proc p ON p.oid=t.tgfoid "
                "WHERE t.tgrelid='identity.principals'::regclass "
                "AND t.tgname='managed_principal_guard' AND NOT t.tgisinternal"
            )).mappings().one_or_none()
            require(
                trigger is not None
                and trigger["tgenabled"] == "O"
                and trigger["prosecdef"] is False
                and "search_path=pg_catalog" in list(trigger["proconfig"] or [])
                and all(fragment in (trigger["prosrc"] or "") for fragment in (
                    "NEW.status IS DISTINCT FROM OLD.status",
                    "current_user<>'eaag_s041_identity_cap'",
                    "governance.subject_is_managed(OLD.principal_id)",
                    "RAISE EXCEPTION 'coordinated Identity path required' "
                    "USING ERRCODE='42501'",
                )),
                "targeted-managed-guard-contract",
            )
            subject_proc = connection.execute(text(
                "SELECT r.rolname,p.prosecdef,p.proconfig "
                "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                "WHERE p.oid=to_regprocedure("
                "'governance.subject_is_managed(text)')"
            )).mappings().one()
            require(
                subject_proc["rolname"] == "eaag_s041_governance_cap"
                and subject_proc["prosecdef"] is True
                and "search_path=pg_catalog"
                in list(subject_proc["proconfig"] or []),
                "targeted-subject-is-managed-contract",
            )
            privileges = connection.execute(text(
                "SELECT "
                "has_function_privilege('eaag_s02_owner',"
                "'governance.subject_is_managed(text)','EXECUTE') AS root_exec,"
                "has_function_privilege('eaag_s03_identity',"
                "'governance.subject_is_managed(text)','EXECUTE') AS identity_exec,"
                "has_function_privilege('eaag_s041_identity_cap',"
                "'governance.subject_is_managed(text)','EXECUTE') AS capability_exec,"
                "has_function_privilege('eaag_fp005_management',"
                "'governance.subject_is_managed(text)','EXECUTE') AS management_exec,"
                "has_function_privilege('eaag_fp005_operator',"
                "'governance.subject_is_managed(text)','EXECUTE') AS operator_exec,"
                "NOT EXISTS(SELECT 1 FROM pg_proc p CROSS JOIN LATERAL "
                "aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a "
                "WHERE p.oid='governance.subject_is_managed(text)'::regprocedure "
                "AND a.grantee=0 AND a.privilege_type='EXECUTE') AS no_public_exec,"
                "EXISTS(SELECT 1 FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
                "WHERE p.oid='governance.iam_p01_execute("
                "text,jsonb,jsonb,jsonb,text)'::regprocedure "
                "AND r.rolname='eaag_s02_owner' AND p.prosecdef "
                "AND p.proconfig @> ARRAY['search_path=pg_catalog']) "
                "AS root_executor_owner,"
                "has_function_privilege('eaag_fp005_management',"
                "'governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)',"
                "'EXECUTE') AS management_execute_exec"
            )).mappings().one()
            require(
                privileges["root_exec"] is True
                and privileges["identity_exec"] is True
                and privileges["capability_exec"] is True
                and privileges["management_exec"] is False
                and privileges["operator_exec"] is False
                and privileges["no_public_exec"] is True
                and privileges["root_executor_owner"] is True
                and privileges["management_execute_exec"] is True,
                "targeted-authorization-privilege-matrix",
            )
            catalog_facts = {
                "managedGuardEnabled": True,
                "managedGuardSecurityInvoker": True,
                "managedGuardPredicatePresent": True,
                "subjectIsManagedOwner": "eaag_s041_governance_cap",
                "subjectIsManagedSecurityDefiner": True,
                "rootExecuteOnSubjectIsManaged": True,
                "identityWriterExecuteOnSubjectIsManaged": True,
                "capabilityExecuteOnSubjectIsManaged": True,
                "managementExecuteOnSubjectIsManaged": False,
                "operatorExecuteOnSubjectIsManaged": False,
                "publicExecuteOnSubjectIsManaged": False,
                "iamExecuteOwner": "eaag_s02_owner",
                "iamExecuteSecurityDefiner": True,
                "managementExecuteOnRoot": True,
            }
        diag.complete()

        diag.begin(
            "targeted.fixture-provisioning", phase="fixture-init",
            fixture_phase="engine-provisioning", operation="fixture-insert",
            expected="accepted",
        )
        marker = {
            "schemaVersion": "iam-p01-h08-targeted-attempt-v1",
            "mode": "targeted",
            "runId": ownership["runId"],
            "candidateSha256": ownership["candidateSha256"],
            "revision": TARGET_REVISION,
            "startedAt": datetime.now(UTC).isoformat(),
            "outputName": output.name,
            "productionAllowed": False,
        }
        with inputs["attemptPath"].open("x", encoding="utf-8") as stream:
            json.dump(marker, stream, indent=2, sort_keys=True)
            stream.write("\n")
        fixture_engine, dispatcher_engine = fixture_engines(
            owner_engine, secret_dir, attestation,
        )
        engines.extend((fixture_engine, dispatcher_engine))
        diag.complete()

        tokens = OpaqueTokens()
        token = tokens.new()
        digest = tokens.digest(token)
        person_token = tokens.new()
        person_digest = tokens.digest(person_token)
        suffix = attestation["taskId"].removeprefix("nexus-val-")
        prefix = "iv-" + suffix + "-tgt-" + uuid4().hex[:8]
        actor = prefix + "actor"
        operator = prefix + "operator"
        person = prefix + "person"
        org = prefix + "org"
        foreign_org = prefix + "foreign"
        event_time = datetime.now(UTC)
        diag.begin(
            "targeted.fixture-seed", phase="fixture-init",
            fixture_phase="principals", operation="fixture-insert",
            expected="accepted",
        )
        with diag.transaction(fixture_engine, phase="fixture-init") as connection:
            connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            diag.set_fixture_phase("principals")
            for principal_id, name in (
                (operator, "Targeted Validation Operator"),
                (actor, "Targeted Validation Actor"),
            ):
                connection.execute(text(
                    "INSERT INTO identity.principals(principal_id,principal_type,"
                    "display_name,status,version) "
                    "VALUES(:id,'human-user',:name,'active',1)"
                ), {"id": principal_id, "name": name})
            diag.set_fixture_phase("credentials")
            connection.execute(text(
                "INSERT INTO identity.credentials(principal_id,verifier,version,revoked) "
                "VALUES(:id,'$argon2id$validation-fixture',1,false)"
            ), {"id": actor})
            diag.set_fixture_phase("sessions")
            connection.execute(text(
                "INSERT INTO identity.sessions(digest,session_id,principal_id,"
                "credential_version,issuer,audience,issued_at,expires_at,idle_expires_at) "
                "VALUES(:digest,:sid,:actor,1,'eaag-local-isolated','eaag-isolated',"
                "transaction_timestamp()-interval '1 minute',"
                "transaction_timestamp()+interval '1 hour',"
                "transaction_timestamp()+interval '30 minutes')"
            ), {"digest": digest, "sid": prefix + "session", "actor": actor})
            diag.set_fixture_phase("organizations")
            connection.execute(text(
                "INSERT INTO organization.organizations(organization_id,name,"
                "owner_id,owner_type,status,version,created_at,updated_at,"
                "business_timezone,locale) "
                "VALUES(:org,'Targeted validation org',:actor,'human-user','active',1,"
                "transaction_timestamp(),transaction_timestamp(),'UTC','en')"
            ), {"org": org, "actor": actor})
            connection.execute(text(
                "INSERT INTO organization.organizations(organization_id,name,"
                "owner_id,owner_type,status,version,created_at,updated_at,"
                "business_timezone,locale) "
                "VALUES(:org,'Targeted foreign validation org',:owner,'human-user',"
                "'active',1,transaction_timestamp(),transaction_timestamp(),'UTC','en')"
            ), {"org": foreign_org, "owner": operator})
            diag.set_fixture_phase("memberships")
            connection.execute(text(
                "INSERT INTO organization.organization_memberships("
                "organization_id,principal_id,status,version) "
                "VALUES(:org,:actor,'active',1)"
            ), {"org": org, "actor": actor})
            diag.set_fixture_phase("governance")
            role = prefix + "role"
            connection.execute(text(
                "INSERT INTO governance.roles(organization_id,role_id,name,"
                "scope_type,workspace_id,version) "
                "VALUES(:org,:role,'Targeted membership admin',"
                "'organization',NULL,1)"
            ), {"org": org, "role": role})
            connection.execute(text(
                "INSERT INTO governance.role_permissions(organization_id,role_id,"
                "permission_id,scope_type) "
                "VALUES(:org,:role,'membership.manage','organization'),"
                "(:org,:role,'organization.identity.activity.read','organization')"
            ), {"org": org, "role": role})
            connection.execute(text(
                "INSERT INTO governance.assignments(organization_id,assignment_id,"
                "principal_id,principal_type,role_id,scope_type,workspace_id,"
                "version,status,inheritance_scope) "
                "VALUES(:org,:assignment,:actor,'human-user',:role,"
                "'organization',NULL,1,'active','self')"
            ), {"org": org, "assignment": prefix + "assign",
                "actor": actor, "role": role})
            workspace_plan = workspace_fixture_plan(
                prefix, org, foreign_org, actor, operator,
            )
            child_ws = workspace_plan["primaryChild"]
            foreign_child_ws = workspace_plan["foreignChild"]
            diag.set_fixture_phase("workspaces")
            for row in workspace_plan["rows"]:
                connection.execute(text(
                    "INSERT INTO organization.workspaces(workspace_id,"
                    "organization_id,parent_workspace_id,name,owner_id,owner_type,"
                    "status,version,created_at,updated_at,business_timezone,"
                    "policy_refs) "
                    "VALUES(:ws,:org,:parent,'Targeted hierarchy validation',"
                    ":owner,'human-user',:status,1,transaction_timestamp(),"
                    "transaction_timestamp(),NULL,'[]'::jsonb)"
                ), {"ws": row["workspace_id"], "org": row["organization_id"],
                    "parent": row["parent_workspace_id"], "owner": row["owner_id"],
                    "status": row["status"]})
        require(capacity["protectedWorkloadAdmitted"] is True,
                "targeted-capacity-admission")
        diag.complete()

        diag.begin(
            "targeted.enrollment-positive-authorization",
            phase="application-scenarios", operation="membership-mutation",
            expected="accepted",
        )
        enroll_event = "ev" + uuid4().hex[:20]
        enroll_digest = _audit_digest(
            enroll_event, event_time, "identity.management.enroll",
            "role-assignment", Scope("platform"), operator, actor,
        )
        with operator_engine.begin() as connection:
            connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            connection.execute(text(
                "SELECT governance.iam_p01_enroll_platform("
                ":op,:sub,:assignment,:event,:when,:digest)"
            ), {"op": operator, "sub": actor, "assignment": prefix + "auth",
                "event": enroll_event, "when": event_time,
                "digest": enroll_digest})
        diag.complete()

        class Clock:
            def now(self):
                return datetime.now(UTC)

        token_tools = tokens

        class StubService:
            passwords = Argon2Passwords()
            tokens = token_tools
            policy = PasswordPolicy(frozenset({"validation-only-password"}))
            clock = Clock()

        def build_service():
            store = PostgreSQLIdentityManagementStore(
                StubService(), ReferenceEvaluator(), tokens, StubService.clock,
                engine=management_engine,
                verifier=IsolatedIamVerifier(attestation),
            )
            return store, IdentityManagement(store, StubService())

        _store, service = build_service()
        diag.begin(
            "targeted.identity-create", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        create_op = "op" + uuid4().hex[:16]
        created = service.execute(
            token,
            IdentityCommand(
                create_op, "identity.create", Scope("platform"), person, None,
                ResourceName("Targeted Person"),
            ),
            SecretText("validation-password-long-enough"),
        )
        require(
            created.get("outcome") == "committed"
            and created.get("version") == 1
            and created.get("action") == "identity.create"
            and created.get("principalId") == person,
            "targeted-identity-create-receipt",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            principal = connection.execute(text(
                "SELECT display_name,locale,business_timezone,status,version "
                "FROM identity.principals WHERE principal_id=:person"
            ), {"person": person}).mappings().one()
            require(
                principal["display_name"] == "Targeted Person"
                and principal["locale"] == "en"
                and principal["business_timezone"] == "UTC"
                and principal["status"] == "active"
                and principal["version"] == 1,
                "targeted-identity-create-principal",
            )
            credential = connection.execute(text(
                "SELECT version,revoked FROM identity.credentials "
                "WHERE principal_id=:person"
            ), {"person": person}).mappings().one()
            require(credential["version"] == 1 and credential["revoked"] is False,
                    "targeted-identity-create-credential")
        diag.complete()

        diag.begin(
            "targeted.managed-subject-fixture", phase="fixture-init",
            fixture_phase="memberships", operation="fixture-insert",
            expected="accepted",
        )
        role_protected = prefix + "protected-role"
        with diag.transaction(fixture_engine, phase="fixture-init") as connection:
            connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            diag.set_fixture_phase("memberships")
            connection.execute(text(
                "INSERT INTO organization.organization_memberships("
                "organization_id,principal_id,status,version) "
                "VALUES(:org,:person,'active',1)"
            ), {"org": org, "person": person})
            diag.set_fixture_phase("governance")
            connection.execute(text(
                "INSERT INTO governance.roles(organization_id,role_id,name,"
                "scope_type,workspace_id,version) "
                "VALUES(:org,:role,'Targeted protected role','organization',NULL,1)"
            ), {"org": org, "role": role_protected})
            connection.execute(text(
                "INSERT INTO governance.role_permissions(organization_id,role_id,"
                "permission_id,scope_type) "
                "VALUES(:org,:role,'role.manage','organization')"
            ), {"org": org, "role": role_protected})
            connection.execute(text(
                "INSERT INTO governance.assignments(organization_id,assignment_id,"
                "principal_id,principal_type,role_id,scope_type,workspace_id,"
                "version,status,inheritance_scope) "
                "VALUES(:org,:assignment,:person,'human-user',:role,"
                "'organization',NULL,1,'active','self')"
            ), {"org": org, "assignment": prefix + "protected-assign",
                "person": person, "role": role_protected})
            diag.set_fixture_phase("coverage")
            connection.execute(text(
                "INSERT INTO governance.administrative_coverage("
                "organization_id,permissions,coordinated) "
                "VALUES(:org,CAST('[\"role.manage\"]' AS jsonb),true)"
            ), {"org": org})
            diag.set_fixture_phase("sessions")
            connection.execute(text(
                "INSERT INTO identity.sessions(digest,session_id,principal_id,"
                "credential_version,issuer,audience,issued_at,expires_at,"
                "idle_expires_at) "
                "VALUES(:digest,:sid,:person,1,'eaag-local-isolated','eaag-isolated',"
                "transaction_timestamp()-interval '1 minute',"
                "transaction_timestamp()+interval '1 hour',"
                "transaction_timestamp()+interval '30 minutes')"
            ), {"digest": person_digest, "sid": prefix + "person-session",
                "person": person})
        diag.complete()

        diag.begin(
            "targeted.subject-is-managed-root-execution",
            phase="application-scenarios", operation="read-model",
            expected="accepted",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            require(
                connection.execute(text(
                    "SELECT governance.subject_is_managed(:person)"
                ), {"person": person}).scalar_one() is True,
                "targeted-managed-subject-projection-false",
            )
        require(
            catalog_facts["rootExecuteOnSubjectIsManaged"] is True
            and catalog_facts["publicExecuteOnSubjectIsManaged"] is False
            and catalog_facts["iamExecuteOwner"] == "eaag_s02_owner"
            and catalog_facts["iamExecuteSecurityDefiner"] is True
            and catalog_facts["managedGuardSecurityInvoker"] is True,
            "targeted-root-effective-role-facts",
        )
        diag.complete()

        diag.begin(
            "targeted.identity-update-preferences", phase="application-scenarios",
            operation="identity-mutation", expected="accepted",
        )
        update_op = "op" + uuid4().hex[:16]
        changed = service.execute(
            token,
            IdentityCommand(
                update_op, "identity.update", Scope("platform"), person,
                ConcurrencyVersion(1), ResourceName("Targeted Updated Person"),
                None, IdentityPreferences("fa", BusinessTimezone("Asia/Tehran")),
            ),
        )
        require(
            changed.get("outcome") == "committed"
            and changed.get("version") == 2
            and changed.get("action") == "identity.update",
            "targeted-identity-update-receipt",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            updated = connection.execute(text(
                "SELECT display_name,locale,business_timezone,status,version "
                "FROM identity.principals WHERE principal_id=:person"
            ), {"person": person}).mappings().one()
            require(
                updated["display_name"] == "Targeted Updated Person"
                and updated["locale"] == "fa"
                and updated["business_timezone"] == "Asia/Tehran"
                and updated["status"] == "active"
                and updated["version"] == 2,
                "targeted-identity-update-principal",
            )
            require(
                connection.execute(text(
                    "SELECT governance.subject_is_managed(:person)"
                ), {"person": person}).scalar_one() is True,
                "targeted-update-managed-subject-projection",
            )
        diag.complete()

        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            before_trigger_events = connection.execute(text(
                "SELECT count(*) FROM audit.events"
            )).scalar_one()
            before_trigger_outbox = connection.execute(text(
                "SELECT count(*) FROM audit.outbox"
            )).scalar_one()
            before_trigger_receipts = connection.execute(text(
                "SELECT count(*) FROM identity.iam_operation_receipts "
                "WHERE actor_id=:actor"
            ), {"actor": actor}).scalar_one()
        diag.begin(
            "targeted.negative-trigger-authorization",
            phase="application-scenarios", operation="authorization-denial",
            expected="denied-expected",
        )
        with identity_engine.connect() as connection:
            transaction = connection.begin()
            try:
                try:
                    connection.execute(text(
                        "UPDATE identity.principals SET status='disabled',"
                        "version=version+1 WHERE principal_id=:person AND version=2"
                    ), {"person": person})
                except DBAPIError as error:
                    require(
                        safe_sqlstate(error) == "42501",
                        "targeted-managed-guard-denial-missing",
                    )
                    diagnostic = getattr(
                        getattr(error, "orig", None), "diag", None,
                    )
                    require(
                        getattr(diagnostic, "message_primary", None)
                        == "coordinated Identity path required",
                        "targeted-managed-guard-denial-message",
                    )
                else:
                    require(False, "targeted-managed-guard-bypass-accepted")
            finally:
                transaction.rollback()
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            require(
                tuple(connection.execute(text(
                    "SELECT status,version FROM identity.principals "
                    "WHERE principal_id=:person"
                ), {"person": person}).one()) == ("active", 2),
                "targeted-managed-guard-rollback",
            )
            require(
                connection.execute(text(
                    "SELECT count(*) FROM audit.events"
                )).scalar_one() == before_trigger_events
                and connection.execute(text(
                    "SELECT count(*) FROM audit.outbox"
                )).scalar_one() == before_trigger_outbox
                and connection.execute(text(
                    "SELECT count(*) FROM identity.iam_operation_receipts "
                    "WHERE actor_id=:actor"
                ), {"actor": actor}).scalar_one() == before_trigger_receipts,
                "targeted-managed-guard-side-effects",
            )
        diag.complete()

        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            before_negative_events = connection.execute(text(
                "SELECT count(*) FROM audit.events"
            )).scalar_one()
            before_negative_outbox = connection.execute(text(
                "SELECT count(*) FROM audit.outbox"
            )).scalar_one()
        diag.begin(
            "targeted.negative-platform-authorization",
            phase="application-scenarios", operation="authorization-denial",
            expected="denied-expected",
        )
        negative_op = "op" + uuid4().hex[:16]
        try:
            service.execute(
                person_token,
                IdentityCommand(
                    negative_op, "identity.update", Scope("platform"), person,
                    ConcurrencyVersion(2), ResourceName("Unauthorized Change"),
                    None, IdentityPreferences("en", BusinessTimezone("UTC")),
                ),
            )
        except AuthorizationDenied:
            pass
        else:
            require(False, "targeted-low-privilege-update-authorized")
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            require(
                tuple(connection.execute(text(
                    "SELECT display_name,locale,business_timezone,status,version "
                    "FROM identity.principals WHERE principal_id=:person"
                ), {"person": person}).one())
                == ("Targeted Updated Person", "fa", "Asia/Tehran",
                    "active", 2),
                "targeted-negative-mutation",
            )
            require(
                connection.execute(text(
                    "SELECT count(*) FROM identity.iam_operation_receipts "
                    "WHERE actor_id=:person AND operation_id=:op"
                ), {"person": person, "op": negative_op}).scalar_one() == 0,
                "targeted-negative-receipt",
            )
            require(
                connection.execute(text(
                    "SELECT count(*) FROM audit.events"
                )).scalar_one() == before_negative_events + 1
                and connection.execute(text(
                    "SELECT count(*) FROM audit.outbox"
                )).scalar_one() == before_negative_outbox + 1,
                "targeted-negative-denial-audit",
            )
            require(
                connection.execute(text(
                    "SELECT EXISTS(SELECT 1 FROM audit.events e "
                    "JOIN audit.outbox o USING(audit_event_id) "
                    "WHERE e.principal_id=:person AND e.action='identity.update' "
                    "AND e.outcome='denied' AND e.resource_id IS NULL "
                    "AND e.scope_type='platform')"
                ), {"person": person}).scalar_one() is True,
                "targeted-negative-denial-audit-event",
            )
        diag.complete()

        diag.begin(
            "targeted.cross-tenant-denial", phase="application-scenarios",
            operation="authorization-denial", expected="denied-expected",
        )
        tenant_before = _enrollment_snapshot(owner_engine, person)
        denied_scopes = (
            Scope("organization", OrganizationId(foreign_org)),
            Scope(
                "workspace", OrganizationId(foreign_org),
                WorkspaceId(foreign_child_ws),
            ),
            Scope("workspace", OrganizationId(org), WorkspaceId(child_ws)),
        )
        denied_operations = []
        for denied_scope in denied_scopes:
            denied_op = "op" + uuid4().hex[:16]
            denied_operations.append(denied_op)
            try:
                service.execute(
                    token,
                    IdentityCommand(
                        denied_op, "membership.add", denied_scope, person, None,
                    ),
                )
            except AuthorizationDenied:
                pass
            else:
                require(False, "targeted-cross-tenant-membership-authorized")
        tenant_after = _enrollment_snapshot(owner_engine, person)
        require(
            all(
                tenant_before[key] == tenant_after[key]
                for key in (
                    "authorities", "organization_memberships",
                    "workspace_memberships", "assignments",
                )
            ),
            "targeted-cross-tenant-mutation",
        )
        require(
            tenant_after["events"] == tenant_before["events"] + len(denied_scopes)
            and tenant_after["outbox"]
            == tenant_before["outbox"] + len(denied_scopes),
            "targeted-cross-tenant-denial-audit",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            for denied_op in denied_operations:
                require(
                    connection.execute(text(
                        "SELECT count(*) FROM identity.iam_operation_receipts "
                        "WHERE actor_id=:actor AND operation_id=:op"
                    ), {"actor": actor, "op": denied_op}).scalar_one() == 0,
                    "targeted-cross-tenant-receipt",
                )
        diag.complete()

        diag.begin(
            "targeted.audit-receipt-consistency", phase="application-scenarios",
            operation="read-model", expected="accepted",
        )
        _store2, service2 = build_service()
        reconciled_create = service2.reconcile(
            token, Scope("platform"), create_op, "identity.create",
        )
        require(
            reconciled_create == created,
            "targeted-durable-create-receipt-reconcile",
        )
        reconciled_update = service2.reconcile(
            token, Scope("platform"), update_op, "identity.update",
        )
        require(
            reconciled_update == changed,
            "targeted-durable-update-receipt-reconcile",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            receipts = connection.execute(text(
                "SELECT operation_id,receipt FROM identity.iam_operation_receipts "
                "WHERE actor_id=:actor ORDER BY operation_id"
            ), {"actor": actor}).mappings().all()
            require(
                {row["operation_id"] for row in receipts}
                == {create_op, update_op},
                "targeted-receipt-inventory",
            )
            expected_receipts = {
                create_op: ("identity.create", 1),
                update_op: ("identity.update", 2),
            }
            for row in receipts:
                receipt = row["receipt"]
                action, version = expected_receipts[row["operation_id"]]
                require(
                    isinstance(receipt, dict)
                    and receipt.get("operationId") == row["operation_id"]
                    and receipt.get("action") == action
                    and receipt.get("scope") == {"type": "platform"}
                    and receipt.get("principalId") == person
                    and receipt.get("version") == version
                    and receipt.get("outcome") == "committed"
                    and re.fullmatch(
                        r"[0-9a-f]{64}", str(receipt.get("fingerprint", "")),
                    ) is not None,
                    "targeted-receipt-consistency",
                )
            rows = connection.execute(text(
                "SELECT e.action,e.outcome,o.audit_event_id IS NOT NULL AS outbox "
                "FROM audit.events e LEFT JOIN audit.outbox o USING(audit_event_id) "
                "WHERE e.action IN ('identity.create','identity.update') "
                "AND e.principal_id=:actor AND e.resource_id=:person "
                "AND e.outcome='succeeded' AND e.scope_type='platform'"
            ), {"actor": actor, "person": person}).mappings().all()
            require(
                sorted((row["action"], row["outbox"]) for row in rows)
                == [("identity.create", True), ("identity.update", True)],
                "targeted-audit-create-update-consistency",
            )
        diag.complete()

        diag.begin(
            "targeted.transaction-atomicity", phase="application-scenarios",
            operation="rollback-regression", expected="rejected",
        )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            atomic_before_events = connection.execute(text(
                "SELECT count(*) FROM audit.events"
            )).scalar_one()
            atomic_before_outbox = connection.execute(text(
                "SELECT count(*) FROM audit.outbox"
            )).scalar_one()
            atomic_before_receipts = connection.execute(text(
                "SELECT count(*) FROM identity.iam_operation_receipts"
            )).scalar_one()
        revoke_op = "op" + uuid4().hex[:16]
        try:
            service2.execute(
                token,
                IdentityCommand(
                    revoke_op, "membership.revoke",
                    Scope("organization", OrganizationId(org)), person,
                    ConcurrencyVersion(1),
                ),
            )
        except InvariantViolation:
            pass
        else:
            require(False, "targeted-last-administrator-protection-missing")
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            require(
                tuple(connection.execute(text(
                    "SELECT status,version FROM organization.organization_memberships "
                    "WHERE organization_id=:org AND principal_id=:person"
                ), {"org": org, "person": person}).one()) == ("active", 1),
                "targeted-transaction-atomicity-membership",
            )
            require(
                connection.execute(text(
                    "SELECT count(*) FROM audit.events"
                )).scalar_one() == atomic_before_events
                and connection.execute(text(
                    "SELECT count(*) FROM audit.outbox"
                )).scalar_one() == atomic_before_outbox
                and connection.execute(text(
                    "SELECT count(*) FROM identity.iam_operation_receipts"
                )).scalar_one() == atomic_before_receipts,
                "targeted-transaction-atomicity-side-effects",
            )
            require(
                connection.execute(text(
                    "SELECT count(*) FROM identity.iam_operation_receipts "
                    "WHERE actor_id=:actor AND operation_id=:op"
                ), {"actor": actor, "op": revoke_op}).scalar_one() == 0,
                "targeted-transaction-atomicity-receipt",
            )
        diag.complete()

        diag.begin(
            "targeted.platform-chain-and-outbox", phase="application-scenarios",
            operation="chain-verification", expected="accepted",
        )
        with identity_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            require(
                verify_platform_history_with_executor(
                    connection.execute,
                ).complete is True,
                "targeted-platform-chain-incomplete",
            )
        with owner_engine.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            require(
                connection.exec_driver_sql(
                    "SELECT NOT EXISTS(SELECT 1 FROM audit.events e "
                    "LEFT JOIN audit.outbox o USING(audit_event_id) "
                    "WHERE o.audit_event_id IS NULL)"
                ).scalar_one() is True,
                "targeted-event-outbox-orphan",
            )
        diag.complete()

        diag.begin(
            "targeted.evidence-write", phase="evidence-write",
            operation="evidence-write", expected="accepted",
        )
        result = {
            "schemaVersion": TARGETED_SCHEMA_VERSION,
            "status": "passed",
            "mode": "targeted",
            "runId": ownership["runId"],
            "clusterId": ownership["clusterId"],
            "database": database,
            "candidateSha256": ownership["candidateSha256"],
            "revision": TARGET_REVISION,
            "pinnedPostgresqlImage": PINNED_POSTGRESQL_IMAGE,
            "liveExecuted": True,
            "httpOrBrowserRequired": False,
            "fullRuntimeStarted": False,
            "fullOwnerValidationSubstituted": False,
            "productionAllowed": False,
            "engineeringAcceptanceGranted": False,
            "runtimeAcceptanceGranted": False,
            "targetedScenarios": {
                "identityCreate": True,
                "identityPreferencesUpdate": True,
                "managedDisableGuardTrigger": True,
                "subjectIsManagedRootExecution": True,
                "positiveAuthorization": True,
                "negativeAuthorization": True,
                "crossTenantDenial": True,
                "auditAndReceiptConsistency": True,
                "transactionAtomicity": True,
            },
            "catalogFacts": catalog_facts,
            "capacityAdmission": capacity,
            "completedScenarioIds": list(TARGETED_SCENARIO_IDS),
            "diagnosticsFile": DIAGNOSTICS_FILENAME,
            "diagnosticsSchema": DIAGNOSTICS_SCHEMA,
            "attemptMarkerFile": TARGETED_ATTEMPT_FILENAME,
        }
        with output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        diag.complete()
        diagnostics_written = write_diagnostics_file(
            output, diag.success_report(),
        )
        require(
            diagnostics_written is not None
            and diagnostics_written.is_file()
            and not diagnostics_written.is_symlink(),
            "targeted-diagnostics-evidence-write",
        )
        return 0
    except Exception as error:
        try:
            report = diag.failure_report(error)
            print(PostgreSQLValidationDiagnostics.serialize(report), file=sys.stderr)
            if output_path is not None:
                write_diagnostics_file(output_path, report)
            print(
                "ACC-01-IAM-P01 targeted PostgreSQL integration failed closed; "
                "preserve the isolated target, evidence and run directory",
                file=sys.stderr,
            )
        except BaseException:
            try:
                print(
                    '{"schemaVersion":"iam-p01-h08-targeted-postgresql-'
                    'integration-v1","status":"failed",'
                    '"productionAllowed":false}',
                    file=sys.stderr,
                )
            except BaseException:
                pass
        return 1
    finally:
        for engine in engines:
            try:
                engine.dispose()
            except Exception:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--static-only", action="store_true")
    mode.add_argument("--owner-run", action="store_true")
    parser.add_argument("--directory")
    parser.add_argument("--secrets")
    parser.add_argument("--output")
    parser.add_argument("--approved-audit-body-sha256")
    parser.add_argument("--approved-authorization-bodies-sha256")
    parser.add_argument("--approved-max-database-bytes", type=int, default=0)
    parser.add_argument(
        "--scenario-set", choices=("targeted", "full"), default="targeted",
    )
    args = parser.parse_args(argv)
    if args.static_only:
        print(json.dumps(validate_static_contract(), indent=2, sort_keys=True))
        return 0
    if getattr(args, "directory", None) is None:
        parser.error("--directory is required with --owner-run")
    try:
        if args.scenario_set == "full":
            return run_owner(args)
        return run_targeted(args)
    except ValueError as error:
        print(json.dumps({
            "schemaVersion": SCHEMA_VERSION,
            "status": "failed",
            "category": str(error),
            "rawExceptionExcluded": True,
            "productionAllowed": False,
            "engineeringAcceptanceGranted": False,
        }, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
