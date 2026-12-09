"""User-operated forward-only read-capability provisioning on the verified disposable DB."""

import argparse
import json
import secrets
from pathlib import Path

from alembic import command
from alembic.config import Config
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from provision_slice02 import STATE, container, docker, load_config
from provision_slice041 import owned_snapshot
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if (
        output.parent != ROOT / "docs"
        or not output.name.startswith("slice-05-1-")
        or output.exists()
    ):
        parser.error("Choose fresh Slice05.1 migration evidence")
    target, data = container(), load_config()
    engine = TestDatabase(data["migrator"], MARKER).engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        with engine.connect() as connection:
            before = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
        if before not in {"s041_003", "s051_001"}:
            raise RuntimeError("Unexpected migration baseline; stop")
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT rolname,rolcanlogin,rolinherit,rolsuper,rolbypassrls,"
                    "rolcreatedb,rolcreaterole "
                    "FROM pg_roles WHERE rolname LIKE 'eaag_s051_%'"
                )
            ).all()
            existing = {row[0]: row for row in rows}
            if ("eaag_s051_context" in existing) != ("context" in data):
                raise RuntimeError(
                    "Existing role/config mismatch; stop without rotating credentials"
                )
            for name, row in existing.items():
                if name not in {
                    "eaag_s051_context",
                    "eaag_s051_identity_read",
                    "eaag_s051_organization_read",
                    "eaag_s051_governance_read",
                }:
                    raise RuntimeError("Unexpected context role; stop")
                if row[1] != (name == "eaag_s051_context") or any(row[2:]):
                    raise RuntimeError("Unsafe existing context role; stop")
                if connection.execute(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM pg_auth_members m JOIN pg_roles r "
                        "ON r.oid=m.member WHERE r.rolname=:role)"
                    ),
                    {"role": name},
                ).scalar_one():
                    raise RuntimeError("Unexpected context role membership; stop")
        previous = owned_snapshot(target)
        sql = ""
        for role in (
            "eaag_s051_identity_read",
            "eaag_s051_organization_read",
            "eaag_s051_governance_read",
        ):
            sql += f"DO $$ BEGIN IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='{role}') THEN "
            sql += (
                f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
                "NOCREATEDB NOCREATEROLE; END IF; END $$;"
            )
            sql += f"GRANT {role} TO eaag_s02_migrator;"
        if "context" not in data:
            password = secrets.token_hex(24)
            sql += (
                f"CREATE ROLE eaag_s051_context LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
                f"NOCREATEDB NOCREATEROLE PASSWORD '{password}';"
            )
            data["context"] = (
                f"postgresql+psycopg://eaag_s051_context:{password}@127.0.0.1:55432/{DATABASE}"
            )
        sql += f"GRANT CONNECT ON DATABASE {DATABASE} TO eaag_s051_context;"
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
        with engine.begin() as connection:
            for schema, role in (
                ("identity", "eaag_s051_identity_read"),
                ("organization", "eaag_s051_organization_read"),
                ("governance", "eaag_s051_governance_read"),
            ):
                connection.execute(text(f"GRANT CREATE ON SCHEMA {schema} TO {role}"))
            config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            for schema, role in (
                ("identity", "eaag_s051_identity_read"),
                ("organization", "eaag_s051_organization_read"),
                ("governance", "eaag_s051_governance_read"),
            ):
                connection.execute(text(f"REVOKE CREATE ON SCHEMA {schema} FROM {role}"))
            after = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
        preserved = owned_snapshot(target) == previous
        if not preserved:
            raise RuntimeError("Owned data changed; stop for investigation")
        output.write_text(
            json.dumps(
                {
                    "fromRevision": before,
                    "toRevision": after,
                    "existingDataPreserved": preserved,
                    "existingDataCounts": {table: value[0] for table, value in previous.items()},
                    "scope": "Disposable read-capability candidate; no production enablement",
                },
                indent=2,
            )
            + "\n"
        )
    finally:
        engine.dispose()
    print("Isolated context read candidate provisioned; production disabled")


if __name__ == "__main__":
    main()
