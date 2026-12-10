"""Explicit isolated pending-record triage; not a delivery worker or chain verifier."""

from dataclasses import dataclass

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.values import OrganizationId

from eaag_application.audit.ports import (
    AuditIntegrityIsolationStore,
    InvalidPersistedAuditCandidate,
    PersistedIntegrityFailure,
    ReconstructedAuditCandidate,
)


@dataclass(frozen=True, slots=True)
class IntegrityIsolationReport:
    examined: int
    quarantined: int
    individually_valid_withheld: int


class IntegrityIsolationService:
    """Bounded triage with no transport authority while chain policy is unresolved.

    Each successful quarantine commits independently. A later failure does not roll
    back earlier durable quarantines. No success report is returned on partial failure.
    No claimed entry is recovered or altered by this service.
    """

    def __init__(self, store: AuditIntegrityIsolationStore, *, batch_limit: int = 32) -> None:
        if type(batch_limit) is not int or not 1 <= batch_limit <= 256:
            raise InvalidValue("Invalid integrity isolation batch bound")
        if not isinstance(store.organization_id, OrganizationId):
            raise AuthorizationDenied("Explicit audit organization required")
        self.store = store
        self.organization_id = store.organization_id
        self.batch_limit = batch_limit

    def run(self) -> IntegrityIsolationReport:
        if self.store.organization_id != self.organization_id:
            raise AuthorizationDenied("Audit isolation scope changed")
        candidates = self.store.pending_candidates(self.batch_limit)
        if type(candidates) is not tuple or len(candidates) > self.batch_limit:
            raise DependencyUnavailable("Invalid integrity isolation batch")
        previous_sequence = 0
        seen: set[str] = set()
        # Prevalidate the entire bounded identity envelope before any mutation. A
        # record-local failure is not an envelope/authority failure.
        for candidate in candidates:
            if not isinstance(
                candidate, (ReconstructedAuditCandidate, InvalidPersistedAuditCandidate)
            ):
                raise DependencyUnavailable("Invalid integrity isolation candidate")
            candidate.__post_init__()
            identity = candidate.identity
            identity.__post_init__()
            if identity.organization_id != self.organization_id:
                raise AuthorizationDenied("Foreign audit candidate scope")
            if identity.sequence <= previous_sequence or identity.audit_event_id in seen:
                raise DependencyUnavailable("Invalid integrity isolation order")
            previous_sequence = identity.sequence
            seen.add(identity.audit_event_id)
            if (
                isinstance(candidate, InvalidPersistedAuditCandidate)
                and candidate.failure is PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION
            ):
                # An unknown version may be valid for another compatible reader. Do
                # not silently convert a compatibility problem into durable corruption.
                raise DependencyUnavailable("Unsupported audit representation requires review")
        quarantined = 0
        for candidate in candidates:
            if isinstance(candidate, InvalidPersistedAuditCandidate):
                if self.store.organization_id != self.organization_id:
                    raise AuthorizationDenied("Audit isolation scope changed")
                if self.store.quarantine_invalid(candidate) is not True:
                    # False could be a claim/ACK/quarantine race or missing row. It is
                    # not a durable isolation success. Stop without guessing which.
                    raise DependencyUnavailable("Audit quarantine not established")
                quarantined += 1
        return IntegrityIsolationReport(len(candidates), quarantined, len(candidates) - quarantined)
