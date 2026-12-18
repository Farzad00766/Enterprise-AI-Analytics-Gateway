"""Owner-only read-only reconciliation of the reported retained Audit range."""

import argparse
import json

import fp005_bootstrap

BASELINE = {
    "eventsCount": 813, "outboxCount": 813, "maxSequence": 866,
    "eventsSha256": "008721c0938ae65202d697ff1e25bc98150fddfcb3ca09986c573c3f212a3d7a",
    "outboxSha256": "e55a6ea18b51a500041ef9a0255e99e27be7285f0075be38e3a7f281f4b7603f",
}


def reconcile():
    fp005_bootstrap.bootstrap()
    from fp005_audit_evidence import snapshot
    from fp005_development_lab import engine, verify_db
    from fp005_h04_evidence import verify_candidate
    from sqlalchemy import text

    candidate = verify_candidate(
        fp005_bootstrap.ROOT / "docs/fp005-publication-candidate.json",
    )
    value = engine()  # Existing positive Docker attestation; never provisions resources.
    try:
        with value.connect().execution_options(isolation_level="REPEATABLE READ") as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            verify_db(c)
            cluster = c.execute(text(
                "SELECT system_identifier::text FROM pg_control_system()"
            )).scalar_one()
            ledger = c.execute(text(
                "SELECT version_num FROM s02_migrations.alembic_version"
            )).scalars().all()
            if cluster != "7720300443366457382" or ledger != ["fp005_008"]:
                raise RuntimeError("RETAINED_IDENTITY_OR_LEDGER_MISMATCH")
            prefix = snapshot(c.execute, text, max_sequence=866)
            reported_stage_a_prefix = snapshot(c.execute, text, max_sequence=980)
            full = snapshot(c.execute, text)
            interval = c.execute(text(
                "SELECT count(*),min(sequence),max(sequence) FROM audit.events "
                "WHERE sequence>866 AND sequence<=980"
            )).one()
            interval_outbox = c.execute(text(
                "SELECT count(*) FROM audit.outbox o JOIN audit.events e "
                "ON e.audit_event_id=o.audit_event_id WHERE e.sequence>866 AND e.sequence<=980"
            )).scalar_one()
            c.rollback()
    finally:
        value.dispose()
    return {
        "candidateSha256": candidate, "clusterId": cluster, "ledger": ledger,
        "historicalPrefix": prefix, "historicalPrefixPreserved": prefix == BASELINE,
        "fullCurrent": full,
        "reportedStageABoundaryPrefix": reported_stage_a_prefix,
        "reportedAdditionalRange": {
            "lowerExclusive": 866, "upperInclusive": 980,
            "eventsCount": int(interval[0]), "minSequence": interval[1],
            "maxSequence": interval[2], "outboxCount": int(interval_outbox),
        },
        "payloadsDisclosed": False, "databaseWritesPerformed": False,
        "productionAllowed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm", required=True, choices=["READ-ONLY-R03-AUDIT-RECONCILE"])
    parser.parse_args()
    try:
        result = reconcile()
        print(json.dumps(result))
        return 0 if result["historicalPrefixPreserved"] else 1
    except Exception as error:
        print(json.dumps({"status": "RECONCILIATION_FAILED", "errorType": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
