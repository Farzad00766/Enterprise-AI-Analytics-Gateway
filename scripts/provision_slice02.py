"""Explicit disposable-container setup/migration/cleanup. No enterprise targets accepted."""

import argparse
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from eaag_domain.errors import AuthorizationDenied
from eaag_persistence.configuration import DATABASE, MARKER, TestDatabase, verify_target
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".slice02-test"
COMPOSE = ROOT / "infrastructure/database/testing/compose.yaml"


def docker(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(
        ["docker", *args],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if result.returncode:
        # Never echo docker/config/SQL exception bodies containing synthetic passwords.
        raise RuntimeError("Docker test operation failed; check Docker Desktop and port 55432")
    return result.stdout


def container() -> str:
    identifier = docker("compose", "-f", str(COMPOSE), "ps", "-q", "postgres").strip()
    if not identifier:
        raise RuntimeError("Disposable test container is not running")
    info = json.loads(docker("inspect", identifier))[0]
    labels = info["Config"].get("Labels", {})
    if (
        labels.get("eaag.test-only") != MARKER
        or labels.get("com.docker.compose.project") != "eaag-slice02"
    ):
        raise AuthorizationDenied("Container identity mismatch")
    return identifier


def load_config() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((STATE / "connections.json").read_text())
    if data.get("marker") != MARKER:
        raise AuthorizationDenied("Local test configuration marker is invalid")
    return data


def migrate(data: dict[str, Any]) -> None:
    engine = TestDatabase(data["migrator"], MARKER).engine()
    try:
        verify_target(engine, "eaag_s02_migrator")
        config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            revision = connection.execute(
                text("SELECT version_num FROM s02_migrations.alembic_version")
            ).scalar_one()
        (ROOT / "docs/slice-02-migration-results.json").write_text(
            json.dumps(
                {
                    "scope": "Disposable synthetic PostgreSQL only",
                    "revision": revision,
                    "upgradeExecuted": True,
                    "downgrade": "disabled; no destructive migration",
                },
                indent=2,
            )
            + "\n"
        )
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("up", "migrate", "down"))
    parser.add_argument("--confirm-disposable", action="store_true", required=True)
    args = parser.parse_args()
    if not args.confirm_disposable:
        parser.error("Explicit disposable environment confirmation required")
    if args.action == "down":
        container()  # Never remove an unknown container/project.
        docker("compose", "-f", str(COMPOSE), "down")
        print("Verified disposable container removed; local test configuration retained")
        return
    if args.action == "migrate":
        container()
        migrate(load_config())
        print("Candidate migration is at head")
        return
    if (STATE / "connections.json").exists():
        raise RuntimeError(
            "Test configuration already exists; use migrate for an active instance. "
            "After down, explicitly remove .slice02-test to initialize a new instance"
        )
    STATE.mkdir(exist_ok=True)
    os.chmod(STATE, 0o700)
    password = secrets.token_hex(24)
    (STATE / "admin-password").write_text(password)
    os.chmod(STATE / "admin-password", 0o600)
    print("Starting isolated PostgreSQL candidate (image download may take time)...", flush=True)
    docker("compose", "-f", str(COMPOSE), "up", "-d", "--wait")
    identifier = container()
    # Read-only empty-database preflight before provisioning anything.
    count = docker(
        "exec",
        identifier,
        "psql",
        "-U",
        "eaag_s02_admin",
        "-d",
        DATABASE,
        "-Atc",
        "SELECT count(*) FROM pg_namespace WHERE nspname NOT LIKE 'pg_%' "
        "AND nspname NOT IN ('public','information_schema')",
    ).strip()
    if count != "0":
        raise AuthorizationDenied("Expected a fresh empty disposable test database")
    passwords = {role: secrets.token_hex(24) for role in ("runtime", "platform", "migrator")}
    sql = "CREATE ROLE eaag_s02_owner NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;\n"
    for role, value in passwords.items():
        inherit = "INHERIT" if role == "migrator" else "NOINHERIT"
        sql += (
            f"CREATE ROLE eaag_s02_{role} LOGIN {inherit} NOSUPERUSER NOBYPASSRLS "
            f"NOCREATEDB NOCREATEROLE PASSWORD '{value}';\n"
        )
    sql += f"""
GRANT eaag_s02_owner TO eaag_s02_migrator;
REVOKE ALL ON DATABASE {DATABASE} FROM PUBLIC;
GRANT CONNECT ON DATABASE {DATABASE} TO eaag_s02_runtime, eaag_s02_platform, eaag_s02_migrator;
GRANT CREATE ON DATABASE {DATABASE} TO eaag_s02_owner, eaag_s02_migrator;
GRANT TEMPORARY ON DATABASE {DATABASE} TO eaag_s02_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA s02_migrations AUTHORIZATION eaag_s02_migrator;
COMMENT ON DATABASE {DATABASE} IS '{MARKER}';
"""
    print("Provisioning restricted synthetic roles...", flush=True)
    docker(
        "exec",
        "-i",
        identifier,
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "eaag_s02_admin",
        "-d",
        DATABASE,
        input_text=sql,
    )
    data = {"marker": MARKER} | {
        role: f"postgresql+psycopg://eaag_s02_{role}:{value}@127.0.0.1:55432/{DATABASE}"
        for role, value in passwords.items()
    }
    (STATE / "connections.json").write_text(json.dumps(data, indent=2))
    os.chmod(STATE / "connections.json", 0o600)
    migrate(data)
    environment = {
        "scope": "Disposable test-only container, synthetic credentials not exported",
        "imageCandidate": "postgres:17.7-bookworm",
        "imageIdentity": json.loads(docker("inspect", identifier))[0]["Image"],
        "postgresVersion": docker("exec", identifier, "postgres", "--version").strip(),
        "dockerServer": docker("version", "--format", "{{.Server.Version}}").strip(),
        "composeVersion": docker("compose", "version", "--short").strip(),
    }
    (ROOT / "docs/slice-02-postgresql-environment.json").write_text(
        json.dumps(environment, indent=2) + "\n"
    )
    print("Disposable PostgreSQL migrated; synthetic credentials stay in ignored .slice02-test")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(
            "Test setup failed; no credentials printed. Check Docker, fresh state and test config.",
            file=sys.stderr,
        )
        sys.exit(1)
