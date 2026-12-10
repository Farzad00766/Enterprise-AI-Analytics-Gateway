"""Explicit, isolated organization-local delivery. No real transport is composed here."""

from dataclasses import dataclass
from enum import StrEnum

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId

from eaag_application.audit.ports import (
    AuditClock,
    AuditReferences,
    AuditTransport,
    ScopedDeliveryDecision,
    ScopedDeliveryStatus,
    ScopedIntegrityDeliveryStore,
    VerifiedDeliveryClaim,
)


class ScopedRunOutcome(StrEnum):
    EMPTY = "empty"
    BLOCKED = "integrity-blocked"
    WAITING = "earlier-obligation-unresolved"
    HISTORY_LIMIT = "history-verification-bound-exceeded"
    STALE = "claim-or-history-changed"
    BATCH_LIMIT = "batch-limit"
    TRANSPORT_FAILED = "transport-failed"
    ACK_UNCONFIRMED = "ack-unconfirmed"


@dataclass(frozen=True, slots=True)
class ScopedDeliveryReport:
    delivered: int
    quarantined: int
    recovered: int
    outcome: ScopedRunOutcome


class ScopedIntegrityDeliveryWorker:
    """One trusted scope; durable barrier and verification are adapter responsibilities.

    The final authorization is a local decision boundary, not a distributed fencing token.
    No database lock is held during the synthetic transport call. An authorization already
    committed cannot be recalled by a later block; external transport remains out of scope.
    """

    def __init__(
        self,
        store: ScopedIntegrityDeliveryStore,
        transport: AuditTransport,
        clock: AuditClock,
        references: AuditReferences,
        *,
        batch_limit: int = 32,
        claim_ttl_seconds: int = 30,
    ) -> None:
        if (
            type(batch_limit) is not int or not 1 <= batch_limit <= 32
            or type(claim_ttl_seconds) is not int or not 1 <= claim_ttl_seconds <= 300
        ):
            raise InvalidValue("invalid-scoped-delivery-bounds")
        if not isinstance(store.organization_id, OrganizationId):
            raise AuthorizationDenied("Explicit audit organization required")
        self.store, self.transport, self.clock, self.references = store, transport, clock, references
        self.organization_id = store.organization_id
        self.batch_limit, self.claim_ttl_seconds = batch_limit, claim_ttl_seconds

    def _checked(self, decision: ScopedDeliveryDecision) -> ScopedDeliveryDecision:
        if self.store.organization_id != self.organization_id:
            raise AuthorizationDenied("Audit delivery scope changed")
        if not isinstance(decision, ScopedDeliveryDecision):
            raise DependencyUnavailable("Invalid scoped audit delivery result")
        decision.__post_init__()
        if decision.claim is not None and decision.claim.record.event.scope != Scope(
            "organization", self.organization_id
        ):
            raise AuthorizationDenied("Foreign audit delivery claim")
        return decision

    @staticmethod
    def _stopped(decision: ScopedDeliveryDecision) -> ScopedRunOutcome:
        if decision.status in (ScopedDeliveryStatus.CLAIMED, ScopedDeliveryStatus.AUTHORIZED):
            raise DependencyUnavailable("Unexpected audit authorization phase")
        return ScopedRunOutcome(decision.status.value)

    def run(self) -> ScopedDeliveryReport:
        if self.store.organization_id != self.organization_id:
            raise AuthorizationDenied("Audit delivery scope changed")
        # Recovery changes only expired claimed -> pending; it does not unblock a scope.
        recovered = self.store.recover_stale(self.clock.now())
        if type(recovered) is not int or recovered < 0:
            raise DependencyUnavailable("Invalid audit recovery result")
        delivered = quarantined = 0
        for _ in range(self.batch_limit):
            attempt = self.references.delivery_attempt_id()
            prepared = self._checked(self.store.claim_verified_next(attempt, self.claim_ttl_seconds))
            quarantined += int(prepared.quarantined)
            if prepared.status is not ScopedDeliveryStatus.CLAIMED:
                return ScopedDeliveryReport(delivered, quarantined, recovered, self._stopped(prepared))
            claim = prepared.claim
            if not isinstance(claim, VerifiedDeliveryClaim) or claim.attempt_id != attempt:
                raise DependencyUnavailable("Unexpected audit claim identity")
            current = self._checked(self.store.authorize_claimed(claim))
            quarantined += int(current.quarantined)
            if current.status is not ScopedDeliveryStatus.AUTHORIZED:
                return ScopedDeliveryReport(delivered, quarantined, recovered, self._stopped(current))
            if current.claim != claim:
                raise DependencyUnavailable("Audit authorization does not bind current claim")
            try:
                sent = self.transport.send(claim.record.event)
            except Exception:
                sent = False
            if sent is not True:
                return ScopedDeliveryReport(
                    delivered, quarantined, recovered, ScopedRunOutcome.TRANSPORT_FAILED
                )
            if self.store.acknowledge(claim.record.event.audit_event_id, attempt) is not True:
                return ScopedDeliveryReport(
                    delivered, quarantined, recovered, ScopedRunOutcome.ACK_UNCONFIRMED
                )
            delivered += 1
        return ScopedDeliveryReport(delivered, quarantined, recovered, ScopedRunOutcome.BATCH_LIMIT)
