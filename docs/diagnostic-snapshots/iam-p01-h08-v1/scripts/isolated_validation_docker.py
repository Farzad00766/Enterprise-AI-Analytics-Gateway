"""Owner-invoked Docker adapter for VAL-AD-001. No import-time effects.

Never use compose down/prune: disposal is by previously bound exact identifiers.
All external process output stays private; only fixed diagnostic categories leave
this adapter. A startup failure with no positive SQL attestation is retained as
cleanup-pending rather than guessed safe to delete.
"""
import json
import os
import subprocess
from pathlib import Path

from isolated_validation import (
    FORBIDDEN_PORTS, SCOPE, ValidationRejected, cleanup_preflight, labels, persist,
    require, validate_plan, verify_resource,
)

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "deployments/validation/r02/compose.yaml"


def docker(*arguments, environment=None):
    try:
        result = subprocess.run(
            ["docker", *arguments], capture_output=True, text=True, timeout=180,
            env=environment, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        raise ValidationRejected("docker-operation") from None
    require(result.returncode == 0, "docker-operation")
    return result.stdout


def inspect(kind, name):
    command = {"container": ["container", "inspect"], "volume": ["volume", "inspect"],
               "network": ["network", "inspect"]}[kind]
    rows = json.loads(docker(*command, name))
    require(len(rows) == 1, "docker-inspect-count")
    row = rows[0]
    return {
        "name": row["Name"].lstrip("/"),
        "id": row.get("Id", row["Name"]),
        "labels": row.get("Labels") or row.get("Config", {}).get("Labels", {}),
        "raw": row,
    }


def no_collisions(value):
    """Listing failures are fatal, not interpreted as absence."""
    for kind in ("container", "volume", "network"):
        command = {"container": ["container", "ls", "-a"],
                   "volume": ["volume", "ls"], "network": ["network", "ls"]}[kind]
        rows = docker(*command, "--format", "{{json .}}").splitlines()
        names = {json.loads(row).get("Names", json.loads(row).get("Name")) for row in rows}
        require(value["resources"][kind]["name"] not in names, "resource-collision")
    for kind in ("container", "volume", "network"):
        command = {"container": ["container", "ls", "-a"],
                   "volume": ["volume", "ls"], "network": ["network", "ls"]}[kind]
        found = docker(*command, "--filter", "label=com.docker.compose.project=" + value["project"],
                       "--format", "{{json .}}").strip()
        require(not found, "project-collision")


def create(value, secret_directory):
    validate_plan(value)
    require(value["state"] == "VALIDATION_ENVIRONMENT_PLANNED", "create-state")
    no_collisions(value)
    secret_directory = Path(secret_directory).resolve()
    require(secret_directory.is_dir() and not secret_directory.is_symlink(), "credential-directory")
    require((secret_directory / "bootstrap").is_file()
            and not (secret_directory / "bootstrap").is_symlink(), "credential-file")
    # No retained config or credentials are loaded. Only explicitly named new keys.
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("COMPOSE_")}
    environment.update(
        NEXUS_VALIDATION_RUN_ID=value["runId"],
        NEXUS_VALIDATION_DATABASE=value["database"],
        NEXUS_VALIDATION_POSTGRES_IMAGE=value["image"],
        NEXUS_VALIDATION_CANDIDATE=value["candidateSha256"],
        NEXUS_VALIDATION_SECRET_DIR=str(secret_directory),
    )
    env_file = secret_directory.parent / "compose.env"
    require(env_file.is_file() and not env_file.is_symlink()
            and env_file.read_bytes() == b"", "compose-environment")
    try:
        docker("compose", "--env-file", str(env_file),
               "--project-name", value["project"], "--file", str(COMPOSE),
               "up", "--detach", "--wait", "--wait-timeout", "120", environment=environment)
    except ValidationRejected:
        raise ValidationRejected("docker-resource-creation") from None
    return bind_existing(value)


def bind_existing(value):
    """Explicit read-only recovery of a complete labeled resource set."""
    validate_plan(value)
    observations = {kind: inspect(kind, row["name"]) for kind, row in value["resources"].items()}
    for kind, row in observations.items():
        value["resources"][kind]["id"] = verify_resource(value, kind, row, allow_bind=True)
    raw = observations["container"]["raw"]
    require(raw["Config"]["Image"] == value["image"], "image-reference")
    require(raw["State"]["Running"] is True, "container-running")
    verify_topology(value, observations)
    value["port"] = published_port(raw)
    image = json.loads(docker("image", "inspect", raw["Image"]))[0]
    require(value["image"] in image["RepoDigests"], "image-digest")
    value["imageId"] = raw["Image"]
    return observations


def published_port(raw):
    ports = raw.get("NetworkSettings", {}).get("Ports") or {}
    bindings = ports.get("5432/tcp")
    require(bool(bindings), "port-publication-missing")
    require(set(ports) == {"5432/tcp"}, "published-port-set")
    require(isinstance(bindings, list) and len(bindings) == 1, "published-loopback")
    binding = bindings[0]
    require(isinstance(binding, dict) and binding.get("HostIp") == "127.0.0.1",
            "published-loopback")
    port = binding.get("HostPort")
    require(isinstance(port, str) and port.isascii() and port.isdecimal(), "published-loopback")
    number = int(port)
    require(1024 <= number <= 65535 and number not in FORBIDDEN_PORTS, "published-loopback")
    return number


def verify_topology(value, observed, *, legacy=False):
    raw = observed["container"]["raw"]
    network_name = value["resources"]["network"]["name"]
    require(raw.get("HostConfig", {}).get("NetworkMode") in
            (network_name, observed["network"]["id"]), "network-isolation")
    networks = raw.get("NetworkSettings", {}).get("Networks") or {}
    require(set(networks) == {network_name}, "network-set")
    network = observed["network"]["raw"]
    require(network.get("Driver") == "bridge"
            and network.get("Internal") is legacy, "network-topology")
    require(networks[network_name].get("NetworkID") == observed["network"]["id"],
            "network-set")
    require(set(network.get("Containers", {})) == {raw["Id"]}, "network-exclusive")
    mounts = [m for m in raw.get("Mounts", []) if m["Destination"] == "/var/lib/postgresql/data"]
    require(len(mounts) == 1 and mounts[0]["Type"] == "volume"
            and mounts[0]["Name"] == value["resources"]["volume"]["name"], "data-volume")
    if legacy:
        ports = raw.get("NetworkSettings", {}).get("Ports") or {}
        require(set(ports) <= {"5432/tcp"} and not ports.get("5432/tcp"), "legacy-port-topology")
    else:
        published_port(raw)


def failure_reason(error, step):
    """Closed vocabulary: never return arbitrary exception text."""
    category = str(error) if isinstance(error, ValidationRejected) else ""
    if category == "docker-resource-creation":
        return "DOCKER_RESOURCE_CREATION_FAILED"
    if category == "port-publication-missing":
        return "PORT_PUBLICATION_MISSING"
    if category in {"network-isolation", "network-set", "network-exclusive", "network-topology",
                    "legacy-port-topology", "published-port-set"}:
        return "UNEXPECTED_NETWORK_TOPOLOGY"
    if category == "published-loopback":
        return "INVALID_LOOPBACK_BINDING"
    if category == "target-connectivity":
        return "TARGET_CONNECTIVITY_FAILED"
    if isinstance(error, ValidationRejected):
        return "OWNERSHIP_ATTESTATION_FAILED"
    return "TARGET_CONNECTIVITY_FAILED" if step == "target-attestation" else "VALIDATION_OPERATION_FAILED"


def verify_all(value):
    validate_plan(value)
    observed = {kind: inspect(kind, row["name"]) for kind, row in value["resources"].items()}
    for kind, row in observed.items():
        verify_resource(value, kind, row)
    raw = observed["container"]["raw"]
    require(raw["Image"] == value["imageId"], "image-identity")
    require(raw["Config"]["Image"] == value["image"], "image-reference")
    require(raw["State"]["Running"] is True, "container-running")
    verify_topology(value, observed)
    require(published_port(raw) == value["port"], "published-loopback")
    return observed


def cleanup(value, evidence_path, attest_target, *, resource_observer=None, mode="published-loopback"):
    """No entrypoint may call this without a fresh independent SQL attestation."""
    archive = Path(evidence_path).with_name("cleanup-preflight.json")
    journal_path = Path(evidence_path).with_name("cleanup-journal.json")
    if journal_path.exists():
        require(not journal_path.is_symlink() and not archive.is_symlink(), "cleanup-journal-path")
        proof = json.loads(archive.read_text("utf-8"))
        journal = json.loads(journal_path.read_text("utf-8"))
        for record in (proof, journal):
            require(record["runId"] == value["runId"]
                    and record["candidateSha256"] == value["candidateSha256"]
                    and record["clusterId"] == value["clusterId"]
                    and record["resources"] == value["resources"], "cleanup-journal-identity")
            require(record.get("connectivityMode", "published-loopback") == mode,
                    "cleanup-connectivity-mode")
        require(proof.get("scope") == SCOPE, "cleanup-proof")
        identifiers = tuple(value["resources"][k]["id"] for k in ("container", "volume", "network"))
    else:
        observations = (resource_observer or verify_all)(value)
        attest_target()
        # Preserve positive SQL/resource proof before any destructive action.
        proof = {
            "runId": value["runId"], "candidateSha256": value["candidateSha256"],
            "clusterId": value["clusterId"], "state": value["state"],
            "resources": value["resources"], "scope": SCOPE,
            "connectivityMode": mode,
        }
        require(not archive.exists(), "cleanup-preflight-incomplete")
        persist(archive, proof)
        identifiers = cleanup_preflight(value, observations, evidence_preserved=archive.is_file())
        journal = {**proof, "completed": [], "intent": None}
        persist(journal_path, journal)
    container, volume, network = identifiers
    require(journal["completed"] in ([], ["container"], ["container", "volume"],
                                    ["container", "volume", "network"]), "cleanup-order")
    for kind, identifier in (("container", container), ("volume", volume), ("network", network)):
        if kind in journal["completed"]:
            continue
        # Successful list + exact identifier absence can resolve an interruption
        # after rm but before the completion record. No failure-as-absence.
        command = {"container": ["container", "ls", "-a", "--no-trunc"],
                   "volume": ["volume", "ls"], "network": ["network", "ls", "--no-trunc"]}[kind]
        entries = [json.loads(row) for row in docker(*command, "--format", "{{json .}}").splitlines()]
        present = any(identifier in (r.get("ID"), r.get("Name"), r.get("Names")) for r in entries)
        if not present:
            require(journal["intent"] == kind, "cleanup-missing-resource")
        else:
            observed = inspect(kind, identifier)
            verify_resource(value, kind, observed)
            if kind == "network":
                require(not observed["raw"]["Containers"], "cleanup-network-in-use")
            if kind == "volume":
                attached = docker("container", "ls", "-a", "--filter", "volume=" + identifier,
                                  "--format", "{{.ID}}")
                require(not attached.strip(), "cleanup-volume-in-use")
            journal["intent"] = kind
            persist(journal_path, journal)
            if kind == "container":
                docker("container", "stop", identifier)
                verify_resource(value, kind, inspect(kind, identifier))
            docker(kind, "rm", identifier)
        journal["completed"].append(kind)
        journal["intent"] = None
        persist(journal_path, journal)
