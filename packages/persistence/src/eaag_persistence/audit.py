"""Isolated audit adapter: explicit scope, three restricted identities, static capabilities only."""

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from eaag_application.audit.ports import (
    AuditCandidate,
    AuditIntegrityIsolationStore,
    AuditIntentWriter,
    AuditOutboxStore,
    AuditPartitionReader,
    InvalidPersistedAuditCandidate,
    PersistedIntegrityFailure,
)
from eaag_domain.audit import (
    AuditEvent,
    AuditOutboxEntry,
    AuditRecord,
    DeliveryState,
    chain_record,
    compute_digest,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, identifier
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection, Engine, text

from eaag_persistence.audit_reconstruction import decode_pending_candidates, reconstruct_record
from eaag_persistence.configuration import verify_target
from eaag_persistence.repositories import database_call

MAX_PENDING = 1024


class PostgresAuditStore(
    AuditIntentWriter, AuditPartitionReader, AuditOutboxStore, AuditIntegrityIsolationStore
):
    """Trusted acquisition supplies organization; it is not inferred from an event or a header."""

    def __init__(
        self, engine: Engine, organization_id: OrganizationId, *, reader: Engine, delivery: Engine
    ) -> None:
        if not isinstance(organization_id, OrganizationId):
            raise AuthorizationDenied("Explicit audit organization required")
        self.engine, self.reader, self.delivery = engine, reader, delivery
        self._organization_id = organization_id

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @contextmanager
    def transaction(
        self, engine: Engine | None = None, role: str = "eaag_s06_audit"
    ) -> Iterator[Connection]:
        target = engine if engine is not None else self.engine
        # Verify BEFORE checkout, not recursively while holding the only pooled connection.
        verify_target(target, role)
        with target.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout='5s'"))
            connection.execute(text("SET LOCAL statement_timeout='30s'"))
            connection.execute(
                text("SELECT set_config('eaag.organization_id',:org,true)"),
                {"org": self.organization_id.value},
            )
            yield connection
            driver = connection.connection.driver_connection
            if driver is not None and driver.info.transaction_status == TransactionStatus.INERROR:
                raise DependencyUnavailable("Aborted audit transaction cannot acknowledge success")

    def require_capacity(self) -> None:
        if self.counts()["undelivered"] >= MAX_PENDING:
            raise DependencyUnavailable("Audit durable intent capacity exhausted")

    def append_intent_on(self, connection: Connection, event: AuditEvent) -> AuditRecord:
        event.__post_init__()
        if event.scope != Scope("organization", self.organization_id):
            raise AuthorizationDenied("Unsupported or foreign audit scope")
        if not connection.in_transaction():
            raise AuthorizationDenied("Active audit participant transaction required")
        previous = database_call(
            lambda: connection.execute(
                text("SELECT audit.append_head(:org)"), {"org": self.organization_id.value}
            ).scalar_one(),
            capability="audit.append-head",
        )
        accepted = database_call(
            lambda: connection.execute(
                text(
                    "SELECT * FROM audit.append_event(:id,:schema,:event_type,:occurred,:principal,"
                    ":principal_type,:scope,:org,:ws,:action,:resource,:kind,:revision,:outcome,:reason,"
                    ":request,:correlation,:execution,:policy,:classification,"
                    "CAST(:fields AS jsonb),"
                    ":attempt,:destination,:resolution,:previous,:digest)"
                ),
                self._parameters(event, previous, compute_digest(event)),
            ).one(),
            capability="audit.append",
        )
        return chain_record(
            event, int(accepted.accepted_sequence), accepted.accepted_previous_digest
        )

    def append_intent(self, event: AuditEvent) -> AuditRecord:
        with self.transaction() as connection:
            return self.append_intent_on(connection, event)

    def _parameters(self, event: AuditEvent, previous: str | None, digest: str) -> dict[str, Any]:
        return {
            "id": event.audit_event_id,
            "schema": event.schema_version,
            "event_type": event.event_type.value,
            "occurred": event.occurred_at,
            "principal": event.principal.principal_id if event.principal else None,
            "principal_type": event.principal.principal_type.value if event.principal else None,
            "scope": event.scope.kind,
            "org": event.scope.organization_id.value if event.scope.organization_id else None,
            "ws": event.scope.workspace_id.value if event.scope.workspace_id else None,
            "action": event.action,
            "resource": event.resource.resource_id if event.resource else None,
            "kind": event.resource.kind if event.resource else None,
            "revision": event.resource.revision if event.resource else None,
            "outcome": event.outcome.value,
            "reason": event.reason_code,
            "request": event.request_id,
            "correlation": event.correlation_id,
            "execution": event.execution_id,
            "policy": event.policy_decision_id,
            "classification": event.classification,
            "fields": json.dumps(list(event.redacted_metadata.changed_field_names)),
            "attempt": event.redacted_metadata.attempt_id,
            "destination": event.redacted_metadata.destination_id,
            "resolution": event.actor_resolution.value,
            "previous": previous,
            "digest": digest,
        }

    def committed(self, audit_event_id: str) -> AuditRecord | None:
        identifier(audit_event_id)
        with self.transaction(self.reader, "eaag_s06_read") as connection:
            row = database_call(
                lambda: connection.execute(
                    text("SELECT * FROM audit.read_event(:org,:id)"),
                    {"org": self.organization_id.value, "id": audit_event_id},
                )
                .mappings()
                .one_or_none(),
                capability="audit.read",
            )
        return self._record({str(k): v for k, v in row.items()}) if row is not None else None

    def counts(self) -> dict[str, int]:
        with self.transaction(self.reader, "eaag_s06_read") as connection:
            row = database_call(
                lambda: connection.execute(
                    text("SELECT * FROM audit.counts(:org)"), {"org": self.organization_id.value}
                )
                .mappings()
                .one(),
                capability="audit.counts",
            )
        return {key: int(row[key]) for key in ("events", "undelivered", "pending")}

    def committed_count(self) -> int:
        return self.counts()["events"]

    def delivery_row(self, audit_event_id: str) -> Mapping[str, Any] | None:
        identifier(audit_event_id)
        with self.transaction(self.reader, "eaag_s06_read") as connection:
            row = database_call(
                lambda: connection.execute(
                    text("SELECT * FROM audit.delivery_row(:org,:id)"),
                    {"org": self.organization_id.value, "id": audit_event_id},
                )
                .mappings()
                .one_or_none(),
                capability="audit.delivery-read",
            )
        return {str(k): v for k, v in row.items()} if row is not None else None

    def _pending_rows(self, limit: int) -> list[Mapping[str, Any]]:
        if type(limit) is not int or not 1 <= limit <= 256:
            raise InvalidValue("Invalid audit batch")
        with self.transaction(self.delivery, "eaag_s06_dispatch") as connection:
            rows = database_call(
                lambda: connection.execute(
                    text("SELECT * FROM audit.pending_events(:org,:limit)"),
                    {"org": self.organization_id.value, "limit": limit},
                )
                .mappings()
                .all(),
                capability="audit.pending",
            )
        return [{str(k): v for k, v in row.items()} for row in rows]

    def pending_candidates(self, limit: int) -> tuple[AuditCandidate, ...]:
        """Read-only scoped acquisition; no chain or delivery decision is implied."""
        return decode_pending_candidates(self._pending_rows(limit), self.organization_id, limit)

    def quarantine_invalid(self, candidate: InvalidPersistedAuditCandidate) -> bool:
        # Internal trusted port; no caller-provided reason or claim credentials.
        if not isinstance(candidate, InvalidPersistedAuditCandidate):
            raise InvalidValue("Typed invalid audit candidate required")
        candidate.__post_init__()
        candidate.identity.__post_init__()
        if candidate.identity.organization_id != self.organization_id:
            raise AuthorizationDenied("Foreign audit candidate scope")
        if candidate.failure not in (
            PersistedIntegrityFailure.DIGEST_MISMATCH,
            PersistedIntegrityFailure.INVALID_STRUCTURE,
        ):
            raise DependencyUnavailable("Unsupported audit representation requires review")
        # Existing s063_001 transition locks and conditionally quarantines only a
        # currently pending row with no claim. The transaction commits before return.
        return self.quarantine(candidate.identity.audit_event_id, "integrity-verification-failed")

    def pending(self, limit: int) -> tuple[AuditOutboxEntry, ...]:
        # Preserve strict historical readback; not the new isolation/delivery path.
        rows = self._pending_rows(limit)
        return tuple(
            AuditOutboxEntry(
                self._record(row["event_payload"]),
                DeliveryState(row["delivery_state"]),
                row["attempts"],
                row["claimed_at"],
                row["claim_expires_at"],
                row["last_error_reason"],
            )
            for row in rows
        )

    def transition(
        self,
        event_id: str,
        operation: str,
        claim: str | None = None,
        reason: str | None = None,
        ttl: int = 30,
    ) -> bool:
        identifier(event_id)
        with self.transaction(self.delivery, "eaag_s06_dispatch") as connection:
            return (
                database_call(
                    lambda: connection.execute(
                        text("SELECT audit.transition(:org,:id,:claim,:op,:reason,:ttl)"),
                        {
                            "org": self.organization_id.value,
                            "id": event_id,
                            "claim": claim,
                            "op": operation,
                            "reason": reason,
                            "ttl": ttl,
                        },
                    ).scalar_one(),
                    capability="audit.transition",
                )
                is True
            )

    def claim(self, audit_event_id: str, attempt_id: str, now: datetime, until: datetime) -> bool:
        duration = (until - now).total_seconds()
        if not 1 <= duration <= 300 or duration != int(duration):
            raise InvalidValue("Invalid audit claim duration")
        return self.transition(audit_event_id, "claim", attempt_id, ttl=int(duration))

    def acknowledge(self, audit_event_id: str, attempt_id: str) -> bool:
        # s063_001 locks the scoped row, then checks current nonce and database-clock expiry.
        # s06_001 is unsafe during lock waits; this comment is not a runtime revision guard.
        return self.transition(audit_event_id, "ack", attempt_id)

    def quarantine(self, audit_event_id: str, reason: str) -> bool:
        return self.transition(audit_event_id, "quarantine", reason=reason)

    def recover_stale(self, now: datetime) -> int:
        # Caller time does not establish expiry; capability uses the database clock.
        with self.transaction(self.delivery, "eaag_s06_dispatch") as connection:
            return int(
                database_call(
                    lambda: connection.execute(
                        text("SELECT audit.recover(:org)"), {"org": self.organization_id.value}
                    ).scalar_one(),
                    capability="audit.recover",
                )
            )

    def pending_count(self) -> int:
        return self.counts()["pending"]

    @staticmethod
    def _record(row: Mapping[str, Any]) -> AuditRecord:
        return reconstruct_record(row)


def audit_record_from_event(event: AuditEvent, sequence: int, previous: str | None) -> AuditRecord:
    return chain_record(event, sequence, previous)
