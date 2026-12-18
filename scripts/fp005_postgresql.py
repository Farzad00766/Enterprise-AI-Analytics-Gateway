"""Owner-operated FP-005 PostgreSQL harness. No automatic invocation on import.

All mutating commands require an exact stage confirmation token. Only the
dedicated FP005 numeric-loopback target is accepted. Historical/FP004 targets
are never inspected by database, credentials or volumes and are never reused.
Secrets remain in an ACL-restricted external directory; output never includes
passwords, DSNs or driver exception text.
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
STATE = ROOT / ".tools/fp005-target.json"
EVIDENCE = ROOT / ".tools/fp005-evidence"
CONTAINER = "eaag-fp005-postgres"
VOLUME = "eaag-fp005-postgres-data"
DATABASE = "eaag_fp005_controlled"
MARKER = "eaag-fp005-controlled-synthetic-only-v1"
PORT = 55485
SERVER_VERSION = 170007
ADMIN = "fp005_provisioner"
ROLE = "eaag_s03_identity"
REVISION = "fp005_001"
IMAGE_NAME = "postgres:17.7-bookworm"
IMAGE = "sha256:52d5e34fcf5c882a859c1269963b35bdc7dcc2814ef0a0de6b8b408b2eb09db1"
REPO_DIGEST = "postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd"
EXPECTED_HEAD = "c6b2561f1adb30ed80b343beecd31d7f393eeef4"
EXPECTED_TREE = "fd90f79eb30da2d617e1cd8d250c1c5d3a26bb76"
PROTECTED_CONTAINERS = (
    "eaag-slice02-postgres-1", "eaag-s0726-policy-postgres-1", "eaag-fp004-postgres",
)
PROTECTED_VOLUMES = (
    "eaag-slice02-postgres-data", "eaag-s0726-policy-postgres-data",
    "eaag-fp004-postgres-data",
)
CONFIRMATIONS = {
    "preflight": "FP005-OWNER-PREFLIGHT",
    "provision": "FP005-OWNER-PROVISION",
    "verify-target": "FP005-OWNER-VERIFY-TARGET",
    "migrate": "FP005-OWNER-MIGRATE",
    "verify-runtime": "FP005-OWNER-VERIFY-RUNTIME",
    "validate-postgres": "FP005-OWNER-VALIDATE-POSTGRES",
    "validate-http": "FP005-OWNER-VALIDATE-HTTP",
    "validate-capacity": "FP005-OWNER-VALIDATE-CAPACITY",
    "restart-application": "FP005-OWNER-RESTART-APPLICATION",
    "restart-postgres": "FP005-OWNER-RESTART-POSTGRES",
    "verify-durability": "FP005-OWNER-VERIFY-DURABILITY",
    "shutdown": "FP005-OWNER-SHUTDOWN",
}


def docker(*args, check=True):
    result = subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=60,
    )
    if check and result.returncode:
        # Never include stderr/stdout: Docker failures may contain environment.
        raise RuntimeError("Dedicated FP005 Docker operation failed")
    return result


def run_docker(*args):
    result = docker(*args)
    return result.stdout.strip()


def save_state(state):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def public_state(state):
    return {key: state.get(key) for key in (
        "owner", "containerId", "containerName", "volumeName", "image",
        "port", "database", "clusterId", "migration",
    )}


def verify_repository():
    def git(*args):
        value = subprocess.check_output(
            ["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL,
        ).strip()
        return value

    if git("branch", "--show-current") != "main":
        raise RuntimeError("FP005 requires main branch")
    if git("rev-parse", "HEAD") != EXPECTED_HEAD:
        raise RuntimeError("FP005 Git baseline HEAD mismatch")
    if git("rev-parse", "HEAD^{tree}") != EXPECTED_TREE:
        raise RuntimeError("FP005 Git baseline tree mismatch")
    if git("remote", "get-url", "origin") != (
        "git@github.com:Farzad00766/Enterprise-AI-Analytics-Gateway.git"
    ):
        raise RuntimeError("FP005 repository origin mismatch")
    if git("diff", "--cached", "--name-only"):
        raise RuntimeError("FP005 requires an empty staged index")
    manifest_path = ROOT / "docs/fp005-publication-candidate.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text("utf-8"))
        for row in manifest.get(
            "explicitWorkingTreeExclusions", manifest.get("exclusions", []),
        ):
            expected = row.get("sha256")
            if expected and hashlib.sha256(
                (ROOT / row["path"]).read_bytes(),
            ).hexdigest() != expected:
                raise RuntimeError("FP005 approved exclusion binding mismatch")


def verify_metadata(state, *, require_cluster=False, require_running=True):
    if (
        state.get("containerName") != CONTAINER or state.get("volumeName") != VOLUME
        or not re.fullmatch(r"[a-f0-9]{32}", state.get("owner", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", state.get("containerId", ""))
        or state.get("database") != DATABASE or state.get("port") != PORT
        or state.get("image") != IMAGE
    ):
        raise RuntimeError("Unexpected FP005 state identity")
    if require_cluster and (
        state.get("clusterId") is None
        or not re.fullmatch(r"[0-9]{1,30}", str(state["clusterId"]))
    ):
        raise RuntimeError("FP005 persistent cluster identity missing")
    if state["containerName"] in PROTECTED_CONTAINERS or state["volumeName"] in PROTECTED_VOLUMES:
        raise RuntimeError("Protected resource selected")
    value = json.loads(run_docker(
        "inspect", "--format",
        '{"id":{{json .Id}},"name":{{json .Name}},"image":{{json .Image}},'
        '"labels":{{json .Config.Labels}},"ports":{{json .HostConfig.PortBindings}},'
        '"mounts":{{json .Mounts}},"state":{{json .State.Running}}}',
        state["containerId"],
    ))
    mounts = [
        m for m in value["mounts"]
        if m["Destination"] == "/var/lib/postgresql/data"
    ]
    if (
        value["id"] != state["containerId"] or value["name"] != "/" + CONTAINER
        or value["image"] != IMAGE
        or (require_running and not value["state"])
        or (not require_running and value["state"])
        or value["labels"].get("eaag.fp005.owner") != state["owner"]
        or value["ports"] != {
            "5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(PORT)}],
        }
        or len(mounts) != 1 or mounts[0]["Type"] != "volume"
        or mounts[0]["Name"] != VOLUME
    ):
        raise RuntimeError("Dedicated FP005 container verification failed")
    labels = json.loads(run_docker(
        "volume", "inspect", "--format", "{{json .Labels}}", VOLUME,
    ))
    if labels.get("eaag.fp005.owner") != state["owner"]:
        raise RuntimeError("Dedicated FP005 volume verification failed")
    return value


def private_directory(state):
    path = Path(state["privateDirectory"]).resolve()
    expected = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / ("fp005-" + state["owner"])
    if path != expected.resolve() or path.is_relative_to(ROOT):
        raise RuntimeError("Invalid dedicated external credential path")
    return path


def load_state(*, require_cluster=True, require_migration=False):
    if not STATE.exists():
        raise RuntimeError("FP005 target state missing; run provision as Owner")
    state = json.loads(STATE.read_text("utf-8"))
    verify_metadata(state, require_cluster=require_cluster)
    if require_migration and state.get("migration") != REVISION:
        raise RuntimeError("FP005 migration prerequisite not satisfied")
    return state


def engine_for(state, runtime=False):
    verify_metadata(state, require_cluster=True)
    directory = private_directory(state)
    password = (
        json.loads((directory / "runtime.json").read_text("utf-8"))["password"]
        if runtime else (directory / "admin-password").read_text("utf-8")
    )
    engine = create_engine(
        URL.create(
            "postgresql+psycopg", username=ROLE if runtime else ADMIN,
            password=password, host="127.0.0.1", port=PORT, database=DATABASE,
        ),
        hide_parameters=True, echo=False, pool_size=1, max_overflow=0,
        connect_args={"connect_timeout": 5, "options": "-c client_encoding=UTF8"},
    )

    @event.listens_for(engine, "do_execute")
    def literal_migration_sql(cursor, statement, parameters, execution):
        # Raw reviewed migration SQL contains literal PL/pgSQL percent operators.
        # Compiled text() already escapes these and must keep DBAPI parameters.
        if execution.compiled is None and not parameters:
            cursor.execute(statement)
            return True
        return None

    return engine


def verify_admin(connection, state, *, fresh=False):
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "current_setting('server_version_num')::integer,"
        "(SELECT system_identifier::text FROM pg_control_system()),"
        "(SELECT shobj_description(oid,'pg_database') FROM pg_database "
        "WHERE datname=current_database())"
    )).one()
    if tuple(row[:4]) != (DATABASE, ADMIN, ADMIN, SERVER_VERSION):
        raise RuntimeError("Dedicated FP005 database identity mismatch")
    if not fresh and row[5] != MARKER:
        raise RuntimeError("FP005 database marker mismatch")
    if state.get("clusterId") is not None and row[4] != state["clusterId"]:
        raise RuntimeError("FP005 persistent cluster changed")
    return row[4]


def preflight():
    verify_repository()
    if STATE.exists():
        state = load_state(require_cluster=False)
        verify_metadata(state)
        return {"preflight": True, "existingTarget": True, **public_state(state)}
    containers = set(run_docker("ps", "-a", "--format", "{{.Names}}").splitlines())
    volumes = set(run_docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    if CONTAINER in containers or VOLUME in volumes:
        raise RuntimeError("FP005 target name collision; preserve existing resources")
    image = run_docker("image", "inspect", "--format", "{{.Id}}", IMAGE_NAME)
    if image != IMAGE:
        raise RuntimeError("Reviewed local PostgreSQL image mismatch; no pull attempted")
    digests = json.loads(run_docker(
        "image", "inspect", "--format", "{{json .RepoDigests}}", IMAGE,
    ))
    if REPO_DIGEST not in digests:
        raise RuntimeError("Reviewed PostgreSQL provenance digest mismatch")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", PORT))
    return {
        "preflight": True, "existingTarget": False, "port": PORT,
        "image": IMAGE, "namesUnused": True, "protectedContainersTouched": [],
    }


def provision():
    if STATE.exists():
        raise RuntimeError("FP005 state exists; preserve and use verify-target")
    preflight()
    owner = secrets.token_hex(16)
    directory = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / ("fp005-" + owner)
    directory.mkdir()
    account = subprocess.check_output(["whoami"], text=True).strip()
    if subprocess.run(
        ["icacls", str(directory), "/inheritance:r", "/grant:r", account + ":(OI)(CI)F"],
        capture_output=True, timeout=30,
    ).returncode:
        raise RuntimeError("Cannot establish dedicated credential directory ACL")
    (directory / "admin-password").write_text(secrets.token_urlsafe(36), encoding="utf-8")
    runtime_password = secrets.token_urlsafe(36)
    (directory / "runtime.json").write_text(json.dumps({
        "marker": MARKER, "database": DATABASE, "role": ROLE, "port": PORT,
        "password": runtime_password,
    }), encoding="utf-8")
    runtime_password = ""
    run_docker("volume", "create", "--label", "eaag.fp005.owner=" + owner, VOLUME)
    container_id = run_docker(
        "run", "--detach", "--name", CONTAINER, "--label", "eaag.fp005.owner=" + owner,
        "--publish", f"127.0.0.1:{PORT}:5432",
        "--mount", f"type=volume,source={VOLUME},target=/var/lib/postgresql/data",
        "--mount", f"type=bind,source={directory},target=/run/secrets,readonly",
        "--env", "POSTGRES_USER=" + ADMIN, "--env", "POSTGRES_DB=" + DATABASE,
        "--env", "POSTGRES_PASSWORD_FILE=/run/secrets/admin-password", IMAGE,
    )
    state = {
        "owner": owner, "containerName": CONTAINER, "containerId": container_id,
        "volumeName": VOLUME, "image": IMAGE, "port": PORT, "database": DATABASE,
        "privateDirectory": str(directory), "clusterId": None, "migration": None,
    }
    save_state(state)
    verify_metadata(state)
    for _ in range(60):
        ready = docker(
            "exec", container_id, "pg_isready", "-U", ADMIN, "-d", DATABASE,
            check=False,
        )
        if ready.returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError("Dedicated PostgreSQL startup deadline exceeded")
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            cluster = verify_admin(connection, state, fresh=True)
            if connection.execute(text(
                "SELECT EXISTS(SELECT 1 FROM pg_namespace "
                "WHERE nspname IN ('identity','organization','audit','governance'))"
            )).scalar_one():
                raise RuntimeError("New FP005 target is not empty")
            connection.exec_driver_sql(f"COMMENT ON DATABASE {DATABASE} IS '{MARKER}'")
        state["clusterId"] = cluster
        save_state(state)
    finally:
        engine.dispose()
    return {"provisioned": True, **public_state(state)}


def verify_target():
    state = load_state(require_cluster=False)
    engine = engine_for(state)
    try:
        with engine.connect() as connection:
            cluster = verify_admin(
                connection, state, fresh=state.get("clusterId") is None,
            )
            if connection.execute(text(
                "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database()"
            )).scalar_one() != ADMIN:
                raise RuntimeError("Unexpected FP005 database owner")
        if state.get("clusterId") is None:
            state["clusterId"] = cluster
            save_state(state)
        elif state["clusterId"] != cluster:
            raise RuntimeError("FP005 cluster mismatch")
    finally:
        engine.dispose()
    return {"targetVerified": True, **public_state(state)}


def migrate():
    from alembic import context
    from alembic.config import Config
    from alembic.runtime.environment import EnvironmentContext
    from alembic.script import ScriptDirectory

    state = load_state()
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            verify_admin(connection, state)
            if connection.execute(text(
                "SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL"
            )).scalar_one():
                raise RuntimeError("Migration stage refuses nonempty ledger; no replay")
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
            connection.exec_driver_sql(f"ALTER ROLE {ROLE} LOGIN PASSWORD '{password}'")
            password = ""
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
                fp005_platform_baseline="fp005-controlled-v1",
                fp005_workspace_lifecycle="fp005-controlled-v1",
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
            verify_admin(connection, state)
        state["migration"] = REVISION
        save_state(state)
    finally:
        engine.dispose()
    return {"migrated": True, "revision": REVISION, **public_state(state)}


def verify_runtime():
    from eaag_persistence.fp005_target import FP005TargetVerifier

    state = load_state(require_cluster=True, require_migration=True)
    verifier = FP005TargetVerifier(PORT)
    engine = engine_for(state, runtime=True)
    try:
        verifier.require_endpoint(engine.url)
        with engine.connect() as connection:
            verifier.verify_on(connection, require_management_capabilities=False)
    finally:
        engine.dispose()
    return {"runtimeVerified": True, **public_state(state)}


def durable_snapshot(state):
    """Non-secret persisted identities/state for before/after restart comparison."""
    engine = engine_for(state)
    try:
        with engine.connect() as connection:
            verify_admin(connection, state)
            organizations = connection.execute(text(
                "SELECT organization_id, name, owner_id, status, version, created_at, updated_at "
                "FROM organization.organizations ORDER BY organization_id"
            )).mappings().all()
            workspaces = connection.execute(text(
                "SELECT workspace_id, organization_id, name, owner_id, status, version, "
                "created_at, updated_at FROM organization.workspaces "
                "ORDER BY organization_id, workspace_id"
            )).mappings().all()
            memberships = connection.execute(text(
                "SELECT organization_id, principal_id, status, version "
                "FROM organization.organization_memberships "
                "ORDER BY organization_id, principal_id"
            )).mappings().all()
            workspace_memberships = connection.execute(text(
                "SELECT organization_id, workspace_id, principal_id, status, version "
                "FROM organization.workspace_memberships "
                "ORDER BY organization_id, workspace_id, principal_id"
            )).mappings().all()
            roles = connection.execute(text(
                "SELECT organization_id, role_id, scope_type, workspace_id, version "
                "FROM governance.roles ORDER BY organization_id, role_id"
            )).mappings().all()
            assignments = connection.execute(text(
                "SELECT organization_id, assignment_id, principal_id, role_id, scope_type, "
                "workspace_id, status, version FROM governance.assignments "
                "ORDER BY organization_id, assignment_id"
            )).mappings().all()
            audit = connection.execute(text(
                "SELECT count(*) AS events, coalesce(max(sequence),0) AS latest_sequence, "
                "(SELECT count(*) FROM audit.outbox) AS outbox FROM audit.events"
            )).mappings().one()
            revision = connection.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalar_one()
        return {
            "clusterId": state["clusterId"], "database": DATABASE, "marker": MARKER,
            "migration": revision,
            "organizations": [dict(row) for row in organizations],
            "workspaces": [dict(row) for row in workspaces],
            "organizationMemberships": [dict(row) for row in memberships],
            "workspaceMemberships": [dict(row) for row in workspace_memberships],
            "roles": [dict(row) for row in roles],
            "assignments": [dict(row) for row in assignments],
            "audit": dict(audit),
        }
    finally:
        engine.dispose()


def write_evidence(name, value):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE / (name + "-" + str(time.time_ns()) + ".json")
    path.write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")
    return str(path.relative_to(ROOT))


def restart_postgres():
    state = load_state(require_cluster=True, require_migration=True)
    verify_metadata(state)
    before = durable_snapshot(state)
    run_docker("stop", "--time", "15", state["containerId"])
    verify_metadata(state, require_running=False)
    run_docker("start", state["containerId"])
    verify_metadata(state)
    for _ in range(60):
        ready = docker(
            "exec", state["containerId"], "pg_isready", "-U", ADMIN, "-d", DATABASE,
            check=False,
        )
        if ready.returncode == 0:
            break
        time.sleep(1)
    else:
        raise RuntimeError("FP005 PostgreSQL restart startup deadline exceeded")
    after = durable_snapshot(state)
    if before != after:
        raise RuntimeError("FP005 PostgreSQL restart changed persisted state")
    evidence = write_evidence("postgresql-restart-durability", {
        "stage": "restart-postgres", "sameCluster": True, "sameVolume": True,
        "sameContainer": True, "snapshotEqual": True, "snapshot": after,
    })
    return {
        "postgresqlRestarted": True, "snapshotEqual": True,
        "evidence": evidence, **public_state(state),
    }


def verify_durability():
    state = load_state(require_cluster=True, require_migration=True)
    verify_metadata(state)
    # Compare all existing post-restart snapshot evidence against current state.
    candidates = sorted(EVIDENCE.glob("postgresql-restart-durability-*.json"))
    if not candidates:
        raise RuntimeError("No PostgreSQL restart durability evidence available")
    current = durable_snapshot(state)
    compared = 0
    for path in candidates:
        value = json.loads(path.read_text("utf-8"))
        if value.get("snapshot") != current:
            raise RuntimeError("Durability evidence differs from current persisted state")
        compared += 1
    app_candidates = sorted(EVIDENCE.glob("application-restart-durability-*.json"))
    if not app_candidates:
        raise RuntimeError("No application restart durability evidence available")
    for path in app_candidates:
        value = json.loads(path.read_text("utf-8"))
        if value.get("snapshot") != current:
            raise RuntimeError("Application restart evidence differs from current state")
        compared += 1
    report = write_evidence("durability-verification", {
        "stage": "verify-durability", "comparedEvidence": compared,
        "samePersistedState": True, "snapshot": current,
    })
    return {
        "durabilityVerified": True, "comparedEvidence": compared,
        "evidence": report, **public_state(state),
    }


def shutdown():
    state = load_state(require_cluster=False)
    verify_metadata(state)
    run_docker("stop", "--time", "15", state["containerId"])
    verify_metadata(state, require_running=False)
    volumes = set(run_docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    if VOLUME not in volumes:
        raise RuntimeError("Dedicated FP005 volume unexpectedly missing")
    return {
        "shutdown": True, "containerStopped": True, "volumePreserved": True,
        **public_state(state),
    }


def _not_yet(stage):
    raise RuntimeError(
        f"{stage} requires the not-yet-implemented FP005 SQL runtime/capability stage; "
        "no Memory fallback or false pass is permitted"
    )


def main():
    parser = argparse.ArgumentParser(description="Owner-operated FP005 PostgreSQL harness")
    parser.add_argument("stage", choices=tuple(CONFIRMATIONS))
    parser.add_argument("--confirm", required=True)
    args = parser.parse_args()
    if args.confirm != CONFIRMATIONS[args.stage]:
        parser.error("Exact Owner stage confirmation token required")
    started = time.time()
    result = {"stage": args.stage}
    try:
        verify_repository()
        functions = {
            "preflight": preflight,
            "provision": provision,
            "verify-target": verify_target,
            "migrate": migrate,
            "verify-runtime": verify_runtime,
            "validate-postgres": lambda: _not_yet("validate-postgres"),
            "validate-http": lambda: _not_yet("validate-http"),
            "validate-capacity": lambda: _not_yet("validate-capacity"),
            "restart-application": lambda: _not_yet("restart-application"),
            "restart-postgres": restart_postgres,
            "verify-durability": verify_durability,
            "shutdown": shutdown,
        }
        result.update(functions[args.stage]())
        result["exitCode"] = 0
    except Exception as error:
        result["exitCode"] = 1
        result["errorType"] = type(error).__name__
        if type(error) is RuntimeError:
            result["reason"] = str(error)
        diagnostic = getattr(getattr(error, "orig", None), "diag", None)
        if diagnostic is not None:
            result["sqlstate"] = diagnostic.sqlstate
    finally:
        result["elapsedSeconds"] = round(time.time() - started, 3)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE / (args.stage + "-" + str(time.time_ns()) + ".json")
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    raise SystemExit(result["exitCode"])


if __name__ == "__main__":
    main()
