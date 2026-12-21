"""VAL-AD-001 validation ownership/evidence contracts. No effects on import.

This module deliberately has no Docker/SQL implementation. Effect adapters must
prove the closed resource set before acting, and preserve evidence independently
of resource disposal. Product runtime composition does not import this module.
"""
import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

SCOPE = "isolated-integration-v1"
AUTHORIZATION = "ORG-R05-H02-OWNER-AUTH-001"
RETAINED_CLUSTER = "7720967072081985574"
FORBIDDEN_PORTS = {55485, 55486, 55487, 55488, 55489, 8765}
STATES = (
    "VALIDATION_ENVIRONMENT_PLANNED", "VALIDATION_ENVIRONMENT_CREATED",
    "VALIDATION_TARGET_ATTESTED", "VALIDATION_PREDECESSOR_READY",
    "VALIDATION_FIXTURES_PROVISIONED", "VALIDATION_MIGRATION_VERIFIED",
    "VALIDATION_BEHAVIORAL_PARITY_PASSED", "VALIDATION_EVIDENCE_SEALED",
    "VALIDATION_CLEANUP_COMPLETED",
)
FAILURE_STATES = {"VALIDATION_FAILED", "VALIDATION_CLEANUP_PENDING"}
FROZEN = {
    "acc01_003_organization_hierarchy.sql": "d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067",
    "acc01_004_workspace_initial_administration.sql": "4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0",
    "acc01_005_principal_discovery.sql": "dfdd012e1865268636c2f039c3db3ec811c1a91ddb44ead2bac0281812ce776d",
}


class ValidationRejected(Exception):
    """Public diagnostics are fixed categories, never external exception text."""


def require(condition, category):
    if not condition:
        raise ValidationRejected(category)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def candidate_identity(root):
    """Byte identity only; not executable validation or engineering acceptance."""
    root = Path(root)
    manifest = root / "docs/acc01-org-source-delta.json"
    value = json.loads(manifest.read_text("utf-8"))
    for row in value["changedFiles"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts, "candidate-path")
        path = root / relative
        require(path.is_file() and not path.is_symlink(), "candidate-file")
        require(path.stat().st_size == row["afterBytes"], "candidate-size")
        require(sha256(path) == row["afterSha256"], "candidate-hash")
    for row in value["preservedFiles"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts, "preserved-path")
        require(sha256(root / relative) == row["sha256"], "preserved-hash")
    for name, digest in FROZEN.items():
        require(sha256(root / "deployments/local/acc01/migrations" / name) == digest,
                "frozen-migration")
    return sha256(manifest)


def plan(candidate, image):
    require(re.fullmatch(r"[a-f0-9]{64}", candidate) is not None, "candidate-format")
    require(re.fullmatch(r"postgres@sha256:[a-f0-9]{64}", image) is not None, "image-format")
    nonce = uuid4().hex
    run = "nexus-val-" + nonce
    return {
        "schemaVersion": SCOPE, "authorization": AUTHORIZATION,
        "runId": run, "project": run, "database": "nexus_val_" + nonce,
        "marker": "nexus-validation:" + run, "candidateSha256": candidate,
        "image": image, "state": STATES[0], "events": [],
        "resources": {
            "container": {"name": run + "-postgres-1", "id": None},
            "volume": {"name": run + "_postgres_data", "id": None},
            "network": {"name": run + "_isolated", "id": None},
        },
        "clusterId": None, "port": None, "productionAllowed": False,
    }


def validate_plan(value):
    run = value.get("runId", "")
    require(re.fullmatch(r"nexus-val-[a-f0-9]{32}", run) is not None, "run-identity")
    require(value.get("schemaVersion") == SCOPE
            and value.get("authorization") == AUTHORIZATION, "ownership-contract")
    require(value.get("project") == run, "project-identity")
    nonce = run.removeprefix("nexus-val-")
    require(value.get("database") == "nexus_val_" + nonce, "database-identity")
    require(value.get("marker") == "nexus-validation:" + run, "marker-identity")
    require(re.fullmatch(r"[a-f0-9]{64}", value.get("candidateSha256", "")) is not None,
            "candidate-format")
    require(re.fullmatch(r"postgres@sha256:[a-f0-9]{64}", value.get("image", "")) is not None,
            "image-format")
    require(value.get("productionAllowed") is False, "production-boundary")
    require(value.get("state") in (*STATES, *FAILURE_STATES), "state")
    require(isinstance(value.get("events"), list), "event-history")
    expected = {"container": run + "-postgres-1", "volume": run + "_postgres_data",
                "network": run + "_isolated"}
    require(set(value.get("resources", {})) == set(expected), "resource-set")
    for kind, name in expected.items():
        require(value["resources"][kind].get("name") == name, "resource-name")
    return value


def labels(value):
    validate_plan(value)
    return {"nexus.validation.scope": SCOPE, "nexus.validation.run": value["runId"],
            "nexus.validation.candidate": value["candidateSha256"],
            "com.docker.compose.project": value["project"]}


def verify_resource(value, kind, observed, *, allow_bind=False):
    """Accept normalized docker inspect facts, never list/substring matches."""
    validate_plan(value)
    require(kind in value["resources"], "resource-kind")
    expected = value["resources"][kind]
    require(observed.get("name") == expected["name"], "resource-name")
    require(all(observed.get("labels", {}).get(k) == v for k, v in labels(value).items()),
            "resource-labels")
    identifier = observed.get("id")
    require(isinstance(identifier, str) and bool(identifier), "resource-id")
    if expected["id"] is None:
        require(allow_bind and value["state"] == STATES[0], "resource-unbound")
    else:
        require(identifier == expected["id"], "resource-id")
    return identifier


def attest(value, observed, *, fresh=False):
    validate_plan(value)
    require(observed.get("database") == value["database"], "target-database")
    require(observed.get("sessionUser") == "nexus_validation_owner"
            and observed.get("currentUser") == "nexus_validation_owner", "target-identity")
    require(observed.get("host") == "127.0.0.1", "target-loopback")
    port = observed.get("port")
    require(type(port) is int and 1024 <= port <= 65535
            and port not in FORBIDDEN_PORTS, "target-port")
    require(value["port"] == port, "target-port")
    cluster = observed.get("clusterId", "")
    require(re.fullmatch(r"[0-9]{16,24}", cluster) is not None
            and cluster not in {RETAINED_CLUSTER, "7720300443366457382"}, "target-cluster")
    if value["clusterId"] is not None:
        require(value["clusterId"] == cluster, "target-cluster")
    require(observed.get("serverVersion") == 170007, "target-version")
    if fresh:
        require(value["state"] == STATES[1] and value["clusterId"] is None
                and observed.get("marker") is None, "fresh-target-marker")
    else:
        require(observed.get("marker") == value["marker"], "target-marker")
    return cluster


def verify_runtime(observed):
    require(observed.get("sessionUser") == "eaag_s03_identity"
            and observed.get("currentUser") == "eaag_s03_identity", "runtime-identity")
    for flag in ("superuser", "bypassRls", "inherit", "createRole", "createDb", "replication",
                 "memberships", "tenantTableAccess", "fixturePrivileges"):
        require(observed.get(flag) is False, "runtime-envelope")


def advance(value, state, result):
    validate_plan(value)
    require(isinstance(result, dict) and result.get("passed") is True, "step-result")
    current = value["state"]
    require(current in STATES and STATES.index(current) + 1 < len(STATES), "state-transition")
    require(state == STATES[STATES.index(current) + 1], "state-transition")
    value["events"].append({"state": state, "passed": True})
    value["state"] = state


def require_sealed(value, candidate):
    validate_plan(value)
    require(value["candidateSha256"] == candidate, "evidence-candidate")
    require(value["state"] in (STATES[7], STATES[8]), "evidence-incomplete")
    require(re.fullmatch(r"[0-9]{16,24}", value.get("clusterId") or "") is not None
            and value["clusterId"] not in {RETAINED_CLUSTER, "7720300443366457382"},
            "evidence-target")
    require(type(value.get("port")) is int and value["port"] not in FORBIDDEN_PORTS
            and 1024 <= value["port"] <= 65535, "evidence-endpoint")
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", value.get("imageId", "")) is not None,
            "evidence-image")
    require(all(row.get("id") for row in value["resources"].values()), "evidence-resources")
    require(value.get("suite") == "r02" and value.get("result", {}).get("passed") is True,
            "behavioral-evidence")
    result = value["result"]
    require(result.get("principalCases", 0) >= 24
            and result.get("timezoneOffsetInstants") == 2
            and result.get("denialCases", 0) >= 8, "behavioral-coverage")
    for key in ("runtimeIdentity", "securityEnvelope", "preservation", "migrationInventory",
                "fixtureLifecycle", "timezoneParity"):
        require(result.get(key) is True, "behavioral-evidence")
    require([e["state"] for e in value["events"][:7]] == list(STATES[1:8]),
            "evidence-history")
    require(all(e.get("passed") is True for e in value["events"][:7]), "evidence-history")


def cleanup_preflight(value, observations, *, evidence_preserved):
    validate_plan(value)
    require(evidence_preserved is True, "cleanup-evidence")
    require(set(observations) == set(value["resources"]), "cleanup-resource-set")
    for kind, observed in observations.items():
        verify_resource(value, kind, observed)
    require(value["clusterId"] is not None and value["clusterId"] != RETAINED_CLUSTER,
            "cleanup-attestation")
    return tuple(value["resources"][k]["id"] for k in ("container", "volume", "network"))


def persist(path, value):
    """Atomic replacement of a caller-owned evidence file; reject symlink targets."""
    path = Path(path)
    require(not path.is_symlink() and path.parent.is_dir(), "evidence-path")
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            import os
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()
