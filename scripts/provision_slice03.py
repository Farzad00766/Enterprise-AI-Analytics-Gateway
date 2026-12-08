"""Incremental identity candidate on the verified disposable Slice 02 database only."""

import json
import os
import secrets
from pathlib import Path

from alembic import command
from alembic.config import Config
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from provision_slice02 import STATE, container, docker, load_config
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    if not parser.parse_args().confirm_disposable:
        parser.error("Explicit disposable test opt-in required")
    target = container()
    data = load_config()
    if "identity" not in data:
        password = secrets.token_hex(24)
        # Only generated hex is interpolated; never user identifiers/credential input.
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
                "CREATE ROLE eaag_s03_identity LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
                f"NOCREATEDB NOCREATEROLE PASSWORD '{password}'; "
                f"GRANT CONNECT ON DATABASE {DATABASE} TO eaag_s03_identity;"
            ),
        )
        data["identity"] = (
            f"postgresql+psycopg://eaag_s03_identity:{password}@127.0.0.1:55432/{DATABASE}"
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
            # Test support is deliberately outside approved identity migration data.
            connection.exec_driver_sql("""
CREATE SCHEMA IF NOT EXISTS s03_test;
GRANT USAGE ON SCHEMA identity TO eaag_s03_identity;
GRANT SELECT, INSERT, UPDATE ON identity.principals,identity.credentials,identity.external_bindings,
 identity.sessions,identity.capabilities,identity.throttles TO eaag_s03_identity;
GRANT SELECT, UPDATE ON identity.installation TO eaag_s03_identity;
GRANT USAGE ON SCHEMA organization TO eaag_s03_identity;
GRANT EXECUTE ON FUNCTION organization.valid_identifier(text) TO eaag_s03_identity;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA identity TO eaag_s03_identity;
REVOKE ALL ON SCHEMA s03_test FROM PUBLIC;
CREATE TABLE IF NOT EXISTS s03_test.authentication_evidence (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 action varchar(128) NOT NULL, outcome varchar(16) NOT NULL CHECK(outcome IN ('allowed','denied')),
 principal_id varchar(128)
);
CREATE TABLE IF NOT EXISTS s03_test.initial_grant_evidence (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 principal_id varchar(128) NOT NULL UNIQUE
);
REVOKE ALL ON ALL TABLES IN SCHEMA s03_test FROM PUBLIC;
GRANT USAGE ON SCHEMA s03_test TO eaag_s03_identity;
GRANT INSERT ON ALL TABLES IN SCHEMA s03_test TO eaag_s03_identity;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA s03_test TO eaag_s03_identity;
""")
            after = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
        name = (
            "slice-03-migration-results.json"
            if before != after
            else "slice-03-migration-repeat-results.json"
        )
        (ROOT / "docs" / name).write_text(
            json.dumps(
                {
                    "scope": "Disposable test DB; no production audit/grant guarantee",
                    "fromRevision": before,
                    "toRevision": after,
                    "upgradeExecuted": True,
                },
                indent=2,
            )
            + "\n"
        )
    finally:
        engine.dispose()
    print("Slice 03 candidate migration and synthetic support ready; no production enablement")


if __name__ == "__main__":
    main()
