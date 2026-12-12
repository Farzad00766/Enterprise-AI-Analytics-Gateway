"""Commit confirmation through Audit-owned capabilities, with explicit attribution gating."""

from enum import StrEnum

from eaag_domain.audit import AuditEvent, AuditRecord
from eaag_domain.secrets import WorkloadIdentity

from eaag_application.secrets.service import AuditIntent


class Admission(StrEnum):
    CONFIRMED = "confirmed"
    UNCONFIRMED = "unconfirmed"
    UNSUPPORTED_ATTRIBUTION = "unsupported-attribution"


class OrganizationAuditConfirmation:
    """Audit-owned append transaction must return before separate readback is attempted."""

    def __init__(self, store: AuditIntent) -> None:
        self._store = store

    def confirm(self, event: AuditEvent) -> Admission:
        if type(event) is not AuditEvent or event.scope.kind != "organization":
            return Admission.UNSUPPORTED_ATTRIBUTION
        try:
            appended = self._store.append_intent(event)
            if (
                type(appended) is AuditRecord
                and appended.event == event
                and self._store.committed(event.audit_event_id) == appended
            ):
                return Admission.CONFIRMED
        except Exception:
            pass
        return Admission.UNCONFIRMED


class BlockedDurableSecretAudit:
    """Audit v1alpha1 has no canonical requester-plus-workload representation."""

    def confirm(self, event: AuditEvent, workload: WorkloadIdentity) -> bool:
        # Do not write a lossy substitute, even for an organization-scoped operation.
        return False
