"""Owner-authorized retained-lab advance fp005_007 -> fp005_008 with preservation.

Retained cluster 7720300443366457382 is never reset or reconstructed. The
authoritative fp005_008 wrapper runs after candidate/source/target checks and
migration-only historical Audit/outbox prefix preservation is recorded.
"""

import argparse
import importlib
import json
import os
from pathlib import Path

import fp005_bootstrap

fp005_bootstrap.bootstrap()
ROOT = fp005_bootstrap.ROOT
lab = importlib.import_module("fp005_development_lab")
support = importlib.import_module("fp005_capacity_support")
owner = importlib.import_module("fp005_owner_validation")

EXPECTED_CLUSTER = "7720300443366457382"
TOKEN = "ADVANCE-RETAINED-FP005-007-TO-008-001"
EVIDENCE_DIR = (
    Path(os.environ["LOCALAPPDATA"]) / "Temp/opencode/fp005-retained-migration-evidence"
)
REQUIRED_PRE_LEDGER = ["fp005_007"]
REQUIRED_POST_LEDGER = ["fp005_008"]


class RetainedMigrationError(RuntimeError):
    pass


def _snapshot(engine_value):
    return support.history_audit_snapshot(engine_value, lab.verify_db)


def _lab_state():
    from sqlalchemy import text

    lab.verify_docker()
    e = lab.engine()
    try:
        with e.connect() as c:
            lab.verify_db(c)
            cluster = c.execute(text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one()
            ledger = c.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            chain_state = c.execute(text(
                "SELECT to_regclass('audit.platform_chain_state') IS NOT NULL"
            )).scalar_one()
            c.rollback()
        return cluster, list(ledger), bool(chain_state), e
    except Exception:
        e.dispose()
        raise


def preflight():
    candidate = owner.source_integrity()
    if owner.MANIFEST.exists():
        raise RetainedMigrationError("FIXTURE_RECOVERY_PREFLIGHT_REQUIRED")
    cluster, ledger, chain_state, e = _lab_state()
    try:
        if cluster != EXPECTED_CLUSTER:
            raise RetainedMigrationError("RETAINED_CLUSTER_IDENTITY_MISMATCH")
        if ledger != REQUIRED_PRE_LEDGER:
            raise RetainedMigrationError("RETAINED_LEDGER_PRECONDITION_FAILED")
        if chain_state:
            raise RetainedMigrationError("RETAINED_CHAIN_STATE_ALREADY_PRESENT")
        snapshot = _snapshot(e)
    finally:
        e.dispose()
    return {
        "status": "RETAINED_MIGRATION_PREFLIGHT_READY",
        "candidateSha256": candidate, "clusterId": cluster,
        "ledger": ledger, "chainStatePresent": chain_state,
        "auditSnapshot": snapshot, "fixtureManifestAbsent": True,
        "productionAllowed": False,
    }


def advance(confirmation):
    if confirmation != TOKEN:
        raise RetainedMigrationError("Explicit retained migration confirmation required")
    before = preflight()
    from alembic import context
    from alembic.config import Config
    from alembic.runtime.environment import EnvironmentContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import text

    config = Config()
    config.set_main_option(
        "script_location", str(ROOT / "infrastructure/database/migrations"),
    )
    config.attributes.update(
        fp005_platform_audit_capacity="fp005-controlled-v1",
        fp005_target_profile="retained-fp005-v1",
    )
    script = ScriptDirectory.from_config(config)
    e = lab.engine()
    try:
        before_audit = _snapshot(e)
        with e.begin() as connection:
            with EnvironmentContext(
                config, script,
                fn=lambda current, _: script._upgrade_revs("fp005_008", current),
            ):
                context.configure(
                    connection=connection, version_table_schema="s02_migrations",
                    transactional_ddl=True,
                )
                context.run_migrations()
        cluster, ledger, chain_state, e_check = _lab_state()
        e_check.dispose()
        if cluster != EXPECTED_CLUSTER or ledger != REQUIRED_POST_LEDGER:
            raise RetainedMigrationError("RETAINED_POST_MIGRATION_STATE_INVALID")
        after_prefix = support.history_audit_snapshot(
            e, lab.verify_db, max_sequence=before_audit["maxSequence"],
        )
        after_full = _snapshot(e)
        preserved = all(
            after_prefix[key] == before_audit[key]
            for key in ("eventsCount", "maxSequence", "eventsSha256",
                        "outboxCount", "outboxSha256")
        )
        if not preserved:
            raise RetainedMigrationError("RETAINED_HISTORICAL_PREFIX_CHANGED")
        chain = None
        with e.connect() as c:
            lab.verify_db(c)
            chain = c.execute(text(
                "SELECT s.head_sequence IS NOT DISTINCT FROM e.sequence "
                "AND s.head_digest IS NOT DISTINCT FROM e.integrity_digest "
                "FROM audit.platform_chain_state s LEFT JOIN LATERAL ("
                "SELECT e1.sequence,e1.integrity_digest FROM audit.events e1 "
                "WHERE e1.scope_type='platform' AND e1.organization_id IS NULL "
                "ORDER BY e1.sequence DESC LIMIT 1) e ON true WHERE s.singleton"
            )).scalar_one()
            c.rollback()
        if chain is not True:
            raise RetainedMigrationError("RETAINED_CHAIN_STATE_MISMATCH")
    finally:
        e.dispose()
    candidate_after = owner.source_integrity()
    if owner.MANIFEST.exists():
        raise RetainedMigrationError("RETAINED_FIXTURE_MANIFEST_PRESENT")
    evidence = {
        "stage": "RETAINED_MIGRATION_FP005_007_TO_008",
        "status": "OWNER_RETAINED_MIGRATION_PREFIX_PRESERVED",
        "candidateSha256": candidate_after,
        "candidateSha256Before": before["candidateSha256"],
        "candidateSha256After": candidate_after,
        "clusterId": EXPECTED_CLUSTER,
        "ledgerBefore": REQUIRED_PRE_LEDGER,
        "ledgerAfter": REQUIRED_POST_LEDGER,
        "auditBefore": before_audit,
        "auditAfterPrefix": after_prefix,
        "auditAfterFull": after_full,
        "historicalPrefixPreserved": preserved,
        "chainStateConsistent": chain,
        "fixtureManifestAbsent": True,
        "productionAllowed": False,
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE_DIR / "retained-migration-results.json"
    if path.exists():
        import uuid
        path.rename(EVIDENCE_DIR / f"retained-migration-results-{uuid.uuid4().hex}.json")
    path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return {
        "status": evidence["status"], "evidence": str(path),
        "clusterId": EXPECTED_CLUSTER, "ledger": REQUIRED_POST_LEDGER,
        "historicalPrefixPreserved": preserved, "productionAllowed": False,
    }


def verify():
    cluster, ledger, chain_state, e = _lab_state()
    try:
        if cluster != EXPECTED_CLUSTER or ledger != REQUIRED_POST_LEDGER:
            raise RetainedMigrationError("RETAINED_POST_MIGRATION_STATE_INVALID")
        if not chain_state:
            raise RetainedMigrationError("RETAINED_CHAIN_STATE_MISSING")
        saved_path = EVIDENCE_DIR / "retained-migration-results.json"
        prefix_preserved = None
        if saved_path.is_file():
            saved = json.loads(saved_path.read_text("utf-8"))
            after_prefix = support.history_audit_snapshot(
                e, lab.verify_db,
                max_sequence=saved["auditBefore"]["maxSequence"],
            )
            prefix_preserved = all(
                after_prefix[key] == saved["auditBefore"][key]
                for key in ("eventsCount", "maxSequence", "eventsSha256",
                            "outboxCount", "outboxSha256")
            )
            if not prefix_preserved:
                raise RetainedMigrationError("RETAINED_HISTORICAL_PREFIX_CHANGED")
    finally:
        e.dispose()
    return {
        "status": "RETAINED_MIGRATION_VERIFIED",
        "clusterId": cluster, "ledger": ledger,
        "chainStatePresent": chain_state,
        "savedPrefixPreserved": prefix_preserved,
        "productionAllowed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preflight", "advance", "verify"])
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        actions = {
            "preflight": lambda: preflight(),
            "advance": lambda: advance(args.confirm),
            "verify": lambda: verify(),
        }
        print(json.dumps(actions[args.action]()))
        return 0
    except Exception as error:
        print(json.dumps({
            "failed": True, "errorType": type(error).__name__,
            "reason": str(error) if isinstance(
                error, RetainedMigrationError | owner.StagePrerequisiteFailure,
            ) else None,
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
