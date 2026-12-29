"""Owner-only fresh ACC-01 demo installer; no connection or migration on import.

Unchanged base migrations run through their own wrappers; unchanged, hash-pinned
FP005 SQL runs through the accepted inventory directly. No historical wrapper,
guard, source file or ledger is edited, and the historical Alembic head remains
fp005_008. This additive profile installs a strictly empty, task-owned database
in one all-or-nothing transaction, applies acc01_001, acc01_002, the
ACC-01-ORG acc01_003 hierarchy migration and the ACC-01-ORG-H01 acc01_004
workspace initial-administration migration, and records acc01_004 only on success.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

from alembic import context
from alembic.config import Config
from alembic.runtime.environment import EnvironmentContext
from alembic.script import ScriptDirectory
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.acc01_target import (
    DEMO_DATABASE, DEMO_MARKER, DEMO_PORT, DEMO_REVISION, IAM_P01_REVISION,
    RETAINED_CLUSTER,
)
from psycopg import sql as pg_sql
from sqlalchemy import URL, create_engine, event, text
from sqlalchemy.pool import NullPool

from fp005_migration_adapter import (
    MIGRATION_INVENTORY, REQUIRED_ROLES, verify_historical_sources,
)

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ROOT / "infrastructure/database/migrations/versions"
DEPLOYMENT_SQL = ROOT / "deployments/local/acc01/migrations"
CONFIRM = "INSTALL-FRESH-ACC01-TASK-OWNED-DEMO"


def read_secret(path):
    value = Path(path).read_text("utf-8").strip()
    if not 24 <= len(value) <= 256 or any(c in value for c in "\x00\r\n"):
        raise AuthorizationDenied("Invalid external credential file")
    return value


def require_attestation(value):
    if (
        not isinstance(value, dict) or value.get("profile") != "acc01-demo-v1"
        or value.get("productionAllowed") is not False
        or re.fullmatch(r"acc01-[a-f0-9]{32}", value.get("taskId", "")) is None
        or value.get("host") != "127.0.0.1" or value.get("port") != DEMO_PORT
        or value.get("database") != DEMO_DATABASE
        or not re.fullmatch(r"[0-9]+", value.get("clusterId", ""))
        or value["clusterId"] == RETAINED_CLUSTER
        or not re.fullmatch(r"[a-f0-9]{64}", value.get("postgresContainerId", ""))
        or value.get("volumeName") != value["taskId"] + "_postgres_data"
        or re.fullmatch(r"sha256:[a-f0-9]{64}", value.get("postgresImageId", "")) is None
        or re.fullmatch(
            r"(?:docker\.io/library/)?postgres(?::[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}",
            value.get("postgresImageReference", ""),
        ) is None
        or value.get("dockerOwnershipVerified") is not True
        or value.get("volumeOwnershipVerified") is not True
    ):
        raise AuthorizationDenied("Positive Owner Docker/volume/cluster attestation required")
    return value


def _verified_sources():
    manifest = json.loads(
        (ROOT / "deployments/local/acc01/migration-sources.json").read_text("utf-8")
    )
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise AuthorizationDenied("Invalid ACC-01 migration source manifest")
    verified = []
    for row in manifest["files"]:
        path = ROOT / row["path"]
        if (
            not isinstance(row["path"], str)
            or not path.resolve().is_relative_to(ROOT.resolve())
            or path.suffix not in {".py", ".sql"}
            or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]
        ):
            raise AuthorizationDenied("ACC-01 migration source identity changed")
        verified.append(row)
    historical = verify_historical_sources(ROOT)
    return historical, verified


def _upgrade_base(connection, target, diagnostic=None):
    config = Config()
    config.set_main_option("script_location", str(VERSIONS.parent))
    config.attributes.update(
        audit_candidate_validation="slice062-v1",
        audit_lease_validation="slice063-v1",
        audit_integrity_validation="slice064-v1",
        audit_attribution_validation="slice072-v1",
    )
    script = ScriptDirectory.from_config(config)
    # Same explicit EnvironmentContext pattern as the accepted isolated harness;
    # env.py target guards are untouched and not monkey-patched.
    def revisions(current, _):
        for migration in script._upgrade_revs(target, current):
            if diagnostic is not None:
                diagnostic("migration-" + migration.revision.revision.replace("_", "-"))
            yield migration

    with EnvironmentContext(config, script, fn=revisions):
        context.configure(
            connection=connection,
            version_table_schema="s02_migrations",
            transactional_ddl=True,
        )
        context.run_migrations()
    connection.exec_driver_sql("RESET ROLE")


def install(connection, attestation, credentials):
    attestation = require_attestation(attestation)
    historical, sources = _verified_sources()
    row = connection.exec_driver_sql(
        "SELECT current_database(),session_user,current_user,"
        "current_setting('server_version_num')::integer,"
        "current_setting('port')::integer,current_setting('listen_addresses'),"
        "(SELECT system_identifier::text FROM pg_control_system())"
    ).one()
    if tuple(row) != (
        DEMO_DATABASE, "acc01_provisioner", "acc01_provisioner",
        170007, DEMO_PORT, "127.0.0.1", attestation["clusterId"],
    ):
        raise AuthorizationDenied("Demo provisioner/endpoint/cluster mismatch")
    return _install_schema(
        connection, database=DEMO_DATABASE, marker=DEMO_MARKER,
        task_id=attestation["taskId"], cluster_id=attestation["clusterId"],
        credentials=credentials, verified=(historical, sources),
    )


def _advance_acc01_ledger(connection, previous, revision):
    updated = connection.execute(text(
        "UPDATE s02_migrations.alembic_version SET version_num=:revision "
        "WHERE version_num=:previous"
    ), {"revision": revision, "previous": previous})
    if updated.rowcount != 1:
        raise AuthorizationDenied("ACC-01 ledger transition mismatch")


def _install_schema(connection, *, database, marker, task_id, cluster_id, credentials, verified,
                    target_revision="acc01_008", diagnostic=lambda operation: None):
    if target_revision not in {"acc01_006", "acc01_007", "acc01_008"}:
        raise AuthorizationDenied("Unsupported isolated target revision")
    """Canonical SQL/ledger sequence shared by attested installers only.

    The retained entrypoint above retains its original guards. VAL-AD-001's
    separate installer supplies an independently attested disposable target;
    no historical SQL, wrappers, guards or module globals are rewritten.
    """
    diagnostic("installer-schema-composition")
    historical, sources = verified
    if database == DEMO_DATABASE:
        if marker != DEMO_MARKER or re.fullmatch(r"acc01-[a-f0-9]{32}", task_id) is None:
            raise AuthorizationDenied("Retained schema composition mismatch")
    elif (
        re.fullmatch(r"nexus_val_[a-f0-9]{32}", database) is None
        or task_id != "nexus-val-" + database.removeprefix("nexus_val_")
        or marker != "nexus-validation:" + task_id
    ):
        raise AuthorizationDenied("Validation schema composition mismatch")
    # Strictly fresh and all-or-nothing. Never adopt/reset an existing schema,
    # ledger, role set or initialized/dirty database.
    diagnostic("installer-fresh-database")
    empty = connection.exec_driver_sql(
        "SELECT to_regnamespace('identity') IS NULL "
        "AND to_regnamespace('organization') IS NULL "
        "AND to_regnamespace('governance') IS NULL "
        "AND to_regnamespace('audit') IS NULL "
        "AND to_regnamespace('s02_migrations') IS NULL "
        "AND to_regnamespace('acc01_target') IS NULL "
        "AND shobj_description(oid,'pg_database') IS NULL "
        "FROM pg_database WHERE datname=current_database()"
    ).scalar_one()
    if empty is not True:
        raise AuthorizationDenied("Fresh empty task-owned database required; no reset/adoption")
    diagnostic("installer-fresh-role-set")
    role_names = [*REQUIRED_ROLES, "eaag_acc01_target_owner"]
    role_placeholders = ",".join(f":r{index}" for index in range(len(role_names)))
    existing_roles = connection.execute(
        text(f"SELECT count(*) FROM pg_roles WHERE rolname IN ({role_placeholders})"),
        {f"r{index}": name for index, name in enumerate(role_names)},
    ).scalar_one()
    if existing_roles != 0:
        raise AuthorizationDenied("Fresh task-owned cluster role set required")
    diagnostic("installer-database-marker")
    connection.exec_driver_sql(f"COMMENT ON DATABASE {database} IS '{marker}'")
    diagnostic("installer-role-creation")
    for role in (*REQUIRED_ROLES, "eaag_acc01_target_owner"):
        connection.exec_driver_sql(
            f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
            "NOCREATEDB NOCREATEROLE NOREPLICATION"
        )
    # Closed role names; generated credentials are bound as data through the
    # driver's escaping composer. Never log the statement or credential values.
    diagnostic("installer-runtime-credentials")
    if set(credentials) != {
        "eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator",
    }:
        raise AuthorizationDenied("Exact demo runtime credential set required")
    driver = connection.connection.driver_connection
    with driver.cursor() as cursor:
        for role, password in credentials.items():
            cursor.execute(
                pg_sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                    pg_sql.Identifier(role), pg_sql.Literal(password),
                )
            )
    diagnostic("installer-database-privileges")
    for role in credentials:
        connection.exec_driver_sql(
            f"GRANT CONNECT ON DATABASE {database} TO {role}"
        )
    connection.exec_driver_sql(
        f"REVOKE ALL ON DATABASE {database} FROM PUBLIC;"
        "REVOKE ALL ON SCHEMA public FROM PUBLIC;"
        f"GRANT CREATE ON DATABASE {database} TO eaag_s02_owner,eaag_s02_migrator;"
        "CREATE SCHEMA s02_migrations;"
        "GRANT USAGE ON SCHEMA s02_migrations TO eaag_s03_identity"
    )
    _upgrade_base(connection, "s03_001", diagnostic)
    diagnostic("installer-identity-privileges")
    connection.exec_driver_sql(
        "GRANT USAGE ON SCHEMA identity,organization TO eaag_s03_identity;"
        "GRANT SELECT,INSERT,UPDATE ON identity.principals,identity.credentials,"
        "identity.external_bindings,identity.sessions,identity.capabilities,"
        "identity.throttles TO eaag_s03_identity;"
        "GRANT SELECT,UPDATE ON identity.installation TO eaag_s03_identity;"
        "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
        "TO eaag_s03_identity;"
        "GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA identity TO eaag_s03_identity;"
        "GRANT SELECT ON s02_migrations.alembic_version TO eaag_s03_identity"
    )
    _upgrade_base(connection, "s04_003", diagnostic)
    diagnostic("installer-coordination-schema-privileges")
    connection.exec_driver_sql(
        "GRANT CREATE ON SCHEMA identity TO eaag_s041_identity_cap;"
        "GRANT CREATE ON SCHEMA governance,organization TO eaag_s041_governance_cap"
    )
    _upgrade_base(connection, "s041_003", diagnostic)
    diagnostic("installer-context-schema-privileges")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA identity FROM eaag_s041_identity_cap;"
        "REVOKE CREATE ON SCHEMA governance,organization FROM eaag_s041_governance_cap;"
        "GRANT CREATE ON SCHEMA identity TO eaag_s051_identity_read;"
        "GRANT CREATE ON SCHEMA organization TO eaag_s051_organization_read;"
        "GRANT CREATE ON SCHEMA governance TO eaag_s051_governance_read"
    )
    _upgrade_base(connection, "s051_001", diagnostic)
    diagnostic("installer-context-schema-revoke")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA identity FROM eaag_s051_identity_read;"
        "REVOKE CREATE ON SCHEMA organization FROM eaag_s051_organization_read;"
        "REVOKE CREATE ON SCHEMA governance FROM eaag_s051_governance_read"
    )
    _upgrade_base(connection, "s072_001", diagnostic)
    current = "s072_001"
    for spec in MIGRATION_INVENTORY:
        diagnostic("migration-" + spec["revision"].replace("_", "-"))
        if spec["down_revision"] != current:
            raise AuthorizationDenied("Historical migration order mismatch")
        names = (
            [item[2] for item in spec["executions"]]
            if spec["kind"] == "platform_baseline" else [spec["sql"]]
        )
        for name in names:
            connection.exec_driver_sql((VERSIONS / name).read_text("utf-8"))
        updated = connection.execute(text(
            "UPDATE s02_migrations.alembic_version SET version_num=:next "
            "WHERE version_num=:previous"
        ), {"next": spec["revision"], "previous": current})
        if updated.rowcount != 1:
            raise AuthorizationDenied("Historical ledger transition mismatch")
        current = spec["revision"]
    if current != "fp005_008":
        raise AuthorizationDenied("Historical predecessor not reached")
    diagnostic("migration-acc01-001")
    connection.exec_driver_sql(
        (DEPLOYMENT_SQL / "acc01_001_runtime_reads.sql").read_text("utf-8")
    )
    diagnostic("migration-acc01-002")
    connection.exec_driver_sql(
        (DEPLOYMENT_SQL / "acc01_002_membership_execute.sql").read_text("utf-8")
    )
    _advance_acc01_ledger(connection, "fp005_008", "acc01_002")
    diagnostic("migration-acc01-003")
    connection.exec_driver_sql(
        (DEPLOYMENT_SQL / "acc01_003_organization_hierarchy.sql").read_text("utf-8")
    )
    _advance_acc01_ledger(connection, "acc01_002", "acc01_003")
    diagnostic("migration-acc01-004")
    connection.exec_driver_sql(
        (DEPLOYMENT_SQL / "acc01_004_workspace_initial_administration.sql").read_text("utf-8")
    )
    _advance_acc01_ledger(connection, "acc01_003", "acc01_004")
    diagnostic("migration-acc01-005")
    connection.exec_driver_sql(
        (DEPLOYMENT_SQL / "acc01_005_principal_discovery.sql").read_text("utf-8")
    )
    _advance_acc01_ledger(connection, "acc01_004", "acc01_005")
    diagnostic("migration-acc01-006")
    connection.exec_driver_sql(
        (DEPLOYMENT_SQL / "acc01_006_iam_p01_primitives.sql").read_text("utf-8")
    )
    _advance_acc01_ledger(connection, "acc01_005", "acc01_006")
    if target_revision in {"acc01_007", "acc01_008"}:
        diagnostic("migration-acc01-007")
        connection.exec_driver_sql(
            (DEPLOYMENT_SQL / "acc01_007_iam_p01_permission_boundary.sql").read_text("utf-8")
        )
        _advance_acc01_ledger(connection, "acc01_006", "acc01_007")
        from iam_p01_permission_successor import verify_permission_successor
        verify_permission_successor(connection)
    if target_revision == "acc01_008":
        diagnostic("migration-acc01-008")
        from iam_p01_authorization_successor import (
            verified_authorization_successor, verify_authorization_predecessor,
        )
        from eaag_persistence.iam_authorization_envelope import verify_iam_authorization_envelope
        verify_authorization_predecessor(connection)
        connection.exec_driver_sql(verified_authorization_successor())
        _advance_acc01_ledger(connection, "acc01_007", "acc01_008")
        verify_iam_authorization_envelope(connection)
    diagnostic("installer-attestation-installation")
    connection.exec_driver_sql(
        "CREATE SCHEMA acc01_target AUTHORIZATION eaag_acc01_target_owner;"
        "CREATE TABLE acc01_target.installation("
        "task_id text PRIMARY KEY,cluster_id text NOT NULL);"
        "ALTER TABLE acc01_target.installation OWNER TO eaag_acc01_target_owner;"
        "ALTER TABLE acc01_target.installation ENABLE ROW LEVEL SECURITY;"
        "ALTER TABLE acc01_target.installation FORCE ROW LEVEL SECURITY;"
        "CREATE POLICY owning_attestation ON acc01_target.installation "
        "TO eaag_acc01_target_owner USING(true);"
        "REVOKE ALL ON acc01_target.installation FROM PUBLIC;"
        "GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() "
        "TO eaag_acc01_target_owner"
    )
    connection.execute(text(
        "INSERT INTO acc01_target.installation(task_id,cluster_id) "
        "VALUES(:task,:cluster)"
    ), {"task": task_id, "cluster": cluster_id})
    connection.exec_driver_sql("""
        CREATE FUNCTION acc01_target.attestation()
        RETURNS TABLE(task_id text,cluster_id text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
         SELECT i.task_id,c.system_identifier::text
         FROM acc01_target.installation i CROSS JOIN pg_catalog.pg_control_system() c
         WHERE c.system_identifier::text=i.cluster_id
        $$;
        ALTER FUNCTION acc01_target.attestation() OWNER TO eaag_acc01_target_owner;
        REVOKE ALL ON FUNCTION acc01_target.attestation() FROM PUBLIC;
        GRANT USAGE ON SCHEMA acc01_target TO
          eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
        GRANT EXECUTE ON FUNCTION acc01_target.attestation() TO
          eaag_s03_identity,eaag_fp005_management,eaag_fp005_operator;
    """)
    # Postconditions on the actual privileges/ledger before returning success.
    diagnostic("installer-postconditions")
    post = connection.exec_driver_sql(
        "SELECT "
        "(SELECT version_num FROM s02_migrations.alembic_version)='" + target_revision + "' "
        "AND has_function_privilege('eaag_s03_identity',"
        "'organization.acc01_membership(text,text,text)','EXECUTE'),"
        "has_function_privilege('eaag_s03_identity',"
        "'organization.acc01_active_organization_member(text,text)','EXECUTE'),"
        "has_function_privilege('eaag_s03_identity',"
        "'organization.acc01_read_lock()','EXECUTE'),"
        "has_function_privilege('eaag_s03_identity',"
        "'organization.acc01_workspace_lineage(text,text,text)','EXECUTE'),"
        "has_function_privilege('eaag_s03_identity',"
        "'governance.acc01_workspace_roles(text,text,text)','EXECUTE'),"
        "has_function_privilege('eaag_fp005_management',"
        "'governance.fp005_execute_organization_create("
        "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
        "text,text,text,text,text,text,timestamptz,text,text,text,text,text,text,text)','EXECUTE'),"
        "has_function_privilege('eaag_fp005_management',"
        "'governance.acc01_execute_workspace_create("
        "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
        "timestamptz,text,text,text)','EXECUTE'),"
        "has_function_privilege('eaag_fp005_management',"
        "'governance.acc01_execute_workspace_create_initial_admin("
        "text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,"
        "text,text,text,timestamptz,text,text,text,text,text)','EXECUTE'),"
        "NOT has_function_privilege('eaag_s03_identity',"
        "'governance.fp005_issue_management_approval_bound("
        "text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)',"
        "'EXECUTE'),"
        "has_function_privilege('eaag_fp005_operator',"
        "'governance.fp005_issue_management_approval_bound("
        "text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,timestamptz)',"
        "'EXECUTE'),"
        "NOT EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member "
        "WHERE r.rolname IN ('eaag_fp005_approval_owner','eaag_fp005_execution_owner',"
        "'eaag_fp005_management','eaag_fp005_operator'))"
    ).one()
    # Eleven selected predicates; the first also includes the ledger condition.
    # Preserve every predicate rather than rejecting an otherwise valid row by
    # comparing it with an impossible twelve-column tuple.
    if tuple(post) != (True,) * 11:
        raise AuthorizationDenied("ACC-01 postcondition failed")
    return {
        "profile": "acc01-demo-v1" if database == DEMO_DATABASE else "nexus-isolated-validation-v1",
        "taskId": task_id,
        "clusterId": cluster_id, "revision": target_revision,
        "productionAllowed": False,
        "historicalSourceRevisions": [entry["revision"] for entry in historical],
        "sourceFiles": sources,
    }


def _engine(url):
    value = create_engine(
        url, poolclass=NullPool, hide_parameters=True, echo=False,
        connect_args={"connect_timeout": 3},
    )
    # Raw exec_driver_sql bypasses SQLAlchemy's psycopg percent escaping;
    # preserve historical SQL meaning without rewriting source bytes.
    @event.listens_for(value, "before_cursor_execute", retval=True)
    def _literal_percent(connection, cursor, statement, parameters, ctx, many):
        if ctx.compiled is None and not parameters:
            statement = statement.replace("%", "%%")
        return statement, parameters
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", required=True, choices=[CONFIRM])
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", default="/run/secrets")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    attestation = require_attestation(
        json.loads(Path(args.attestation).read_text("utf-8"))
    )
    output = Path(args.output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise AuthorizationDenied("Fresh existing external evidence directory required")
    secret_dir = Path(args.secrets)
    url = URL.create(
        "postgresql+psycopg", username="acc01_provisioner",
        password=read_secret(secret_dir / "provisioner_password"),
        host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE,
    )
    engine = _engine(url)
    try:
        credentials = {
            "eaag_s03_identity": read_secret(secret_dir / "identity_password"),
            "eaag_fp005_management": read_secret(secret_dir / "management_password"),
            "eaag_fp005_operator": read_secret(secret_dir / "operator_password"),
        }
        with engine.begin() as connection:
            record = install(connection, attestation, credentials)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Never serialize raw SQLAlchemy/driver exceptions or connection secrets.
        raise SystemExit(
            "ACC-01 installation failed closed; retained targets untouched"
        ) from None
