"""Owner-only retained structural migration gated by isolated R02 evidence.

Never provisions fixtures. Does not call the obsolete rollback-only upgrade CLI.
"""
import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import URL

from acc01_migrate import (
    _engine, read_secret, require_attestation,
)
from acc01_org_ux_r02_upgrade import SOURCE, envelope, snapshot, sources, verify_target
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from eaag_persistence.acc01_target import DEMO_DATABASE, DEMO_PORT
from isolated_validation import (
    RETAINED_CLUSTER, candidate_identity, persist, require, require_sealed, sha256,
)
from isolated_validation_docker import inspect
from isolated_r02_security import verify_security

ROOT = Path(__file__).resolve().parents[1]
TASK = "acc01-7eab8fbbf0784d6ab757eddeca657a9d"


def retained_resources(attestation):
    container = inspect("container", attestation["postgresContainerId"])
    raw = container["raw"]
    require(container["id"] == attestation["postgresContainerId"]
            and raw["State"]["Running"] is True, "retained-container")
    require(container["labels"].get("com.docker.compose.project") == TASK
            and container["labels"].get("eaag.scope") == "acc01-durable-postgresql",
            "retained-container-labels")
    require(raw["Image"] == attestation["postgresImageId"]
            and raw["Config"]["Image"] == attestation["postgresImageReference"],
            "retained-image")
    require(raw["HostConfig"]["NetworkMode"] == "host", "retained-network")
    require(any(m["Type"] == "volume" and m.get("Name") == attestation["volumeName"]
                and m["Destination"] == "/var/lib/postgresql/data" for m in raw["Mounts"]),
            "retained-volume")
    volume = inspect("volume", attestation["volumeName"])
    require(volume["labels"].get("com.docker.compose.project") == TASK
            and volume["labels"].get("eaag.scope") == "acc01-durable-postgresql",
            "retained-volume-labels")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner-run", action="store_true", required=True)
    parser.add_argument("--confirm", required=True, choices=["STRUCTURAL-ACC01-R02-NO-FIXTURES"])
    parser.add_argument("--isolated-evidence", required=True)
    parser.add_argument("--evidence-sha256", required=True)
    parser.add_argument("--attestation", required=True)
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    step, outcome = "isolated-evidence", "not_started"
    engine = None
    commit_attempted = False
    try:
        candidate = candidate_identity(ROOT)
        evidence_path = Path(args.isolated_evidence)
        require(not evidence_path.is_symlink() and sha256(evidence_path) == args.evidence_sha256,
                "isolated-evidence-integrity")
        evidence = json.loads(evidence_path.read_text("utf-8"))
        require_sealed(evidence, candidate)
        completion_path = evidence_path.with_name("ownership.json")
        require(not completion_path.is_symlink(), "isolated-completion-path")
        completion = json.loads(completion_path.read_text("utf-8"))
        require_sealed(completion, candidate)
        require(completion["state"] == "VALIDATION_CLEANUP_COMPLETED"
                and completion.get("cleanup") == "completed"
                and completion.get("credentialsDisposed") is True
                and completion["runId"] == evidence["runId"]
                and completion["clusterId"] == evidence["clusterId"]
                and completion["resources"] == evidence["resources"], "isolated-cleanup-evidence")
        digest = sources()
        require(evidence["migrationSha256"] == digest, "isolated-migration-identity")
        attestation = require_attestation(json.loads(Path(args.attestation).read_text("utf-8")))
        require(attestation["taskId"] == TASK and attestation["clusterId"] == RETAINED_CLUSTER,
                "retained-owner-target")
        retained_resources(attestation)
        output = Path(args.output)
        require(output.parent.is_dir() and not output.exists() and not output.is_symlink(),
                "output-path")
        secret_dir = Path(args.secrets)
        require(secret_dir.is_dir() and not secret_dir.is_symlink(), "secret-directory")
        secret = secret_dir / "provisioner_password"
        require(secret.is_file() and not secret.is_symlink(), "secret-file")
        engine = _engine(URL.create(
            "postgresql+psycopg", username="acc01_provisioner", password=read_secret(secret),
            host="127.0.0.1", port=DEMO_PORT, database=DEMO_DATABASE,
        ))
        step = "retained-structural-transaction"
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                outcome = "active"
                connection.exec_driver_sql("SELECT pg_advisory_xact_lock(310016)")
                retained_resources(attestation)
                revision = connection.exec_driver_sql(
                    "SELECT version_num FROM s02_migrations.alembic_version"
                ).scalars().all()
                require(revision in (["acc01_004"], ["acc01_005"]), "retained-revision")
                predecessor = revision[0]
                verify_target(connection, attestation, predecessor)
                require(not args.verify_only or predecessor == "acc01_005", "verification-revision")
                before = snapshot(connection)
                if predecessor == "acc01_004":
                    step = "apply-frozen-acc01-005"
                    # Source verified again directly before execution.
                    require(sources() == digest, "migration-source-changed")
                    connection.exec_driver_sql((ROOT / SOURCE).read_text("utf-8"))
                    require(connection.exec_driver_sql(
                        "UPDATE s02_migrations.alembic_version SET version_num='acc01_005'"
                        " WHERE version_num='acc01_004'"
                    ).rowcount == 1, "ledger-transition")
                step = "structural-preservation-security"
                verify_target(connection, attestation, "acc01_005")
                verify_security(connection)
                require(snapshot(connection) == before, "retained-preservation")
                if predecessor == "acc01_004":
                    step = "structural-commit"
                    commit_attempted = True
                    transaction.commit()
                    outcome = "committed"
                else:
                    transaction.rollback()
                    outcome = "verification_rolled_back"
            except Exception:
                if transaction.is_active:
                    try:
                        transaction.rollback()
                        if not commit_attempted:
                            outcome = "migration_rolled_back"
                    except Exception:
                        outcome = "indeterminate"
                if commit_attempted and outcome != "committed":
                    outcome = "indeterminate"
                raise
        step = "independent-committed-verification"
        with engine.connect() as connection:
            retained_resources(attestation)
            verify_target(connection, attestation, "acc01_005")
            verify_security(connection)
            require(snapshot(connection) == before, "committed-preservation")
        step = "structural-evidence"
        persist(output, {
            "status": "ACC-01-ORG-UX-R02_RETAINED_STRUCTURAL_MIGRATION_VERIFIED",
            "candidateSha256": candidate, "isolatedEvidenceSha256": args.evidence_sha256,
            "taskId": TASK, "clusterId": RETAINED_CLUSTER,
            "fromRevision": predecessor, "revision": "acc01_005", "transaction": outcome,
            "migrationSha256": digest, "preservationVerified": True,
            "fixturesCreated": False, "engineeringAccepted": False, "productionAllowed": False,
        })
    except Exception as error:
        print("Retained structural validation failed closed; step=" + step
              + "; sqlstate=" + (safe_sqlstate(error) or "unknown")
              + "; transaction=" + outcome, file=sys.stderr)
        raise SystemExit(1) from None
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    main()
