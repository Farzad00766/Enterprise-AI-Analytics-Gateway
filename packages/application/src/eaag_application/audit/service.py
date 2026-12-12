"""Audit Management application services and bounded delivery worker. No external effects."""

from dataclasses import dataclass
from datetime import timedelta

from eaag_domain.audit import (
    AuditEvent,
    AuditOutboxEntry,
    AuditRecord,
    DualActorAuditEvent,
    VersionedAuditEvent,
    versioned_compute_digest,
)
from eaag_domain.errors import DependencyUnavailable, InvalidValue

from eaag_application.audit.ports import (
    AuditClock,
    AuditIntegrityIsolationStore,
    AuditIntegrityVerifier,
    AuditIntentWriter,
    AuditOutboxStore,
    AuditPartitionReader,
    AuditReferences,
    AuditTransport,
)

# Isolated engineering guardrails, not approved production sizing or SLOs.
MAX_PENDING = 1024
MAX_RETRY_ATTEMPTS = 5
DEFAULT_CLAIM_TTL_SECONDS = 30
DEFAULT_BATCH_LIMIT = 32


@dataclass(frozen=True)
class DeliveryReport:
    delivered: int
    quarantined: int
    recovered: int
    remaining_pending: int


class IntegrityVerifier:
    """Detects ordinary-runtime content mutation where the digest was not recomputed."""

    def verify(self, record: AuditRecord) -> bool:
        try:
            return isinstance(
                record, AuditRecord
            ) and record.integrity_digest == versioned_compute_digest(record.event)
        except (InvalidValue, AttributeError):
            return False


class AuditService:
    def __init__(
        self,
        writer: AuditIntentWriter,
        reader: AuditPartitionReader,
        outbox: AuditOutboxStore,
        references: AuditReferences,
        clock: AuditClock,
    ) -> None:
        self.writer, self.reader, self.outbox = writer, reader, outbox
        self.references, self.clock = references, clock

    def append_intent(self, event: AuditEvent) -> AuditRecord:
        """Validate and durably append a mandatory intent. Raises; never silently drops."""
        if not isinstance(event, AuditEvent):
            raise InvalidValue("typed-audit-event-required")
        event.__post_init__()
        # Capacity reservation and duplicate recognition belong inside the writer's atomic
        # append boundary. A separate preflight would reject an identical retry at saturation.
        return self.writer.append_intent(event)

    def append_versioned_intent(self, event: VersionedAuditEvent) -> AuditRecord:
        """Validate and durably append a versioned (v1alpha1 or v1alpha2) mandatory intent."""
        if not isinstance(event, AuditEvent | DualActorAuditEvent):
            raise InvalidValue("typed-audit-event-required")
        event.__post_init__()
        return self.writer.append_versioned_intent(event)

    def committed(self, audit_event_id: str) -> AuditRecord | None:
        return self.reader.committed(audit_event_id)


class DeliveryWorker:
    """Historical synthetic delivery path; persisted delivery awaits chain-policy review."""

    def __init__(
        self,
        outbox: AuditOutboxStore,
        transport: AuditTransport,
        verifier: AuditIntegrityVerifier,
        clock: AuditClock,
        references: AuditReferences,
        *,
        claim_ttl_seconds: int = DEFAULT_CLAIM_TTL_SECONDS,
        batch_limit: int = DEFAULT_BATCH_LIMIT,
        max_attempts: int = MAX_RETRY_ATTEMPTS,
    ) -> None:
        if (
            type(batch_limit) is not int
            or not 1 <= batch_limit <= 256
            or type(max_attempts) is not int
            or not 1 <= max_attempts <= 5
            or type(claim_ttl_seconds) is not int
            or not 1 <= claim_ttl_seconds <= 300
        ):
            raise InvalidValue("invalid-delivery-bounds")
        self.outbox, self.transport, self.verifier = outbox, transport, verifier
        self.clock, self.references = clock, references
        self.claim_ttl_seconds, self.batch_limit, self.max_attempts = (
            claim_ttl_seconds,
            batch_limit,
            max_attempts,
        )

    def run(self) -> DeliveryReport:
        # The scoped persisted adapter now exposes record-local isolation. Do not
        # route it through the old batch delivery path while chain eligibility is
        # unresolved. This composition check is not a security sandbox.
        if isinstance(self.outbox, AuditIntegrityIsolationStore):
            raise DependencyUnavailable("Persisted audit delivery eligibility requires review")
        recovered = self.outbox.recover_stale(self.clock.now())
        delivered = 0
        quarantined = 0
        for entry in self.outbox.pending(self.batch_limit):
            result = self._deliver(entry)
            if result == "delivered":
                delivered += 1
            elif result == "quarantined":
                quarantined += 1
        return DeliveryReport(delivered, quarantined, recovered, self.outbox.pending_count())

    def _deliver(self, entry: AuditOutboxEntry) -> str:
        event_id = entry.record.event.audit_event_id
        if self.verifier.verify(entry.record) is not True:
            return (
                "quarantined"
                if self.outbox.quarantine(event_id, "integrity-verification-failed") is True
                else "claimed-elsewhere"
            )
        if entry.attempts >= self.max_attempts:
            return (
                "quarantined"
                if self.outbox.quarantine(event_id, "retry-limit-exceeded") is True
                else "claimed-elsewhere"
            )
        attempt_id = self.references.delivery_attempt_id()
        now = self.clock.now()
        claim_until = now + timedelta(seconds=self.claim_ttl_seconds)
        # Claim is its own short transaction, committed before any transport call.
        if self.outbox.claim(event_id, attempt_id, now, claim_until) is not True:
            return "claimed-elsewhere"
        try:
            sent = self.transport.send(entry.record.event)
        except Exception:
            sent = False
        if sent is True:
            # Acknowledgment is a separate short transaction; failure leaves the claim to expire.
            if self.outbox.acknowledge(event_id, attempt_id) is True:
                return "delivered"
            return "ambiguous-acknowledgment"
        # Non-permanent failure: leave the claim to expire and retry on a later run.
        return "retryable-failure"
