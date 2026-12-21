"""Cleanup-only recovery for the single Owner-identified H02 failed topology.

No schema/fixture migration or topology repair. Authentication uses TCP inside
the exact owned container, not a local trusted Unix socket. SQL is read-only.
"""
import json
import re
import subprocess

from isolated_validation import (
    RETAINED_CLUSTER, ValidationRejected, persist, require, validate_plan, verify_resource,
)
from isolated_validation_docker import docker, inspect, verify_topology

LEGACY_RUN = "nexus-val-df660b753b7f4bcd9da08ce85719825c"
LEGACY_CANDIDATE = "f0de2845794cf108f39af1e124ffefff9320386ac77fe0479ddd42a2149ae30e"
LEGACY_MODE = "legacy-internal-container-local-readonly"
SQL = """
BEGIN READ ONLY;
SELECT json_build_object(
 'database',current_database(),'sessionUser',session_user,'currentUser',current_user,
 'clusterId',(SELECT system_identifier::text FROM pg_control_system()),
 'serverVersion',current_setting('server_version_num')::integer,
 'serverPort',current_setting('port')::integer,
 'clientAddress',host(inet_client_addr()),
 'readOnly',current_setting('transaction_read_only'),
 'marker',(SELECT shobj_description(oid,'pg_database') FROM pg_database
           WHERE datname=current_database()),
 'empty',NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname IN
    ('identity','organization','governance','audit','s02_migrations','acc01_target')),
 'scramHostOnly',NOT EXISTS(SELECT 1 FROM pg_hba_file_rules
    WHERE error IS NOT NULL OR (type IN ('host','hostssl','hostnossl')
                               AND auth_method IS DISTINCT FROM 'scram-sha-256'))
);
ROLLBACK;
"""
# No password in argv, Docker env overrides, SQL parameters, stdout or evidence.
# Bootstrap is read only inside the existing container's secret mount.
COMMAND = (
    'export PGPASSWORD="$(cat /run/secrets/bootstrap)" || exit 1; '
    'export PGCONNECT_TIMEOUT=5 PGPASSFILE=/dev/null '
    'PGOPTIONS="-c default_transaction_read_only=on"; '
    'exec psql -X -qAt --no-password -v ON_ERROR_STOP=1 '
    '-h 127.0.0.1 -p 5432 -U nexus_validation_owner -d "$1"'
)


def legacy_identity(value):
    validate_plan(value)
    require(value["runId"] == LEGACY_RUN
            and value["candidateSha256"] == LEGACY_CANDIDATE, "legacy-identity")
    require(value["state"] in ("VALIDATION_FAILED", "VALIDATION_CLEANUP_PENDING"),
            "legacy-state")
    require(value["port"] is None, "legacy-port-topology")
    require(all(row.get("id") for row in value["resources"].values()), "legacy-unbound-resource")


def observe_legacy(value):
    legacy_identity(value)
    observed = {kind: inspect(kind, row["id"]) for kind, row in value["resources"].items()}
    for kind, row in observed.items():
        verify_resource(value, kind, row)
    raw = observed["container"]["raw"]
    require(raw["State"]["Running"] is True
            and raw["State"].get("Health", {}).get("Status") == "healthy", "legacy-container")
    require(raw["Config"]["Image"] == value["image"], "image-reference")
    if value.get("imageId") is not None:
        require(raw["Image"] == value["imageId"], "image-identity")
    image = json.loads(docker("image", "inspect", raw["Image"]))
    require(len(image) == 1 and value["image"] in image[0]["RepoDigests"], "image-digest")
    verify_topology(value, observed, legacy=True)
    require({m["Destination"] for m in raw["Mounts"]} ==
            {"/var/lib/postgresql/data", "/run/secrets/bootstrap"}, "legacy-mount-set")
    return observed


def verify_local_identity(value, row):
    require(row.get("database") == value["database"]
            and row.get("sessionUser") == "nexus_validation_owner"
            and row.get("currentUser") == "nexus_validation_owner", "legacy-sql-identity")
    require(row.get("serverVersion") == 170007 and row.get("serverPort") == 5432
            and row.get("clientAddress") == "127.0.0.1"
            and row.get("readOnly") == "on"
            and row.get("scramHostOnly") is True, "legacy-sql-envelope")
    require(row.get("empty") is True and row.get("marker") is None, "legacy-not-empty")
    cluster = row.get("clusterId", "")
    require(re.fullmatch(r"[0-9]{16,24}", cluster) is not None
            and cluster not in (RETAINED_CLUSTER, "7720300443366457382"), "legacy-cluster")
    require(value["clusterId"] in (None, cluster), "legacy-cluster")
    return cluster


def attest_legacy(value, directory):
    observed = observe_legacy(value)
    container_id = value["resources"]["container"]["id"]
    try:
        result = subprocess.run(
            ["docker", "exec", "-i", container_id, "sh", "-c", COMMAND,
             "legacy-readonly-attestation", value["database"]],
            input=SQL, capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        raise ValidationRejected("target-connectivity") from None
    require(result.returncode == 0, "target-connectivity")
    try:
        row = json.loads(result.stdout)
    except (ValueError, TypeError):
        raise ValidationRejected("legacy-sql-output") from None
    require(isinstance(row, dict), "legacy-sql-output")
    cluster = verify_local_identity(value, row)
    # Recheck Docker ownership/topology after SQL, before persisting a proof.
    observe_legacy(value)
    proof = {
        "runId": value["runId"], "candidateSha256": value["candidateSha256"],
        "resources": value["resources"], "clusterId": cluster,
        "imageId": observed["container"]["raw"]["Image"],
        "connectivityMode": LEGACY_MODE, "authenticatedTcp": True, "readOnly": True,
        "emptyDatabase": True, "sessionUser": "nexus_validation_owner",
        "currentUser": "nexus_validation_owner", "portPublished": False,
        "validationPassed": False,
    }
    persist(directory / "legacy-attestation.json", proof)
    value["clusterId"] = cluster
    value["imageId"] = proof["imageId"]
    value["legacyRecovery"] = LEGACY_MODE
    persist(directory / "ownership.json", value)
