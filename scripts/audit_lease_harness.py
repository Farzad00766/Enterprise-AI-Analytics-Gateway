"""User-operated exact-fixture lock schedules. Importing this module never connects."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from time import monotonic
from typing import Any
from uuid import uuid4

from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from sqlalchemy import Connection, text


class HarnessFailure(Exception):
    """Static categories only; never export underlying driver exception strings."""


def poll(check: Any, seconds: float = 4) -> Any:
    limit = monotonic() + seconds
    while monotonic() < limit:
        value = check()
        if value:
            return value
        Event().wait(0.01)
    raise HarnessFailure("schedule-observation-timeout")


class LeaseHarness:
    def __init__(self, data: dict[str, Any], required_revision: str) -> None:
        self.engines = {
            key: TestDatabase(data[key], MARKER, pool_size=4).engine()
            for key in ("audit", "audit_read", "audit_delivery", "migrator")
        }
        try:
            for key, role in (
                ("audit", "eaag_s06_audit"),
                ("audit_read", "eaag_s06_read"),
                ("audit_delivery", "eaag_s06_dispatch"),
                ("migrator", "eaag_s02_migrator"),
            ):
                verify_target(self.engines[key], role)
            with self.engines["migrator"].connect() as c:
                c.execute(text("SET TRANSACTION READ ONLY"))
                if (
                    c.execute(
                        text("SELECT version_num FROM s02_migrations.alembic_version")
                    ).scalar_one()
                    != required_revision
                ):
                    raise HarnessFailure("fixture-revision-mismatch")
        except Exception:
            self.close()
            raise
        self.org = OrganizationId("af63-" + uuid4().hex)
        self.event_id = self.org.value + "-event"
        self.store = PostgresAuditStore(
            self.engines["audit"],
            self.org,
            reader=self.engines["audit_read"],
            delivery=self.engines["audit_delivery"],
        )
        self.records: list[dict[str, Any]] = []

    def close(self) -> None:
        for engine in self.engines.values():
            engine.dispose()

    def mark(self, stage: str, **facts: Any) -> None:
        self.records.append({"stage": stage, **facts})

    def create(self) -> None:
        self.store.append_intent(
            AuditEvent(
                self.event_id,
                EventType.MEMBERSHIP_CHANGE,
                datetime(2026, 1, 1, tzinfo=UTC),
                Scope("organization", self.org),
                "membership.edit",
                Outcome.SUCCEEDED,
                "approved",
                "request-lease",
                "correlation-lease",
                "internal",
                ActorResolution.AUTHENTICATED,
                PrincipalReference("synthetic-lease", PrincipalType.HUMAN_USER),
            )
        )
        self.mark("fixture-created", eventId=self.event_id, organizationId=self.org.value)

    def state(self) -> dict[str, Any]:
        # Observer is existing offline fixture authority, never a new runtime privilege.
        with self.engines["migrator"].connect() as c:
            c.execute(text("SET TRANSACTION READ ONLY"))
            row = (
                c.execute(
                    text(
                        "SELECT o.* FROM audit.outbox o JOIN audit.events e USING(audit_event_id) "
                        "WHERE e.organization_id=:org AND o.audit_event_id=:id"
                    ),
                    {"org": self.org.value, "id": self.event_id},
                )
                .mappings()
                .one()
            )
            history = (
                c.execute(
                    text(
                        "SELECT claim_id FROM audit.claim_ids WHERE audit_event_id=:id "
                        "ORDER BY claim_id"
                    ),
                    {"id": self.event_id},
                )
                .scalars()
                .all()
            )
            payload = c.execute(
                text(
                    "SELECT to_jsonb(e) FROM audit.events e "
                    "WHERE organization_id=:org AND audit_event_id=:id"
                ),
                {"org": self.org.value, "id": self.event_id},
            ).scalar_one()
        return {
            "row": dict(row),
            "history": list(history),
            "immutableSha256": hashlib.sha256(
                json.dumps(payload, sort_keys=True, default=str).encode()
            ).hexdigest(),
            "counts": self.store.counts(),
        }

    def transition(self, c: Connection, operation: str, nonce: str = "nonce", ttl: int = 2) -> bool:
        c.execute(text("SET LOCAL lock_timeout='5s'"))
        c.execute(text("SET LOCAL statement_timeout='15s'"))
        c.execute(
            text("SELECT set_config('eaag.organization_id',:org,true)"),
            {"org": self.org.value},
        )
        value = c.execute(
            text("SELECT audit.transition(:org,:id,:nonce,:operation,:reason,:ttl)"),
            {
                "org": self.org.value,
                "id": self.event_id,
                "nonce": nonce,
                "operation": operation,
                "reason": "transport-permanent-failure" if operation == "quarantine" else None,
                "ttl": ttl,
            },
        ).scalar_one()
        if type(value) is not bool:
            raise HarnessFailure("unexpected-transition-result-type")
        return value

    def schedule(
        self, operation: str, *, benign_update: bool = False, queued_recovery: bool = False
    ) -> dict[str, Any]:
        self.create()
        if operation != "claim":
            if not self.store.transition(self.event_id, "claim", "nonce", ttl=2):
                raise HarnessFailure("initial-claim-not-accepted")
        before = self.state()
        ready, go = Event(), Event()
        recovery_ready, recovery_go = Event(), Event()
        pids: dict[str, int] = {}

        def transition() -> bool:
            with self.engines["audit_delivery"].begin() as c:
                pids["transition"] = int(c.execute(text("SELECT pg_backend_pid()")).scalar_one())
                ready.set()
                if not go.wait(3):
                    raise HarnessFailure("transition-barrier-timeout")
                result = self.transition(c, operation, ttl=1 if operation == "claim" else 2)
            self.mark("transition-completed", result=result)
            return result

        def recover() -> int:
            with self.engines["audit_delivery"].begin() as c:
                c.execute(text("SET LOCAL lock_timeout='5s'"))
                c.execute(text("SET LOCAL statement_timeout='15s'"))
                c.execute(
                    text("SELECT set_config('eaag.organization_id',:org,true)"),
                    {"org": self.org.value},
                )
                pids["recovery"] = int(c.execute(text("SELECT pg_backend_pid()")).scalar_one())
                recovery_ready.set()
                if not recovery_go.wait(3):
                    raise HarnessFailure("recovery-barrier-timeout")
                return int(
                    c.execute(
                        text("SELECT audit.recover(:org)"), {"org": self.org.value}
                    ).scalar_one()
                )

        # Executor outlives blocker context: failures release A before waiting for worker cleanup.
        with ThreadPoolExecutor(max_workers=2) as pool:
            with (
                self.engines["migrator"].begin() as blocker,
                self.engines["migrator"].connect() as observer,
            ):
                blocker.execute(text("SET LOCAL lock_timeout='5s'"))
                blocker.execute(text("SET LOCAL statement_timeout='15s'"))
                observer.execute(text("SET TRANSACTION READ ONLY"))
                observer.execute(text("SET LOCAL statement_timeout='5s'"))
                pids["blocker"] = int(blocker.execute(text("SELECT pg_backend_pid()")).scalar_one())
                pids["observer"] = int(
                    observer.execute(text("SELECT pg_backend_pid()")).scalar_one()
                )
                locked = (
                    blocker.execute(
                        text(
                            "SELECT o.* FROM audit.outbox o "
                            "JOIN audit.events e USING(audit_event_id) "
                            "WHERE e.organization_id=:org AND o.audit_event_id=:id FOR UPDATE OF o"
                        ),
                        {"org": self.org.value, "id": self.event_id},
                    )
                    .mappings()
                    .one()
                )
                self.mark("row-lock-acquired")
                future = pool.submit(transition)
                if not ready.wait(2):
                    raise HarnessFailure("transition-connection-timeout")
                if len(set(pids.values())) != 3:
                    raise HarnessFailure("connections-not-independent")
                go.set()
                self.mark("transition-entered")

                def blocked(pid: int, holders: list[int]) -> Any:
                    row = observer.execute(
                        text("SELECT clock_timestamp(),pg_blocking_pids(:pid)"), {"pid": pid}
                    ).one()
                    return row[0] if set(row[1]) & set(holders) else None

                waited_at = poll(lambda: blocked(pids["transition"], [pids["blocker"]]), 1)
                deadline = (
                    waited_at + timedelta(seconds=1)
                    if operation == "claim"
                    else locked["claim_expires_at"]
                )
                if operation != "claim" and waited_at >= deadline:
                    raise HarnessFailure("transition-not-observed-before-expiry")
                self.mark("verified-lock-wait", independentConnections=True, beforeExpiry=True)

                def expired() -> Any:
                    now = observer.execute(text("SELECT clock_timestamp()")).scalar_one()
                    if not blocked(pids["transition"], [pids["blocker"]]):
                        raise HarnessFailure("transition-left-required-wait")
                    return now if now > deadline else None

                crossed_at = poll(expired, 3)
                self.mark("deadline-observed", databaseClock=True)
                recovery_future = None
                if queued_recovery:
                    recovery_future = pool.submit(recover)
                    if not recovery_ready.wait(1):
                        raise HarnessFailure("recovery-connection-timeout")
                    if len(set(pids.values())) != 4:
                        raise HarnessFailure("recovery-connection-not-independent")
                    recovery_go.set()
                    poll(
                        lambda: blocked(pids["recovery"], [pids["blocker"], pids["transition"]]),
                        1,
                    )
                    self.mark("recovery-lock-wait-verified")
                if benign_update:
                    affected = blocker.execute(
                        text(
                            "UPDATE audit.outbox SET last_error_reason=last_error_reason "
                            "WHERE audit_event_id=:id"
                        ),
                        {"id": self.event_id},
                    ).rowcount
                    if affected != 1:
                        raise HarnessFailure("benign-update-not-exact")
                    self.mark("exact-fixture-benign-update")
                release_lower = observer.execute(text("SELECT clock_timestamp()")).scalar_one()
            self.mark("lock-released")
            accepted = future.result(timeout=8)
            recovered = recovery_future.result(timeout=8) if recovery_future else None
        after = self.state()
        self.mark("persisted-state-inspected")
        self.mark("fixture-retained", eventId=self.event_id)
        return {
            "accepted": accepted,
            "before": before,
            "after": after,
            "recovered": recovered,
            "waitObservedAt": waited_at,
            "deadline": deadline,
            "deadlineCrossedAt": crossed_at,
            "releaseLowerBound": release_lower,
            "pids": pids,
        }

    def recovery_competition(self, operation: str) -> dict[str, Any]:
        """Recover waits behind a valid uncommitted transition, then must recheck current state."""
        self.create()
        if not self.store.transition(self.event_id, "claim", "nonce", ttl=2):
            raise HarnessFailure("initial-claim-not-accepted")
        before = self.state()
        ready = Event()
        pids: dict[str, int] = {}

        def recovery() -> int:
            with self.engines["audit_delivery"].begin() as c:
                c.execute(text("SET LOCAL lock_timeout='5s'"))
                c.execute(text("SET LOCAL statement_timeout='15s'"))
                c.execute(
                    text("SELECT set_config('eaag.organization_id',:org,true)"),
                    {"org": self.org.value},
                )
                pids["recovery"] = int(c.execute(text("SELECT pg_backend_pid()")).scalar_one())
                ready.set()
                return int(
                    c.execute(
                        text("SELECT audit.recover(:org)"), {"org": self.org.value}
                    ).scalar_one()
                )

        with ThreadPoolExecutor(max_workers=1) as pool:
            with (
                self.engines["audit_delivery"].begin() as holder,
                self.engines["migrator"].connect() as observer,
            ):
                holder.execute(text("SET LOCAL lock_timeout='5s'"))
                holder.execute(text("SET LOCAL statement_timeout='15s'"))
                observer.execute(text("SET TRANSACTION READ ONLY"))
                observer.execute(text("SET LOCAL statement_timeout='5s'"))
                pids["holder"] = int(holder.execute(text("SELECT pg_backend_pid()")).scalar_one())
                pids["observer"] = int(
                    observer.execute(text("SELECT pg_backend_pid()")).scalar_one()
                )
                if operation in {"recover", "new-claim"}:
                    # Wait for the committed old claim to expire before recovering it in B.
                    poll(
                        lambda: observer.execute(text("SELECT clock_timestamp()")).scalar_one()
                        > before["row"]["claim_expires_at"],
                        3,
                    )
                    holder.execute(
                        text("SELECT set_config('eaag.organization_id',:org,true)"),
                        {"org": self.org.value},
                    )
                    if (
                        holder.execute(
                            text("SELECT audit.recover(:org)"), {"org": self.org.value}
                        ).scalar_one()
                        != 1
                    ):
                        raise HarnessFailure("holder-recovery-not-accepted")
                    if operation == "new-claim" and not self.transition(
                        holder, "claim", "new", ttl=300
                    ):
                        raise HarnessFailure("replacement-claim-not-accepted")
                elif not self.transition(holder, operation, ttl=300):
                    raise HarnessFailure("valid-holder-transition-not-accepted")
                poll(
                    lambda: observer.execute(text("SELECT clock_timestamp()")).scalar_one()
                    > before["row"]["claim_expires_at"],
                    3,
                )
                future = pool.submit(recovery)
                if not ready.wait(1):
                    raise HarnessFailure("recovery-connection-timeout")
                if len(set(pids.values())) != 3:
                    raise HarnessFailure("recovery-connections-not-independent")
                poll(
                    lambda: pids["holder"]
                    in observer.execute(
                        text("SELECT pg_blocking_pids(:pid)"), {"pid": pids["recovery"]}
                    ).scalar_one(),
                    1,
                )
                self.mark("recovery-lock-wait-verified", operation=operation)
            recovered = future.result(timeout=8)
        after = self.state()
        self.mark("persisted-state-inspected")
        self.mark("fixture-retained", eventId=self.event_id)
        return {"recovered": recovered, "before": before, "after": after}
