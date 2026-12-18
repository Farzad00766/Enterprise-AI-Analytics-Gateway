"""Owner-controlled independent FP005 final-lab harness; never retained-lab default.

The script pins the explicit final-fp005-v1 profile before importing the shared
lab abstraction. No operation runs on import, no retained lab resource is reused,
and every mutating action requires an exact confirmation token. Historical
migrations are executed through the verified target-profile-aware adapter,
never by rewriting historical wrappers.
"""

import argparse
import hashlib
import importlib
import json
import os
import socket
import subprocess
from pathlib import Path

import fp005_bootstrap

fp005_bootstrap.bootstrap()
ROOT = fp005_bootstrap.ROOT
lab = importlib.import_module("fp005_development_lab")
profiles = importlib.import_module("fp005_final_profile")
profiles.apply_profile(lab, "final-fp005-v1")
adapter = importlib.import_module("fp005_migration_adapter")

EXPECTED_RETAINED_CLUSTER = "7720300443366457382"
EXPECTED_IMAGE_DIGEST = adapter.EXPECTED_IMAGE_DIGEST
EXPECTED_REPO_DIGEST = adapter.EXPECTED_REPO_DIGEST
TOKENS = {
    "create": "CREATE-FINAL-FP005-LAB-001",
    "initialize": "INITIALIZE-FINAL-FP005-LAB-001",
    "migrate": "MIGRATE-FINAL-FP005-LAB-001",
    "advance": "ADVANCE-FINAL-FP005-LAB-001",
    "run-tests": "RUN-FINAL-FP005-LAB-TESTS-001",
    "preserve": "PRESERVE-FINAL-FP005-EVIDENCE-001",
    "destroy": "DESTROY-FINAL-FP005-LAB-001",
}
EVIDENCE_DIR = (
    Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-final-evidence"
)
RETIRED_NAMES = {
    "eaag-englab-fp005-s06-20261217",
    "eaag-englab-fp005-s06-20261217-data",
    "eaag-fp004-postgres",
    "eaag-fp004-postgres-data",
    "eaag-slice02-postgres-1",
    "eaag-s0726-policy-postgres-1",
}
ALLOWED_LEDGERS = [
    ["s072_001"], ["fp005_003"], ["fp005_004"], ["fp005_005"],
    ["fp005_006"], ["fp005_007"], ["fp005_008"],
]


class FinalLabError(RuntimeError):
    pass


def _candidate_sha():
    return hashlib.sha256(
        (ROOT / "docs/fp005-publication-candidate.json").read_bytes()
    ).hexdigest()


def _archive_write(path, payload):
    import uuid

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.rename(path.parent / f"{path.stem}-{uuid.uuid4().hex}.json")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return str(path)


def verify_profile():
    config = lab.CONFIG
    retained, retained_private = profiles.load_profile(
        "retained-fp005-v1", local_app_data=os.environ["LOCALAPPDATA"],
    )
    if lab.PROFILE != "final-fp005-v1":
        raise FinalLabError("Final profile pin missing")
    for key in ("container", "volume", "ownerLabel", "port", "database", "marker",
                "provisioner"):
        if config.get(key) == retained.get(key):
            raise FinalLabError("Final profile collides with retained identity")
    if (
        config["container"] in RETIRED_NAMES or config["volume"] in RETIRED_NAMES
        or config["host"] != "127.0.0.1" or config["port"] != 55486
        or config["database"] != "eaag_fp005_final_controlled"
        or config["marker"] != "eaag-fp005-final-controlled-synthetic-only-v1"
        or config["provisioner"] != "fp005_final_provisioner"
        or config["serverVersion"] != 170007
        or config["productionAllowed"] is not False
        or lab.STATE == retained_private / "lab.json"
    ):
        raise FinalLabError("Final profile identity verification failed")
    return config


def verify_docker_attestation():
    config = verify_profile()
    labels = json.loads(lab.docker(
        "inspect", "--format", "{{json .Config.Labels}}", config["container"],
    ))
    mounts = json.loads(lab.docker(
        "inspect", "--format", "{{json .Mounts}}", config["container"],
    ))
    ports = json.loads(lab.docker(
        "inspect", "--format", "{{json .HostConfig.PortBindings}}", config["container"],
    ))
    image = lab.docker(
        "inspect", "--format", "{{.Config.Image}}", config["container"],
    )
    image_id = lab.docker("image", "inspect", "--format", "{{.Id}}", image)
    digests = json.loads(lab.docker(
        "image", "inspect", "--format", "{{json .RepoDigests}}", image_id,
    ))
    volume_labels = json.loads(lab.docker(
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
        or image_id != EXPECTED_IMAGE_DIGEST
        or EXPECTED_REPO_DIGEST not in digests
    ):
        raise FinalLabError("Final Docker target attestation mismatch")
    return {
        "container": config["container"], "volume": config["volume"],
        "ownerLabel": config["ownerLabel"], "image": image_id,
        "repoDigest": EXPECTED_REPO_DIGEST,
        "loopback": f"{config['host']}:{config['port']}",
    }


def preflight():
    config = verify_profile()
    if lab.STATE.exists() or lab.PRIVATE.exists():
        raise FinalLabError("Final lab state already exists; preserve and verify")
    containers = set(lab.docker("ps", "-a", "--format", "{{.Names}}").splitlines())
    volumes = set(lab.docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    if config["container"] in containers or config["volume"] in volumes:
        raise FinalLabError("Final lab resource name collision")
    if config["container"] in RETIRED_NAMES or config["volume"] in RETIRED_NAMES:
        raise FinalLabError("Retained resource selected")
    image_id = lab.docker("image", "inspect", "--format", "{{.Id}}", config["image"])
    if image_id != EXPECTED_IMAGE_DIGEST:
        raise FinalLabError("Reviewed PostgreSQL image mismatch")
    digests = json.loads(lab.docker(
        "image", "inspect", "--format", "{{json .RepoDigests}}", image_id,
    ))
    if EXPECTED_REPO_DIGEST not in digests:
        raise FinalLabError("Reviewed PostgreSQL provenance digest mismatch")
    with socket.socket() as listener:
        listener.bind((config["host"], config["port"]))
    return {
        "profile": "final-fp005-v1", "preflight": True,
        "container": config["container"], "volume": config["volume"],
        "host": config["host"], "port": config["port"],
        "database": config["database"], "marker": config["marker"],
        "image": image_id, "productionAllowed": False,
    }


def _require_token(action, confirmation):
    expected = TOKENS.get(action)
    if expected is None or confirmation != expected:
        raise FinalLabError("Explicit final-lab confirmation token required")


def create(confirmation):
    _require_token("create", confirmation)
    preflight()
    result = lab.start()
    attestation = verify_docker_attestation()
    return {"profile": "final-fp005-v1", "created": result,
            "attestation": attestation, "productionAllowed": False}


def _verify_empty_database(connection):
    from sqlalchemy import text

    lab.verify_db(connection, marked=False)
    if connection.execute(text(
        "SELECT to_regnamespace('organization') IS NULL "
        "AND to_regnamespace('s02_migrations') IS NULL"
    )).scalar_one() is not True:
        raise FinalLabError("Final lab database is not empty")


def _initialize_base(connection, config_value):
    from alembic import context
    from alembic.config import Config
    from alembic.runtime.environment import EnvironmentContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import text

    _verify_empty_database(connection)
    connection.exec_driver_sql(
        "COMMENT ON DATABASE " + config_value["database"] + " IS '" +
        config_value["marker"] + "'"
    )
    roles = {
        "eaag_s02_owner", "eaag_s02_migrator", "eaag_s02_runtime", "eaag_s02_platform",
        "eaag_s03_identity", "eaag_s04_access", "eaag_s041_coordination",
        "eaag_s041_identity_cap", "eaag_s041_governance_cap", "eaag_s051_context",
        "eaag_s051_identity_read", "eaag_s051_organization_read",
        "eaag_s051_governance_read", "eaag_s06_audit_writer", "eaag_s06_audit_reader",
        "eaag_s06_audit_delivery", "eaag_s06_audit", "eaag_s06_read",
        "eaag_s06_dispatch", "eaag_fp005_approval_owner", "eaag_fp005_operator",
        "eaag_fp005_management", "eaag_fp005_execution_owner",
    }
    for role in sorted(roles):
        connection.exec_driver_sql(
            f"CREATE ROLE {role} NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS "
            "NOCREATEDB NOCREATEROLE NOREPLICATION"
        )
    password = json.loads(lab.STATE.read_bytes())["identity"]
    connection.exec_driver_sql(
        "ALTER ROLE eaag_s03_identity LOGIN PASSWORD '" + password + "'"
    )
    lab._issue_management_credentials(connection)
    database_name = config_value["database"]
    connection.exec_driver_sql(
        f"REVOKE ALL ON DATABASE {database_name} FROM PUBLIC;"
        f"GRANT CONNECT ON DATABASE {database_name} TO eaag_s03_identity;"
        "REVOKE ALL ON SCHEMA public FROM PUBLIC;"
        f"GRANT CREATE ON DATABASE {database_name} TO eaag_s02_owner,eaag_s02_migrator;"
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
    )
    script = ScriptDirectory.from_config(config)

    def upgrade(target):
        with EnvironmentContext(
            config, script, fn=lambda current, _: script._upgrade_revs(target, current),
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
        "GRANT SELECT ON s02_migrations.alembic_version TO eaag_s03_identity"
    )
    lab.verify_db(connection)
    ledger = connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all()
    if ledger != ["s072_001"]:
        raise FinalLabError("Final base initialization ledger mismatch")


def initialize(confirmation):
    from sqlalchemy import text

    _require_token("initialize", confirmation)
    verify_profile()
    verify_docker_attestation()
    if not lab.STATE.is_file():
        raise FinalLabError("Final lab state missing")
    config_value = verify_profile()
    e = lab.engine()
    try:
        with e.begin() as connection:
            _initialize_base(connection, config_value)
        with e.connect() as connection:
            cluster_id = connection.execute(text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one()
    finally:
        e.dispose()
    return {
        "profile": "final-fp005-v1", "initializedBase": True,
        "ledger": ["s072_001"], "clusterId": cluster_id, "productionAllowed": False,
    }


def _expected_cluster_id():
    from sqlalchemy import text

    e = lab.engine()
    try:
        with e.connect() as connection:
            return connection.execute(text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one()
    finally:
        e.dispose()


def migrate(confirmation):
    _require_token("migrate", confirmation)
    config_value = verify_profile()
    if not lab.STATE.is_file():
        raise FinalLabError("Final lab state missing")
    attestation = verify_docker_attestation()
    cluster_id = _expected_cluster_id()
    if cluster_id == EXPECTED_RETAINED_CLUSTER or not cluster_id.isdigit():
        raise FinalLabError("Final cluster identity is invalid or retained")
    e = lab.engine()
    try:
        with e.begin() as connection:
            result = adapter.apply_chain(
                connection,
                profile_name="final-fp005-v1",
                config=config_value,
                attestation=attestation,
                expected_cluster_id=cluster_id,
                retained_cluster_id=EXPECTED_RETAINED_CLUSTER,
                authorization_token=adapter.AUTHORIZATION_TOKEN,
                target_revision=adapter.TARGET_LEDGER,
                root=ROOT,
            )
    finally:
        e.dispose()
    return {
        "profile": "final-fp005-v1", "migrated": True,
        "result": result, "productionAllowed": False,
    }


def advance(confirmation):
    _require_token("advance", confirmation)
    return migrate(TOKENS["migrate"])


def _source_hashes():
    versions = ROOT / "infrastructure/database/migrations/versions"
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(versions.glob("fp005_*"))
    }


def _graph_heads():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(ROOT / "infrastructure/database/migrations"))
    script = ScriptDirectory.from_config(config)
    heads = sorted(script.get_heads())
    if heads != ["fp004_002", "fp005_008"]:
        raise FinalLabError("Authoritative migration graph heads mismatch")
    return heads


def _verify_database_contract(connection):
    from sqlalchemy import text

    cluster_id = connection.execute(text(
        "SELECT system_identifier::text FROM pg_control_system()"
    )).scalar_one()
    if cluster_id == EXPECTED_RETAINED_CLUSTER or not cluster_id.isdigit():
        raise FinalLabError("Final cluster identity is invalid or retained")
    ledger = connection.execute(text(
        "SELECT version_num FROM s02_migrations.alembic_version"
    )).scalars().all()
    if ledger != ["fp005_008"]:
        raise FinalLabError("Final lab ledger is not fp005_008")
    roles = [dict(row) for row in connection.execute(text(
        "SELECT rolname,rolcanlogin,rolsuper,rolbypassrls,rolinherit "
        "FROM pg_roles WHERE rolname LIKE 'eaag_%' ORDER BY rolname"
    )).mappings()]
    login_roles = {r["rolname"] for r in roles if r["rolcanlogin"]}
    if login_roles != {
        "eaag_s03_identity", "eaag_fp005_management", "eaag_fp005_operator",
    }:
        raise FinalLabError("Final role login envelope mismatch")
    if any(r["rolsuper"] or r["rolbypassrls"] or r["rolinherit"] for r in roles):
        raise FinalLabError("Final role privilege envelope mismatch")
    rls = [dict(row) for row in connection.execute(text(
        "SELECT n.nspname AS schema,c.relname,c.relrowsecurity,"
        "c.relforcerowsecurity,r.rolname AS owner FROM pg_class c "
        "JOIN pg_namespace n ON n.oid=c.relnamespace "
        "JOIN pg_roles r ON r.oid=c.relowner WHERE n.nspname IN "
        "('identity','organization','governance','audit') AND c.relkind='r' "
        "ORDER BY n.nspname,c.relname"
    )).mappings()]
    rls_map = {(r["schema"], r["relname"]): r for r in rls}
    required_force = [
        ("governance", "fp005_management_approvals"),
        ("governance", "fp005_management_intents"),
        ("organization", "organizations"), ("organization", "workspaces"),
        ("organization", "organization_memberships"),
        ("organization", "workspace_memberships"),
        ("governance", "roles"), ("governance", "role_permissions"),
        ("governance", "assignments"), ("governance", "administrative_coverage"),
        ("audit", "platform_chain_state"),
    ]
    if any(
        key not in rls_map or not rls_map[key]["relrowsecurity"]
        or not rls_map[key]["relforcerowsecurity"]
        for key in required_force
    ):
        raise FinalLabError("Final RLS/FORCE RLS contract mismatch")
    if any(
        rls_map[key]["relrowsecurity"] is not True
        for key in (("audit", "events"), ("audit", "outbox"))
        if key in rls_map
    ):
        raise FinalLabError("Final Audit RLS mismatch")
    constraints = [dict(row) for row in connection.execute(text(
        "SELECT conname,condeferrable,condeferred FROM pg_constraint "
        "WHERE conname IN ('fp005_approval_intent_fk','fp005_intent_approval_fk') "
        "ORDER BY conname"
    )).mappings()]
    if len(constraints) != 2 or any(
        not r["condeferrable"] or not r["condeferred"] for r in constraints
    ):
        raise FinalLabError("Final approval/intent constraint contract mismatch")
    definer = connection.execute(text(
        "SELECT count(*)=4 AND bool_and(p.prosecdef "
        "AND r.rolname='eaag_fp005_execution_owner' "
        "AND p.proconfig @> ARRAY['search_path=pg_catalog']) "
        "FROM pg_proc p JOIN pg_roles r ON r.oid=p.proowner "
        "WHERE p.pronamespace='governance'::regnamespace AND p.proname IN "
        "('fp005_execute_organization_create','fp005_execute_organization_update',"
        "'fp005_execute_workspace_create','fp005_execute_workspace_update')"
    )).scalar_one()
    if definer is not True:
        raise FinalLabError("Final management definer contract mismatch")
    audit_count = connection.execute(text(
        "SELECT count(*) FROM audit.events e LEFT JOIN audit.outbox o "
        "USING(audit_event_id) WHERE o.audit_event_id IS NULL"
    )).scalar_one()
    if int(audit_count) != 0:
        raise FinalLabError("Final canonical Audit/outbox linkage mismatch")
    chain_state = connection.execute(text(
        "SELECT s.head_sequence IS NOT DISTINCT FROM e.sequence "
        "AND s.head_digest IS NOT DISTINCT FROM e.integrity_digest "
        "FROM audit.platform_chain_state s LEFT JOIN LATERAL ("
        "SELECT e1.sequence,e1.integrity_digest FROM audit.events e1 "
        "WHERE e1.scope_type='platform' AND e1.organization_id IS NULL "
        "AND e1.workspace_id IS NULL ORDER BY e1.sequence DESC LIMIT 1"
        ") e ON true WHERE s.singleton"
    )).scalar_one()
    if chain_state is not True:
        raise FinalLabError("Final platform Audit chain state mismatch")
    ready = connection.execute(text(
        "SELECT organization.fp005_management_allowed()"
    )).scalar_one()
    if ready is not True:
        raise FinalLabError("Final management readiness predicate false")
    return cluster_id, ledger, roles, rls, constraints


def _verify_identity_history_entry(config_value):
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import URL

    values = json.loads(lab.STATE.read_bytes())
    engine = create_engine(URL.create(
        "postgresql+psycopg", username="eaag_s03_identity",
        password=values["identity"], host=config_value["host"],
        port=config_value["port"], database=config_value["database"],
    ), echo=False, hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as connection:
            bound = connection.execute(text(
                "SELECT upper_sequence,upper_digest "
                "FROM audit.fp005_platform_history_bound()"
            )).mappings().one()
            upper = int(bound["upper_sequence"])
            if upper == 0:
                rows = connection.execute(text(
                    "SELECT * FROM audit.fp005_platform_history_page(0,64,0)"
                )).mappings().all()
                if rows or bound["upper_digest"] is not None:
                    raise FinalLabError("Empty platform history contract mismatch")
            connection.rollback()
            return {"emptyHistoryChecked": upper == 0, "upperSequence": upper}
    finally:
        engine.dispose()


def verify_clean_install():
    config_value = verify_profile()
    attestation = verify_docker_attestation()
    e = lab.engine()
    try:
        with e.connect() as connection:
            lab.verify_db(connection)
            cluster_id, ledger, roles, rls, constraints = _verify_database_contract(
                connection,
            )
        history_entry = _verify_identity_history_entry(config_value)
        return {
            "profile": "final-fp005-v1", "verified": True,
            "clusterId": cluster_id, "ledger": ledger,
            "database": config_value["database"], "marker": config_value["marker"],
            "roles": roles, "rlsReadiness": rls, "constraints": constraints,
            "attestation": attestation,
            "identityHistoryEntry": history_entry,
            "graphHeads": _graph_heads(),
            "migrationSourceHashes": _source_hashes(),
            "verifiedHistoricalSources": adapter.verify_historical_sources(ROOT),
            "productionAllowed": False,
        }
    finally:
        e.dispose()


def inspect():
    from sqlalchemy import text

    config_value = verify_profile()
    e = lab.engine()
    try:
        with e.connect() as connection:
            lab.verify_db(connection)
            return {
                "profile": "final-fp005-v1",
                "clusterId": connection.execute(text(
                    "SELECT system_identifier::text FROM pg_control_system()"
                )).scalar_one(),
                "ledger": connection.execute(text(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                )).scalars().all(),
                "database": config_value["database"], "marker": config_value["marker"],
                "productionAllowed": False,
            }
    finally:
        e.dispose()


def preserve_evidence(confirmation):
    _require_token("preserve", confirmation)
    verified = verify_clean_install()
    payload = {
        "stage": "FINAL_FP005_CLEAN_INSTALL_EVIDENCE",
        "status": "CLEAN_INSTALL_VERIFIED_PENDING_TESTS_AND_OWNER_ACCEPTANCE",
        "verification": verified,
        "candidateSha256": _candidate_sha(),
        "candidateManifestSha256": _candidate_sha(),
        "productionAllowed": False,
    }
    path = _archive_write(EVIDENCE_DIR / "clean-install-evidence.json", payload)
    return {"profile": "final-fp005-v1", "evidence": path, "productionAllowed": False}


def run_tests(confirmation):
    _require_token("run-tests", confirmation)
    verify_profile()
    verified = verify_clean_install()
    from fp005_capability_fixture import MANIFEST_FILENAME

    manifest = lab.STATE.parent / MANIFEST_FILENAME
    if manifest.exists():
        raise FinalLabError("Fixture manifest present before final tests")
    env = fp005_bootstrap.child_environment(extra={
        "EAAG_ENG_LAB_PROFILE": "final-fp005-v1",
        "EAAG_ENG_LAB_RUN": "owned-fp005-s06",
        "EAAG_FP004_RUN_POSTGRESQL": "0",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    })
    command = fp005_bootstrap.python_command(
        "-m", "pytest", "-p", "no:cacheprovider",
        "-p", "fp005_final_profile_plugin", "tests/eng_lab", "-q",
    )
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900, check=False,
    )
    manifest_absent = not manifest.exists()
    evidence = {
        "profile": "final-fp005-v1", "command": command, "cwd": str(ROOT),
        "exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
        "verification": verified, "fixtureManifestAbsentAfter": manifest_absent,
        "candidateSha256": _candidate_sha(), "productionAllowed": False,
    }
    path = _archive_write(EVIDENCE_DIR / "clean-install-results.json", evidence)
    if result.returncode or not manifest_absent:
        raise FinalLabError("Final lab tests failed or fixture cleanup incomplete")
    return {"profile": "final-fp005-v1", "cleanInstallTestsPassed": True,
            "evidence": path, "productionAllowed": False}


def destroy(confirmation):
    from sqlalchemy import text

    _require_token("destroy", confirmation)
    config_value = verify_profile()
    if not lab.STATE.is_file():
        raise FinalLabError("Final lab state missing")
    attestation = verify_docker_attestation()
    e = lab.engine()
    try:
        with e.connect() as connection:
            lab.verify_db(connection)
            ledger = connection.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            if ledger not in ALLOWED_LEDGERS:
                raise FinalLabError("Unexpected final lab ledger; preserve resources")
    finally:
        e.dispose()
    verify_docker_attestation()
    lab.docker("stop", config_value["container"])
    lab.docker("rm", config_value["container"])
    labels = json.loads(lab.docker(
        "volume", "inspect", "--format", "{{json .Labels}}", config_value["volume"],
    ))
    if labels.get("eaag.owner") != config_value["ownerLabel"]:
        raise FinalLabError("Final volume ownership mismatch; not removed")
    lab.docker("volume", "rm", config_value["volume"])
    lab.STATE.unlink()
    if lab.PRIVATE.is_dir():
        lab.PRIVATE.rmdir()
    return {
        "profile": "final-fp005-v1", "destroyed": True,
        "attestation": attestation, "productionAllowed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=[
        "preflight", "create", "initialize", "migrate", "advance", "verify",
        "inspect", "preserve", "run-tests", "destroy",
    ])
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        actions = {
            "preflight": lambda: preflight(),
            "create": lambda: create(args.confirm),
            "initialize": lambda: initialize(args.confirm),
            "migrate": lambda: migrate(args.confirm),
            "advance": lambda: advance(args.confirm),
            "verify": lambda: verify_clean_install(),
            "inspect": lambda: inspect(),
            "preserve": lambda: preserve_evidence(args.confirm),
            "run-tests": lambda: run_tests(args.confirm),
            "destroy": lambda: destroy(args.confirm),
        }
        result = actions[args.action]()
        print(json.dumps(result))
        return 0
    except Exception as error:
        print(json.dumps({
            "profile": "final-fp005-v1", "failed": True,
            "errorType": type(error).__name__,
            "reason": str(error) if isinstance(
                error, FinalLabError | adapter.AdapterError,
            ) else None,
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
