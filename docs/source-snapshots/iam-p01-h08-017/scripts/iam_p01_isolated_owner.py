"""Owner-only VAL-AD-001 isolated environment preparation for IAM P01.

No Docker/network/database action happens on import. Reuses the accepted
`isolated_validation` ownership contracts and `isolated_validation_docker`
resource adapter. All credentials remain in Owner-protected files; output and
evidence contain no passwords. The retained database is never selected.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from acc01_migrate import (
    ROOT,
    _engine,
    _install_schema,
    _verified_sources,
    read_secret,
)
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.platform_history import verify_platform_history_with_executor
from iam_p01_preparation import (
    PreparationTrace,
    audit_reader,
    repository_location,
    verify_cleanup_catalog,
)
from isolated_validation import (
    STATES,
    ValidationRejected,
    attest,
    persist,
    plan,
    require,
    validate_plan,
)
from isolated_validation_docker import bind_existing, cleanup, create, verify_all
from sqlalchemy import URL, text

RUNTIME_ROLES = ("eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator")
CREDENTIALS = ("bootstrap", *RUNTIME_ROLES, "fixture_actor", "fixture_operator",
               "fixture_coordination", "fixture_dispatch")
P01_MANIFEST = ROOT / "docs/acc01-iam-p01-source-delta.json"
P01_INVENTORY_STATUS = "IAM-P01-H08-016_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION"
P01_BASELINE = "9ce8e8944783296704c2366d16ebf4ff8ef666a6"
P01_PREDECESSOR_SHA256 = "f39cd291318d6214317d698a96b8ea9132cb3557764acae66f3cf4ce5d8cfa4b"
P01_PRE_016_ACC01_DIAGNOSTICS_SHA256 = (
    "f4ab3feab23caee37c8a2ed44b588ba17176aaf3ac66d1078d9256e8409e3fb3"
)
P01_SNAPSHOT_016_ORIGINALS = (
    "deployments/local/acc01/iam-p01-authorization-sources.json",
    "deployments/local/acc01/migration-sources.json",
    "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql",
    "docs/13-development/open-issues-and-validation.md",
    "packages/persistence/src/eaag_persistence/acc01_diagnostics.py",
    "packages/persistence/src/eaag_persistence/iam_authorization_envelope.py",
    "packages/persistence/src/eaag_persistence/repositories.py",
    "scripts/acc01-iam-p01-owner-validation.ps1",
    "scripts/iam_p01_authorization_contracts.py",
    "scripts/iam_p01_isolated_owner.py",
    "scripts/iam_p01_permission_successor.py",
    "scripts/iam_p01_pg_diagnostics.py",
    "scripts/iam_p01_postgresql_validation.py",
    "scripts/iam_p01_preparation.py",
    "scripts/iam-p01-h08-owner.ps1",
    "scripts/iam-p01-isolated-owner.ps1",
    "scripts/iam-p01-output-contract.ps1",
    "tests/identity/test_iam_p01_h08.py",
    "tests/identity/test_iam_p01_preservation.py",
)
P01_ADDITIONAL_PATHS = frozenset({
    "docs/13-development/acc01-iam-p01-h08-016-handoff.md",
    "docs/acc01-iam-p01-h08-015-source-delta.json",
    "docs/source-snapshots/iam-p01-h08-016/deployments/local/acc01/iam-p01-authorization-sources.json",
    "docs/source-snapshots/iam-p01-h08-016/deployments/local/acc01/migration-sources.json",
    "docs/source-snapshots/iam-p01-h08-016/deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql",
    "docs/source-snapshots/iam-p01-h08-016/docs/13-development/open-issues-and-validation.md",
    "docs/source-snapshots/iam-p01-h08-016/packages/persistence/src/eaag_persistence/acc01_diagnostics.py",
    "docs/source-snapshots/iam-p01-h08-016/packages/persistence/src/eaag_persistence/iam_authorization_envelope.py",
    "docs/source-snapshots/iam-p01-h08-016/packages/persistence/src/eaag_persistence/repositories.py",
    "docs/source-snapshots/iam-p01-h08-016/scripts/acc01-iam-p01-owner-validation.ps1",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam-p01-h08-owner.ps1",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam-p01-isolated-owner.ps1",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam-p01-output-contract.ps1",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_authorization_contracts.py",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_isolated_owner.py",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_permission_successor.py",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_pg_diagnostics.py",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_postgresql_validation.py",
    "docs/source-snapshots/iam-p01-h08-016/scripts/iam_p01_preparation.py",
    "docs/source-snapshots/iam-p01-h08-016/tests/identity/test_iam_p01_h08.py",
    "docs/source-snapshots/iam-p01-h08-016/tests/identity/test_iam_p01_preservation.py",
    "packages/persistence/src/eaag_persistence/acc01_diagnostics.py",
    "scripts/iam_p01_h08_live_harness.py",
    "tests/identity/test_iam_p01_h08_016.py",
    "scripts/iam-p01-h08-targeted-owner.ps1",
    "tests/identity/iam_p01_h08_016_targeted_owner_harness.ps1",
})
P01_TASK_PATH_COUNT = 204
P01_H08_PATHS = frozenset({
    "deployments/local/acc01/iam-p01-authorization-sources.json",
    "deployments/local/acc01/migration-sources.json",
    "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql",
    "docs/13-development/acc01-iam-p01-h08-016-handoff.md",
    "docs/13-development/open-issues-and-validation.md",
    "scripts/iam-p01-h08-targeted-owner.ps1",
    "tests/identity/iam_p01_h08_016_targeted_owner_harness.ps1",
    "docs/acc01-iam-p01-source-delta.json",
    "packages/persistence/src/eaag_persistence/acc01_diagnostics.py",
    "packages/persistence/src/eaag_persistence/repositories.py",
    "scripts/acc01-iam-p01-owner-validation.ps1",
    "scripts/iam-p01-h08-owner.ps1",
    "scripts/iam-p01-isolated-owner.ps1",
    "scripts/iam-p01-output-contract.ps1",
    "scripts/iam_p01_authorization_contracts.py",
    "scripts/iam_p01_h08_live_harness.py",
    "scripts/iam_p01_isolated_owner.py",
    "scripts/iam_p01_permission_successor.py",
    "scripts/iam_p01_pg_diagnostics.py",
    "scripts/iam_p01_postgresql_validation.py",
    "scripts/iam_p01_preparation.py",
    "tests/identity/test_iam_p01_h08.py",
    "tests/identity/test_iam_p01_h08_016.py",
    "tests/identity/test_iam_p01_preservation.py",
})
FROZEN = {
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


def validate_p01_inventory(value, root=ROOT):
    """Validate the fixed H08 contract and every source fingerprint."""
    require(isinstance(value, dict), "p01-source-inventory-object")
    require(value.get("schemaVersion") == "iam-p01-h08-016-source-v1",
            "p01-source-inventory-schema")
    require(value.get("predecessorManifest") == "docs/acc01-iam-p01-h08-015-source-delta.json"
            and value.get("predecessorManifestSha256") == P01_PREDECESSOR_SHA256,
            "p01-source-inventory-predecessor")
    require(value.get("authorization") == "IAM-P01-OWNER-AUTH-001",
            "p01-source-inventory-authorization")
    require(value.get("status") == P01_INVENTORY_STATUS, "p01-source-inventory-status")
    require(value.get("baselineCommit") == P01_BASELINE, "p01-source-inventory-baseline")
    require(value.get("targetRevision") == "acc01_008", "p01-source-inventory-target-revision")
    require(value.get("inventorySelfExcluded") is True
            and value.get("testsExecuted") is True
            and value.get("offlineValidationExecuted") is True
            and value.get("runtimeValidationExecuted") is False
            and value.get("runtimeAcceptanceGranted") is False
            and value.get("engineeringAcceptanceGranted") is False
            and value.get("productionAllowed") is False,
            "p01-source-inventory-evidence-boundary")
    changed = value.get("changedFiles")
    preserved = value.get("preservedFiles")
    h08_paths = value.get("h08ChangedPaths")
    require(isinstance(changed, list) and isinstance(preserved, list)
            and isinstance(h08_paths, list), "p01-source-inventory-lists")
    require(value.get("totalTaskPaths") == P01_TASK_PATH_COUNT
            and len(changed) + len(preserved) == P01_TASK_PATH_COUNT,
            "p01-source-inventory-count")
    require(set(h08_paths) == P01_H08_PATHS and len(h08_paths) == len(P01_H08_PATHS),
            "p01-source-inventory-h08-path-contract")
    changed_paths = {row.get("path") for row in changed if isinstance(row, dict)}
    preserved_paths = {row.get("path") for row in preserved if isinstance(row, dict)}
    require((P01_H08_PATHS - {"docs/acc01-iam-p01-source-delta.json"}) <= changed_paths
            and not (set(h08_paths) & preserved_paths),
            "p01-source-inventory-h08-preservation-overlap")
    rows = changed + preserved
    predecessor_path = Path(root) / "docs/acc01-iam-p01-h08-015-source-delta.json"
    require(hashlib.sha256(predecessor_path.read_bytes()).hexdigest() == P01_PREDECESSOR_SHA256,
            "p01-predecessor-archive-changed")
    predecessor = json.loads(predecessor_path.read_text("utf-8"))
    baseline_rows = {
        row["path"]: row
        for row in predecessor["changedFiles"] + predecessor["preservedFiles"]
    }
    require(len(baseline_rows) == 178, "p01-015-predecessor-count")
    expected_paths = set(baseline_rows) | P01_ADDITIONAL_PATHS
    expected_changed = P01_H08_PATHS - {"docs/acc01-iam-p01-source-delta.json"}
    require(changed_paths == expected_changed
            and preserved_paths == expected_paths - expected_changed,
            "p01-source-inventory-preservation-contract")
    require({row.get("path") for row in rows if isinstance(row, dict)}
            == expected_paths, "p01-exact-task-path-set")
    for row in preserved:
        if row.get("path") in baseline_rows:
            require(row["sha256"] == baseline_rows[row["path"]]["sha256"]
                    and row["bytes"] == baseline_rows[row["path"]]["bytes"],
                    "p01-preserved-predecessor-pin-changed")
    pinned_preserved = {row["path"]: row["sha256"] for row in preserved}
    require(
        pinned_preserved["docs/acc01-iam-p01-h08-015-source-delta.json"]
        == P01_PREDECESSOR_SHA256,
        "p01-016-predecessor-archive-pin",
    )
    for original in P01_SNAPSHOT_016_ORIGINALS:
        snapshot = "docs/source-snapshots/iam-p01-h08-016/" + original
        expected = (
            baseline_rows[original]["sha256"]
            if original in baseline_rows else P01_PRE_016_ACC01_DIAGNOSTICS_SHA256
        )
        require(pinned_preserved.get(snapshot) == expected, "p01-016-snapshot-pin")
    require(len(rows) == len({row.get("path") for row in rows if isinstance(row, dict)}),
            "p01-source-inventory-duplicate-path")
    root = Path(root).resolve()

    def safe_path(relative_value):
        require(isinstance(relative_value, str) and relative_value, "p01-source-path")
        relative = Path(relative_value)
        require(not relative.is_absolute() and ".." not in relative.parts, "p01-source-path")
        path = root / relative
        require(path.resolve().is_relative_to(root), "p01-source-path")
        require(path.is_file() and not path.is_symlink(), "p01-source-path")
        node = path
        while node != root:
            require(not node.is_symlink() and not (
                hasattr(node, "is_junction") and node.is_junction()
            ), "p01-source-path")
            node = node.parent
        return path
    for row in rows:
        require(isinstance(row, dict)
                and re.fullmatch(r"[a-f0-9]{64}", str(row.get("sha256", ""))) is not None
                and type(row.get("bytes")) is int and row["bytes"] >= 0,
                "p01-source-inventory-row")
        path = safe_path(row["path"])
        require(path.stat().st_size == row["bytes"], "p01-source-size")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"],
                "p01-preserved-hash" if row in preserved else "p01-source-hash")
    return hashlib.sha256((root / "docs/acc01-iam-p01-source-delta.json").read_bytes()).hexdigest()


def p01_candidate_identity():
    """Validate the authoritative IAM-P01 candidate, never the superseded ORG candidate."""
    value = json.loads(P01_MANIFEST.read_text("utf-8"))
    validate_p01_inventory(value)
    for name, digest in FROZEN.items():
        require(
            hashlib.sha256(
                (ROOT / "deployments/local/acc01/migrations" / name).read_bytes()
            ).hexdigest() == digest,
            "p01-frozen-migration",
        )
    migration_manifest = json.loads(
        (ROOT / "deployments/local/acc01/iam-p01-migration-sources.json").read_text("utf-8")
    )
    require(
        migration_manifest.get("predecessor") == "acc01_005"
        and migration_manifest.get("revision") == "acc01_006"
        and migration_manifest.get("path")
        == "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql",
        "p01-migration-manifest",
    )
    migration_006 = ROOT / migration_manifest["path"]
    require(migration_006.is_file() and not migration_006.is_symlink(), "p01-migration-path")
    require(
        hashlib.sha256(migration_006.read_bytes()).hexdigest()
        == migration_manifest.get("sha256"),
        "p01-migration-hash",
    )
    source_manifest = json.loads(
        (ROOT / "deployments/local/acc01/migration-sources.json").read_text("utf-8")
    )
    source_hashes = {row.get("path"): row.get("sha256") for row in source_manifest.get("files", [])}
    require(source_hashes.get(migration_manifest["path"]) == migration_manifest.get("sha256"),
            "p01-migration-inventory")
    for name, digest in FROZEN.items():
        relative = "deployments/local/acc01/migrations/" + name
        require(source_hashes.get(relative) == digest, "p01-migration-inventory")
    # Pure source verification belongs before Plan creates private artifacts or
    # Prepare creates resources, not first inside the schema transaction.
    _verified_sources()
    from iam_p01_permission_successor import verified_successor
    verified_successor()
    from iam_p01_authorization_successor import verified_authorization_successor
    verified_authorization_successor()
    diagnostic_manifest = ROOT / "docs/acc01-iam-p01-h08-diagnostic-sources-v2.json"
    require(hashlib.sha256(diagnostic_manifest.read_bytes()).hexdigest()
            == "516d62b133b1fddd5af15db1708946ee8a658e41169ee6227ddf19b6350259bb",
            "p01-preserved-v2-diagnostic-manifest")
    for row in json.loads(diagnostic_manifest.read_text("utf-8"))["files"]:
        require(hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest() == row["sha256"],
                "p01-preserved-v2-diagnostic-source")
    return hashlib.sha256(P01_MANIFEST.read_bytes()).hexdigest()


class IsolatedRun:
    def __init__(self, directory):
        supplied = Path(directory).absolute()
        for node in (supplied, *supplied.parents):
            require(not node.is_symlink() and not (
                hasattr(node, "is_junction") and node.is_junction()
            ), "run-directory-reparse-point")
        self.directory = supplied.resolve()
        self.path = self.directory / "ownership.json"
        require(self.directory.is_dir() and not self.directory.is_symlink(), "run-directory")
        require(not self.path.is_symlink(), "ownership-path")
        self.value = validate_plan(json.loads(self.path.read_text("utf-8")))
        require(self.directory.name == self.value["runId"], "run-directory-identity")
        self.credentials = self.directory / "credentials"
        require(
            not self.credentials.is_symlink() and self.credentials.is_dir(),
            "credential-directory",
        )

    def save(self):
        persist(self.path, self.value)

    def owner_engine(self):
        return _engine(URL.create(
            "postgresql+psycopg", username="nexus_validation_owner",
            password=read_secret(self.credentials / "bootstrap"),
            host="127.0.0.1", port=self.value["port"], database=self.value["database"],
        ))

    def reattest(self, expected_revision="acc01_008", *, require_permission_successor=True):
        engine = self.owner_engine()
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                require(connection.exec_driver_sql(
                    "SELECT task_id,cluster_id FROM acc01_target.attestation()"
                ).all() == [(self.value["runId"], self.value["clusterId"])], "isolated-attestation")
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == [expected_revision], "isolated-revision")
                if require_permission_successor:
                    from iam_p01_permission_successor import verify_permission_successor
                    verify_permission_successor(connection)
                    if expected_revision == "acc01_008":
                        from eaag_persistence.iam_authorization_envelope import (
                            verify_iam_authorization_envelope,
                        )
                        verify_iam_authorization_envelope(connection)
        finally:
            engine.dispose()

    def prepare(self, image, target_revision="acc01_008"):
        require(
            target_revision in {"acc01_006", "acc01_007", "acc01_008"},
            "prepare-target-revision",
        )
        require(self.value["state"] == STATES[0], "prepare-state-no-retry")
        require(self.value["image"] == image, "prepare-image")
        require(p01_candidate_identity() == self.value["candidateSha256"], "candidate-changed")
        self.trace = PreparationTrace(self.directory, self.value)
        try:
            result = self._prepare(image, target_revision)
            self.trace.value["status"] = "prepared-not-runtime-validated"
            self.trace.save()
            return result
        except BaseException as error:
            try:
                self.trace.failure(error)
            except Exception:
                print(
                    "Preparation diagnostic persistence failed; "
                    "preserve run and inspect ownership.",
                    file=sys.stderr,
                )
            raise

    def _prepare(self, image, target_revision):
        require(self.value["state"] == STATES[0], "prepare-state")
        require(self.value["image"] == image, "prepare-image")
        require(p01_candidate_identity() == self.value["candidateSha256"], "candidate-changed")
        self.trace.operation("prepare-resource-creation")
        create(self.value, self.credentials)
        self.value["state"] = STATES[1]
        self.save()
        self.trace.checkpoint("resources-bound")
        self.trace.operation("prepare-target-attestation")
        engine = self.owner_engine()
        try:
            with engine.connect() as connection:
                cluster = attest(self.value, {
                    "database": connection.exec_driver_sql(
                        "SELECT current_database()"
                    ).scalar_one(),
                    "sessionUser": connection.exec_driver_sql("SELECT session_user").scalar_one(),
                    "currentUser": connection.exec_driver_sql("SELECT current_user").scalar_one(),
                    "host": "127.0.0.1", "port": self.value["port"],
                    "clusterId": connection.exec_driver_sql(
                        "SELECT system_identifier::text FROM pg_control_system()"
                    ).scalar_one(), "serverVersion": connection.exec_driver_sql(
                        "SELECT current_setting('server_version_num')::integer"
                    ).scalar_one(), "marker": connection.exec_driver_sql(
                        "SELECT shobj_description(oid,'pg_database') "
                        "FROM pg_database WHERE datname=current_database()"
                    ).scalar_one(),
                }, fresh=True)
                self.value["clusterId"] = cluster
                self.value["state"] = STATES[2]
                self.save()
                self.trace.checkpoint("target-attested")
            # Close the read/attestation transaction before the fresh installer root.
            with self.trace.transaction(engine, "schema") as connection:
                self.trace.backend(connection, "schema")
                verified = _verified_sources()
                credentials = {role: read_secret(self.credentials / role) for role in RUNTIME_ROLES}
                record = _install_schema(
                    connection, database=self.value["database"], marker=self.value["marker"],
                    task_id=self.value["runId"], cluster_id=cluster,
                    credentials=credentials, verified=verified,
                    target_revision=target_revision,
                    diagnostic=self.trace.operation,
                )
            self.value["schemaInstalled"] = True
            self.value["prepareCheckpoint"] = "schema-committed"
            self.value["state"] = STATES[3]
            self.save()
            self.trace.checkpoint("schema-committed")
            self.trace.operation("prepare-schema-verification")
            with engine.connect() as connection:
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == [target_revision], "prepared-revision")
                self.reexamine = verify_all(self.value)
                self.reattest(
                    target_revision,
                    require_permission_successor=(target_revision in {"acc01_007", "acc01_008"}),
                )
            self.trace.checkpoint("schema-verified")
            suffix = self.value["runId"].removeprefix("nexus-val-")[:20]
            actor, operator = "val-actor-" + suffix, "val-operator-" + suffix
            from eaag_domain.identity import SecretText
            from eaag_identity_adapters.security import Argon2Passwords
            self.trace.operation("fixtures-credential-hashing")
            verifier = Argon2Passwords().hash(
                SecretText(read_secret(self.credentials / "fixture_actor"))
            ).value
            with self.trace.transaction(engine, "fixtures") as connection:
                connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
                self.trace.backend(connection, "fixtures")
                self.trace.operation("fixtures-principals")
                for principal_id, name in ((actor, "Isolated Validation Actor"),
                                           (operator, "Isolated Validation Operator")):
                    connection.execute(text(
                        "INSERT INTO identity.principals"
                        "(principal_id,principal_type,display_name,status,version) "
                        "VALUES(:id,'human-user',:name,'active',1)"
                    ), {"id": principal_id, "name": name})
                self.trace.operation("fixtures-credential")
                connection.execute(text(
                    "INSERT INTO identity.credentials(principal_id,verifier,version,revoked) "
                    "VALUES(:id,:verifier,1,false)"
                ), {"id": actor, "verifier": verifier})
            self.value["prepareCheckpoint"] = "fixtures-committed"
            self.value["state"] = STATES[4]
            self.save()
            self.trace.checkpoint("fixtures-committed")
            if target_revision == "acc01_008":
                self._enroll_fixtures(actor, operator)
            self.trace.operation("prepare-artifact-publication")
            persist(self.directory / "fixtures.json", {
                "schemaVersion": "iam-p01-isolated-fixture-v1",
                "actorId": actor, "operatorId": operator, "initialAdministratorId": actor,
                "actorPasswordFile": "credentials/fixture_actor",
                "authorization": "IAM-P01-OWNER-AUTH-001",
            })
            attestation = {
                "schemaVersion": "iam-p01-isolated-attestation-v1",
                "profile": "nexus-isolated-validation-v1", "taskId": self.value["runId"],
                "clusterId": cluster, "database": self.value["database"],
                "port": self.value["port"],
                "marker": self.value["marker"], "revision": target_revision,
                "candidateSha256": self.value["candidateSha256"], "productionAllowed": False,
                "ownerRole": "nexus_validation_owner", "ownerSecret": "bootstrap",
                "runtimeRoles": list(RUNTIME_ROLES), "sourceFiles": record["sourceFiles"],
            }
            self.trace.operation("prepare-final-readiness")
            verify_all(self.value)
            if target_revision == "acc01_008":
                with audit_reader(attestation, self.credentials) as reader:
                    checkpoint = verify_platform_history_with_executor(reader.execute)
                    require(checkpoint.complete is True, "prepared-audit-chain-incomplete")
            self.trace.operation("prepare-attestation-publication")
            persist(self.directory / "attestation.json", attestation)
            self.value["schemaInstalled"] = True
            self.value["revision"] = target_revision
            self.value["state"] = STATES[5]
            self.value["prepareCheckpoint"] = "artifacts-published"
            self.save()
            self.trace.checkpoint("artifacts-published")
            return {"runId": self.value["runId"], "revision": target_revision,
                    "attestation": str(self.directory / "attestation.json"),
                    "fixtures": str(self.directory / "fixtures.json"),
                    "credentials": str(self.credentials)}
        finally:
            engine.dispose()

    def _enroll_fixtures(self, actor=None, operator=None):
        suffix = self.value["runId"].removeprefix("nexus-val-")[:20]
        actor = actor or "val-actor-" + suffix
        operator = operator or "val-operator-" + suffix
        self.trace.operation("enrollment-connection")
        op_engine = _engine(URL.create(
            "postgresql+psycopg", username="eaag_fp005_operator",
            password=read_secret(self.credentials / "eaag_fp005_operator"),
            host="127.0.0.1", port=self.value["port"], database=self.value["database"],
        ))
        try:
            from eaag_domain.audit import (
                ActorResolution,
                AuditEvent,
                AuditResource,
                EventType,
                Outcome,
                compute_digest,
            )
            from eaag_domain.governance import Scope
            from eaag_domain.values import PrincipalReference, PrincipalType
            event_id = "ev" + uuid4().hex[:20]
            assignment_id = "auth" + uuid4().hex[:20]
            now = datetime.now(UTC)
            event = AuditEvent(
                event_id, EventType.ROLE_ASSIGNMENT, now, Scope("platform"),
                "identity.management.enroll", Outcome.SUCCEEDED, "iam-p01", event_id,
                event_id, "internal", ActorResolution.AUTHENTICATED,
                principal=PrincipalReference(operator, PrincipalType.HUMAN_USER),
                resource=AuditResource(actor, "principal"),
            )
            with self.trace.transaction(op_engine, "enrollment") as connection:
                connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
                self.trace.backend(connection, "enrollment")
                self.trace.operation("enrollment-authority-and-audit")
                connection.execute(text(
                    "SELECT governance.iam_p01_enroll_platform("
                    ":op,:actor,:assignment,:event,:when,:digest)"
                ), {"op": operator, "actor": actor, "assignment": assignment_id,
                    "event": event_id, "when": now, "digest": compute_digest(event)})
        finally:
            op_engine.dispose()
        self.value["prepareCheckpoint"] = "enrollment-committed"
        self.save()
        self.trace.checkpoint("enrollment-committed")

    def upgrade(self):
        require(self.value["state"] == STATES[5], "upgrade-state")
        predecessor = self.value.get("revision")
        require(predecessor in {"acc01_006", "acc01_007"}, "upgrade-predecessor")
        require(p01_candidate_identity() == self.value["candidateSha256"], "candidate-changed")
        from iam_p01_authorization_successor import H08_FAILED_RUN
        from iam_p01_permission_successor import PRESERVED_RUNS
        require(self.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN},
                "historical-failed-run-preserved")
        verify_all(self.value)
        self.trace = PreparationTrace(self.directory, self.value, upgrade=True)
        engine = self.owner_engine()
        try:
            from iam_p01_authorization_successor import upgrade_preservation_snapshot
            self.trace.operation("upgrade-precondition")
            self.reattest(predecessor, require_permission_successor=(predecessor == "acc01_007"))
            self.trace.value["fromRevision"] = predecessor
            with engine.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                self.trace.value["baselinePrincipalCount"] = connection.exec_driver_sql(
                    "SELECT count(*) FROM identity.principals"
                ).scalar_one()
                before_upgrade = upgrade_preservation_snapshot(connection)
                require(connection.exec_driver_sql(
                    "SELECT to_regclass('audit.iam_p01_integrity_fences') IS NULL"
                ).scalar_one() is True, "upgrade-008-absence")
            self.trace.save()
            with self.trace.transaction(engine, "schema") as connection:
                self.trace.backend(connection, "schema")
                if predecessor == "acc01_006":
                    self.trace.operation("upgrade-006-to-007")
                    from iam_p01_permission_successor import apply_isolated_successor
                    apply_isolated_successor(connection, self.value)
                self.trace.operation("upgrade-007-to-008")
                from iam_p01_authorization_successor import apply_authorization_successor
                apply_authorization_successor(connection, self.value)
            self.value["revision"] = "acc01_008"
            self.value["prepareCheckpoint"] = "upgraded-to-008"
            self.value["state"] = STATES[5]
            self.save()
            self.trace.checkpoint("schema-committed")
            self.trace.operation("upgrade-verification")
            with engine.connect() as connection:
                require(connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all() == ["acc01_008"], "upgraded-revision")
                require(
                    connection.exec_driver_sql(
                        "SELECT count(*) FROM identity.principals"
                    ).scalar_one() == self.trace.value["baselinePrincipalCount"],
                    "upgrade-source-data-preserved",
                )
                require(upgrade_preservation_snapshot(connection) == before_upgrade,
                        "upgrade-existing-rows-preserved")
                self.trace.value["existingRowsPreserved"] = True
                self.reattest("acc01_008")
            attestation_path = self.directory / "attestation.json"
            if attestation_path.is_file() and not attestation_path.is_symlink():
                attestation = json.loads(attestation_path.read_text("utf-8"))
                require(attestation.get("revision") == predecessor
                        and attestation.get("candidateSha256") == self.value["candidateSha256"],
                        "upgrade-attestation-predecessor")
                attestation["revision"] = "acc01_008"
                persist(attestation_path, attestation)
            else:
                raise AuthorizationDenied("Baseline attestation missing")
            self._enroll_fixtures()
            with audit_reader(attestation, self.credentials) as reader:
                checkpoint = verify_platform_history_with_executor(reader.execute)
                require(checkpoint.complete is True, "upgraded-audit-chain-incomplete")
            self.value["prepareCheckpoint"] = "upgraded-to-008"
            self.save()
            self.trace.value["status"] = "upgraded-not-runtime-validated"
            self.trace.save()
            return {"runId": self.value["runId"], "revision": "acc01_008",
                    "fromRevision": predecessor, "upgrade": "committed"}
        except BaseException as error:
            try:
                self.trace.failure(error)
            except Exception:
                print(
                    "Upgrade diagnostic persistence failed; "
                    "preserve run and inspect ownership.",
                    file=sys.stderr,
                )
            raise
        finally:
            engine.dispose()
    def audit_review(self):
        from iam_p01_authorization_successor import H08_FAILED_RUN
        from iam_p01_permission_successor import PRESERVED_RUNS
        require(self.value["runId"] not in PRESERVED_RUNS | {H08_FAILED_RUN}
                and self.value["candidateSha256"] == p01_candidate_identity()
                and self.value.get("revision") == "acc01_008",
                "audit-review-new-current-008-run-required")
        verify_all(self.value)
        engine = self.owner_engine()
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                self.reattest()
                row = connection.exec_driver_sql(
                    "SELECT p.prosrc,r.rolname,p.prosecdef,p.proconfig "
                    "FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_roles r ON r.oid=p.proowner "
                    "WHERE p.oid=to_regprocedure('audit.fp005_append_management("
                    "text,text,timestamptz,"
                    "text,text,text,text,text,text,text,text,"
                    "text,text,text,text,text)')"
                ).mappings().one()
                body = row["prosrc"]
                require(isinstance(body, str), "audit-function-body")
                body_hash = hashlib.sha256(
                    body.replace("\r\n", "\n").strip().encode("utf-8")
                ).hexdigest()
                attestation = json.loads((self.directory / "attestation.json").read_text("utf-8"))
                with audit_reader(attestation, self.credentials) as reader:
                    checkpoint = verify_platform_history_with_executor(reader.execute)
                pending = connection.execute(text(
                    "SELECT count(*) FROM audit.outbox o JOIN audit.events e USING(audit_event_id) "
                    "WHERE e.scope_type='platform' AND o.delivery_state<>'acked'"
                )).scalar_one()
                database_bytes = connection.execute(text(
                    "SELECT pg_database_size(current_database())"
                )).scalar_one()
                result = {
                    "schemaVersion": "iam-p01-audit-review-v1",
                    "runId": self.value["runId"], "clusterId": self.value["clusterId"],
                    "candidateSha256": self.value["candidateSha256"], "revision": "acc01_008",
                    "installedAuditFunctionBodySha256": body_hash,
                    "installedAuditFunctionBody": body,
                    "auditOwner": row["rolname"], "securityDefiner": bool(row["prosecdef"]),
                    "searchPath": row["proconfig"],
                    "chainIntegrityVerified": checkpoint.complete is True,
                    "platformEventCount": checkpoint.event_count,
                    "platformHeadSequence": checkpoint.last_sequence,
                    "pendingOutboxEvents": pending, "databaseBytes": database_bytes,
                    "storageHeadroomBytes": None,
                    "storageHeadroomNote": (
                        "Owner must review host volume free space and approve an explicit "
                        "conservative database bound; SQL cannot certify host filesystem "
                        "headroom."
                    ),
                    "proposedApprovedMaxDatabaseBytes": None,
                    "ownerApprovalRequired": True,
                    "autoApprovalGranted": False, "productionAllowed": False,
                    "reviewInstructions": [
                        "Review the exact installed body hash and pg_proc owner/search_path above.",
                        "Review chain integrity, pending outbox and current database size.",
                        "Approve an explicit hash and database bound externally; "
                        "do not paste credentials into evidence.",
                    ],
                }
                from iam_p01_authorization_contracts import authorization_body_review
                result.update(authorization_body_review(connection, include_bodies=True))
                persist(self.directory / "audit-review.json", result)
                return result
        finally:
            engine.dispose()

    def recover_cleanup_binding(self):
        require(self.value["state"] == STATES[0], "recovery-planned-state-only")
        # Observes the COMPLETE original resource set; never creates/adopts a
        # different candidate or resource. SQL proof is still mandatory at Cleanup.
        bind_existing(self.value)
        self.value["state"] = STATES[1]
        self.value["prepareCheckpoint"] = "resources-recovered-cleanup-only"
        self.save()
        return {"runId": self.value["runId"], "cleanupOnly": True,
                "sqlAttestationStillRequired": True}

    def cleanup(self):
        def reattest_cleanup():
            engine = self.owner_engine()
            try:
                with engine.connect() as connection:
                    connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                    row = connection.exec_driver_sql("""
                        SELECT current_database(),session_user,current_user,
                         current_setting('server_version_num')::integer,
                         (SELECT system_identifier::text FROM pg_control_system()),
                         shobj_description(oid,'pg_database')
                        FROM pg_database WHERE datname=current_database()
                    """).one()
                    require(
                        tuple(row[:4]) == (
                            self.value["database"], "nexus_validation_owner",
                            "nexus_validation_owner", 170007,
                        ), "cleanup target identity mismatch",
                    )
                    cluster = str(row[4])
                    require(re.fullmatch(r"[0-9]{16,24}", cluster) is not None
                            and cluster not in {"7720967072081985574", "7720300443366457382"},
                            "cleanup cluster safety")
                    marker = row[5]
                    require(marker in (None, self.value["marker"]), "cleanup marker mismatch")
                    if self.value.get("clusterId") is None:
                        self.value["clusterId"] = cluster
                        self.save()
                    else:
                        require(str(self.value["clusterId"]) == cluster, "cleanup cluster changed")
                    schemas = connection.exec_driver_sql(
                        "SELECT nspname FROM pg_namespace WHERE nspname IN "
                        "('identity','organization','governance','audit','s02_migrations','acc01_target')"
                    ).scalars().all()
                    has_installation = connection.exec_driver_sql(
                        "SELECT to_regclass('acc01_target.installation') IS NOT NULL"
                    ).scalar_one()
                    rows = None
                    if has_installation:
                        rows = [tuple(row) for row in connection.exec_driver_sql(
                            "SELECT task_id,cluster_id FROM acc01_target.installation LIMIT 2"
                        ).all()]
                    verify_cleanup_catalog(self.value, cluster, marker, schemas, rows)
            finally:
                engine.dispose()
        cleanup(self.value, self.path, reattest_cleanup)
        self.value["cleanup"] = "completed"
        self.save()
        remaining = {path.name for path in self.credentials.iterdir()}
        require(remaining <= set(CREDENTIALS), "credential-cleanup-set")
        for name in sorted(remaining):
            path = self.credentials / name
            require(path.is_file() and not path.is_symlink(), "credential-cleanup-file")
            path.unlink()
        self.credentials.rmdir()
        return {"runId": self.value["runId"], "cleanup": "completed",
                "evidencePreserved": True}


def preflight(directory, image):
    """Read-only static prerequisite validation; creates/connects to nothing."""
    import importlib.util
    checks = []
    runtime_only = [
        "Docker daemon, reviewed image availability, unique resource creation and ownership",
        "PostgreSQL target connectivity, role/password provisioning and migration execution",
        "actual application process start/readiness/restart and durable HTTP/browser behavior",
        "Owner Audit body-hash review and explicit capacity-bound approval",
    ]
    def record(name, operation, *, static=True):
        try:
            detail = operation()
            checks.append({"name": name, "status": "passed", "static": static,
                           "detail": detail if isinstance(detail, str) else "verified"})
            return True
        except Exception as error:
            if isinstance(error, ValidationRejected | AuthorizationDenied):
                category = str(error)
            else:
                category = type(error).__name__
            checks.append({"name": name, "status": "failed", "static": static,
                           "diagnostic": category})
            return False
    candidate = {"value": None}
    def check_source_manifest():
        candidate["value"] = p01_candidate_identity()
        require(re.fullmatch(r"[a-f0-9]{64}", candidate["value"]) is not None, "candidate-format")
        return "candidate=" + candidate["value"]
    record("source-manifest-integrity", check_source_manifest)
    record("candidate-inventory-real-path", lambda: (
        "authoritative IAM-P01 manifest validated; legacy ORG manifest is not rebound to IAM files"
        if p01_candidate_identity() == candidate["value"] else require(False, "candidate-drift")
    ))
    def check_migrations():
        required = [
            "acc01_001_runtime_reads.sql", "acc01_002_membership_execute.sql",
            "acc01_003_organization_hierarchy.sql",
            "acc01_004_workspace_initial_administration.sql",
            "acc01_005_principal_discovery.sql", "acc01_006_iam_p01_primitives.sql",
            "acc01_007_iam_p01_permission_boundary.sql",
            "acc01_008_iam_p01_authorization_closure.sql",
        ]
        base = ROOT / "deployments/local/acc01/migrations"
        for name in required:
            path = base / name
            require(path.is_file() and not path.is_symlink(), "migration-file-missing")
        manifest = json.loads(
            (ROOT / "deployments/local/acc01/migration-sources.json").read_text("utf-8")
        )
        hashes = {row.get("path"): row.get("sha256") for row in manifest.get("files", [])}
        for name in required:
            relative = "deployments/local/acc01/migrations/" + name
            require(hashes.get(relative) == hashlib.sha256((base / name).read_bytes()).hexdigest(),
                    "migration-inventory-hash")
        return "migrations 001..008 present and hash-pinned"
    record("migration-inventory", check_migrations)
    def check_image_plan():
        require(isinstance(image, str) and re.fullmatch(r"postgres@sha256:[a-f0-9]{64}", image),
                "image-format")
        candidate_value = candidate["value"] or p01_candidate_identity()
        planned = plan(candidate_value, image)
        validate_plan(planned)
        require(planned.get("productionAllowed") is False, "plan-production-boundary")
        return "candidate/image plan format valid; no resources created"
    record("target-profile-and-image", check_image_plan)
    def check_parent():
        require(isinstance(directory, str) and directory, "private-parent")
        parent = Path(directory).resolve()
        require(parent.is_dir() and not parent.is_symlink(), "private-parent")
        require(not any(parent.iterdir()), "private-parent-not-empty")
        return "existing empty non-symlink private parent verified"
    record("private-parent-directory", check_parent)
    def check_modules():
        missing = []
        for name in ("yaml", "jsonschema", "sqlalchemy", "psycopg", "alembic", "uvicorn", "argon2"):
            if importlib.util.find_spec(name) is None:
                missing.append(name)
        require(not missing, "python-module-missing:" + ",".join(missing))
        return "required Python runtime/contract modules available"
    record("python-module-availability", check_modules)
    def check_required_files():
        required = [
            "scripts/iam_p01_preparation.py", "scripts/iam_p01_h06_sql_validation.py",
            "scripts/iam_p01_permission_successor.py", "scripts/iam_p01_h08_sql_validation.py",
            "scripts/iam_p01_authorization_successor.py",
            "scripts/iam_p01_authorization_contracts.py",
            "scripts/iam_p01_008_validation.py",
            "deployments/local/acc01/iam-p01-authorization-sources.json",
            "deployments/local/acc01/iam-p01-permission-sources.json",
            "scripts/iam_p01_isolated_runtime_app.py", "scripts/iam_p01_isolated_runtime.py",
            "scripts/iam_p01_restart_validation.py", "scripts/iam_p01_postgresql_validation.py",
            "scripts/iam_p01_durable_probe.py", "scripts/iam-p01-browser-validation.mjs",
            "deployments/validation/r02/compose.yaml",
            "deployments/local/acc01/iam-p01-migration-sources.json",
            "apps/web-console/dist/index.html",
        ]
        for relative in required:
            path = ROOT / relative
            require(
                path.is_file() and not path.is_symlink(),
                "required-artifact-missing:" + relative,
            )
        return "runtime/runner/compose/console artifacts present"
    record("required-runtime-artifacts", check_required_files)
    def check_helpers():
        for name in ("_install_schema", "_verified_sources", "read_secret"):
            require(callable(globals().get(name)), "orchestration-helper-missing:" + name)
        for name in ("create", "verify_all", "cleanup"):
            require(callable(globals().get(name)), "docker-helper-missing:" + name)
        compiler = Path(__file__).read_text("utf-8")
        require("args = parser.parse_args()" in compiler, "cli-argument-dispatch-missing")
        return "existing installer/docker helpers and CLI dispatch available"
    record("cli-and-helper-compatibility", check_helpers)
    passed = all(row["status"] == "passed" for row in checks)
    return {
        "schemaVersion": "iam-p01-isolated-preflight-v1",
        "status": "passed" if passed else "failed",
        "action": "preflight", "candidateSha256": candidate["value"],
        "checks": checks, "runtimeOnlyChecks": runtime_only,
        "createdDirectories": False, "createdCredentials": False,
        "dockerTouched": False, "databaseTouched": False, "productionAllowed": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument(
        "--action", required=True,
        choices=[
            "source-integrity", "preflight", "plan", "prepare", "prepare-006",
            "prepare-007", "upgrade", "audit-review", "cleanup",
            "recover-cleanup-binding",
        ],
    )
    parser.add_argument("--directory")
    parser.add_argument("--image")
    args = parser.parse_args()
    try:
        if args.action == "source-integrity":
            print(json.dumps({
                "schemaVersion": "iam-p01-source-integrity-v1",
                "candidateSha256": p01_candidate_identity(),
                "status": P01_INVENTORY_STATUS,
                "baselineCommit": P01_BASELINE,
                "taskPathCount": P01_TASK_PATH_COUNT,
                "targetRevision": "acc01_008",
                "productionAllowed": False,
            }, indent=2))
            return
        if args.action == "preflight":
            report = preflight(args.directory, args.image)
            print(json.dumps(report, indent=2))
            if report["status"] != "passed":
                raise SystemExit(1)
            return
        if args.action == "plan":
            parent = Path(args.directory).resolve()
            require(parent.is_dir() and not parent.is_symlink(), "private-parent")
            require(isinstance(args.image, str) and args.image.startswith("postgres@sha256:")
                    and len(args.image.split("@sha256:", 1)[1]) == 64, "image-format")
            value = plan(p01_candidate_identity(), args.image)
            directory = parent / value["runId"]
            directory.mkdir(mode=0o700)
            credentials = directory / "credentials"
            credentials.mkdir(mode=0o700)
            compose_env = directory / "compose.env"
            compose_env.touch(exist_ok=False)
            for name in CREDENTIALS:
                descriptor = os.open(
                    credentials / name,
                    os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                    0o600,
                )
                with os.fdopen(descriptor, "w", encoding="ascii") as stream:
                    stream.write(secrets.token_urlsafe(48))
            persist(directory / "ownership.json", value)
            print(str(directory))
            return
        run = IsolatedRun(args.directory)
        if args.action == "prepare":
            print(json.dumps(run.prepare(args.image), indent=2))
        elif args.action == "prepare-006":
            print(json.dumps(run.prepare(args.image, "acc01_006"), indent=2))
        elif args.action == "prepare-007":
            print(json.dumps(run.prepare(args.image, "acc01_007"), indent=2))
        elif args.action == "upgrade":
            print(json.dumps(run.upgrade(), indent=2))
        elif args.action == "audit-review":
            print(json.dumps(run.audit_review(), indent=2))
        elif args.action == "cleanup":
            print(json.dumps(run.cleanup(), indent=2))
        elif args.action == "recover-cleanup-binding":
            print(json.dumps(run.recover_cleanup_binding(), indent=2))
    except Exception as error:
        action = getattr(args, "action", "argument-parse")
        if isinstance(error, ValidationRejected | AuthorizationDenied):
            category = str(error)
        else:
            category = type(error).__name__
        frames = traceback.extract_tb(error.__traceback__)
        location = repository_location([(frame.filename, frame.lineno) for frame in frames])
        source = (
            (str(location["path"]) + ":" + str(location["line"]))
            if location["path"] else "unknown"
        )
        print(
            "IAM-P01 isolated orchestration failed; action=" + str(action)
            + "; category=" + category + "; sqlstate=" + (safe_sqlstate(error) or "none")
            + "; source=" + source,
            file=sys.stderr,
        )
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
