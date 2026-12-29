"""Owner-only, hash-pinned additive acc01_005 -> acc01_006 IAM P01 upgrade.

No import-time connection and no replay/adoption. Requires the existing
task/cluster attestation and refuses anything except the exact 005 predecessor.
This source is not execution evidence; the retained database is never a target.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from sqlalchemy import URL, text

from acc01_migrate import ROOT, _engine, read_secret, require_attestation
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import (
    DEMO_DATABASE, DEMO_MARKER, DEMO_PORT, IAM_P01_REVISION,
)

CONFIRM = "UPGRADE-ACC01-IAM-P01-TASK-OWNED-DEMO"
SOURCE = "deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql"
SOURCE_MANIFEST = "deployments/local/acc01/iam-p01-migration-sources.json"
SIGNATURES = (
    "governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)",
    "identity.iam_p01_authenticate(text)",
    "identity.iam_p01_directory(text,text,jsonb)",
    "identity.iam_p01_read(text,text,text,text,text)",
    "governance.iam_p01_facts(text,text,text)",
    "organization.iam_p01_eligible_scopes(text,text,text,text,integer,integer)",
)


def require(value, message="IAM P01 upgrade guard rejected"):
    if not value:
        raise AuthorizationDenied(message)


def source_hash():
    manifest = json.loads((ROOT / SOURCE_MANIFEST).read_text("utf-8"))
    require(
        manifest.get("predecessor") == "acc01_005"
        and manifest.get("revision") == "acc01_006"
        and manifest.get("path") == SOURCE
    )
    expected = manifest.get("sha256")
    require(isinstance(expected, str) and len(expected) == 64)
    actual = hashlib.sha256((ROOT / SOURCE).read_bytes()).hexdigest()
    require(actual == expected, "IAM P01 migration source identity changed")
    return actual


def verify_target(connection, attestation, revision):
    row = connection.exec_driver_sql("""
      SELECT current_database(),session_user,current_user,
       current_setting('server_version_num')::integer,current_setting('port')::integer,
       current_setting('listen_addresses'),shobj_description(oid,'pg_database'),
       (SELECT system_identifier::text FROM pg_control_system()),
       (SELECT task_id FROM acc01_target.installation)
      FROM pg_database WHERE datname=current_database()
    """).one()
    require(tuple(row) == (
        DEMO_DATABASE, "acc01_provisioner", "acc01_provisioner", 170007, DEMO_PORT,
        "127.0.0.1", DEMO_MARKER, attestation["clusterId"], attestation["taskId"],
    ), "IAM P01 target attestation mismatch")
    require(
        connection.exec_driver_sql(
            "SELECT version_num FROM s02_migrations.alembic_version"
        ).scalars().all() == [revision],
        "IAM P01 exact revision required",
    )


def preservation_snapshot(connection):
    """Old columns/rows only; additive default columns and new tables don't change it."""
    queries = {
        "principals": "SELECT principal_id,principal_type,display_name,status,version FROM identity.principals ORDER BY principal_id",
        "credentials": "SELECT principal_id,verifier,version,revoked FROM identity.credentials ORDER BY principal_id",
        "organizations": "SELECT organization_id,name,owner_id,owner_type,status,version,locale,business_timezone FROM organization.organizations ORDER BY organization_id",
        "workspaces": "SELECT organization_id,workspace_id,name,status,version,parent_workspace_id,policy_refs::text FROM organization.workspaces ORDER BY organization_id,workspace_id",
        "organization_memberships": "SELECT organization_id,principal_id,status,version FROM organization.organization_memberships ORDER BY organization_id,principal_id",
        "workspace_memberships": "SELECT organization_id,workspace_id,principal_id,status,version FROM organization.workspace_memberships ORDER BY organization_id,workspace_id,principal_id",
        "roles": "SELECT organization_id,role_id,name,scope_type,workspace_id,version FROM governance.roles ORDER BY organization_id,role_id",
        "role_permissions": "SELECT organization_id,role_id,permission_id,scope_type FROM governance.role_permissions ORDER BY organization_id,role_id,permission_id",
        "assignments": "SELECT organization_id,assignment_id,principal_id,principal_type,role_id,scope_type,workspace_id,status,version,inheritance_scope FROM governance.assignments ORDER BY organization_id,assignment_id",
    }
    result = {}
    for name, sql in queries.items():
        rows = connection.exec_driver_sql(sql).all()
        result[name] = [list(row) for row in rows]
    result["audit_event_count"] = connection.exec_driver_sql(
        "SELECT count(*) FROM audit.events"
    ).scalar_one()
    result["outbox_count"] = connection.exec_driver_sql(
        "SELECT count(*) FROM audit.outbox"
    ).scalar_one()
    return result


def envelope(connection):
    checks = []
    for signature in SIGNATURES:
        checks.append(
            "has_function_privilege('eaag_fp005_management',%s,'EXECUTE')"
            % _literal(signature)
        )
    checks.extend([
        "NOT has_table_privilege('eaag_fp005_management','identity.iam_operation_receipts','SELECT')",
        "NOT has_table_privilege('eaag_s03_identity','identity.iam_operation_receipts','SELECT')",
        "NOT has_table_privilege('eaag_fp005_management','governance.iam_p01_platform_authorities','SELECT')",
        "NOT has_table_privilege('eaag_fp005_management','governance.iam_p01_admissions','SELECT')",
        "has_function_privilege('eaag_fp005_operator','governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)','EXECUTE')",
        "has_function_privilege('eaag_fp005_operator','governance.iam_p01_admit_subject(text,text,text,text,text,timestamptz,text)','EXECUTE')",
        "NOT has_function_privilege('eaag_fp005_management','governance.iam_p01_enroll_platform(text,text,text,text,timestamptz,text)','EXECUTE')",
        "NOT has_function_privilege('eaag_fp005_management','governance.iam_p01_admit_subject(text,text,text,text,text,timestamptz,text)','EXECUTE')",
    ])
    query = "SELECT " + " AND ".join(checks)
    require(connection.exec_driver_sql(query).scalar_one() is True,
            "IAM P01 bounded capability envelope unavailable")


def _literal(value):
    return "'" + value.replace("'", "''") + "'"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", required=True, choices=[CONFIRM])
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if not args.verify_only:
        raise SystemExit("Legacy demo migration writes disabled; use an approved isolated successor composition.")
    engine = connection = transaction = None
    operation = "source-verification"
    outcome = "not_started"
    try:
        digest = source_hash()
        operation = "attestation-validation"
        attestation = require_attestation(json.loads(Path(args.attestation).read_text("utf-8")))
        output = Path(args.output)
        require(not output.exists() and not output.is_symlink() and output.parent.is_dir())
        secret_dir = Path(args.secrets)
        require(secret_dir.is_dir() and not secret_dir.is_symlink())
        secret = secret_dir / "provisioner_password"
        require(secret.is_file() and not secret.is_symlink())
        operation = "connection-acquire"
        engine = _engine(URL.create(
            "postgresql+psycopg", username="acc01_provisioner", password=read_secret(secret),
            host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE,
        ))
        connection = engine.connect()
        transaction = connection.begin()
        outcome = "active"
        operation = "preconditions"
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(310016)")
        verify_target(connection, attestation, IAM_P01_REVISION if args.verify_only else "acc01_005")
        before = preservation_snapshot(connection)
        if not args.verify_only:
            operation = "apply-acc01-006"
            raw = (ROOT / SOURCE).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == digest)
            connection.exec_driver_sql(raw.decode("utf-8"))
            operation = "ledger-transition"
            changed = connection.exec_driver_sql(
                "UPDATE s02_migrations.alembic_version SET version_num=:next WHERE version_num='acc01_005'"
                .replace(":next", "'" + IAM_P01_REVISION + "'")
            )
            require(changed.rowcount == 1)
        operation = "postconditions"
        verify_target(connection, attestation, IAM_P01_REVISION)
        envelope(connection)
        require(preservation_snapshot(connection) == before, "IAM P01 preservation check failed")
        if args.verify_only:
            operation = "verification-rollback"
            transaction.rollback()
            outcome = "rolled_back"
        else:
            operation = "commit"
            transaction.commit()
            outcome = "committed"
        with output.open("x", encoding="utf-8") as stream:
            json.dump({
                "schemaVersion": "acc01-iam-p01-upgrade-v1", "status": "passed",
                "taskId": attestation["taskId"], "clusterId": attestation["clusterId"],
                "fromRevision": "acc01_005", "revision": IAM_P01_REVISION,
                "sourceSha256": digest, "verifyOnly": args.verify_only,
                "preservationVerified": True, "productionAllowed": False,
            }, stream, indent=2)
            stream.write("\n")
    except Exception as error:
        if transaction is not None and transaction.is_active:
            try:
                transaction.rollback()
                if outcome == "active":
                    outcome = "rolled_back"
            except Exception:
                pass
        print(
            f"ACC-01-IAM-P01 upgrade diagnostic; operation={operation}; "
            f"sqlstate={safe_sqlstate(error) or 'none'}; transaction={outcome}",
            file=sys.stderr,
        )
        raise SystemExit("ACC-01-IAM-P01 upgrade failed closed; no reset or replay") from None
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                pass


if __name__ == "__main__":
    main()
