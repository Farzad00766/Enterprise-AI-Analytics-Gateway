"""Owner-authorized CAP-19 destructive test launcher for independent final lab only."""

import argparse
import importlib
import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4

import fp005_bootstrap

fp005_bootstrap.bootstrap()
ROOT = fp005_bootstrap.ROOT
lab = importlib.import_module("fp005_development_lab")
final = importlib.import_module("fp005_final_lab")

TOKEN = "CAP19-FINAL-LAB-EXHAUSTION-001"
PROFILE = "final-fp005-v1"
EVIDENCE_DIR = Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-final-evidence"
EXPECTED_RETAINED_CLUSTER = "7720300443366457382"


class CapacityHarnessError(RuntimeError):
    pass


def _snapshot(engine, verify_db, text):
    with engine().connect() as c:
        verify_db(c)
        value = c.execute(text(
            "SELECT (SELECT count(*) FROM audit.events),"
            "(SELECT count(*) FROM audit.outbox),"
            "(SELECT coalesce(max(sequence),0) FROM audit.events),"
            "(SELECT system_identifier::text FROM pg_control_system()),"
            "(SELECT array_agg(version_num) FROM s02_migrations.alembic_version)"
        )).one()
        return {
            "events": int(value[0]), "outbox": int(value[1]),
            "maxSequence": int(value[2]), "clusterId": value[3],
            "ledger": list(value[4]),
        }


def run(confirmation, max_operations, timeout_seconds):
    if confirmation != TOKEN:
        raise CapacityHarnessError("Explicit CAP-19 final-lab confirmation required")
    if type(max_operations) is not int or not 1 <= max_operations <= 4096:
        raise CapacityHarnessError("Bounded max-operations 1..4096 required")
    if type(timeout_seconds) is not int or not 60 <= timeout_seconds <= 1800:
        raise CapacityHarnessError("Bounded timeout 60..1800 required")
    config = final.verify_profile()
    verified = final.verify_clean_install()
    if verified["clusterId"] == EXPECTED_RETAINED_CLUSTER:
        raise CapacityHarnessError("Retained cluster is forbidden")
    from fp005_capability_fixture import MANIFEST_FILENAME
    from sqlalchemy import text

    if (lab.STATE.parent / MANIFEST_FILENAME).exists():
        raise CapacityHarnessError("Fixture manifest present; run PREFLIGHT first")
    before = _snapshot(lab.engine, lab.verify_db, text)
    env = fp005_bootstrap.child_environment(extra={
        "EAAG_ENG_LAB_PROFILE": PROFILE,
        "EAAG_FINAL_FP005_CAPACITY_RUN": TOKEN,
        "EAAG_ENG_LAB_RUN": "owned-fp005-s06",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    })
    command = fp005_bootstrap.python_command(
        "-m", "pytest", "-p", "no:cacheprovider",
        "-p", "fp005_final_profile_plugin", "tests/final_lab/test_fp005_capacity.py", "-q",
    )
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True,
        timeout=timeout_seconds, check=False,
    )
    after = _snapshot(lab.engine, lab.verify_db, text)
    evidence = {
        "stage": "CAP19_FINAL_LAB", "profile": PROFILE,
        "classification": (
            "ORGANIZATION_BACKLOG_RECOVERY_AND_PLATFORM_4096_LIMITATION_CHARACTERIZATION"
        ),
        "target": {
            "container": config["container"], "volume": config["volume"],
            "host": config["host"], "port": config["port"],
            "database": config["database"], "marker": config["marker"],
            "clusterId": verified["clusterId"], "ledger": verified["ledger"],
        },
        "maxOperations": max_operations, "timeoutSeconds": timeout_seconds,
        "command": command, "exitCode": result.returncode,
        "stdout": result.stdout, "stderr": result.stderr,
        "auditBefore": before, "auditAfter": after,
        "historicalAuditPrefixPreserved": (
            after["maxSequence"] >= before["maxSequence"]
            and after["clusterId"] == before["clusterId"]
            and after["ledger"] == before["ledger"]
        ),
        "platformRecoveryClaimed": False,
        "separateCleanupAuthorizationRequired": True,
        "productionAllowed": False,
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE_DIR / "capacity-results.json"
    if path.exists():
        path.rename(EVIDENCE_DIR / f"capacity-results-{uuid4().hex}.json")
    path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    if result.returncode:
        raise CapacityHarnessError("CAP-19 final-lab test failed; stop and return evidence")
    return {"stage": "CAP19_FINAL_LAB", "exitCode": 0, "evidence": str(path),
            "productionAllowed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", required=True)
    parser.add_argument("--max-operations", type=int, default=4096)
    parser.add_argument("--timeout-seconds", type=int, default=900)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.confirm, args.max_operations, args.timeout_seconds)))
        return 0
    except Exception as error:
        print(json.dumps({
            "stage": "CAP19_FINAL_LAB", "failed": True,
            "errorType": type(error).__name__,
            "reason": str(error) if isinstance(
                error, CapacityHarnessError | final.FinalLabError,
            ) else None,
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
