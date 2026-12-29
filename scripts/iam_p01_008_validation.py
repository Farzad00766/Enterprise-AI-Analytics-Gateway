"""Owner-only 008 fixture and behavioral regressions; no effects on import.

Invoked only after isolated attestation and explicit Audit/capacity admission.
Reuses VAL-AD-001's authenticated coordination fixture, never impersonation.
"""
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError

from acc01_migrate import _engine, read_secret
from eaag_persistence.acc01_diagnostics import safe_sqlstate
from isolated_validation import require


def run_constraint_writer_regressions(identity_engine, prefix):
    """Existing authenticated Identity writer; every probe rolls back entirely."""
    for timezone in (None, "Asia/Tehran"):
        with identity_engine.connect() as connection:
            transaction = connection.begin()
            try:
                principal = prefix + "identity-" + uuid4().hex[:8]
                optional = "" if timezone is None else ",business_timezone"
                value = "" if timezone is None else ",:timezone"
                connection.execute(text(
                    "INSERT INTO identity.principals"
                    "(principal_id,principal_type,display_name,status,version" + optional + ")"
                    " VALUES(:id,'human-user','Writer compatibility','active',1" + value + ")"
                ), {"id": principal, "timezone": timezone})
                # The timezone CHECK still executes although its value is unchanged.
                connection.execute(text(
                    "UPDATE identity.principals SET display_name='Updated compatibility',version=2 "
                    "WHERE principal_id=:id"
                ), {"id": principal})
                row = connection.execute(text(
                    "SELECT business_timezone,version FROM identity.principals WHERE principal_id=:id"
                ), {"id": principal}).one()
                require(tuple(row) == (timezone or "UTC", 2), "008-identity-writer-default-update")
            finally:
                transaction.rollback()
    for identifier, timezone in (("INVALID-ID", "UTC"), (prefix + "invalid-zone", "Not/A_Timezone")):
        with identity_engine.connect() as connection:
            transaction = connection.begin()
            try:
                try:
                    connection.execute(text(
                        "INSERT INTO identity.principals"
                        "(principal_id,principal_type,display_name,status,version,business_timezone)"
                        " VALUES(:id,'human-user','Invalid constraint fixture','active',1,:timezone)"
                    ), {"id": identifier, "timezone": timezone})
                except DBAPIError as error:
                    require(safe_sqlstate(error) == "23514", "008-invalid-helper-value-not-check-denial")
                else:
                    require(False, "008-invalid-helper-value-accepted")
            finally:
                transaction.rollback()
    return {"identityWriterDefaultAndExplicitTimezone": True,
            "identityWriterUnchangedTimezoneUpdate": True,
            "identifierAndTimezoneChecksPreserved": True,
            "constraintWriterProbesRolledBack": True}


def fixture_engines(owner, secrets, attestation):
    from isolated_r02_suite import provision_capability
    with owner.begin() as connection:
        provision_capability(connection, read_secret(secrets / "fixture_coordination"),
                             attestation["taskId"])
        connection.exec_driver_sql(
            "GRANT EXECUTE ON FUNCTION organization.valid_policy_refs(jsonb) TO eaag_s041_coordination"
        )
        prefix = "iv-" + attestation["taskId"].removeprefix("nexus-val-") + "-"
        for table in ("organization.workspaces", "organization.workspace_memberships",
                      "governance.administrative_coverage"):
            connection.exec_driver_sql(
                f"GRANT SELECT,INSERT ON {table} TO eaag_s041_coordination"
            )
            # Validated UUID-derived literal, not a caller-provided SQL fragment.
            connection.exec_driver_sql(
                f"CREATE POLICY iam_p01_fixture_scope ON {table} TO eaag_s041_coordination "
                f"USING(left(organization_id,{len(prefix)})='{prefix}') "
                f"WITH CHECK(left(organization_id,{len(prefix)})='{prefix}')"
            )
        # Existing Audit dispatcher rights only; no new table grants/memberships.
        from psycopg import sql
        with connection.connection.driver_connection.cursor() as cursor:
            cursor.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier("eaag_s06_dispatch"),
                sql.Literal(read_secret(secrets / "fixture_dispatch")),
            ))
        connection.exec_driver_sql(
            f"GRANT CONNECT ON DATABASE {attestation['database']} TO eaag_s06_dispatch"
        )
    engines = []
    for role, secret in (("eaag_s041_coordination", "fixture_coordination"),
                         ("eaag_s06_dispatch", "fixture_dispatch")):
        engines.append(_engine(URL.create(
            "postgresql+psycopg", username=role, password=read_secret(secrets / secret),
            host="127.0.0.1", port=attestation["port"], database=attestation["database"],
        )))
    return engines


def run_fence_regressions(owner, fixture, dispatcher, operator_engine,
                         identities, org_prefix, operator, actor, subject):
    """Actual mixed-isolation interleaving, 40001, rollback and fresh-tx denial."""
    from eaag_domain.governance import Scope
    from eaag_domain.values import OrganizationId
    from iam_p01_postgresql_validation import _audit_digest

    org = org_prefix + "fence"
    new_subject = org_prefix + "fencedsubject"
    with fixture.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        connection.execute(text(
            "INSERT INTO identity.principals(principal_id,principal_type,display_name,status,version)"
            " VALUES(:id,'human-user','Fence fixture','active',1)"
        ), {"id": new_subject})
        connection.execute(text(
            "INSERT INTO organization.organizations(organization_id,name,owner_id,owner_type,"
            "status,version,created_at,updated_at,business_timezone,locale)"
            " VALUES(:org,'Fence fixture',:actor,'human-user','active',1,"
            "transaction_timestamp(),transaction_timestamp(),'UTC','en')"
        ), {"org": org, "actor": actor})

    def admission(connection, target, event):
        now = datetime.now(UTC)
        digest = _audit_digest(event, now, "identity.subject.admit", "principal-change",
                               Scope("organization", OrganizationId(org)), operator, target)
        connection.execute(text(
            "SELECT governance.iam_p01_admit_subject(:operator,:actor,:org,:target,:event,:now,:digest)"
        ), {"operator": operator, "actor": actor, "org": org, "target": target,
            "event": event, "now": now, "digest": digest})

    seed_event = "ev" + uuid4().hex[:20]
    with operator_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        admission(connection, subject, seed_event)
    with owner.connect() as connection:
        sequence = connection.execute(text(
            "SELECT sequence FROM audit.events WHERE audit_event_id=:event"
        ), {"event": seed_event}).scalar_one()

    stale = operator_engine.connect()
    transaction = stale.begin()
    failed_event = "ev" + uuid4().hex[:20]
    try:
        stale.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        stale.exec_driver_sql("SELECT count(*) FROM pg_catalog.pg_class")  # establish snapshot
        with dispatcher.begin() as connection:
            connection.execute(text("SELECT set_config('eaag.organization_id',:org,true)"), {"org": org})
            require(connection.execute(text(
                "SELECT audit.integrity_block(:org,:event,:sequence,'record-integrity-failed')"
            ), {"org": org, "event": seed_event, "sequence": sequence}).scalar_one()
                    == "record-integrity-failed", "008-historical-read-committed-block")
        try:
            admission(stale, new_subject, failed_event)
        except DBAPIError as error:
            require(safe_sqlstate(error) == "40001", "008-stale-snapshot-must-serialize-fail")
        else:
            require(False, "008-stale-snapshot-incorrectly-admitted")
    finally:
        transaction.rollback()
        stale.close()

    # No in-transaction retry. A fresh complete transaction sees the block and denies.
    with operator_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            try:
                admission(connection, new_subject, failed_event)
            except DBAPIError as error:
                require(safe_sqlstate(error) == "42501", "008-fresh-transaction-must-see-block")
            else:
                require(False, "008-integrity-block-ignored")
        finally:
            transaction.rollback()
    with owner.connect() as connection:
        require(connection.execute(text(
            "SELECT NOT EXISTS(SELECT 1 FROM governance.iam_p01_admissions "
            "WHERE organization_id=:org AND subject_id=:subject)"
            " AND NOT EXISTS(SELECT 1 FROM audit.events WHERE audit_event_id=:event)"
            " AND NOT EXISTS(SELECT 1 FROM audit.outbox WHERE audit_event_id=:event)"
        ), {"org": org, "subject": new_subject, "event": failed_event}).scalar_one() is True,
                "008-integrity-failure-atomicity")
    # Opposite order: a SERIALIZABLE append owns the fence/advisory lock first.
    # The historical RC blocker must wait until that append commits.
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from time import monotonic
    org = org_prefix + "ordered"
    with fixture.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        connection.execute(text(
            "INSERT INTO organization.organizations(organization_id,name,owner_id,owner_type,"
            "status,version,created_at,updated_at,business_timezone,locale)"
            " VALUES(:org,'Ordered fence fixture',:actor,'human-user','active',1,"
            "transaction_timestamp(),transaction_timestamp(),'UTC','en')"
        ), {"org": org, "actor": actor})
    ordered_seed = "ev" + uuid4().hex[:20]
    with operator_engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        admission(connection, subject, ordered_seed)
    with owner.connect() as connection:
        ordered_sequence = connection.execute(text(
            "SELECT sequence FROM audit.events WHERE audit_event_id=:event"
        ), {"event": ordered_seed}).scalar_one()
    started = Event()
    observer_pid = {}

    def block_after_append():
        with dispatcher.begin() as connection:
            connection.exec_driver_sql("SET LOCAL statement_timeout='8s'")
            connection.exec_driver_sql("SET LOCAL lock_timeout='6s'")
            connection.execute(text("SELECT set_config('eaag.organization_id',:org,true)"), {"org": org})
            observer_pid["pid"] = connection.exec_driver_sql("SELECT pg_backend_pid()").scalar_one()
            started.set()
            return connection.execute(text(
                "SELECT audit.integrity_block(:org,:event,:sequence,'record-integrity-failed')"
            ), {"org": org, "event": ordered_seed, "sequence": ordered_sequence}).scalar_one()

    pool = ThreadPoolExecutor(max_workers=1)
    pending = operator_engine.connect()
    pending_transaction = pending.begin()
    try:
        pending.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        admission(pending, new_subject, "ev" + uuid4().hex[:20])
        blocked_future = pool.submit(block_after_append)
        require(started.wait(3), "008-blocker-backend-not-started")
        waiting = False
        deadline = monotonic() + 3
        while monotonic() < deadline and not blocked_future.done():
            with owner.connect() as observer:
                row = observer.execute(text(
                    "SELECT wait_event_type,wait_event FROM pg_catalog.pg_stat_activity WHERE pid=:pid"
                ), {"pid": observer_pid["pid"]}).one_or_none()
            if row is not None and tuple(row) == ("Lock", "advisory"):
                waiting = True
                break
            Event().wait(0.02)  # bounded read-only observation, never effect retry
        require(waiting, "008-historical-blocker-did-not-wait-on-advisory-lock")
        pending_transaction.commit()
        require(blocked_future.result(timeout=10) == "record-integrity-failed",
                "008-blocker-after-append-commit")
    finally:
        if pending_transaction.is_active:
            pending_transaction.rollback()
        pending.close()
        pool.shutdown(wait=True)
    for engine in identities:
        for statement in (
            "SELECT audit.iam_p01_integrity_status_serializable(:org)",
            "SELECT audit.iam_p01_touch_integrity_fence(:org)",
            "SELECT count(*) FROM audit.iam_p01_integrity_fences WHERE organization_id=:org",
        ):
            with engine.connect() as connection:
                transaction = connection.begin()
                try:
                    try:
                        connection.execute(text(statement), {"org": org})
                    except DBAPIError as error:
                        require(safe_sqlstate(error) == "42501", "008-direct-capability-denial")
                    else:
                        require(False, "008-private-integrity-capability-exposed")
                finally:
                    transaction.rollback()
    return {"mixedIsolationStaleSnapshot40001": True, "freshTransactionSeesBlock": True,
            "appendBeforeBlockSerialized": True,
            "historicalReadCommittedBlockPreserved": True,
            "admissionEventOutboxRollback": True, "privateIntegrityDenied": True}
