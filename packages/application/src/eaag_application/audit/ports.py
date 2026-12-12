"""Audit Management product-owned ports. No ORM, driver, broker or vendor SDK types."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

from eaag_domain.audit import (
    AuditEvent,
    AuditOutboxEntry,
    AuditRecord,
    DeliveryState,
    DualActorAuditEvent,
    VersionedAuditEvent,
)
from eaag_domain.errors import InvalidValue
from eaag_domain.values import OrganizationId, WorkspaceId, identifier


class AuditReferences(Protocol):
    def audit_event_id(self) -> str: ...
    def delivery_attempt_id(self) -> str: ...


class AuditClock(Protocol):
    def now(self) -> datetime: ...


class AuditIntentWriter(Protocol):
    """Durable mandatory-intent write inside the caller's active local transaction."""

    def require_capacity(self) -> None:
        """Fail closed when pending durable intent is saturated; never drop mandatory records."""

    def append_intent(self, event: AuditEvent) -> AuditRecord:
        """Atomically recognize duplicates, enforce capacity and append within the transaction."""

    def append_versioned_intent(self, event: VersionedAuditEvent) -> AuditRecord:
        """Version-aware append. The v1alpha1 path is unchanged; the v1alpha2 path verifies
        Workspace ownership authoritatively and persists dual-actor attribution."""


class AuditPartitionReader(Protocol):
    def committed(self, audit_event_id: str) -> AuditRecord | None: ...
    def committed_count(self) -> int: ...


class AdmissionStatus(StrEnum):
    CONFIRMED = "confirmed"
    BLOCKED = "integrity-blocked"
    REJECTED = "not-committed"
    UNCONFIRMED = "unconfirmed"


class VersionedAuditAdmission(Protocol):
    def admit(self, event: DualActorAuditEvent) -> AdmissionStatus: ...
    def terminal(self, event: DualActorAuditEvent) -> AdmissionStatus: ...
    def check_integrity(self, organization_id: OrganizationId) -> AdmissionStatus: ...


def delivery_scope_supported(event: VersionedAuditEvent) -> bool:
    return event.scope.kind == "organization" or (
        type(event) is DualActorAuditEvent and event.scope.kind == "workspace"
    )


class PersistedIntegrityFailure(StrEnum):
    """Record-local classification only; not a delivery or quarantine authorization."""

    INVALID_STRUCTURE = "invalid-persisted-structure"
    DIGEST_MISMATCH = "digest-mismatch"
    UNSUPPORTED_REPRESENTATION = "unsupported-persisted-representation"


@dataclass(frozen=True, slots=True)
class AuditCandidateIdentity:
    """Relational identity from the scoped acquisition boundary, not event metadata."""

    organization_id: OrganizationId
    audit_event_id: str
    sequence: int

    def __post_init__(self) -> None:
        if not isinstance(self.organization_id, OrganizationId):
            raise InvalidValue("invalid-audit-candidate-organization")
        self.organization_id.__post_init__()
        identifier(self.audit_event_id)
        if type(self.sequence) is not int or not 1 <= self.sequence <= 2**63 - 1:
            raise InvalidValue("invalid-audit-candidate-sequence")


@dataclass(frozen=True, slots=True)
class ReconstructedAuditCandidate:
    """Individually reconstructed record; no claim of chain or delivery eligibility."""

    identity: AuditCandidateIdentity
    entry: AuditOutboxEntry

    def __post_init__(self) -> None:
        if not isinstance(self.identity, AuditCandidateIdentity) or not isinstance(
            self.entry, AuditOutboxEntry
        ):
            raise InvalidValue("invalid-audit-candidate")
        self.identity.__post_init__()
        self.entry.__post_init__()
        if (
            self.entry.delivery_state is not DeliveryState.PENDING
            or self.entry.record.sequence != self.identity.sequence
            or self.entry.record.event.audit_event_id != self.identity.audit_event_id
            or not delivery_scope_supported(self.entry.record.event)
            or self.entry.record.event.scope.organization_id != self.identity.organization_id
        ):
            raise InvalidValue("audit-candidate-identity-mismatch")
        self.entry.record.__post_init__()
        if (
            self.entry.claimed_at is not None
            or self.entry.claim_expires_at is not None
            or self.entry.last_error_reason is not None
        ):
            raise InvalidValue("invalid-pending-audit-candidate")


@dataclass(frozen=True, slots=True)
class InvalidPersistedAuditCandidate:
    """Minimal scoped identity and bounded reason; never contains malformed content."""

    identity: AuditCandidateIdentity
    failure: PersistedIntegrityFailure

    def __post_init__(self) -> None:
        if not isinstance(self.identity, AuditCandidateIdentity) or not isinstance(
            self.failure, PersistedIntegrityFailure
        ):
            raise InvalidValue("invalid-audit-failure-candidate")
        self.identity.__post_init__()


AuditCandidate = ReconstructedAuditCandidate | InvalidPersistedAuditCandidate


class AuditCandidateReader(Protocol):
    """Read-only bounded candidate acquisition, not permission to deliver or quarantine."""

    def pending_candidates(self, limit: int) -> tuple[AuditCandidate, ...]: ...


@runtime_checkable
class AuditIntegrityIsolationStore(AuditCandidateReader, Protocol):
    """Trusted scoped isolation port; no transport or claim authority is exposed here."""

    @property
    def organization_id(self) -> OrganizationId: ...

    def quarantine_invalid(self, candidate: InvalidPersistedAuditCandidate) -> bool:
        """Return True only after a conditional pending quarantine has committed."""


class AuditOutboxStore(Protocol):
    """Mutable delivery state, kept separate from immutable event content."""

    def pending(self, limit: int) -> tuple[AuditOutboxEntry, ...]: ...
    def claim(
        self, audit_event_id: str, attempt_id: str, now: datetime, until: datetime
    ) -> bool: ...
    def acknowledge(self, audit_event_id: str, attempt_id: str) -> bool: ...
    def quarantine(self, audit_event_id: str, reason: str) -> bool: ...
    def recover_stale(self, now: datetime) -> int: ...
    def pending_count(self) -> int: ...


class AuditTransport(Protocol):
    """Explicit synthetic transport. A False return or raised failure means not delivered.

    Accepts the versioned event union; a synthetic transport that cannot faithfully represent a
    version must fail closed. Real SIEM compatibility is out of scope.
    """

    def send(self, event: VersionedAuditEvent) -> bool: ...


class AuditIntegrityVerifier(Protocol):
    def verify(self, record: AuditRecord) -> bool: ...


class ScopedDeliveryStatus(StrEnum):
    """Internal isolated decision, never an externally transferable authorization."""

    CLAIMED = "claimed"
    AUTHORIZED = "authorized"
    EMPTY = "empty"
    BLOCKED = "integrity-blocked"
    WAITING = "earlier-obligation-unresolved"
    HISTORY_LIMIT = "history-verification-bound-exceeded"
    STALE = "claim-or-history-changed"


@dataclass(frozen=True, slots=True)
class VerifiedDeliveryClaim:
    record: AuditRecord
    attempt_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.record, AuditRecord):
            raise InvalidValue("typed-audit-claim-required")
        self.record.__post_init__()
        if not delivery_scope_supported(self.record.event):
            raise InvalidValue("unsupported-audit-delivery-scope")
        identifier(self.attempt_id)


@dataclass(frozen=True, slots=True)
class ScopedDeliveryDecision:
    status: ScopedDeliveryStatus
    claim: VerifiedDeliveryClaim | None = None
    quarantined: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.status, ScopedDeliveryStatus) or type(self.quarantined) is not bool:
            raise InvalidValue("invalid-scoped-delivery-decision")
        ready = self.status in (ScopedDeliveryStatus.CLAIMED, ScopedDeliveryStatus.AUTHORIZED)
        if (ready and not isinstance(self.claim, VerifiedDeliveryClaim)) or (
            not ready and self.claim is not None
        ):
            raise InvalidValue("invalid-scoped-delivery-claim")
        if self.claim is not None:
            self.claim.__post_init__()
        if self.quarantined and self.status not in (
            ScopedDeliveryStatus.BLOCKED,
            ScopedDeliveryStatus.WAITING,
        ):
            raise InvalidValue("invalid-scoped-delivery-quarantine")


class ScopedIntegrityDeliveryStore(Protocol):
    """Trusted, explicit organization-scoped candidate; no production composition."""

    @property
    def organization_id(self) -> OrganizationId: ...

    def claim_verified_next(self, attempt_id: str, ttl_seconds: int) -> ScopedDeliveryDecision:
        """Verify bounded history and acquire the first eligible claim in one local transaction."""

    def authorize_claimed(self, claim: VerifiedDeliveryClaim) -> ScopedDeliveryDecision:
        """Fresh history, barrier, current nonce and post-lock lease check before dispatch."""

    def acknowledge(self, audit_event_id: str, attempt_id: str) -> bool: ...
    def recover_stale(self, now: datetime) -> int: ...


class WorkspaceOwnership(Protocol):
    """Authoritative Organization/Workspace-owned ownership fact, never a caller claim."""

    def verify(self, organization_id: OrganizationId, workspace_id: WorkspaceId) -> bool:
        """Return True only for a workspace that exists and is owned by the exact organization."""
