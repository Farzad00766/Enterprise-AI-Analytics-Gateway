"""Owner-controlled independent FP004 preservation target harness.

This target is separate from both the retained FP004/historical target and the
FP005 targets. Historical FP004 wrappers remain byte-for-byte unchanged; the
verified FP004 target adapter applies the original SQL bytes to this unique
database/marker/port/provisioner/cluster only. All 19 original PostgreSQL
contract tests remain the preservation evidence set.
"""

import argparse
import hashlib
import importlib
import json
import os
import re
import secrets
import socket
import subprocess
import time
from pathlib import Path

import fp005_bootstrap
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL

fp005_bootstrap.bootstrap()
ROOT = fp005_bootstrap.ROOT
profiles = importlib.import_module("fp004_final_profile")
adapter = importlib.import_module("fp004_migration_adapter")

STATE = ROOT / ".tools/fp004-final-target.json"
DATABASE = "eaag_fp004_final_controlled"
MARKER = "eaag-fp004-final-controlled-synthetic-only-v1"
CONTAINER = "eaag-final-fp004-20261217"
VOLUME = "eaag-final-fp004-20261217-data"
PORT = 55487
ADMIN = "fp004_final_provisioner"
ROLE = "eaag_s03_identity"
REVISION = "fp004_002"
IMAGE = adapter.common.EXPECTED_IMAGE_DIGEST
REPO_DIGEST = adapter.common.EXPECTED_REPO_DIGEST
TOKENS = {
    "create": "CREATE-FINAL-FP004-LAB-001",
    "initialize": "INITIALIZE-FINAL-FP004-LAB-001",
    "migrate": "MIGRATE-FINAL-FP004-LAB-001",
    "run-tests": "RUN-FINAL-FP004-PRESERVATION-001",
    "preserve": "PRESERVE-FINAL-FP004-EVIDENCE-001",
    "destroy": "DESTROY-FINAL-FP004-LAB-001",
}
EVIDENCE_DIR = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-final-evidence"
RETIRED_NAMES = {
    "eaag-final-fp005-20261217", "eaag-final-fp005-20261217-data",
    "eaag-capacity-fp005-20261217", "eaag-capacity-fp005-20261217-data",
    "eaag-fp004-postgres", "eaag-fp004-postgres-data",
}


class FinalFP004LabError(RuntimeError):
    pass


def _candidate_sha():
    return hashlib.sha256(
        (ROOT / "docs/fp005-publication-candidate.json").read_bytes()
    ).hexdigest()


def _config():
    config, _ = profiles.load_profile("fp004-final-v1", root=ROOT)
    return config


def _require_token(action, confirmation):
    if confirmation != TOKENS.get(action):
        raise FinalFP004LabError("Explicit FP004 final confirmation token required")


def _docker(*args):
    result = subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=120, check=False,
    )
    if result.returncode:
        raise FinalFP004LabError("Owned FP004 final Docker operation failed")
    return result.stdout.strip()


def _archive_write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.rename(path.parent / f"{path.stem}-{secrets.token_hex(8)}.json")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return str(path)


def verify_profile():
    config = _config()
    if (
        config["container"] != CONTAINER or config["volume"] != VOLUME
        or config["port"] != PORT or config["database"] != DATABASE
        or config["marker"] != MARKER or config["provisioner"] != ADMIN
        or config["host"] != "127.0.0.1" or config["serverVersion"] != 170007
        or config["productionAllowed"] is not False
    ):
        raise FinalFP004LabError("FP004 final profile identity mismatch")
    return config


def verify_docker_attestation(config=None):
    config = config or verify_profile()
    labels = json.loads(_docker(
        "inspect", "--format", "{{json .Config.Labels}}", config["container"],
    ))
    mounts = json.loads(_docker(
        "inspect", "--format", "{{json .Mounts}}", config["container"],
    ))
    ports = json.loads(_docker(
        "inspect", "--format", "{{json .HostConfig.PortBindings}}", config["container"],
    ))
    image_name = _docker("inspect", "--format", "{{.Config.Image}}", config["container"])
    image_id = _docker("image", "inspect", "--format", "{{.Id}}", image_name)
    digests = json.loads(_docker(
        "image", "inspect", "--format", "{{json .RepoDigests}}", image_id,
    ))
    volume_labels = json.loads(_docker(
        "volume", "inspect", "--format", "{{json .Labels}}", config["volume"],
    ))
    if (
        labels.get("eaag.owner") != config["ownerLabel"]
        or labels.get("eaag.purpose") != config["purpose"]
        or volume_labels.get("eaag.owner") != config["ownerLabel"]
        or ports != {"5432/tcp": [{
            "HostIp": config["host"], "HostPort": str(config["port"]),
        }]}
        or not any(
            mount.get("Name") == config["volume"]
            and mount.get("Destination") == "/var/lib/postgresql/data"
            for mount in mounts
        )
        or image_id != IMAGE or REPO_DIGEST not in digests
    ):
        raise FinalFP004LabError("FP004 final Docker target attestation mismatch")
    return {
        "container": config["container"], "volume": config["volume"],
        "ownerLabel": config["ownerLabel"], "image": image_id,
        "repoDigest": REPO_DIGEST,
        "loopback": f"{config['host']}:{config['port']}",
    }


def verify_metadata(state):
    config = verify_profile()
    if (
        state.get("containerName") != CONTAINER or state.get("volumeName") != VOLUME
        or not re.fullmatch(r"[a-f0-9]{32}", state.get("owner", ""))
        or not re.fullmatch(r"[a-f0-9]{64}", state.get("containerId", ""))
    ):
        raise FinalFP004LabError("Unexpected FP004 final resource identity")
    public = verify_docker_attestation(config)
    if state.get("attestation") not in (None, public):
        raise FinalFP004LabError("FP004 final attestation changed")
    return public


def private_directory(state):
    path = Path(state["privateDirectory"]).resolve()
    expected = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / (
        "fp004-final-" + state["owner"]
    )
    if (
        path != expected.resolve() or path.is_relative_to(ROOT)
        or not re.fullmatch(r"fp004-final-[a-f0-9]{32}", path.name)
    ):
        raise FinalFP004LabError("Invalid FP004 final credential directory")
    return path


def load_state():
    state = json.loads(STATE.read_text("utf-8"))
    verify_metadata(state)
    return state


def _engine(password, role=ADMIN):
    engine = create_engine(URL.create(
        "postgresql+psycopg", username=role, password=password,
        host="127.0.0.1", port=PORT, database=DATABASE,
    ), hide_parameters=True, echo=False, pool_size=1, max_overflow=0,
        connect_args={"connect_timeout": 5, "options": "-c client_encoding=UTF8"})

    @event.listens_for(engine, "do_execute")
    def literal_migration_sql(cursor, statement, parameters, execution):
        if execution.compiled is None and not parameters:
            cursor.execute(statement)
            return True
        return None

    return engine


def engine_for(state, runtime=False):
    verify_metadata(state)
    directory = private_directory(state)
    if runtime:
        value = json.loads((directory / "runtime.json").read_text("utf-8"))
        return _engine(value["password"], role=ROLE)
    return _engine((directory / "admin-password").read_text("utf-8"))


def check_admin(connection, state, *, fresh=False):
    row = connection.execute(text(
        "SELECT current_database(),session_user,current_user,"
        "current_setting('server_version_num')::integer,"
        "(SELECT system_identifier::text FROM pg_control_system()),"
        "(SELECT shobj_description(oid,'pg_database') FROM pg_database "
        "WHERE datname=current_database())"
    )).one()
    if tuple(row[:4]) != (DATABASE, ADMIN, ADMIN, 170007):
        raise FinalFP004LabError("FP004 final database identity mismatch")
    if state.get("clusterId") is not None and row[4] != state["clusterId"]:
        raise FinalFP004LabError("FP004 final cluster changed")
    if not fresh and row[5] != MARKER:
        raise FinalFP004LabError("FP004 final deployment marker mismatch")
    return row[4]


def preflight():
    config = verify_profile()
    if STATE.exists():
        raise FinalFP004LabError("FP004 final state exists; preserve and verify")
    containers = _docker("ps", "-a", "--format", "{{.Names}}").splitlines()
    volumes = _docker("volume", "ls", "--format", "{{.Name}}").splitlines()
    if CONTAINER in containers or VOLUME in volumes:
        raise FinalFP004LabError("FP004 final resource collision")
    if CONTAINER in RETIRED_NAMES or VOLUME in RETIRED_NAMES:
        raise FinalFP004LabError("Forbidden shared or retained target selected")
    image = _docker("image", "inspect", "--format", "{{.Id}}", config["image"])
    if image != IMAGE or REPO_DIGEST not in json.loads(_docker(
        "image", "inspect", "--format", "{{json .RepoDigests}}", image,
    )):
        raise FinalFP004LabError("Reviewed PostgreSQL image mismatch")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", PORT))
    return {"preflight": True, "profile": "fp004-final-v1", "port": PORT,
            "productionAllowed": False}


def create(confirmation):
    _require_token("create", confirmation)
    config = verify_profile()
    preflight()
    owner = secrets.token_hex(16)
    directory = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode" / (
        "fp004-final-" + owner
    )
    directory.mkdir(exist_ok=False)
    if os.name == "nt":
        account = subprocess.check_output(["whoami"], text=True).strip()
        if subprocess.run(
            ["icacls", str(directory), "/inheritance:r", "/grant:r",
             account + ":(OI)(CI)F"], capture_output=True,
        ).returncode:
            raise FinalFP004LabError("Cannot establish final credential directory ACL")
    (directory / "admin-password").write_text(secrets.token_urlsafe(36), encoding="utf-8")
    (directory / "runtime.json").write_text(json.dumps({
        "marker": MARKER, "database": DATABASE, "role": ROLE, "port": PORT,
        "password": secrets.token_urlsafe(36),
    }), encoding="utf-8")
    _docker("volume", "create", "--label", "eaag.owner=" + config["ownerLabel"], VOLUME)
    container_id = _docker(
        "run", "--detach", "--name", CONTAINER,
        "--label", "eaag.owner=" + config["ownerLabel"],
        "--label", "eaag.purpose=" + config["purpose"],
        "--publish", f"127.0.0.1:{PORT}:5432",
        "--mount", f"type=volume,source={VOLUME},target=/var/lib/postgresql/data",
        "--mount", f"type=bind,source={directory},target=/run/secrets,readonly",
        "--env", "POSTGRES_USER=" + ADMIN,
        "--env", "POSTGRES_DB=" + DATABASE,
        "--env", "POSTGRES_PASSWORD_FILE=/run/secrets/admin-password",
        IMAGE,
    )
    state = {
        "owner": owner, "containerName": CONTAINER, "containerId": container_id,
        "volumeName": VOLUME, "image": IMAGE, "port": PORT, "database": DATABASE,
        "marker": MARKER, "privateDirectory": str(directory), "clusterId": None,
        "migration": None, "attestation": None,
    }
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    for _ in range(60):
        if subprocess.run(
            ["docker", "exec", container_id, "pg_isready", "-U", ADMIN, "-d", DATABASE],
            capture_output=True,
        ).returncode == 0:
            break
        time.sleep(1)
    else:
        raise FinalFP004LabError("FP004 final PostgreSQL startup deadline exceeded")
    state["attestation"] = verify_docker_attestation(config)
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            cluster = check_admin(connection, state, fresh=True)
            if connection.execute(text(
                "SELECT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname IN "
                "('identity','organization','audit','governance'))"
            )).scalar_one():
                raise FinalFP004LabError("FP004 final target is not empty")
            connection.execute(text(
                "COMMENT ON DATABASE " + DATABASE + " IS '" + MARKER + "'"
            ))
        state["clusterId"] = cluster
        state["attestation"] = verify_docker_attestation(config)
        STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    finally:
        engine.dispose()
    return {"created": True, **public_state(state), "productionAllowed": False}


def public_state(state):
    return {key: state[key] for key in (
        "owner", "containerId", "containerName", "volumeName", "image",
        "port", "database", "clusterId", "migration",
    )}


def _initialize_base(connection, config):
    from alembic import context
    from alembic.config import Config
    from alembic.runtime.environment import EnvironmentContext
    from alembic.script import ScriptDirectory

    roles = set(adapter.REQUIRED_ROLES)
    for role in sorted(roles):
        connection.exec_driver_sql(
            f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
            "NOCREATEDB NOCREATEROLE NOREPLICATION"
        )
    state = load_state()
    password = json.loads(
        (private_directory(state) / "runtime.json").read_text("utf-8")
    )["password"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{48}", password):
        raise FinalFP004LabError("Unexpected generated credential format")
    connection.exec_driver_sql(f"ALTER ROLE {ROLE} LOGIN PASSWORD '{password}'")
    connection.exec_driver_sql(f"REVOKE ALL ON DATABASE {DATABASE} FROM PUBLIC")
    connection.exec_driver_sql(f"GRANT CONNECT ON DATABASE {DATABASE} TO {ROLE}")
    connection.exec_driver_sql(
        f"GRANT CREATE ON DATABASE {DATABASE} TO eaag_s02_owner,eaag_s02_migrator"
    )
    connection.exec_driver_sql("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    connection.exec_driver_sql("CREATE SCHEMA s02_migrations")
    connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA s02_migrations TO {ROLE}")
    config_a = Config()
    config_a.set_main_option(
        "script_location", str(ROOT / "infrastructure/database/migrations"),
    )
    config_a.attributes.update(
        audit_candidate_validation="slice062-v1",
        audit_lease_validation="slice063-v1",
        audit_integrity_validation="slice064-v1",
        audit_attribution_validation="slice072-v1",
    )
    script = ScriptDirectory.from_config(config_a)

    def upgrade(target):
        with EnvironmentContext(
            config_a, script,
            fn=lambda current, _: script._upgrade_revs(target, current),
        ):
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
    upgrade("s072_001")
    connection.exec_driver_sql(
        f"GRANT SELECT ON s02_migrations.alembic_version TO {ROLE}"
    )


def initialize(confirmation):
    _require_token("initialize", confirmation)
    config = verify_profile()
    state = load_state()
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            check_admin(connection, state)
            if connection.execute(text(
                "SELECT to_regclass('s02_migrations.alembic_version') IS NOT NULL"
            )).scalar_one():
                raise FinalFP004LabError("FP004 final target is not empty; no reset")
            _initialize_base(connection, config)
            ledger = connection.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            if ledger != ["s072_001"]:
                raise FinalFP004LabError("FP004 final base ledger mismatch")
    finally:
        engine.dispose()
    return {"initializedBase": True, "ledger": ["s072_001"],
            "clusterId": state["clusterId"], "productionAllowed": False}


def migrate(confirmation):
    _require_token("migrate", confirmation)
    config = verify_profile()
    state = load_state()
    attestation = verify_metadata(state)
    engine = engine_for(state)
    try:
        with engine.begin() as connection:
            check_admin(connection, state)
            result = adapter.apply_fp004_branch(
                connection,
                profile_name="fp004-final-v1",
                config=config,
                attestation=attestation,
                expected_cluster_id=state["clusterId"],
                retained_cluster_id=adapter.RETAINED_CLUSTER,
                authorization_token=adapter.AUTHORIZATION_TOKEN,
                target_revision=adapter.TARGET_LEDGER,
                root=ROOT,
            )
        state["migration"] = REVISION
        STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    finally:
        engine.dispose()
    return {"migrated": True, "result": result, **public_state(state),
            "productionAllowed": False}


def verify():
    from eaag_persistence.fp004_final_configuration import acquire_final_store

    state = load_state()
    directory = private_directory(state)
    store = acquire_final_store(PORT, directory / "runtime.json")
    try:
        store.verify()
    finally:
        store.close()
    return {"verifiedRuntime": True, "profile": "fp004-final-v1",
            **public_state(state), "productionAllowed": False}


def preserve_evidence(confirmation):
    _require_token("preserve", confirmation)
    verified = verify()
    payload = {
        "stage": "FP004_FINAL_PRESERVATION_TARGET_EVIDENCE",
        "status": "FP004_FINAL_TARGET_VERIFIED_PENDING_19_TESTS",
        "verification": verified,
        "verifiedHistoricalSources": adapter.verify_historical_sources(ROOT),
        "candidateSha256": _candidate_sha(),
        "candidateManifestSha256": _candidate_sha(),
        "productionAllowed": False,
    }
    path = _archive_write(EVIDENCE_DIR / "fp004-preservation-target.json", payload)
    return {"profile": "fp004-final-v1", "evidence": path, "productionAllowed": False}


def run_tests(confirmation):
    _require_token("run-tests", confirmation)
    verified = verify()
    env = fp005_bootstrap.child_environment(extra={
        "EAAG_FP004_RUN_POSTGRESQL": "1",
        "EAAG_FP004_FINAL_PROFILE": "fp004-final-v1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    })
    base = fp005_bootstrap.python_command(
        "-m", "pytest", "-p", "no:cacheprovider",
        "tests/fp004/test_persistence_contract.py",
    )
    collected = subprocess.run(
        [*base, "-k", "PostgreSQLContracts", "--collect-only", "-q"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=120, check=False,
    )
    identities = sorted({
        line.strip() for line in collected.stdout.splitlines()
        if line.strip().startswith(
            "tests/fp004/test_persistence_contract.py::PostgreSQLContracts::test_"
        )
    })
    run = subprocess.run(
        [*base, "-k", "PostgreSQLContracts", "-q"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=900, check=False,
    )
    passed = bool(re.search(r"\b19 passed\b", run.stdout)) and not re.search(
        r"\b\d+ (?:failed|error|errors|skipped)\b", run.stdout,
    )
    evidence = {
        "stage": "FP004_FINAL_POSTGRESQL_PRESERVATION",
        "profile": "fp004-final-v1", "verification": verified,
        "collectExitCode": collected.returncode, "collectStdout": collected.stdout,
        "collectStderr": collected.stderr, "testIdentities": identities,
        "command": [*base, "-k", "PostgreSQLContracts", "-q"],
        "exitCode": run.returncode, "stdout": run.stdout, "stderr": run.stderr,
        "expectedCount": 19, "passedCountMatched": passed,
        "candidateSha256": _candidate_sha(),
        "productionAllowed": False, "formalAcceptanceIssued": False,
    }
    path = _archive_write(EVIDENCE_DIR / "fp004-preservation-results.json", evidence)
    if (
        collected.returncode or run.returncode or len(identities) != 19 or not passed
    ):
        raise FinalFP004LabError("FP004 final preservation tests failed; return evidence")
    return {"profile": "fp004-final-v1", "preservationTestsPassed": True,
            "identities": len(identities), "evidence": path, "productionAllowed": False}


def destroy(confirmation):
    _require_token("destroy", confirmation)
    state = load_state()
    verify_metadata(state)
    engine = engine_for(state)
    try:
        with engine.connect() as connection:
            check_admin(connection, state)
            ledger = connection.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            if ledger not in [["s072_001"], ["fp004_001"], ["fp004_002"]]:
                raise FinalFP004LabError("Unexpected FP004 final ledger; preserve resources")
    finally:
        engine.dispose()
    verify_metadata(state)
    _docker("stop", CONTAINER)
    _docker("rm", CONTAINER)
    labels = json.loads(_docker(
        "volume", "inspect", "--format", "{{json .Labels}}", VOLUME,
    ))
    if labels.get("eaag.owner") != verify_profile()["ownerLabel"]:
        raise FinalFP004LabError("FP004 final volume ownership mismatch; not removed")
    _docker("volume", "rm", VOLUME)
    directory = private_directory(state)
    for name in ("admin-password", "runtime.json", "synthetic.json"):
        path = directory / name
        if path.is_file():
            path.unlink()
    if directory.is_dir():
        directory.rmdir()
    STATE.unlink()
    return {"destroyed": True, "profile": "fp004-final-v1", "productionAllowed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=[
        "preflight", "create", "initialize", "migrate", "verify",
        "preserve", "run-tests", "destroy",
    ])
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        actions = {
            "preflight": lambda: preflight(),
            "create": lambda: create(args.confirm),
            "initialize": lambda: initialize(args.confirm),
            "migrate": lambda: migrate(args.confirm),
            "verify": lambda: verify(),
            "preserve": lambda: preserve_evidence(args.confirm),
            "run-tests": lambda: run_tests(args.confirm),
            "destroy": lambda: destroy(args.confirm),
        }
        print(json.dumps(actions[args.stage]()))
        return 0
    except Exception as error:
        print(json.dumps({
            "failed": True, "errorType": type(error).__name__,
            "reason": str(error) if isinstance(
                error, FinalFP004LabError | adapter.FP004AdapterError,
            ) else None,
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
