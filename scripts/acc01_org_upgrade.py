"""Owner-only additive ACC-01-ORG upgrade from acc01_002 or acc01_003 to acc01_004.

No import-time connection or migration. The script requires an explicit
confirmation token, the existing task/cluster attestation, provisioner secret
file and exact acc01_002 or acc01_003 predecessor ledger. It applies only the
hash-pinned missing additive migrations (acc01_003 and acc01_004 as needed) in
one transaction, preserves existing organization, workspace, membership, role
and assignment rows, and refuses adoption/reset.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from acc01_migrate import (
    ROOT,
    _engine,
    _verified_sources,
    read_secret,
    require_attestation,
)
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import (
    DEMO_DATABASE, DEMO_MARKER, DEMO_PORT, DEMO_REVISION,
)
from sqlalchemy import URL, text
from sqlalchemy.exc import SQLAlchemyError

CONFIRM = "UPGRADE-ACC01-ORG-TASK-OWNED-DEMO"
MIGRATION_STEPS = (
    (
        "deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql",
        "acc01_002",
        "acc01_003",
    ),
    (
        "deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql",
        "acc01_003",
        "acc01_004",
    ),
)
UPGRADE_SOURCE = MIGRATION_STEPS[-1][0]
INITIAL_ADMIN_SIGNATURE = (
    "governance.acc01_execute_workspace_create_initial_admin("
    "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
    "text,text,text,timestamptz,text,text,text,text,text)"
)
_DIAGNOSTIC_OPERATIONS = frozenset({
    "attestation_validation", "evidence_path_validation",
    "secret_directory_validation", "credential_read", "engine_creation",
    "connection_acquire", "transaction_begin", "transaction_commit",
    "transaction_rollback", "source_verification", "source_hashes",
    "advisory_lock", "preconditions", "preservation_counts",
    "apply_acc01_003", "ledger_transition_acc01_003",
    "apply_acc01_004", "ledger_transition_acc01_004", "postconditions",
    "upgrade", "evidence_write", "unclassified",
})
_DIAGNOSTIC_CATEGORIES = frozenset({
    "authorization_denied", "invalid_state", "conflict",
    "coordination_failure", "dependency_unavailable", "persistence_failure",
    "io_failure", "configuration_error", "unexpected_failure",
})
_DIAGNOSTIC_TRANSACTIONS = frozenset({
    "not_started", "active", "committed", "rolled_back", "indeterminate",
    "not_established",
})


def _failure_category(error, state):
    if isinstance(error, AuthorizationDenied) or state == "42501":
        return "authorization_denied"
    if state in {"23502", "23503", "23514"}:
        return "invalid_state"
    if state in {"23505", "40001", "40P01"}:
        return "conflict"
    if state in {"53000", "55P03"}:
        return "coordination_failure"
    if state in {"08000", "08001", "08003", "08006", "57P01", "57P03"}:
        return "dependency_unavailable"
    if isinstance(error, SQLAlchemyError):
        return "persistence_failure"
    if isinstance(error, OSError):
        return "io_failure"
    if isinstance(error, (KeyError, TypeError, ValueError)):
        return "configuration_error"
    return "unexpected_failure"


def _failure_diagnostic(progress, error):
    operation = progress.get("operation") if isinstance(progress, dict) else None
    if not isinstance(operation, str) or operation not in _DIAGNOSTIC_OPERATIONS:
        operation = "unclassified"
    transaction = progress.get("transaction") if isinstance(progress, dict) else None
    if not isinstance(transaction, str) or transaction not in _DIAGNOSTIC_TRANSACTIONS:
        transaction = "not_established"
    state = safe_sqlstate(error)
    category = _failure_category(error, state)
    if not isinstance(category, str) or category not in _DIAGNOSTIC_CATEGORIES:
        category = "unexpected_failure"
    text_value = (
        "ACC-01-ORG upgrade diagnostic; operation=" + operation
        + "; category=" + category
        + "; sqlstate=" + (state or "none")
        + "; transaction=" + transaction
    )
    return text_value


def _report_failure(progress, error):
    # Fixed allowlisted fields only; never serialize raw exceptions or values.
    try:
        print(_failure_diagnostic(progress, error), file=sys.stderr, flush=True)
    except Exception:
        pass


def _source_hashes():
    manifest = json.loads(
        (ROOT / "deployments/local/acc01/migration-sources.json").read_text("utf-8")
    )
    rows = {row.get("path"): row.get("sha256") for row in manifest.get("files", [])}
    hashes = {}
    for path, _, _ in MIGRATION_STEPS:
        sha256 = rows.get(path)
        if not isinstance(sha256, str) or len(sha256) != 64:
            raise AuthorizationDenied("ACC-01-ORG migration source manifest mismatch")
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != sha256:
            raise AuthorizationDenied("ACC-01-ORG migration source identity changed")
        hashes[path] = sha256
    return hashes


def _preservation_counts(connection):
    return tuple(
        connection.exec_driver_sql(
            "SELECT (SELECT count(*) FROM organization.organizations),"
            "(SELECT count(*) FROM organization.workspaces),"
            "(SELECT count(*) FROM organization.organization_memberships),"
            "(SELECT count(*) FROM organization.workspace_memberships),"
            "(SELECT count(*) FROM governance.roles),"
            "(SELECT count(*) FROM governance.assignments)"
        ).one()
    )


def _preconditions(connection, attestation):
    identity = connection.exec_driver_sql(
        "SELECT current_database(),session_user,current_user,"
        "current_setting('server_version_num')::integer,"
        "current_setting('port')::integer,current_setting('listen_addresses'),"
        "shobj_description(oid,'pg_database'),"
        "(SELECT system_identifier::text FROM pg_control_system()) "
        "FROM pg_database WHERE datname=current_database()"
    ).one()
    if tuple(identity) != (
        DEMO_DATABASE, "acc01_provisioner", "acc01_provisioner", 170007,
        DEMO_PORT, "127.0.0.1", DEMO_MARKER, attestation["clusterId"],
    ):
        raise AuthorizationDenied("ACC-01 demo provisioner/endpoint/cluster mismatch")
    installed_task = connection.exec_driver_sql(
        "SELECT task_id FROM acc01_target.installation"
    ).scalar_one_or_none()
    if installed_task != attestation["taskId"]:
        raise AuthorizationDenied("ACC-01-ORG task attestation mismatch")
    ledger = connection.execute(
        text("SELECT version_num FROM s02_migrations.alembic_version")
    ).scalars().all()
    if ledger not in (["acc01_002"], ["acc01_003"]):
        raise AuthorizationDenied(
            "ACC-01-ORG upgrade requires exact acc01_002 or acc01_003 predecessor"
        )
    columns = connection.execute(text(
        "SELECT EXISTS(SELECT 1 FROM information_schema.columns "
        "WHERE table_schema='organization' AND table_name='workspaces' "
        "AND column_name='parent_workspace_id'), "
        "EXISTS(SELECT 1 FROM information_schema.columns "
        "WHERE table_schema='governance' AND table_name='assignments' "
        "AND column_name='inheritance_scope'), "
        "to_regprocedure('organization.acc01_workspace_lineage(text,text,text)') IS NOT NULL, "
        "to_regprocedure('governance.acc01_workspace_roles(text,text,text)') IS NOT NULL, "
        "to_regprocedure('organization.acc01_active_organization_member(text,text)') IS NOT NULL, "
        "to_regprocedure(:initial_admin_signature) IS NOT NULL"
    ).bindparams(initial_admin_signature=INITIAL_ADMIN_SIGNATURE)).one()
    parent_present, inheritance_present, lineage_present, roles_present, member_present, initial_present = (
        tuple(columns)
    )
    if member_present is not False or initial_present is not False:
        raise AuthorizationDenied("ACC-01-ORG initial-administration objects already exist")
    if ledger == ["acc01_002"]:
        if (
            parent_present is not False or inheritance_present is not False
            or lineage_present is not False or roles_present is not False
        ):
            raise AuthorizationDenied(
                "ACC-01-ORG hierarchy objects already exist or predecessor incomplete"
            )
        pending = list(MIGRATION_STEPS)
    else:
        if (
            parent_present is not True or inheritance_present is not True
            or lineage_present is not True or roles_present is not True
        ):
            raise AuthorizationDenied(
                "ACC-01-ORG acc01_003 predecessors incomplete for acc01_004 upgrade"
            )
        pending = [MIGRATION_STEPS[-1]]
    return ledger[0], pending


def _postconditions(connection, before_counts):
    ledger = connection.execute(
        text("SELECT version_num FROM s02_migrations.alembic_version")
    ).scalars().all()
    if ledger != [DEMO_REVISION] or DEMO_REVISION != "acc01_004":
        raise AuthorizationDenied("ACC-01-ORG postcondition revision mismatch")
    if _preservation_counts(connection) != before_counts:
        raise AuthorizationDenied("ACC-01-ORG existing resource counts changed")
    safe = connection.execute(text(
        "SELECT has_function_privilege('eaag_s03_identity',"
        "'organization.acc01_active_organization_member(text,text)','EXECUTE') "
        "AND has_function_privilege('eaag_fp005_management',"
        ":initial_admin_signature,'EXECUTE') "
        "AND NOT has_function_privilege('eaag_fp005_operator',"
        ":initial_admin_signature,'EXECUTE') "
        "AND has_function_privilege('eaag_fp005_execution_owner',"
        "'audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,"
        "text,text,text,text,text,text,text,text)','EXECUTE')"
    ).bindparams(initial_admin_signature=INITIAL_ADMIN_SIGNATURE)).scalar_one()
    if safe is not True:
        raise AuthorizationDenied("ACC-01-ORG initial-administration postconditions failed")


def upgrade(connection, attestation, progress=None):
    if progress is None:
        progress = {"operation": "upgrade", "transaction": "active"}
    progress["operation"] = "attestation_validation"
    attestation = require_attestation(attestation)
    progress["operation"] = "source_verification"
    _verified_sources()
    progress["operation"] = "source_hashes"
    source_hashes = _source_hashes()
    progress["operation"] = "advisory_lock"
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(310016)")
    progress["operation"] = "preconditions"
    from_revision, pending = _preconditions(connection, attestation)
    progress["operation"] = "preservation_counts"
    before_counts = _preservation_counts(connection)
    applied = []
    for path, previous, next_revision in pending:
        progress["operation"] = "apply_" + next_revision
        raw = (ROOT / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != source_hashes[path]:
            raise AuthorizationDenied("ACC-01-ORG migration source hash mismatch")
        connection.exec_driver_sql(raw.decode("utf-8"))
        progress["operation"] = "ledger_transition_" + next_revision
        updated = connection.execute(
            text("UPDATE s02_migrations.alembic_version SET version_num=:next "
                 "WHERE version_num=:previous"),
            {"next": next_revision, "previous": previous},
        )
        if updated.rowcount != 1:
            raise AuthorizationDenied("ACC-01-ORG migration ledger transition failed")
        applied.append({"path": path, "sha256": source_hashes[path]})
    progress["operation"] = "postconditions"
    _postconditions(connection, before_counts)
    return {
        "profile": "acc01-demo-v1",
        "taskId": attestation["taskId"],
        "clusterId": attestation["clusterId"],
        "revision": DEMO_REVISION,
        "fromRevision": from_revision,
        "productionAllowed": False,
        "preservedCounts": list(before_counts),
        "upgradeSources": applied,
        "upgradeSource": applied[-1],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", required=True, choices=[CONFIRM])
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", default="/run/secrets")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    progress = {"operation": "attestation_validation", "transaction": "not_started"}
    engine = None
    connection = None
    try:
        attestation = require_attestation(
            json.loads(Path(args.attestation).read_text("utf-8"))
        )
        progress["operation"] = "evidence_path_validation"
        output = Path(args.output)
        if output.exists() or output.is_symlink() or not output.parent.is_dir():
            raise AuthorizationDenied("Fresh existing external evidence directory required")
        progress["operation"] = "secret_directory_validation"
        secret_dir = Path(args.secrets)
        if not secret_dir.is_dir() or secret_dir.is_symlink():
            raise AuthorizationDenied("Protected secret directory required")
        progress["operation"] = "credential_read"
        url = URL.create(
            "postgresql+psycopg", username="acc01_provisioner",
            password=read_secret(secret_dir / "provisioner_password"),
            host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE,
        )
        progress["operation"] = "engine_creation"
        engine = _engine(url)
        progress["operation"] = "connection_acquire"
        connection = engine.connect()
        transaction = None
        commit_attempted = False
        try:
            progress["operation"] = "transaction_begin"
            transaction = connection.begin()
            progress["transaction"] = "active"
            progress["operation"] = "upgrade"
            record = upgrade(connection, attestation, progress)
            progress["operation"] = "transaction_commit"
            commit_attempted = True
            transaction.commit()
            progress["transaction"] = "committed"
        except Exception:
            if commit_attempted:
                progress["transaction"] = "indeterminate"
            if transaction is not None and transaction.is_active:
                try:
                    transaction.rollback()
                    if not commit_attempted:
                        progress["transaction"] = "rolled_back"
                except Exception:
                    progress["operation"] = "transaction_rollback"
                    progress["transaction"] = "indeterminate"
            elif not commit_attempted and progress["transaction"] == "active":
                progress["transaction"] = "indeterminate"
            raise
        finally:
            connection.close()
        progress["operation"] = "evidence_write"
        with output.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
    except Exception as error:
        _report_failure(progress, error)
        raise SystemExit(
            "ACC-01-ORG upgrade failed closed; retained targets untouched"
        ) from None
    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                pass


if __name__ == "__main__":
    main()
