"""Dedicated FP-004 protected harness. Never imports/runs historical workflows.

Secrets live only in a newly created ACL-restricted external directory. Docker
metadata is projected, not dumped. Runtime connections never use provisioning
credentials. No reset, destructive cleanup, volume removal or implicit reuse.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import time
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".tools/fp004-target.json"
DATABASE = "eaag_fp004_controlled"
MARKER = "eaag-fp004-controlled-synthetic-only-v1"
CONTAINER = "eaag-fp004-postgres"
VOLUME = "eaag-fp004-postgres-data"
IMAGE = "sha256:52d5e34fcf5c882a859c1269963b35bdc7dcc2814ef0a0de6b8b408b2eb09db1"
REPO_DIGEST = "postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd"
PORT = 55484
ADMIN = "fp004_provisioner"
ROLE = "eaag_s03_identity"
REVISION = "fp004_002"


def docker(*args):
    result = subprocess.run(["docker", *args], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError("Dedicated FP-004 Docker operation failed")
    return result.stdout.strip()


def save_state(state):
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def verify_metadata(state):
    if (
        state["containerName"] != CONTAINER or state["volumeName"] != VOLUME
        or not re.fullmatch(r"[a-f0-9]{32}", state["owner"])
        or not re.fullmatch(r"[a-f0-9]{64}", state["containerId"])
    ):
        raise RuntimeError("Unexpected FP-004 resource identity")
    value = json.loads(docker("inspect", "--format",
        '{"id":{{json .Id}},"name":{{json .Name}},"image":{{json .Image}},'
        '"labels":{{json .Config.Labels}},"ports":{{json .HostConfig.PortBindings}},'
        '"mounts":{{json .Mounts}}}', state["containerId"]))
    mounts = [m for m in value["mounts"] if m["Destination"] == "/var/lib/postgresql/data"]
    if (
        value["id"] != state["containerId"] or value["name"] != "/" + CONTAINER
        or value["image"] != IMAGE
        or value["labels"].get("eaag.fp004.owner") != state["owner"]
        or value["ports"] != {"5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(PORT)}]}
        or len(mounts) != 1 or mounts[0]["Type"] != "volume" or mounts[0]["Name"] != VOLUME
    ):
        raise RuntimeError("Dedicated FP-004 container verification failed")
    labels = json.loads(docker("volume", "inspect", "--format", "{{json .Labels}}", VOLUME))
    if labels.get("eaag.fp004.owner") != state["owner"]:
        raise RuntimeError("Dedicated FP-004 volume verification failed")


def verify_baseline():
    for args, expected in (
        (["branch", "--show-current"], "main"),
        (["rev-parse", "HEAD"], "099b56a421fb09cc192366299a02b187d0eac159"),
        (["rev-parse", "HEAD^{tree}"], "4219a140278078bc6d36c95256f84f5056296598"),
    ):
        value = subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
        if value != expected:
            raise RuntimeError("FP-004 Git baseline mismatch")
    manifest = json.loads((ROOT / "docs/fp004-publication-candidate.json").read_text("utf-8"))
    for row in (
        manifest["protectedPreservationBindings"] + manifest["explicitWorkingTreeExclusions"]
    ):
        expected = row.get("workingSha256") or row.get("sha256")
        if expected and hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest() != expected:
            raise RuntimeError("FP-004 protected source binding mismatch")


def load_state():
    state = json.loads(STATE.read_text("utf-8"))
    verify_metadata(state)
    return state


def private_directory(state):
    path = Path(state["privateDirectory"]).resolve()
    expected = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / ("fp004-" + state["owner"])
    if path != expected.resolve() or path.is_relative_to(ROOT):
        raise RuntimeError("Invalid dedicated external credential path")
    return path


def engine_for(state, runtime=False):
    verify_metadata(state)
    directory = private_directory(state)
    password = (
        json.loads((directory / "runtime.json").read_text("utf-8"))["password"]
        if runtime else (directory / "admin-password").read_text("utf-8")
    )
    engine = create_engine(
        URL.create("postgresql+psycopg", username=ROLE if runtime else ADMIN,
                   password=password, host="127.0.0.1", port=PORT, database=DATABASE),
        hide_parameters=True, echo=False, pool_size=1, max_overflow=0,
        connect_args={"connect_timeout": 5, "options": "-c client_encoding=UTF8"},
    )
    @event.listens_for(engine, "do_execute")
    def literal_migration_sql(cursor, statement, parameters, execution):
        # Raw reviewed migration SQL contains literal PL/pgSQL percent operators.
        # Compiled text() already escapes these for DBAPI and MUST retain its
        # normal parameter protocol. No SQL bytes are rewritten.
        if execution.compiled is None and not parameters:
            cursor.execute(statement)
            return True
    return engine


def check_admin(connection, state, *, fresh=False):
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "current_setting('server_version_num')::integer,"
        "(SELECT system_identifier::text FROM pg_control_system()),"
        "(SELECT shobj_description(oid,'pg_database') FROM pg_database "
        "WHERE datname=current_database())"
    )).one()
    if tuple(row[:4]) != (DATABASE, ADMIN, ADMIN, 170007):
        raise RuntimeError("Dedicated FP-004 database identity mismatch")
    if state.get("clusterId") is not None and row[4] != state["clusterId"]:
        raise RuntimeError("FP-004 persistent cluster changed")
    if not fresh and row[5] != MARKER:
        raise RuntimeError("FP-004 deployment marker mismatch")
    return row[4]


def create():
    if STATE.exists():
        raise RuntimeError("FP-004 state exists; explicit verified resume required")
    if CONTAINER in docker("ps", "-a", "--format", "{{.Names}}").splitlines():
        raise RuntimeError("FP-004 container name already exists")
    if VOLUME in docker("volume", "ls", "--format", "{{.Name}}").splitlines():
        raise RuntimeError("FP-004 volume name already exists")
    image = docker("image", "inspect", "--format", "{{.Id}}", "postgres:17.7-bookworm")
    if image != IMAGE:
        raise RuntimeError("Reviewed local PostgreSQL image mismatch; no pull attempted")
    if REPO_DIGEST not in json.loads(docker(
        "image", "inspect", "--format", "{{json .RepoDigests}}", IMAGE,
    )):
        raise RuntimeError("Reviewed PostgreSQL provenance digest mismatch")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", PORT))
    owner = secrets.token_hex(16)
    directory = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / ("fp004-" + owner)
    directory.mkdir()
    account = subprocess.check_output(["whoami"], text=True).strip()
    if subprocess.run(
        ["icacls", str(directory), "/inheritance:r", "/grant:r", account + ":(OI)(CI)F"],
        capture_output=True,
    ).returncode:
        raise RuntimeError("Cannot establish dedicated credential directory ACL")
    (directory / "admin-password").write_text(secrets.token_urlsafe(36), encoding="utf-8")
    (directory / "runtime.json").write_text(json.dumps({
        "marker": MARKER, "database": DATABASE, "role": ROLE, "port": PORT,
        "password": secrets.token_urlsafe(36),
    }), encoding="utf-8")
    docker("volume", "create", "--label", "eaag.fp004.owner=" + owner, VOLUME)
    container_id = docker(
        "run", "--detach", "--name", CONTAINER, "--label", "eaag.fp004.owner=" + owner,
        "--publish", f"127.0.0.1:{PORT}:5432",
        "--mount", f"type=volume,source={VOLUME},target=/var/lib/postgresql/data",
        "--mount", f"type=bind,source={directory},target=/run/secrets,readonly",
        "--env", "POSTGRES_USER=" + ADMIN, "--env", "POSTGRES_DB=" + DATABASE,
        "--env", "POSTGRES_PASSWORD_FILE=/run/secrets/admin-password", IMAGE,
    )
    state = dict(
        owner=owner, containerName=CONTAINER, containerId=container_id,
        volumeName=VOLUME, image=IMAGE, port=PORT, database=DATABASE,
        privateDirectory=str(directory), clusterId=None, migration=None,
    )
    save_state(state)
    verify_metadata(state)
    for _ in range(60):
        ready = subprocess.run(
            ["docker", "exec", container_id, "pg_isready", "-U", ADMIN, "-d", DATABASE],
            capture_output=True,
        )
        if ready.returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError("Dedicated PostgreSQL startup deadline exceeded")
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            cluster = check_admin(connection, state, fresh=True)
            if connection.execute(text(
                "SELECT EXISTS(SELECT 1 FROM pg_namespace "
                "WHERE nspname IN ('identity','organization','audit','governance'))"
            )).scalar_one():
                raise RuntimeError("New target is not empty")
            connection.exec_driver_sql(f"COMMENT ON DATABASE {DATABASE} IS '{MARKER}'")
        state["clusterId"] = cluster
        save_state(state)
    finally:
        engine.dispose()
    return {"created": True, **public_state(state)}


def public_state(state):
    return {key: state[key] for key in (
        "owner", "containerId", "containerName", "volumeName", "image",
        "port", "database", "clusterId", "migration",
    )}


def migrate():
    from alembic import context
    from alembic.config import Config
    from alembic.runtime.environment import EnvironmentContext
    from alembic.script import ScriptDirectory

    state = load_state()
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            check_admin(connection, state)
            if connection.execute(text(
                "SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL"
            )).scalar_one():
                raise RuntimeError("Migration stage refuses nonempty ledger; no reset/replay")
            # Fixed reviewed roles, no role passwords except the isolated runtime.
            roles = {
                "eaag_s02_owner", "eaag_s02_migrator", "eaag_s02_runtime", "eaag_s02_platform",
                "eaag_s03_identity", "eaag_s04_access", "eaag_s041_coordination",
                "eaag_s041_identity_cap", "eaag_s041_governance_cap", "eaag_s051_context",
                "eaag_s051_identity_read", "eaag_s051_organization_read",
                "eaag_s051_governance_read",
                "eaag_s06_audit_writer", "eaag_s06_audit_reader", "eaag_s06_audit_delivery",
                "eaag_s06_audit", "eaag_s06_read", "eaag_s06_dispatch",
            }
            password = json.loads(
                (private_directory(state) / "runtime.json").read_text("utf-8")
            )["password"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{48}", password):
                raise RuntimeError("Unexpected generated credential format")
            for role in sorted(roles):
                connection.exec_driver_sql(
                    f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
                    "NOCREATEDB NOCREATEROLE NOREPLICATION"
                )
            connection.exec_driver_sql(
                f"ALTER ROLE {ROLE} LOGIN PASSWORD '{password}'"
            )
            connection.exec_driver_sql(f"REVOKE ALL ON DATABASE {DATABASE} FROM PUBLIC")
            connection.exec_driver_sql(f"GRANT CONNECT ON DATABASE {DATABASE} TO {ROLE}")
            connection.exec_driver_sql(
                f"GRANT CREATE ON DATABASE {DATABASE} TO eaag_s02_owner,eaag_s02_migrator"
            )
            connection.exec_driver_sql("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            connection.exec_driver_sql("CREATE SCHEMA s02_migrations")
            connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA s02_migrations TO {ROLE}")
            config = Config()
            config.set_main_option(
                "script_location", str(ROOT / "infrastructure/database/migrations"),
            )
            config.attributes.update(
                audit_candidate_validation="slice062-v1",
                audit_lease_validation="slice063-v1",
                audit_integrity_validation="slice064-v1",
                audit_attribution_validation="slice072-v1",
                fp004_platform_audit="fp004-controlled-v1",
            )
            script = ScriptDirectory.from_config(config)

            def upgrade(target):
                def steps(current, _):
                    return script._upgrade_revs(target, current)

                with EnvironmentContext(config, script, fn=steps):
                    context.configure(
                        connection=connection, version_table_schema="s02_migrations",
                        transactional_ddl=True,
                    )
                    context.run_migrations()
                connection.exec_driver_sql("RESET ROLE")

            upgrade("s03_001")
            # Identity privileges from accepted support, excluding synthetic evidence.
            connection.exec_driver_sql(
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
            connection.exec_driver_sql(
                "GRANT CREATE ON SCHEMA identity TO eaag_s041_identity_cap;"
                "GRANT CREATE ON SCHEMA governance,organization TO eaag_s041_governance_cap"
            )
            upgrade("s041_003")
            connection.exec_driver_sql(
                "REVOKE CREATE ON SCHEMA identity FROM eaag_s041_identity_cap;"
                "REVOKE CREATE ON SCHEMA governance,organization FROM eaag_s041_governance_cap;"
                "GRANT CREATE ON SCHEMA identity TO eaag_s051_identity_read;"
                "GRANT CREATE ON SCHEMA organization TO eaag_s051_organization_read;"
                "GRANT CREATE ON SCHEMA governance TO eaag_s051_governance_read"
            )
            upgrade("s051_001")
            connection.exec_driver_sql(
                "REVOKE CREATE ON SCHEMA identity FROM eaag_s051_identity_read;"
                "REVOKE CREATE ON SCHEMA organization FROM eaag_s051_organization_read;"
                "REVOKE CREATE ON SCHEMA governance FROM eaag_s051_governance_read"
            )
            upgrade(REVISION)
            connection.exec_driver_sql(
                f"GRANT SELECT ON s02_migrations.alembic_version TO {ROLE}"
            )
            check_admin(connection, state)
        state["migration"] = REVISION
        save_state(state)
    finally:
        engine.dispose()
    return {"migrated": True, **public_state(state)}


def verify():
    from eaag_persistence.fp004_configuration import acquire_store

    state = load_state()
    store = acquire_store(PORT, private_directory(state) / "runtime.json")
    try:
        store.verify()
    finally:
        store.close()
    return {"verifiedRuntime": True, **public_state(state)}


def preflight():
    if STATE.exists():
        return verify()
    if CONTAINER in docker("ps", "-a", "--format", "{{.Names}}").splitlines():
        raise RuntimeError("FP-004 container name collision")
    if VOLUME in docker("volume", "ls", "--format", "{{.Name}}").splitlines():
        raise RuntimeError("FP-004 volume name collision")
    if docker("image", "inspect", "--format", "{{.Id}}", "postgres:17.7-bookworm") != IMAGE:
        raise RuntimeError("Reviewed local image not available")
    with socket.socket() as test:
        test.bind(("127.0.0.1", PORT))
    return {"preflight": True, "port": PORT, "image": IMAGE, "namesUnused": True}


def extend():
    """Apply only the reviewed new outbox guard to this verified fp004_001 target."""
    from alembic import context
    from alembic.config import Config
    from alembic.runtime.environment import EnvironmentContext
    from alembic.script import ScriptDirectory

    state = load_state()
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            check_admin(connection, state)
            if connection.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalar_one() != "fp004_001":
                raise RuntimeError("Explicit fp004_001 predecessor required; no replay/reset")
            config = Config()
            config.set_main_option(
                "script_location", str(ROOT / "infrastructure/database/migrations"),
            )
            config.attributes["fp004_platform_audit"] = "fp004-controlled-v1"
            script = ScriptDirectory.from_config(config)
            with EnvironmentContext(
                config, script, fn=lambda current, _: script._upgrade_revs(REVISION, current),
            ):
                context.configure(
                    connection=connection, version_table_schema="s02_migrations",
                    transactional_ddl=True,
                )
                context.run_migrations()
        state["migration"] = REVISION
        save_state(state)
    finally:
        engine.dispose()
    return {"extended": True, **public_state(state)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=[
        "preflight", "create", "migrate", "extend", "verify", "restart", "stop",
    ])
    args = parser.parse_args()
    started = time.time()
    result = {"stage": args.stage}
    try:
        verify_baseline()
        if args.stage in {"preflight", "create", "migrate", "extend", "verify"}:
            result.update(globals()[args.stage]())
        else:
            state = load_state()
            docker(args.stage, state["containerId"])
            verify_metadata(state)
            result.update(public_state(state))
        result.update(exitCode=0, elapsedSeconds=round(time.time() - started, 3))
    except Exception as error:
        # SQL/driver exception strings may include passwords; emit type only.
        result.update(exitCode=1, errorType=type(error).__name__)
        if type(error) is RuntimeError:
            result["reason"] = str(error)
        original = getattr(error, "orig", None)
        diagnostic = getattr(original, "diag", None)
        if diagnostic is not None:
            result["sqlstate"] = diagnostic.sqlstate
            # Only driver primary diagnosis; quoted values/identifiers are redacted.
            result["diagnosis"] = re.sub(
                r"""'[^']*'|"[^"]*" """.strip(), "[redacted]",
                diagnostic.message_primary or str(original),
            )[:300]
        trace = error.__traceback__
        frames = []
        while trace is not None:
            file = Path(trace.tb_frame.f_code.co_filename)
            if file.is_relative_to(ROOT) and not any(
                part.startswith(".venv") for part in file.parts
            ):
                frames.append({
                    "file": file.relative_to(ROOT).as_posix(), "line": trace.tb_lineno,
                    "function": trace.tb_frame.f_code.co_name,
                })
            trace = trace.tb_next
        result["frames"] = frames[-6:]
    path = ROOT / ".tools/fp004-validation" / (
        "protected-" + args.stage + "-" + str(time.time_ns()) + ".json"
    )
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    raise SystemExit(result["exitCode"])


if __name__ == "__main__":
    main()
