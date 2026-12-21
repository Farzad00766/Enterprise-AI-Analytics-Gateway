"""Owner-only, hash-pinned acc01_004 -> acc01_005 additive read capability.

No import-time connection. Never installs/replays previous migrations or adopts
a target. Existing attestation/role/cluster/marker guards remain mandatory.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from sqlalchemy import URL, text

from acc01_migrate import ROOT, _engine, _verified_sources, read_secret, require_attestation
from acc01_org_pg_regression import snapshot as _business_snapshot, digest_rows
from acc01_org_ux_r02_parity import verify_parity
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import DEMO_DATABASE, DEMO_MARKER, DEMO_PORT

CONFIRM = "UPGRADE-ACC01-ORG-UX-R02-TASK-OWNED-DEMO"
SOURCE = "deployments/local/acc01/migrations/acc01_005_principal_discovery.sql"
SIGNATURE = "organization.acc01_principal_discovery(text,text,text,integer,integer)"


def require(value):
    if not value:
        raise AuthorizationDenied("R02 isolated additive upgrade guard rejected")


def snapshot(connection):
    value = _business_snapshot(connection)
    value["identity"] = {
        table: digest_rows(connection, f"SELECT to_jsonb(t) FROM identity.{table} t ORDER BY to_jsonb(t)::text")
        for table in (
            "principals", "credentials", "external_bindings", "sessions",
            "installation", "capabilities", "throttles",
        )
    }
    return value


def sources():
    _verified_sources()
    record = json.loads((ROOT / "deployments/local/acc01/ux-r02-migration-sources.json").read_text("utf-8"))
    require(record["predecessor"] == "acc01_004" and record["revision"] == "acc01_005")
    require(record["migration"]["path"] == SOURCE)
    require(hashlib.sha256((ROOT / SOURCE).read_bytes()).hexdigest() == record["migration"]["sha256"])
    return record["migration"]["sha256"]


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
    ))
    require(connection.exec_driver_sql(
        "SELECT version_num FROM s02_migrations.alembic_version"
    ).scalars().all() == [revision])


def envelope(connection):
    require(connection.execute(text("""
      SELECT has_function_privilege('eaag_s03_identity',:fn,'EXECUTE')
       AND NOT has_function_privilege('eaag_fp005_management',:fn,'EXECUTE')
       AND NOT has_function_privilege('eaag_fp005_operator',:fn,'EXECUTE')
       AND has_function_privilege('eaag_s051_organization_read',
          'identity.acc01_active_human_summary(text)','EXECUTE')
       AND NOT has_function_privilege('eaag_s03_identity',
          'identity.acc01_active_human_summary(text)','EXECUTE')
       AND NOT EXISTS(SELECT 1 FROM pg_proc p
        CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
        WHERE p.oid IN (to_regprocedure(:fn),to_regprocedure('identity.acc01_active_human_summary(text)'))
         AND a.grantee=0 AND a.privilege_type='EXECUTE')
    """), {"fn": SIGNATURE}).scalar_one() is True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", required=True, choices=[CONFIRM])
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verify-only", action="store_true",
                        help="Verify existing acc01_005 with rollback-only fixtures; never replay DDL")
    args = parser.parse_args()
    engine = connection = transaction = None
    operation = "source-verification"; outcome = "not_started"; commit_attempted = False
    try:
        digest = sources()
        operation = "attestation-validation"
        attestation = require_attestation(json.loads(Path(args.attestation).read_text("utf-8")))
        output = Path(args.output)
        require(not output.exists() and not output.is_symlink() and output.parent.is_dir())
        secret_dir = Path(args.secrets)
        secret = secret_dir / "provisioner_password"
        require(secret_dir.is_dir() and not secret_dir.is_symlink() and secret.is_file() and not secret.is_symlink())
        operation = "connection-acquire"
        engine = _engine(URL.create(
            "postgresql+psycopg", username="acc01_provisioner", password=read_secret(secret),
            host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE,
        ))
        connection = engine.connect(); transaction = connection.begin(); outcome = "active"
        operation = "preconditions"
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(310016)")
        verify_target(connection, attestation, "acc01_005" if args.verify_only else "acc01_004")
        before = snapshot(connection)
        if not args.verify_only:
            operation = "apply-acc01-005"
            raw = (ROOT / SOURCE).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == digest)
            connection.exec_driver_sql(raw.decode("utf-8"))
            operation = "ledger-transition"
            changed = connection.exec_driver_sql(
                "UPDATE s02_migrations.alembic_version SET version_num='acc01_005' WHERE version_num='acc01_004'"
            )
            require(changed.rowcount == 1)
        operation = "postconditions"
        verify_target(connection, attestation, "acc01_005"); envelope(connection)
        operation = "rollback-only-projection-parity"
        parity = verify_parity(connection)
        require(snapshot(connection) == before)
        if args.verify_only:
            operation = "verification-rollback"; transaction.rollback(); outcome = "rolled_back"
        else:
            operation = "commit"; commit_attempted = True; transaction.commit(); outcome = "committed"
        operation = "evidence-write"
        with output.open("x", encoding="utf-8") as stream:
            json.dump({
                "schemaVersion": "acc01-org-ux-r02-upgrade-v1", "status": "passed",
                "taskId": attestation["taskId"], "clusterId": attestation["clusterId"],
                "fromRevision": "acc01_005" if args.verify_only else "acc01_004",
                "revision": "acc01_005", "sourceSha256": digest, "verifyOnly": args.verify_only,
                "preservationVerified": True, "productionAllowed": False,
                "projectionParity": parity,
            }, stream, indent=2)
            stream.write("\n")
    except Exception as error:
        if commit_attempted and outcome != "committed":
            outcome = "indeterminate"
        if transaction is not None and transaction.is_active:
            try:
                transaction.rollback()
                if not commit_attempted: outcome = "rolled_back"
            except Exception:
                outcome = "indeterminate"
        print(f"ACC-01-ORG UX-R02 upgrade diagnostic; operation={operation}; sqlstate={safe_sqlstate(error) or 'none'}; transaction={outcome}", file=sys.stderr)
        raise SystemExit("ACC-01-ORG UX-R02 upgrade failed closed; no reset or replay") from None
    finally:
        if connection is not None:
            try: connection.close()
            except Exception: pass
        if engine is not None:
            try: engine.dispose()
            except Exception: pass


if __name__ == "__main__":
    main()
