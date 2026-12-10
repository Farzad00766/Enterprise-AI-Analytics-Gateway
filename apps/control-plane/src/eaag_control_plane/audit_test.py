"""Test-only Audit composition. No startup hook, endpoint, worker thread or production wiring."""

from eaag_application.audit.ports import (
    AuditClock,
    AuditIntentWriter,
    AuditOutboxStore,
    AuditPartitionReader,
    AuditReferences,
    AuditTransport,
)
from eaag_application.audit.service import AuditService, DeliveryWorker, IntegrityVerifier
from eaag_domain.errors import AuthorizationDenied


def compose_audit_test(
    *,
    mode: str,
    writer: AuditIntentWriter,
    reader: AuditPartitionReader,
    outbox: AuditOutboxStore,
    transport: AuditTransport,
    references: AuditReferences,
    clock: AuditClock,
) -> tuple[AuditService, DeliveryWorker]:
    if mode != "isolated-audit-test":
        raise AuthorizationDenied("Production audit composition disabled")
    if not type(transport).__module__.startswith("eaag_application.testing"):
        raise AuthorizationDenied("Synthetic audit transport required")
    service = AuditService(writer, reader, outbox, references, clock)
    worker = DeliveryWorker(outbox, transport, IntegrityVerifier(), clock, references)
    return service, worker
