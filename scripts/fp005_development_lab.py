"""ENG-LAB-001: new owned synthetic lab only. No retained-target configuration."""

import argparse
import hashlib
import importlib
import json
import os
import secrets
import subprocess
from pathlib import Path

import fp005_bootstrap
from alembic import context
from alembic.config import Config
from alembic.runtime.environment import EnvironmentContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL

fp005_bootstrap.bootstrap()
ROOT = fp005_bootstrap.ROOT
_diagnostics = importlib.import_module("fp005_migration_diagnostics")
MigrationExecutionFailure = _diagnostics.MigrationExecutionFailure
migration_diagnostic = _diagnostics.migration_diagnostic
CONFIG_BYTES = (ROOT / "infrastructure/database/development/fp005-lab.json").read_bytes()
if hashlib.sha256(CONFIG_BYTES).hexdigest() != (
    "b308f96576a6f8b3bfcaaa1bc50e9e14d2522c60e7cb8a7978740e1b2707ad62"
):
    raise RuntimeError("Reviewed development-only lab configuration required")
CONFIG = json.loads(CONFIG_BYTES)
PRIVATE = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/eaag-englab-fp005-s06"
STATE = PRIVATE / "lab.json"


def docker(*args, input=None):
    p = subprocess.run(
        ["docker", *args], input=input, capture_output=True, text=True, timeout=120, check=False,
    )
    if p.returncode:
        # Never echo command environment/driver errors/credentials.
        raise RuntimeError("Owned lab Docker command failed")
    return p.stdout.strip()


def verify_docker():
    c = CONFIG
    labels = json.loads(docker("inspect", "--format", "{{json .Config.Labels}}", c["container"]))
    mounts = json.loads(docker("inspect", "--format", "{{json .Mounts}}", c["container"]))
    ports = json.loads(docker(
        "inspect", "--format", "{{json .HostConfig.PortBindings}}", c["container"],
    ))
    assert labels.get("eaag.owner") == c["ownerLabel"]
    assert labels.get("eaag.purpose") == c["purpose"]
    assert ports == {"5432/tcp": [{"HostIp": c["host"], "HostPort": str(c["port"])}]}
    assert any(m["Name"] == c["volume"] and m["Destination"] == "/var/lib/postgresql/data"
               for m in mounts)
    vl = json.loads(docker("volume", "inspect", "--format", "{{json .Labels}}", c["volume"]))
    assert vl.get("eaag.owner") == c["ownerLabel"]
    assert docker("inspect", "--format", "{{.Config.Image}}", c["container"]) == c["image"]
    assert STATE.is_file(), "No task-owned private state"


def engine():
    verify_docker()
    value = json.loads(STATE.read_bytes())
    result = create_engine(URL.create(
        "postgresql+psycopg", username=CONFIG["provisioner"], password=value["admin"],
        host=CONFIG["host"], port=CONFIG["port"], database=CONFIG["database"],
    ), echo=False, hide_parameters=True, connect_args={"connect_timeout": 5})

    @event.listens_for(result, "before_cursor_execute", retval=True)
    def literal_migration_percent(connection, cursor, statement, parameters, ctx, many):
        # Raw exec_driver_sql bypasses SQLAlchemy's psycopg percent escaping.
        # Preserve historical SQL bytes/meaning; compiled text already escapes.
        if ctx.compiled is None and not parameters:
            statement = statement.replace("%", "%%")
        return statement, parameters

    return result


def _issue_management_credentials(conn):
    """Development-only bounded profile credentials; never production provisioning."""
    value = json.loads(STATE.read_bytes())
    value.setdefault("operator", secrets.token_urlsafe(36))
    value.setdefault("management", secrets.token_urlsafe(36))
    STATE.write_text(json.dumps(value), encoding="utf-8")
    conn.exec_driver_sql(
        "ALTER ROLE eaag_fp005_operator LOGIN PASSWORD '" + value["operator"] + "'"
    )
    conn.exec_driver_sql(
        "ALTER ROLE eaag_fp005_management LOGIN PASSWORD '" + value["management"] + "'"
    )
    conn.exec_driver_sql(
        "GRANT CONNECT ON DATABASE " + CONFIG["database"] +
        " TO eaag_fp005_operator,eaag_fp005_management"
    )


def verify_db(connection, *, marked=True):
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "current_setting('server_version_num')::integer,"
        "shobj_description(oid,'pg_database') FROM pg_database WHERE datname=current_database()"
    )).one()
    assert tuple(row[:4]) == (
        CONFIG["database"], CONFIG["provisioner"], CONFIG["provisioner"], CONFIG["serverVersion"],
    )
    if marked:
        assert row[4] == CONFIG["marker"]


def start():
    c = CONFIG
    if STATE.exists():
        verify_docker()
        return {"ownedExistingLab": True}
    existing = docker("ps", "-a", "--format", "{{.Names}}").splitlines()
    assert c["container"] not in existing, "Refuse existing unowned container"
    assert c["volume"] not in docker("volume", "ls", "--format", "{{.Name}}").splitlines()
    PRIVATE.mkdir(parents=True, exist_ok=False)
    if os.name == "nt":
        user = subprocess.check_output(["whoami"], text=True).strip()
        p = subprocess.run(
            ["icacls", str(PRIVATE), "/inheritance:r", "/grant:r", f"{user}:(OI)(CI)F"],
            capture_output=True, text=True, check=False,
        )
        assert p.returncode == 0, "Private lab ACL unavailable"
    else:
        PRIVATE.chmod(0o700)
    values = {
        "admin": secrets.token_urlsafe(36),
        "identity": secrets.token_urlsafe(36),
        "operator": secrets.token_urlsafe(36),
        "management": secrets.token_urlsafe(36),
    }
    STATE.write_text(json.dumps(values), encoding="utf-8")
    envfile = PRIVATE / "container.env"
    envfile.write_text(
        f"POSTGRES_USER={c['provisioner']}\nPOSTGRES_DB={c['database']}\n"
        f"POSTGRES_PASSWORD={values['admin']}\n", encoding="utf-8",
    )
    docker("image", "inspect", c["image"])
    docker("volume", "create", "--label", f"eaag.owner={c['ownerLabel']}", c["volume"])
    docker("run", "-d", "--name", c["container"], "--label", f"eaag.owner={c['ownerLabel']}",
           "--label", f"eaag.purpose={c['purpose']}", "--env-file", str(envfile),
           "-p", f"{c['host']}:{c['port']}:5432",
           "-v", f"{c['volume']}:/var/lib/postgresql/data", c["image"])
    envfile.unlink()
    verify_docker()
    return {"newOwnedLabCreated": True, "productionAllowed": False}


def initialize():
    e = engine()
    try:
        with e.begin() as conn:
            verify_db(conn, marked=False)
            # Empty database only; never reset an unknown or initialized ledger.
            assert conn.execute(text(
                "SELECT to_regnamespace('organization') IS NULL "
                "AND to_regnamespace('s02_migrations') IS NULL"
            )).scalar_one() is True
            conn.exec_driver_sql(
                "COMMENT ON DATABASE " + CONFIG["database"] + " IS '" +
                CONFIG["marker"] + "'"
            )
            roles = {
                "eaag_s02_owner", "eaag_s02_migrator", "eaag_s02_runtime", "eaag_s02_platform",
                "eaag_s03_identity", "eaag_s04_access", "eaag_s041_coordination",
                "eaag_s041_identity_cap", "eaag_s041_governance_cap", "eaag_s051_context",
                "eaag_s051_identity_read", "eaag_s051_organization_read",
                "eaag_s051_governance_read", "eaag_s06_audit_writer", "eaag_s06_audit_reader",
                "eaag_s06_audit_delivery", "eaag_s06_audit", "eaag_s06_read", "eaag_s06_dispatch",
                "eaag_fp005_approval_owner", "eaag_fp005_operator", "eaag_fp005_management",
                "eaag_fp005_execution_owner",
            }
            for role in sorted(roles):
                conn.exec_driver_sql(
                    f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
                    "NOCREATEDB NOCREATEROLE NOREPLICATION"
                )
            password = json.loads(STATE.read_bytes())["identity"]
            conn.exec_driver_sql(
                "ALTER ROLE eaag_s03_identity LOGIN PASSWORD '" + password + "'"
            )
            _issue_management_credentials(conn)
            database_name = CONFIG["database"]
            conn.exec_driver_sql(
                f"REVOKE ALL ON DATABASE {database_name} FROM PUBLIC;"
                f"GRANT CONNECT ON DATABASE {database_name} TO eaag_s03_identity;"
                "REVOKE ALL ON SCHEMA public FROM PUBLIC;"
                f"GRANT CREATE ON DATABASE {database_name} "
                "TO eaag_s02_owner,eaag_s02_migrator;"
                "CREATE SCHEMA s02_migrations;"
                "GRANT USAGE ON SCHEMA s02_migrations TO eaag_s03_identity"
            )
            config = Config()
            config.set_main_option(
                "script_location", str(ROOT / "infrastructure/database/migrations"),
            )
            config.attributes.update(
                audit_candidate_validation="slice062-v1", audit_lease_validation="slice063-v1",
                audit_integrity_validation="slice064-v1",
                audit_attribution_validation="slice072-v1",
                fp005_platform_baseline="fp005-controlled-v1",
                fp005_workspace_lifecycle="fp005-controlled-v1",
                fp005_resource_primitives="fp005-controlled-v1",
                fp005_initial_administration="fp005-controlled-v1",
                fp005_management_context="fp005-controlled-v1",
                fp005_management_audit="fp005-controlled-v1",
                fp005_management_capability="fp005-controlled-v1",
                fp005_management_execution="fp005-controlled-v1",
            )
            script = ScriptDirectory.from_config(config)

            def upgrade(target):
                with EnvironmentContext(
                    config, script, fn=lambda current, _: script._upgrade_revs(target, current),
                ):
                    context.configure(connection=conn, version_table_schema="s02_migrations",
                                      transactional_ddl=True)
                    context.run_migrations()
                conn.exec_driver_sql("RESET ROLE")

            upgrade("s03_001")
            conn.exec_driver_sql(
                "GRANT USAGE ON SCHEMA identity,organization TO eaag_s03_identity;"
                "GRANT SELECT,INSERT,UPDATE ON identity.principals,identity.credentials,"
                "identity.external_bindings,identity.sessions,identity.capabilities,"
                "identity.throttles TO eaag_s03_identity;"
                "GRANT SELECT,UPDATE ON identity.installation TO eaag_s03_identity;"
                "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
                "TO eaag_s03_identity;"
                "GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA identity TO eaag_s03_identity;"
            )
            upgrade("s04_003")
            conn.exec_driver_sql(
                "GRANT CREATE ON SCHEMA identity TO eaag_s041_identity_cap;"
                "GRANT CREATE ON SCHEMA governance,organization TO eaag_s041_governance_cap"
            )
            upgrade("s041_003")
            conn.exec_driver_sql(
                "REVOKE CREATE ON SCHEMA identity FROM eaag_s041_identity_cap;"
                "REVOKE CREATE ON SCHEMA governance,organization FROM eaag_s041_governance_cap;"
                "GRANT CREATE ON SCHEMA identity TO eaag_s051_identity_read;"
                "GRANT CREATE ON SCHEMA organization TO eaag_s051_organization_read;"
                "GRANT CREATE ON SCHEMA governance TO eaag_s051_governance_read"
            )
            upgrade("s051_001")
            conn.exec_driver_sql(
                "REVOKE CREATE ON SCHEMA identity FROM eaag_s051_identity_read;"
                "REVOKE CREATE ON SCHEMA organization FROM eaag_s051_organization_read;"
                "REVOKE CREATE ON SCHEMA governance FROM eaag_s051_governance_read"
            )
            upgrade("fp005_003")
            conn.exec_driver_sql(
                "GRANT SELECT ON s02_migrations.alembic_version TO eaag_s03_identity"
            )
            verify_db(conn)
            return {"migrated": True, "revision": conn.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalar_one()}
    finally:
        e.dispose()


def inspect():
    e = engine()
    try:
        with e.connect() as conn:
            verify_db(conn)
            return {"verified": True, "revision": conn.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all(), "productionAllowed": False}
    finally:
        e.dispose()


def database_snapshot(e):
    with e.connect() as conn:
        verify_db(conn)
        return {
            "ledger": conn.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all(),
            "clusterId": conn.execute(text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one(),
        }


def advance(expected_ledger="fp005_003"):
    """Run reviewed candidate next migrations; require explicit partial-ledger consent."""
    assert expected_ledger in {
        "fp005_003", "fp005_004", "fp005_005", "fp005_006", "fp005_007",
    }
    e = engine()
    before = None
    try:
        before = database_snapshot(e)
        assert before["ledger"] == [expected_ledger], "Unexpected lab ledger"
        with e.begin() as conn:
            verify_db(conn)
            assert conn.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all() == [expected_ledger]
            # Existing labs may predate the capability roles; create and provision
            # development-only credentials before applying fp005_006.
            conn.exec_driver_sql(
                "DO $$ BEGIN "
                "IF NOT EXISTS(SELECT 1 FROM pg_roles "
                "WHERE rolname='eaag_fp005_approval_owner') THEN "
                "CREATE ROLE eaag_fp005_approval_owner NOLOGIN NOINHERIT NOSUPERUSER "
                "NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION; END IF; "
                "IF NOT EXISTS(SELECT 1 FROM pg_roles "
                "WHERE rolname='eaag_fp005_operator') THEN "
                "CREATE ROLE eaag_fp005_operator NOLOGIN NOINHERIT NOSUPERUSER "
                "NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION; END IF; "
                "IF NOT EXISTS(SELECT 1 FROM pg_roles "
                "WHERE rolname='eaag_fp005_management') THEN "
                "CREATE ROLE eaag_fp005_management NOLOGIN NOINHERIT NOSUPERUSER "
                "NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION; END IF; "
                "IF NOT EXISTS(SELECT 1 FROM pg_roles "
                "WHERE rolname='eaag_fp005_execution_owner') THEN "
                "CREATE ROLE eaag_fp005_execution_owner NOLOGIN NOINHERIT NOSUPERUSER "
                "NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION; END IF; END $$"
            )
            _issue_management_credentials(conn)
            config = Config()
            config.set_main_option(
                "script_location", str(ROOT / "infrastructure/database/migrations"),
            )
            target_revision = (
                "fp005_008" if expected_ledger == "fp005_007" else "fp005_007"
            )
            config.attributes.update(
                fp005_management_context="fp005-controlled-v1",
                fp005_management_audit="fp005-controlled-v1",
                fp005_management_capability="fp005-controlled-v1",
                fp005_management_execution="fp005-controlled-v1",
                fp005_platform_audit_capacity="fp005-controlled-v1",
                fp005_target_profile="retained-fp005-v1",
            )
            script = ScriptDirectory.from_config(config)
            with EnvironmentContext(
                config, script,
                fn=lambda current, _: script._upgrade_revs(target_revision, current),
            ):
                context.configure(connection=conn, version_table_schema="s02_migrations",
                                  transactional_ddl=True)
                context.run_migrations()
            return {"migrated": True, "revision": target_revision}
    except Exception as error:
        # Preserve the original migration classification even when fresh-ledger
        # inspection fails. Never emit DSN, parameter values or raw exceptions.
        try:
            values = json.loads(STATE.read_bytes()) if STATE.is_file() else {}
        except (OSError, ValueError):
            values = {}  # Diagnostic enrichment must not replace original failure.
        evidence = migration_diagnostic(error, secrets=tuple(values.values()))
        if evidence["category"] == "MIGRATION_EXECUTION_FAILURE":
            evidence["ledgerBefore"] = before["ledger"] if before else None
            evidence["clusterBefore"] = before["clusterId"] if before else None
            evidence["candidateSha256"] = hashlib.sha256(
                (ROOT / "docs/fp005-publication-candidate.json").read_bytes()
            ).hexdigest()
            try:
                after = database_snapshot(e)
                evidence["ledgerAfterFailure"] = after["ledger"]
                evidence["clusterAfter"] = after["clusterId"]
                evidence["rollbackVerification"] = (
                    "LEDGER_RESTORED_ON_SAME_CLUSTER"
                    if before and before == after else "UNCONFIRMED"
                )
            except Exception as cleanup_error:
                evidence["ledgerAfterFailure"] = None
                evidence["rollbackVerification"] = "UNCONFIRMED"
                evidence["inspectionFailureType"] = type(cleanup_error).__name__
            raise MigrationExecutionFailure(evidence) from None
        raise
    finally:
        e.dispose()


def destroy(confirmation):
    """Exact owned resources only; verify DB too before any destructive action."""
    assert confirmation == "DESTROY-OWNED-ENG-LAB-001"
    verify_docker()
    e = engine()
    try:
        with e.connect() as conn:
            verify_db(conn)
            assert conn.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all() in [
                ["fp005_003"], ["fp005_005"], ["fp005_006"], ["fp005_007"],
                ["fp005_008"],
            ]
    finally:
        e.dispose()
    verify_docker()  # Recheck exact labels, mount and numeric-loopback before delete.
    docker("stop", CONFIG["container"])
    docker("rm", CONFIG["container"])
    # Never remove a differently named/labelled retained volume.
    labels = json.loads(docker(
        "volume", "inspect", "--format", "{{json .Labels}}", CONFIG["volume"],
    ))
    assert labels.get("eaag.owner") == CONFIG["ownerLabel"]
    docker("volume", "rm", CONFIG["volume"])
    STATE.unlink()
    PRIVATE.rmdir()  # Empty exact private directory only; never recursive deletion.
    return {"ownedLabDestroyed": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "initialize", "advance", "inspect", "destroy"])
    parser.add_argument("--confirm")
    parser.add_argument(
        "--expected-ledger",
        choices=["fp005_003", "fp005_004", "fp005_005", "fp005_006", "fp005_007"],
        default="fp005_003",
    )
    args = parser.parse_args()
    try:
        action = {"start": start, "initialize": initialize, "advance": advance, "inspect": inspect}
        if args.action == "destroy":
            result = destroy(args.confirm)
        elif args.action == "advance":
            result = advance(args.expected_ledger)
        else:
            result = action[args.action]()
        print(json.dumps(result))
    except Exception as error:
        # Only safe type, never raw exception/DSN/secret-bearing parameters.
        state = getattr(getattr(error, "orig", None), "sqlstate", None)
        safe_state = state if state in {"42703", "42601", "42501", "23514"} else "unclassified"
        failure = {
            "failed": True, "errorType": type(error).__name__, "sqlstate": safe_state,
        }
        if isinstance(error, MigrationExecutionFailure):
            failure["category"] = "MIGRATION_EXECUTION_FAILURE"
            failure["diagnostic"] = error.evidence
        else:
            failure["category"] = "PREFLIGHT_OR_OPERATION_FAILURE"
        print(json.dumps(failure))
        raise SystemExit(1) from None
