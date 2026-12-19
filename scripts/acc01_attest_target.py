"""Owner-only pre-install attestation for a fresh task-owned ACC-01 PostgreSQL.

Read-only Docker inspection plus read-only SQL identity lookup. Does not start,
create, remove, migrate or connect with provisioner credentials from the host.
Writes a fresh external JSON file; no secret is printed or placed in argv.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

TASK = re.compile(r"^acc01-[a-f0-9]{32}$")
IMAGE = re.compile(
    r"^(?:docker\.io/library/)?postgres(?::[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}$"
)
RETAINED_CLUSTER = "7720300443366457382"
IDENTITY_SQL = (
    "SELECT current_database(),current_user,current_setting('port'),"
    "current_setting('listen_addresses'),"
    "(SELECT system_identifier::text FROM pg_control_system())"
)


def docker(*args):
    completed = subprocess.run(
        ["docker", *args], check=False, capture_output=True, text=True, timeout=20,
    )
    if completed.returncode != 0:
        raise RuntimeError("Docker inspection unavailable")
    return completed.stdout.strip()


def inspect(kind, identity):
    value = json.loads(docker("inspect", "--type", kind, identity))
    if not isinstance(value, list) or len(value) != 1 or not isinstance(value[0], dict):
        raise RuntimeError("Docker inspection malformed")
    return value[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    task = args.task_id
    if TASK.fullmatch(task) is None:
        raise RuntimeError("Fresh task-owned acc01-<32 hex> identifier required")
    output = Path(args.output)
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise RuntimeError("Fresh existing external output directory required")
    ids = docker(
        "ps", "--no-trunc", "--filter", f"label=com.docker.compose.project={task}",
        "--filter", "label=com.docker.compose.service=postgres",
        "--filter", "status=running", "-q",
    ).splitlines()
    ids = [item for item in ids if item]
    if len(ids) != 1 or re.fullmatch(r"[a-f0-9]{64}", ids[0]) is None:
        raise RuntimeError("Exactly one running task-owned postgres container required")
    container = inspect("container", ids[0])
    labels = container.get("Config", {}).get("Labels") or {}
    if (
        labels.get("com.docker.compose.project") != task
        or labels.get("com.docker.compose.service") != "postgres"
        or labels.get("eaag.scope") != "acc01-durable-postgresql"
        or container.get("HostConfig", {}).get("NetworkMode") != "host"
        or container.get("HostConfig", {}).get("Privileged") is not False
        or container.get("State", {}).get("Running") is not True
        or not isinstance(container.get("Image"), str)
        or re.fullmatch(r"sha256:[a-f0-9]{64}", container["Image"]) is None
        or not isinstance(container.get("Config", {}).get("Image"), str)
        or IMAGE.fullmatch(container["Config"]["Image"]) is None
    ):
        raise RuntimeError("Container ownership, loopback/host topology or image binding invalid")
    volume_name = task + "_postgres_data"
    volume = inspect("volume", volume_name)
    volume_labels = volume.get("Labels") or {}
    if (
        volume.get("Name") != volume_name
        or volume_labels.get("com.docker.compose.project") != task
        or volume_labels.get("eaag.scope") != "acc01-durable-postgresql"
    ):
        raise RuntimeError("Task-owned PostgreSQL volume binding invalid")
    script = (
        'PGPASSWORD="$(cat /run/secrets/provisioner_password)" '
        "exec psql -X -v ON_ERROR_STOP=1 -A -t -q -h 127.0.0.1 -p 55489 "
        "-U acc01_provisioner -d eaag_acc01_demo -c "
        '"$1"'
    )
    row = docker("exec", ids[0], "sh", "-c", script, "acc01-attest", IDENTITY_SQL)
    fields = row.splitlines()
    if len(fields) != 1:
        raise RuntimeError("Database identity unavailable")
    values = fields[0].split("|")
    if (
        len(values) != 5 or values[0] != "eaag_acc01_demo"
        or values[1] != "acc01_provisioner" or values[2] != "55489"
        or values[3] != "127.0.0.1" or re.fullmatch(r"[0-9]+", values[4]) is None
        or values[4] == RETAINED_CLUSTER
    ):
        raise RuntimeError("Task-owned database/loopback/cluster identity invalid")
    attestation = {
        "profile": "acc01-demo-v1",
        "productionAllowed": False,
        "taskId": task,
        "clusterId": values[4],
        "host": "127.0.0.1",
        "port": 55489,
        "database": "eaag_acc01_demo",
        "postgresContainerId": ids[0],
        "postgresImageId": container["Image"],
        "postgresImageReference": container["Config"]["Image"],
        "volumeName": volume_name,
        "dockerOwnershipVerified": True,
        "volumeOwnershipVerified": True,
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(attestation, stream, indent=2)
        stream.write("\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print(
            "ACC-01 attestation failed closed; no Docker/DB/credential details emitted.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
