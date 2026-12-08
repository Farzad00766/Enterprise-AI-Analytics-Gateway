"""Explicit isolated incremental test provisioning; never enterprise databases."""

import argparse
import json
import os
import secrets
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from provision_slice02 import STATE, container, docker, load_config
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    if not parser.parse_args().confirm_disposable:
        parser.error("Explicit opt-in required")
    target = container()
    data = load_config()
    if "access" not in data:
        password = secrets.token_hex(24)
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
            input_text=(
                "CREATE ROLE eaag_s04_access LOGIN NOINHERIT NOSUPERUSER "
                "NOBYPASSRLS NOCREATEROLE NOCREATEDB "
                f"PASSWORD '{password}'; GRANT CONNECT ON DATABASE {DATABASE} TO eaag_s04_access;"
            ),
        )
        data["access"] = (
            f"postgresql+psycopg://eaag_s04_access:{password}@127.0.0.1:55432/{DATABASE}"
        )
        (STATE / "connections.json").write_text(json.dumps(data, indent=2))
        os.chmod(STATE / "connections.json", 0o600)
    engine = TestDatabase(data["migrator"], MARKER).engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
        with engine.begin() as connection:
            before = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.exec_driver_sql("""
GRANT USAGE ON SCHEMA organization,governance TO eaag_s04_access;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s04_access;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA governance TO eaag_s04_access;
GRANT SELECT,INSERT,UPDATE ON organization.organization_memberships,
 organization.workspace_memberships,
 governance.roles,governance.assignments TO eaag_s04_access;
GRANT SELECT,INSERT,DELETE ON governance.role_permissions TO eaag_s04_access;
GRANT SELECT,INSERT ON governance.administrative_coverage TO eaag_s04_access;
GRANT SELECT ON governance.permissions TO eaag_s04_access;
CREATE SCHEMA IF NOT EXISTS s04_test;
REVOKE ALL ON SCHEMA s04_test FROM PUBLIC;
CREATE TABLE IF NOT EXISTS s04_test.audit_intents(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 organization_id varchar(128) NOT NULL,action varchar(128) NOT NULL,actor varchar(128) NOT NULL);
GRANT USAGE ON SCHEMA s04_test TO eaag_s04_access;
GRANT INSERT ON s04_test.audit_intents TO eaag_s04_access;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA s04_test TO eaag_s04_access;
""")
        head = ScriptDirectory.from_config(config).get_current_head()
        name = (
            "slice-04-migration-results.json"
            if before != head
            else "slice-04-migration-repeat-results.json"
        )
        (ROOT / "docs" / name).write_text(
            json.dumps(
                {
                    "fromRevision": before,
                    "toRevision": head,
                    "scope": "Disposable synthetic database only",
                    "passed": True,
                },
                indent=2,
            )
            + "\n"
        )
    finally:
        engine.dispose()
    print("Slice 04 isolated candidate ready")


if __name__ == "__main__":
    main()
