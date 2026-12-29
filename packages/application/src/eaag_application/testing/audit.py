"""Synthetic in-memory Audit store and transport. Not PostgreSQL durability or delivery evidence."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import RLock

from eaag_domain.audit import (
    AuditEvent,
    AuditOutboxEntry,
    AuditRecord,
    DeliveryState,
    DualActorAuditEvent,
    VersionedAuditEvent,
    EventType as AuditEventType,
    chain_record,
    outbox_entry,
)
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
)
from eaag_domain.values import OrganizationId, WorkspaceId

from eaag_application.audit.ports import (
    AuditIntentWriter,
    AuditOutboxStore,
    AuditPartitionReader,
    AuditReferences,
    AuditTransport,
    WorkspaceOwnership,
)

MAX_PENDING = 1024


@dataclass
class _Delivery:
    entry: AuditOutboxEntry
    attempt_id: str | None = None


class MemoryAuditStore(
    AuditIntentWriter, AuditPartitionReader, AuditOutboxStore, WorkspaceOwnership
):
    """Closed synthetic partition with stable identity, chain digest and bounded capacity.

    Extends the historical in-memory partition with authoritative Workspace ownership facts and
    a version-aware append path for the v1alpha2 dual-actor representation. This is synthetic
    process-local evidence, never PostgreSQL durability or delivery.
    """

    def __init__(self, *, max_pending: int = MAX_PENDING) -> None:
        if not 1 <= max_pending <= 1_000_000:
            raise InvalidValue("invalid-capacity")
        self.max_pending = max_pending
        self._committed: dict[str, AuditRecord] = {}
        self._delivery: dict[str, _Delivery] = {}
        self._owned_workspaces: set[tuple[str, str]] = set()
        self._sequence = 0
        self._last_digest: str | None = None
        self._lock = RLock()

    # WorkspaceOwnership
    def enroll_workspace(self, organization_id: OrganizationId, workspace_id: WorkspaceId) -> None:
        if not isinstance(organization_id, OrganizationId) or not isinstance(
            workspace_id, WorkspaceId
        ):
            raise InvalidValue("invalid-workspace-ownership-enrollment")
        self._owned_workspaces.add((organization_id.value, workspace_id.value))

    def verify(self, organization_id: OrganizationId, workspace_id: WorkspaceId) -> bool:
        return (organization_id.value, workspace_id.value) in self._owned_workspaces

    # AuditIntentWriter
    def require_capacity(self) -> None:
        with self._lock:
            if (
                sum(
                    d.entry.delivery_state is not DeliveryState.ACKED
                    for d in self._delivery.values()
                )
                >= self.max_pending
            ):
                raise DependencyUnavailable("Audit durable intent capacity exhausted")

    def append_intent(self, event: AuditEvent) -> AuditRecord:
        event.__post_init__()
        return self._append(event)

    def append_atomic_intents(self, events: tuple[AuditEvent, ...]) -> tuple[AuditRecord, ...]:
        """Bounded same-transaction Memory batch; publish no prefix on failure."""
        if not isinstance(events, tuple) or not 1 <= len(events) <= 16:
            raise InvalidValue("invalid-audit-batch")
        with self._lock:
            committed, delivery = dict(self._committed), dict(self._delivery)
            sequence, digest = self._sequence, self._last_digest
            records = []
            pending = sum(
                d.entry.delivery_state is not DeliveryState.ACKED
                for d in delivery.values()
            )
            for event in events:
                if not isinstance(event, AuditEvent):
                    raise InvalidValue("typed-audit-event-required")
                event.__post_init__()
                existing = committed.get(event.audit_event_id)
                if existing is not None:
                    if existing.event != event:
                        raise InvariantViolation("Conflicting audit event identity")
                    records.append(existing)
                    continue
                if pending >= self.max_pending:
                    raise DependencyUnavailable("Audit durable intent capacity exhausted")
                sequence += 1
                pending += 1
                record = chain_record(event, sequence, digest)
                committed[event.audit_event_id] = record
                delivery[event.audit_event_id] = _Delivery(outbox_entry(record))
                digest = record.integrity_digest
                records.append(record)
            self._committed, self._delivery = committed, delivery
            self._sequence, self._last_digest = sequence, digest
            return tuple(records)

    def append_versioned_intent(self, event: VersionedAuditEvent) -> AuditRecord:
        event.__post_init__()
        if isinstance(event, DualActorAuditEvent):
            # Authoritative Workspace ownership is verified, never trusted from the caller.
            if event.scope.kind == "workspace":
                assert (
                    event.scope.organization_id is not None and event.scope.workspace_id is not None
                )
                if not self.verify(event.scope.organization_id, event.scope.workspace_id):
                    raise AuthorizationDenied("Unresolved workspace audit ownership")
        elif not isinstance(event, AuditEvent):
            raise InvalidValue("invalid-audit-record")
        return self._append(event)

    def _append(self, event: VersionedAuditEvent) -> AuditRecord:
        with self._lock:
            if event.audit_event_id in self._committed:
                existing = self._committed[event.audit_event_id]
                if existing.event == event:
                    return existing  # Idempotent same-content replay.
                raise InvariantViolation("Conflicting audit event identity")
            self.require_capacity()
            self._sequence += 1
            record = chain_record(event, self._sequence, self._last_digest)
            self._committed[event.audit_event_id] = record
            self._delivery[event.audit_event_id] = _Delivery(outbox_entry(record))
            self._last_digest = record.integrity_digest
            return record

    # AuditPartitionReader
    def committed(self, audit_event_id: str) -> AuditRecord | None:
        with self._lock:
            return self._committed.get(audit_event_id)

    def committed_count(self) -> int:
        with self._lock:
            return len(self._committed)

    def identity_activity(self, scope, principal_id: str, *, limit: int = 25) -> tuple[dict, ...]:
        """Minimal canonical IAM facts only, after independent disclosure Policy.

        No credentials, actor names, metadata payloads, policy text or foreign
        scope events. This is a projection of actual committed records, not a feed
        synthesized from mutation receipts.
        """
        from eaag_domain.governance import Scope
        from eaag_domain.values import identifier

        identifier(principal_id)
        if not isinstance(scope, Scope) or type(limit) is not int or not 1 <= limit <= 25:
            raise InvalidValue("Invalid activity projection")
        with self._lock:
            values = []
            for record in sorted(self._committed.values(), key=lambda row: row.sequence, reverse=True):
                event = record.event
                if event.scope != scope:
                    continue
                subject = event.resource.resource_id if event.resource and event.resource.kind == "principal" else None
                actor = getattr(event, "principal", None)
                own_authentication = event.event_type.value == "authentication" and actor and actor.principal_id == principal_id
                if subject != principal_id and not own_authentication:
                    continue
                if event.event_type not in {
                    # Restrict to identity/membership facts, never operational
                    # data/query/exposure history implicit in platform authority.
                    AuditEventType.AUTHENTICATION, AuditEventType.PRINCIPAL_CHANGE,
                    AuditEventType.MEMBERSHIP_CHANGE, AuditEventType.ROLE_ASSIGNMENT,
                    AuditEventType.RESOURCE_READ,
                }:
                    continue
                values.append({"auditEventId": event.audit_event_id,
                               "occurredAt": event.occurred_at.isoformat(),
                               "action": event.action, "outcome": event.outcome.value,
                               "scope": {"type": scope.kind,
                                   **({"organizationId": scope.organization_id.value} if scope.organization_id else {}),
                                   **({"workspaceId": scope.workspace_id.value} if scope.workspace_id else {})}})
                if len(values) == limit:
                    break
            return tuple(values)

    # AuditOutboxStore
    def pending(self, limit: int) -> tuple[AuditOutboxEntry, ...]:
        if not 1 <= limit <= 256:
            raise InvalidValue("invalid-pending-limit")
        with self._lock:
            ordered = sorted(
                (
                    d
                    for d in self._delivery.values()
                    if d.entry.delivery_state is DeliveryState.PENDING
                ),
                key=lambda d: d.entry.record.sequence,
            )
            return tuple(d.entry for d in ordered[:limit])

    def claim(self, audit_event_id: str, attempt_id: str, now: datetime, until: datetime) -> bool:
        with self._lock:
            delivery = self._delivery.get(audit_event_id)
            if delivery is None or delivery.entry.delivery_state is not DeliveryState.PENDING:
                return False
            entry = delivery.entry
            delivery.entry = AuditOutboxEntry(
                entry.record,
                DeliveryState.CLAIMED,
                entry.attempts + 1,
                now,
                until,
                entry.last_error_reason,
            )
            delivery.attempt_id = attempt_id
            return True

    def acknowledge(self, audit_event_id: str, attempt_id: str) -> bool:
        with self._lock:
            delivery = self._delivery.get(audit_event_id)
            if delivery is None or delivery.attempt_id != attempt_id:
                return False
            entry = delivery.entry
            if entry.delivery_state is not DeliveryState.CLAIMED:
                return False
            delivery.entry = AuditOutboxEntry(entry.record, DeliveryState.ACKED, entry.attempts)
            delivery.attempt_id = None
            return True

    def quarantine(self, audit_event_id: str, reason: str) -> bool:
        with self._lock:
            delivery = self._delivery.get(audit_event_id)
            if delivery is None:
                return False
            entry = delivery.entry
            if entry.delivery_state is not DeliveryState.PENDING:
                return False
            delivery.entry = AuditOutboxEntry(
                entry.record, DeliveryState.QUARANTINED, entry.attempts, None, None, reason
            )
            delivery.attempt_id = None
            return True

    def recover_stale(self, now: datetime) -> int:
        with self._lock:
            recovered = 0
            for delivery in self._delivery.values():
                entry = delivery.entry
                if (
                    entry.delivery_state is DeliveryState.CLAIMED
                    and entry.claim_expires_at is not None
                    and entry.claim_expires_at <= now
                ):
                    delivery.entry = AuditOutboxEntry(
                        entry.record,
                        DeliveryState.PENDING,
                        entry.attempts,
                        None,
                        None,
                        entry.last_error_reason,
                    )
                    delivery.attempt_id = None
                    recovered += 1
            return recovered

    def pending_count(self) -> int:
        with self._lock:
            return self.pending_count_locked()

    def pending_count_locked(self) -> int:
        return sum(
            1 for d in self._delivery.values() if d.entry.delivery_state is DeliveryState.PENDING
        )


class SyntheticAuditReferences(AuditReferences):
    def __init__(self) -> None:
        self._events = 0
        self._attempts = 0

    def audit_event_id(self) -> str:
        self._events += 1
        return f"audit-event-{self._events}"

    def delivery_attempt_id(self) -> str:
        self._attempts += 1
        return f"delivery-attempt-{self._attempts}"


@dataclass
class SyntheticTransport(AuditTransport):
    """Scripted send outcomes; never contacts a real destination."""

    sent: list[VersionedAuditEvent] = field(default_factory=list)
    succeed: bool = True
    raise_error: bool = False

    def send(self, event: VersionedAuditEvent) -> bool:
        self.sent.append(event)
        if self.raise_error:
            raise ConnectionError("synthetic transport failure")
        return self.succeed


class FixedAuditClock:
    def __init__(self, at: datetime) -> None:
        self.at = at

    def now(self) -> datetime:
        return self.at


def later(base: datetime, seconds: int) -> datetime:
    return base + timedelta(seconds=seconds)
