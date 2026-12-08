"""User-operated, explicit disposable-only coordination provisioning; never executed on import."""

import argparse
import json
import secrets
from pathlib import Path

from alembic import command
from alembic.config import Config
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from provision_slice02 import STATE, container, docker, load_config
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def owned_snapshot(target: str) -> dict[str, tuple[int, str]]:
    # Offline fixture verification only; runtime privilege tests never use this login.
    tables = (
        "identity.principals",
        "identity.credentials",
        "identity.installation",
        "organization.organizations",
        "organization.workspaces",
        "organization.organization_memberships",
        "organization.workspace_memberships",
        "governance.roles",
        "governance.role_permissions",
        "governance.assignments",
    )
    result: dict[str, tuple[int, str]] = {}
    for table in tables:
        value = (
            docker(
                "exec",
                target,
                "psql",
                "-U",
                "eaag_s02_admin",
                "-d",
                DATABASE,
                "-Atc",
                "SELECT count(*),md5(coalesce(string_agg(row_to_json(t)::text,'' "
                f"ORDER BY row_to_json(t)::text),'')) FROM {table} t",
            )
            .strip()
            .split("|")
        )
        result[table] = (int(value[0]), value[1])
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    parser.add_argument("--output", required=True, help="Fresh Slice04.1 migration evidence path")
    args = parser.parse_args()
    output = (ROOT / args.output).resolve() if args.output else None
    if output is not None and (
        output.parent != ROOT / "docs"
        or not output.name.startswith("slice-04-1-")
        or output.exists()
    ):
        parser.error("Choose a fresh docs/slice-04-1-*.json output")
    target, data = container(), load_config()
    engine = TestDatabase(data["migrator"], MARKER).engine()
    verify_target(engine, "eaag_s02_migrator")
    sql = ""
    for role in ("eaag_s041_identity_cap", "eaag_s041_governance_cap"):
        sql += f"DO $$ BEGIN IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='{role}') THEN "
        sql += (
            f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
            "NOCREATEDB NOCREATEROLE; END IF; END $$;"
        )
    if "coordination" not in data:
        password = secrets.token_hex(24)
        sql += (
            f"CREATE ROLE eaag_s041_coordination LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
            f"NOCREATEDB NOCREATEROLE PASSWORD '{password}';"
        )
        data["coordination"] = (
            f"postgresql+psycopg://eaag_s041_coordination:{password}@127.0.0.1:55432/{DATABASE}"
        )
    sql += (
        "GRANT eaag_s041_identity_cap,eaag_s041_governance_cap TO eaag_s02_migrator; "
        f"GRANT CONNECT ON DATABASE {DATABASE} TO eaag_s041_coordination;"
    )
    docker(
        "exec",
        "-i",
        target,
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "eaag_s02_admin",
        "-d",
        DATABASE,
        input_text=sql,
    )
    (STATE / "connections.json").write_text(json.dumps(data, indent=2))
    previous = owned_snapshot(target)
    try:
        with engine.begin() as connection:
            connection.execute(text("GRANT CREATE ON SCHEMA identity TO eaag_s041_identity_cap"))
            connection.execute(
                text("GRANT CREATE ON SCHEMA governance,organization TO eaag_s041_governance_cap")
            )
            before = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
            config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.execute(text("REVOKE CREATE ON SCHEMA identity FROM eaag_s041_identity_cap"))
            connection.execute(
                text(
                    "REVOKE CREATE ON SCHEMA governance,organization FROM eaag_s041_governance_cap"
                )
            )
            connection.execute(
                text("GRANT USAGE ON SCHEMA organization,governance TO eaag_s041_coordination")
            )
            connection.execute(
                text(
                    "GRANT SELECT ON organization.organizations,organization.workspaces "
                    "TO eaag_s041_coordination"
                )
            )
            connection.execute(
                text(
                    "GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) "
                    "TO eaag_s041_coordination"
                )
            )
            connection.execute(
                text(
                    "GRANT SELECT,INSERT,UPDATE ON organization.organization_memberships,"
                    "organization.workspace_memberships,governance.roles,governance.assignments "
                    "TO eaag_s041_coordination"
                )
            )
            connection.execute(
                text(
                    "GRANT SELECT,INSERT,DELETE ON governance.role_permissions "
                    "TO eaag_s041_coordination"
                )
            )
            connection.execute(
                text(
                    "GRANT SELECT,INSERT ON governance.administrative_coverage "
                    "TO eaag_s041_coordination"
                )
            )
            connection.execute(
                text("GRANT SELECT ON governance.permissions TO eaag_s041_coordination")
            )
            connection.execute(text("CREATE SCHEMA IF NOT EXISTS s041_test"))
            connection.execute(text("REVOKE ALL ON SCHEMA s041_test FROM PUBLIC"))
            connection.execute(
                text(
                    "CREATE TABLE IF NOT EXISTS s041_test.audit_intents("
                    "id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"
                    "action varchar(128) NOT NULL,actor varchar(128) NOT NULL)"
                )
            )
            connection.execute(text("GRANT USAGE ON SCHEMA s041_test TO eaag_s041_coordination"))
            connection.execute(
                text("GRANT INSERT ON s041_test.audit_intents TO eaag_s041_coordination")
            )
            connection.execute(
                text("GRANT USAGE ON ALL SEQUENCES IN SCHEMA s041_test TO eaag_s041_coordination")
            )
            after = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
        name = "repeat-migration" if before == after else "migration"
        preserved = owned_snapshot(target) == previous
        counts = {table: value[0] for table, value in previous.items()}
        if not preserved:
            raise RuntimeError("Existing owned data changed; do not proceed with tests")
        destination = output or (ROOT / f"docs/slice-04-1-{name}-results.json")
        if destination.exists():
            raise RuntimeError(
                "Evidence exists; use a fresh --output path (migration may already be applied)"
            )
        destination.write_text(
            json.dumps(
                {
                    "fromRevision": before,
                    "toRevision": after,
                    "existingDataCounts": counts,
                    "existingDataPreserved": preserved,
                    "scope": "Disposable isolated database only",
                },
                indent=2,
            )
        )
    finally:
        engine.dispose()
    print("Isolated coordination candidate provisioned; production remains disabled")


if __name__ == "__main__":
    main()
