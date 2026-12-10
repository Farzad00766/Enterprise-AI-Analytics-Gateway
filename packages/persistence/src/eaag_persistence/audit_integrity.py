"""Candidate organization-local integrity gate over static Slice 06.4 capabilities."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from time import monotonic
from typing import Any

from eaag_application.audit.ports import (
    ScopedDeliveryDecision,
    ScopedDeliveryStatus,
    ScopedIntegrityDeliveryStore,
    VerifiedDeliveryClaim,
)
from eaag_domain.audit import DeliveryState
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, identifier
from sqlalchemy import Connection, text

from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.audit_history import (
    HistoryAssessment,
    HistoryFault,
    IntegrityBlockReason,
    assess_history,
)
from eaag_persistence.repositories import database_call


class PostgresIntegrityDeliveryStore(ScopedIntegrityDeliveryStore):
    """Explicit test-only composition. Ordinary runtime never owns or writes audit tables.

    All history reads, eligibility and claim operations share an organization advisory lock
    and physical transaction. The gate commits before any transport. A second transaction
    verifies the history and current nonce/expiry immediately before dispatch.
    """

    def __init__(self, store: PostgresAuditStore) -> None:
        self.store = store
        self._organization_id = store.organization_id

    @property
    def organization_id(self) -> OrganizationId:
        if self.store.organization_id != self._organization_id:
            raise AuthorizationDenied("Audit delivery scope changed")
        return self._organization_id

    def _parameters(self, **values: Any) -> dict[str, Any]:
        return {"org": self.organization_id.value, **values}

    def _lock(self, connection: Connection) -> bool:
        reason = database_call(
            lambda: connection.execute(
                text("SELECT audit.integrity_lock(:org)"), self._parameters()
            ).scalar_one(),
            capability="audit.integrity-lock",
        )
        if reason is None:
            return False
        if type(reason) is not str or reason not in {item.value for item in IntegrityBlockReason}:
            raise DependencyUnavailable("Unknown audit integrity block reason")
        return True

    def _page(self, connection: Connection, after: int, limit: int) -> Sequence[Mapping[str, Any]]:
        return database_call(
            lambda: [dict(row) for row in connection.execute(
                text("SELECT * FROM audit.integrity_history(:org,:after,:limit)"),
                self._parameters(after=after, limit=limit),
            ).mappings()],
            capability="audit.integrity-history",
        )

    def _assess(self, connection: Connection) -> HistoryAssessment:
        # Candidate-only time and row budgets. SQL statement/lock limits remain active.
        deadline = monotonic() + 10.0

        def fetch(after: int, limit: int) -> Sequence[Mapping[str, Any]]:
            if monotonic() >= deadline:
                raise DependencyUnavailable("Audit history verification time bound exceeded")
            rows = self._page(connection, after, limit)
            if monotonic() >= deadline:
                raise DependencyUnavailable("Audit history verification time bound exceeded")
            return rows

        result = assess_history(fetch, self.organization_id)
        if monotonic() >= deadline:
            raise DependencyUnavailable("Audit history verification time bound exceeded")
        return result

    def _latch(self, connection: Connection, fault: HistoryFault) -> None:
        if fault.identity.organization_id != self.organization_id:
            raise AuthorizationDenied("Foreign audit integrity fault")
        result = database_call(
            lambda: connection.execute(
                text("SELECT audit.integrity_block(:org,:id,:seq,:reason)"),
                self._parameters(
                    id=fault.identity.audit_event_id, seq=fault.identity.sequence,
                    reason=fault.reason.value,
                ),
            ).scalar_one(),
            capability="audit.integrity-block",
        )
        if type(result) is not str or result not in {item.value for item in IntegrityBlockReason}:
            raise DependencyUnavailable("Audit integrity block not established")

    def _quarantine_after_block(self, fault: HistoryFault) -> ScopedDeliveryDecision:
        # The latch has already committed. Quarantine is a separate conditional transaction;
        # failure cannot erase the barrier. A failed transition is not isolation success.
        if not fault.can_quarantine_pending:
            return ScopedDeliveryDecision(ScopedDeliveryStatus.BLOCKED)
        if fault.identity.organization_id != self.organization_id:
            raise AuthorizationDenied("Foreign audit integrity fault")
        if self.store.quarantine(fault.identity.audit_event_id, "integrity-verification-failed") is not True:
            raise DependencyUnavailable("Audit integrity blocked; quarantine not established")
        return ScopedDeliveryDecision(ScopedDeliveryStatus.BLOCKED, quarantined=True)

    def claim_verified_next(self, attempt_id: str, ttl_seconds: int) -> ScopedDeliveryDecision:
        identifier(attempt_id)
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 300:
            raise InvalidValue("Invalid audit claim duration")
        fault: HistoryFault | None = None
        with self.store.transaction(self.store.delivery, "eaag_s06_dispatch") as connection:
            if self._lock(connection):
                return ScopedDeliveryDecision(ScopedDeliveryStatus.BLOCKED)
            assessment = self._assess(connection)
            if assessment.fault is not None:
                fault = assessment.fault
                self._latch(connection, fault)
            elif assessment.bound_exceeded:
                return ScopedDeliveryDecision(ScopedDeliveryStatus.HISTORY_LIMIT)
            elif assessment.earliest is None:
                return ScopedDeliveryDecision(ScopedDeliveryStatus.EMPTY)
            else:
                earliest = assessment.earliest
                if earliest.state is not DeliveryState.PENDING:
                    return ScopedDeliveryDecision(ScopedDeliveryStatus.WAITING)
                if earliest.attempts >= 5:
                    retry_exhausted = earliest.record.event.audit_event_id
                    # Use the same transaction and scope lock for the conditional transition.
                    accepted = self._transition_on(
                        connection, retry_exhausted, None, "quarantine", "retry-limit-exceeded", 30
                    )
                    if not accepted:
                        return ScopedDeliveryDecision(ScopedDeliveryStatus.STALE)
                    return ScopedDeliveryDecision(ScopedDeliveryStatus.WAITING, quarantined=True)
                if not self._transition_on(
                    connection, earliest.record.event.audit_event_id, attempt_id, "claim", None,
                    ttl_seconds,
                ):
                    return ScopedDeliveryDecision(ScopedDeliveryStatus.STALE)
                return ScopedDeliveryDecision(
                    ScopedDeliveryStatus.CLAIMED, VerifiedDeliveryClaim(earliest.record, attempt_id)
                )
        if fault is None:
            raise DependencyUnavailable("Audit history assessment did not establish a decision")
        return self._quarantine_after_block(fault)

    def _transition_on(
        self, connection: Connection, event_id: str, claim: str | None, operation: str,
        reason: str | None, ttl: int,
    ) -> bool:
        return database_call(
            lambda: connection.execute(
                text("SELECT audit.transition(:org,:id,:claim,:op,:reason,:ttl)"),
                self._parameters(id=event_id, claim=claim, op=operation, reason=reason, ttl=ttl),
            ).scalar_one(),
            capability="audit.integrity-transition",
        ) is True

    def authorize_claimed(self, claim: VerifiedDeliveryClaim) -> ScopedDeliveryDecision:
        if not isinstance(claim, VerifiedDeliveryClaim):
            raise InvalidValue("Typed verified audit claim required")
        claim.__post_init__()
        if claim.record.event.scope != Scope("organization", self.organization_id):
            raise AuthorizationDenied("Foreign audit delivery claim")
        fault: HistoryFault | None = None
        with self.store.transaction(self.store.delivery, "eaag_s06_dispatch") as connection:
            if self._lock(connection):
                return ScopedDeliveryDecision(ScopedDeliveryStatus.BLOCKED)
            assessment = self._assess(connection)
            if assessment.fault is not None:
                fault = assessment.fault
                self._latch(connection, fault)
            elif assessment.bound_exceeded:
                return ScopedDeliveryDecision(ScopedDeliveryStatus.HISTORY_LIMIT)
            elif (
                assessment.earliest is None
                or assessment.earliest.state is not DeliveryState.CLAIMED
                or assessment.earliest.record != claim.record
            ):
                return ScopedDeliveryDecision(ScopedDeliveryStatus.STALE)
            else:
                accepted = database_call(
                    lambda: connection.execute(
                        text("SELECT audit.dispatch_ready(:org,:id,:claim)"),
                        self._parameters(id=claim.record.event.audit_event_id, claim=claim.attempt_id),
                    ).scalar_one(),
                    capability="audit.dispatch-ready",
                )
                if accepted is not True:
                    return ScopedDeliveryDecision(ScopedDeliveryStatus.STALE)
                return ScopedDeliveryDecision(ScopedDeliveryStatus.AUTHORIZED, claim)
        if fault is None:
            raise DependencyUnavailable("Audit history assessment did not establish a decision")
        return self._quarantine_after_block(fault)

    def acknowledge(self, audit_event_id: str, attempt_id: str) -> bool:
        _ = self.organization_id
        return self.store.acknowledge(audit_event_id, attempt_id)

    def recover_stale(self, now: datetime) -> int:
        _ = self.organization_id
        return self.store.recover_stale(now)
