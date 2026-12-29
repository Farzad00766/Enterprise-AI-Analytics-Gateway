"""Pinned 007->008 application port; caller owns a verified isolated transaction."""
import hashlib
import json
from pathlib import Path

from sqlalchemy import text
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
from iam_p01_permission_successor import PRESERVED_RUNS

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql"
MANIFEST = "deployments/local/acc01/iam-p01-authorization-sources.json"
H08_FAILED_RUN = "nexus-val-d8b2281e149d4619b3c02175d5a6d150"

UPGRADE_PRESERVED_TABLES = (
    "identity.principals", "identity.credentials", "identity.sessions",
    "identity.external_bindings", "identity.capabilities", "identity.throttles",
    "identity.installation", "identity.iam_operation_receipts",
    "organization.organizations", "organization.workspaces",
    "organization.organization_memberships", "organization.workspace_memberships",
    "governance.roles", "governance.role_permissions", "governance.assignments",
    "governance.administrative_coverage", "governance.iam_p01_platform_authorities",
    "governance.iam_p01_admissions", "audit.events", "audit.outbox",
    "audit.platform_chain_state", "audit.integrity_blocks", "audit.claim_ids",
)


def upgrade_preservation_snapshot(connection):
    """Private in-memory comparison only; never export rows or credential verifiers."""
    return {
        table: connection.exec_driver_sql(
            f"SELECT to_jsonb(t) FROM {table} t ORDER BY to_jsonb(t)::text"
        ).all()
        for table in UPGRADE_PRESERVED_TABLES
    }


def verify_historical_participants(connection, *, include_scoped_predecessor=False):
    """Exact owning bodies/metadata, not a reconstruction of historical outcomes."""
    contracts = [
        ("audit.integrity_lock(text)", "eaag_s06_audit_delivery",
         "infrastructure/database/migrations/versions/s064_001_audit_integrity.sql"),
        ("audit.integrity_block(text,text,bigint,text)", "eaag_s06_audit_delivery",
         "infrastructure/database/migrations/versions/s064_001_audit_integrity.sql"),
        ("audit.integrity_status(text)", "eaag_s06_audit_writer",
         "infrastructure/database/migrations/versions/s072_001_audit_attribution.sql"),
        ("audit.workspace_owned(text,text)", "eaag_s06_audit_reader",
         "infrastructure/database/migrations/versions/s072_001_audit_attribution.sql"),
    ]
    if include_scoped_predecessor:
        contracts.append((
            "audit.iam_p01_append_scoped(text,text,timestamptz,text,text,text,text,text,text,text,text,text)",
            "eaag_s06_audit_writer",
            "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql",
        ))
    result = []
    for signature, owner, relative in contracts:
        source = (ROOT / relative).read_text("utf-8")
        name = signature.split("(", 1)[0]
        start = source.index("CREATE FUNCTION " + name + "(")
        start = source.index("AS $$", start) + len("AS $$")
        body = source[start:source.index("$$;", start)]
        row = connection.execute(text(
            "SELECT p.prosrc,r.rolname AS owner,p.prosecdef,p.proconfig "
            "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
            "WHERE p.oid=to_regprocedure(:signature)"
        ), {"signature": signature}).mappings().one()
        if (row["prosrc"] != body or row["owner"] != owner or row["prosecdef"] is not True
                or "search_path=pg_catalog" not in (row["proconfig"] or [])):
            raise AuthorizationDenied("IAM 008 historical participant drift")
        result.append({"signature": signature, "owner": owner,
                       "bodySha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                       "sourceMatched": True})
    return result


def verify_authorization_predecessor(connection):
    from iam_p01_permission_successor import verify_permission_successor
    verify_permission_successor(connection)
    verify_historical_participants(connection, include_scoped_predecessor=True)


def verified_authorization_successor():
    manifest = json.loads((ROOT / MANIFEST).read_text("utf-8"))
    if (manifest.get("schemaVersion") != "iam-p01-authorization-sources-v1"
            or manifest.get("predecessor") != "acc01_007"
            or manifest.get("revision") != "acc01_008" or manifest.get("path") != SOURCE
            or manifest.get("productionAllowed") is not False):
        raise AuthorizationDenied("IAM 008 source manifest mismatch")
    path = ROOT / SOURCE
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != manifest.get("sha256"):
        raise AuthorizationDenied("IAM 008 source identity mismatch")
    return path.read_text("utf-8")


def apply_authorization_successor(connection, ownership):
    from isolated_validation import validate_plan
    from isolated_validation_docker import verify_all
    validate_plan(ownership)
    if ownership["runId"] in PRESERVED_RUNS | {H08_FAILED_RUN}:
        raise AuthorizationDenied("Historical failed target is preserved")
    verify_all(ownership)
    url = connection.engine.url
    if (not connection.in_transaction() or url.drivername != "postgresql+psycopg"
            or url.username != "nexus_validation_owner" or url.host != "127.0.0.1"
            or url.port != ownership["port"] or url.database != ownership["database"] or url.query):
        raise AuthorizationDenied("Explicit isolated 008 upgrade transaction required")
    row = connection.exec_driver_sql(
        "SELECT current_database(),session_user,current_user,"
        "(SELECT system_identifier::text FROM pg_control_system()),"
        "shobj_description(oid,'pg_database'),current_setting('server_version_num')::integer "
        "FROM pg_database WHERE datname=current_database()"
    ).one()
    if tuple(row) != (
        ownership["database"], "nexus_validation_owner", "nexus_validation_owner",
        ownership["clusterId"], ownership["marker"], 170007,
    ):
        raise AuthorizationDenied("IAM 008 isolated target mismatch")
    if connection.exec_driver_sql(
        "SELECT task_id,cluster_id FROM acc01_target.installation"
    ).all() != [(ownership["runId"], ownership["clusterId"])]:
        raise AuthorizationDenied("IAM 008 installation mismatch")
    if connection.exec_driver_sql(
        "SELECT version_num FROM s02_migrations.alembic_version"
    ).scalars().all() != ["acc01_007"]:
        raise AuthorizationDenied("Exact IAM 008 predecessor required")
    verify_authorization_predecessor(connection)
    connection.exec_driver_sql(verified_authorization_successor())
    changed = connection.execute(text(
        "UPDATE s02_migrations.alembic_version SET version_num='acc01_008' "
        "WHERE version_num='acc01_007'"
    ))
    if changed.rowcount != 1:
        raise AuthorizationDenied("IAM 008 ledger transition mismatch")
    verify_iam_authorization_envelope(connection)
    # No commit, retry, credential creation or historical artifact rewrite.
