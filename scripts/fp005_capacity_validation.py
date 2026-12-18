"""Owner-only isolated capacity target orchestration (historical + post-4096).

Uses only capacity-fp005-v1's unique container/volume/port/database/marker/
provisioner/cluster identity. It never touches the retained lab or final lab.
Each destructive or provisioning action requires its exact token and phases do
not auto-advance.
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
final_lab = importlib.import_module("fp005_final_lab")
profiles.apply_profile(lab, "capacity-fp005-v1")
adapter = importlib.import_module("fp005_migration_adapter")
support = importlib.import_module("fp005_capacity_support")

EVIDENCE_DIR = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-capacity-evidence"
RETAINED_CLUSTER = "7720300443366457382"
CAPACITY_TOKEN = "CAP19-CAPACITY-MIGRATION-001"
TOKENS = {
    "create": "CREATE-CAPACITY-FP005-LAB-001",
    "initialize": "INITIALIZE-CAPACITY-FP005-LAB-001",
    "migrate007": "MIGRATE-CAPACITY-FP005-TO-007-001",
    "historical": "HISTORICAL-CAPACITY-CHARACTERIZATION-001",
    "migrate008": "MIGRATE-CAPACITY-FP005-TO-008-001",
    "post": "CAPACITY-MIGRATION-VALIDATION-001",
    "organization": "ORGANIZATION-CAPACITY-VALIDATION-001",
    "destroy": "DESTROY-CAPACITY-FP005-LAB-001",
}
TOKENS["preflight"] = None
ALLOWED_LEDGERS = [
    ["s072_001"], ["fp005_003"], ["fp005_004"], ["fp005_005"],
    ["fp005_006"], ["fp005_007"], ["fp005_008"],
]


class CapacityError(RuntimeError):
    pass


def _candidate_sha():
    return hashlib.sha256(
        (ROOT / "docs/fp005-publication-candidate.json").read_bytes()
    ).hexdigest()


def _archive_write(name, payload):
    import uuid

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE_DIR / name
    if path.exists():
        path.rename(EVIDENCE_DIR / f"{path.stem}-{uuid.uuid4().hex}.json")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return str(path)


def verify_profile():
    config = lab.CONFIG
    if lab.PROFILE != "capacity-fp005-v1":
        raise CapacityError("Capacity profile pin missing")
    retained, retained_private = profiles.load_profile(
        "retained-fp005-v1", local_app_data=os.environ["LOCALAPPDATA"],
    )
    for key in ("container", "volume", "ownerLabel", "port", "database", "marker",
                "provisioner"):
        if config.get(key) == retained.get(key):
            raise CapacityError("Capacity profile collides with retained identity")
    if (
        config["host"] != "127.0.0.1" or config["port"] != 55488
        or config["database"] != "eaag_fp005_capacity_controlled"
        or config["marker"] != "eaag-fp005-capacity-controlled-synthetic-only-v1"
        or config["provisioner"] != "fp005_capacity_provisioner"
        or config["serverVersion"] != 170007
        or config["productionAllowed"] is not False
        or lab.STATE == retained_private / "lab.json"
    ):
        raise CapacityError("Capacity profile identity verification failed")
    return config


def _require_token(action, confirmation):
    expected = TOKENS.get(action)
    if expected is not None and confirmation != expected:
        raise CapacityError("Explicit capacity confirmation token required")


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
    image = lab.docker("inspect", "--format", "{{.Config.Image}}", config["container"])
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
        or image_id != adapter.EXPECTED_IMAGE_DIGEST
        or adapter.EXPECTED_REPO_DIGEST not in digests
    ):
        raise CapacityError("Capacity Docker target attestation mismatch")
    return {
        "container": config["container"], "volume": config["volume"],
        "ownerLabel": config["ownerLabel"], "image": image_id,
        "repoDigest": adapter.EXPECTED_REPO_DIGEST,
        "loopback": f"{config['host']}:{config['port']}",
    }


def preflight():
    config = verify_profile()
    if lab.STATE.exists() or lab.PRIVATE.exists():
        raise CapacityError("Capacity state exists; preserve and verify")
    names = set(lab.docker("ps", "-a", "--format", "{{.Names}}").splitlines())
    volumes = set(lab.docker("volume", "ls", "--format", "{{.Name}}").splitlines())
    if config["container"] in names or config["volume"] in volumes:
        raise CapacityError("Capacity resource name collision")
    image = lab.docker("image", "inspect", "--format", "{{.Id}}", config["image"])
    if image != adapter.EXPECTED_IMAGE_DIGEST or adapter.EXPECTED_REPO_DIGEST not in (
        json.loads(lab.docker("image", "inspect", "--format", "{{json .RepoDigests}}",
                              image))
    ):
        raise CapacityError("Reviewed PostgreSQL image mismatch")
    with socket.socket() as listener:
        listener.bind((config["host"], config["port"]))
    return {"preflight": True, "profile": "capacity-fp005-v1",
            "port": config["port"], "productionAllowed": False}


def create(confirmation):
    _require_token("create", confirmation)
    preflight()
    created = lab.start()
    attestation = verify_docker_attestation()
    e = lab.engine()
    try:
        with e.connect() as c:
            lab.verify_db(c, marked=False)
            cluster = c.execute(__import__("sqlalchemy").text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one()
        if cluster == RETAINED_CLUSTER:
            raise CapacityError("Capacity cluster unexpectedly equals retained")
        values = json.loads(lab.STATE.read_bytes())
        values["clusterId"] = cluster
        lab.STATE.write_text(json.dumps(values), encoding="utf-8")
    finally:
        e.dispose()
    return {"profile": "capacity-fp005-v1", "created": created,
            "clusterId": cluster, "attestation": attestation,
            "productionAllowed": False}


def _cluster_id():
    values = json.loads(lab.STATE.read_bytes())
    cluster = values.get("clusterId")
    if not isinstance(cluster, str) or not cluster.isdigit() or (
        cluster == RETAINED_CLUSTER
    ):
        raise CapacityError("Capacity cluster identity unavailable")
    return cluster


def initialize(confirmation):
    _require_token("initialize", confirmation)
    config = verify_profile()
    verify_docker_attestation()
    if not lab.STATE.is_file():
        raise CapacityError("Capacity lab state missing")
    e = lab.engine()
    try:
        with e.begin() as connection:
            final_lab._initialize_base(connection, config)
            ledger = connection.execute(__import__("sqlalchemy").text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            if ledger != ["s072_001"]:
                raise CapacityError("Capacity base ledger mismatch")
    finally:
        e.dispose()
    return {"profile": "capacity-fp005-v1", "initializedBase": True,
            "ledger": ["s072_001"], "clusterId": _cluster_id(),
            "productionAllowed": False}


def _migrate_to(target_revision, confirmation):
    config = verify_profile()
    verify_docker_attestation()
    cluster = _cluster_id()
    e = lab.engine()
    try:
        with e.begin() as connection:
            result = adapter.apply_chain(
                connection, profile_name="capacity-fp005-v1", config=config,
                attestation=verify_docker_attestation(),
                expected_cluster_id=cluster, retained_cluster_id=RETAINED_CLUSTER,
                authorization_token=adapter.AUTHORIZATION_TOKEN,
                target_revision=target_revision, root=ROOT,
            )
    finally:
        e.dispose()
    return {"profile": "capacity-fp005-v1", "migrated": True,
            "result": result, "productionAllowed": False}


def migrate007(confirmation):
    _require_token("migrate007", confirmation)
    return _migrate_to("fp005_007", confirmation)


def migrate008(confirmation):
    _require_token("migrate008", confirmation)
    verify_profile()
    verify_docker_attestation()
    admin_before = lab.engine()
    try:
        before = support.history_audit_snapshot(admin_before, lab.verify_db)
    finally:
        admin_before.dispose()
    result = _migrate_to("fp005_008", confirmation)
    admin = lab.engine()
    try:
        after_prefix = support.history_audit_snapshot(
            admin, lab.verify_db, max_sequence=before["maxSequence"],
        )
        after_full = support.history_audit_snapshot(admin, lab.verify_db)
    finally:
        admin.dispose()
    preserved = all(
        after_prefix[key] == before[key]
        for key in ("eventsCount", "maxSequence", "eventsSha256",
                    "outboxCount", "outboxSha256")
    )
    if not preserved:
        raise CapacityError("Historical Audit/outbox prefix was not preserved")
    evidence = {
        "stage": "CAPACITY_MIGRATION_FP005_007_TO_008",
        "status": "MIGRATION_AND_HISTORICAL_PREFIX_PRESERVED",
        "migration": result, "auditBefore": before,
        "auditAfterPrefix": after_prefix, "auditAfterFull": after_full,
        "historicalPrefixPreserved": preserved,
        "candidateSha256": _candidate_sha(),
        "productionAllowed": False,
    }
    path = _archive_write("capacity-migration-results.json", evidence)
    return {"profile": "capacity-fp005-v1", "migrated": True,
            "historicalPrefixPreserved": preserved, "evidence": path,
            "productionAllowed": False}


def _run_pytest(action, confirmation, path, filename):
    _require_token(action, confirmation)
    verify_profile()
    expected_ledger = "fp005_007" if action == "historical" else "fp005_008"
    env = fp005_bootstrap.child_environment(extra={
        "EAAG_ENG_LAB_PROFILE": "capacity-fp005-v1",
        "EAAG_ENG_LAB_RUN": "owned-fp005-s06",
        "EAAG_EXPECTED_LEDGER": expected_ledger,
        "EAAG_FINAL_FP005_CAPACITY_RUN": CAPACITY_TOKEN,
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    })
    command = fp005_bootstrap.python_command(
        "-m", "pytest", "-p", "no:cacheprovider",
        "-p", "fp005_final_profile_plugin", path, "-q",
    )
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True,
        timeout=1200, check=False,
    )
    evidence = {
        "stage": action.upper(), "profile": "capacity-fp005-v1",
        "target": verify_docker_attestation(), "clusterId": _cluster_id(),
        "command": command, "exitCode": result.returncode,
        "stdout": result.stdout, "stderr": result.stderr,
        "candidateSha256": _candidate_sha(),
        "productionAllowed": False,
    }
    evidence_path = _archive_write(filename, evidence)
    if result.returncode:
        raise CapacityError("Capacity phase failed; stop and return evidence")
    return {"profile": "capacity-fp005-v1", "exitCode": 0,
            "evidence": evidence_path, "productionAllowed": False}


def historical(confirmation):
    return _run_pytest(
        "historical", confirmation,
        "tests/final_lab/test_fp005_historical_capacity.py",
        "historical-capacity-results.json",
    )


def post(confirmation):
    return _run_pytest(
        "post", confirmation,
        "tests/final_lab/test_fp005_post_capacity.py",
        "capacity-migration-validation-results.json",
    )


def organization(confirmation):
    result = _run_pytest(
        "organization", confirmation,
        "tests/final_lab/test_fp005_capacity.py",
        "organization-capacity-results.json",
    )
    return result


def destroy(confirmation):
    _require_token("destroy", confirmation)
    config = verify_profile()
    if not lab.STATE.is_file():
        raise CapacityError("Capacity lab state missing")
    verify_docker_attestation()
    e = lab.engine()
    try:
        with e.connect() as c:
            lab.verify_db(c)
            ledger = c.execute(__import__("sqlalchemy").text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            if ledger not in ALLOWED_LEDGERS:
                raise CapacityError("Unexpected capacity ledger; preserve resources")
    finally:
        e.dispose()
    verify_docker_attestation()
    lab.docker("stop", config["container"])
    lab.docker("rm", config["container"])
    labels = json.loads(lab.docker(
        "volume", "inspect", "--format", "{{json .Labels}}", config["volume"],
    ))
    if labels.get("eaag.owner") != config["ownerLabel"]:
        raise CapacityError("Capacity volume ownership mismatch; not removed")
    lab.docker("volume", "rm", config["volume"])
    lab.STATE.unlink()
    if lab.PRIVATE.is_dir():
        lab.PRIVATE.rmdir()
    return {"profile": "capacity-fp005-v1", "destroyed": True,
            "productionAllowed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=[
        "preflight", "create", "initialize", "migrate007", "historical",
        "migrate008", "post", "organization", "destroy",
    ])
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        actions = {
            "preflight": lambda: preflight(),
            "create": lambda: create(args.confirm),
            "initialize": lambda: initialize(args.confirm),
            "migrate007": lambda: migrate007(args.confirm),
            "historical": lambda: historical(args.confirm),
            "migrate008": lambda: migrate008(args.confirm),
            "post": lambda: post(args.confirm),
            "organization": lambda: organization(args.confirm),
            "destroy": lambda: destroy(args.confirm),
        }
        print(json.dumps(actions[args.action]()))
        return 0
    except Exception as error:
        print(json.dumps({
            "profile": "capacity-fp005-v1", "failed": True,
            "errorType": type(error).__name__,
            "reason": str(error) if isinstance(
                error, CapacityError | adapter.AdapterError,
            ) else None,
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
