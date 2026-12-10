"""Synthetic Audit fixtures; no PostgreSQL, no real credentials, no production effects."""

from datetime import UTC, datetime
from types import SimpleNamespace

from eaag_application.audit.service import AuditService, DeliveryWorker, IntegrityVerifier
from eaag_application.testing.audit import (
    FixedAuditClock,
    MemoryAuditStore,
    SyntheticAuditReferences,
    SyntheticTransport,
)
from eaag_domain.audit import (
    ActorResolution,
    AuditEvent,
    AuditResource,
    EventType,
    Outcome,
    RedactedMetadata,
)
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType

ALICE = PrincipalReference("alice", PrincipalType.HUMAN_USER)
ORG_A = OrganizationId("org-a")
ORG_SCOPE = Scope("organization", ORG_A)
AT = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
DEFAULT_METADATA = RedactedMetadata(changed_field_names=("status",))


def event(
    event_id="audit-event-1",
    *,
    scope=None,
    event_type=EventType.MEMBERSHIP_CHANGE,
    outcome=Outcome.SUCCEEDED,
    principal=ALICE,
    action="membership.edit",
    reason_code="approved",
    request_id="request-1",
    correlation_id="correlation-1",
    actor_resolution=ActorResolution.AUTHENTICATED,
    redacted_metadata=DEFAULT_METADATA,
    **changes,
):
    return AuditEvent(
        audit_event_id=event_id,
        event_type=event_type,
        occurred_at=AT,
        scope=scope or ORG_SCOPE,
        action=action,
        outcome=outcome,
        reason_code=reason_code,
        request_id=request_id,
        correlation_id=correlation_id,
        classification="internal",
        actor_resolution=actor_resolution,
        principal=principal,
        resource=AuditResource("resource-1", "synthetic"),
        redacted_metadata=redacted_metadata,
        **changes,
    )


def fixture(*, max_pending=1024, succeed=True, at=AT):
    store = MemoryAuditStore(max_pending=max_pending)
    references = SyntheticAuditReferences()
    clock = FixedAuditClock(at)
    transport = SyntheticTransport(succeed=succeed)
    service = AuditService(store, store, store, references, clock)
    worker = DeliveryWorker(store, transport, IntegrityVerifier(), clock, references)
    return SimpleNamespace(
        store=store,
        references=references,
        clock=clock,
        transport=transport,
        service=service,
        worker=worker,
    )


def issue(f, **kwargs):
    event_id = kwargs.pop("event_id", f.references.audit_event_id())
    return f.service.append_intent(event(event_id=event_id, **kwargs))
