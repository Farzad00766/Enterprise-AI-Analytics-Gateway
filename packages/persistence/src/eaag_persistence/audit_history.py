"""Bounded full-history assessment, over a trusted organization-locked projection.

Checks content digests and stored predecessor links; not authenticity or an external anchor.
No database/transport effects. The caller must keep acquisition in one appropriate transaction.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from eaag_application.audit.ports import (
    AuditCandidateIdentity,
    InvalidPersistedAuditCandidate,
    PersistedIntegrityFailure,
)
from eaag_domain.audit import AuditRecord, DeliveryState
from eaag_domain.errors import DependencyUnavailable, InvalidValue
from eaag_domain.values import OrganizationId

from eaag_persistence.audit_reconstruction import _scoped_identity, decode_persisted_record

PAGE_LIMIT = 64
HISTORY_LIMIT = 4096
_FIELDS = frozenset(("event_payload", "delivery_state", "attempts", "last_error_reason"))
_QUARANTINE_REASONS = frozenset((
    "integrity-verification-failed", "retry-limit-exceeded", "transport-permanent-failure"
))


class IntegrityBlockReason(StrEnum):
    RECORD = "record-integrity-failed"
    LINK = "chain-link-invalid"
    UNSUPPORTED = "unsupported-history-representation"
    OUTBOX = "missing-or-invalid-outbox"
    HISTORICAL = "historical-integrity-quarantine"


@dataclass(frozen=True, slots=True)
class HistoryFault:
    identity: AuditCandidateIdentity
    reason: IntegrityBlockReason
    can_quarantine_pending: bool = False


@dataclass(frozen=True, slots=True)
class HistoricalObligation:
    record: AuditRecord
    state: DeliveryState
    attempts: int


@dataclass(frozen=True, slots=True)
class HistoryAssessment:
    earliest: HistoricalObligation | None = None
    fault: HistoryFault | None = None
    bound_exceeded: bool = False


Page = Callable[[int, int], Sequence[Mapping[str, Any]]]


def assess_history(fetch: Page, organization: OrganizationId, *, bound: int = HISTORY_LIMIT) -> HistoryAssessment:
    if type(bound) is not int or not 1 <= bound <= HISTORY_LIMIT:
        raise InvalidValue("Invalid audit history verification bound")
    last_sequence = 0
    previous_digest: str | None = None
    earliest: HistoricalObligation | None = None
    seen: set[str] = set()
    while True:
        # One sentinel row proves the bound is exceeded. Never scan an unbounded history.
        size = min(PAGE_LIMIT, bound - len(seen) + 1)
        rows = fetch(last_sequence, size)
        if len(rows) > size:
            raise DependencyUnavailable("Audit history projection exceeded page bound")
        for row in rows:
            if len(seen) == bound:
                return HistoryAssessment(bound_exceeded=True)
            if not isinstance(row, Mapping) or frozenset(row) != _FIELDS:
                raise DependencyUnavailable("Unexpected audit history projection")
            payload = row["event_payload"]
            if not isinstance(payload, Mapping):
                raise DependencyUnavailable("Unexpected audit history event projection")
            identity = _scoped_identity(payload, organization)
            if identity.sequence <= last_sequence or identity.audit_event_id in seen:
                raise DependencyUnavailable("Invalid audit history order")
            seen.add(identity.audit_event_id)
            last_sequence = identity.sequence
            state, attempts, reason = row["delivery_state"], row["attempts"], row["last_error_reason"]
            if (
                type(state) is not str or state not in {item.value for item in DeliveryState}
                or type(attempts) is not int or not 0 <= attempts <= 1_000_000
                or (state == DeliveryState.QUARANTINED.value and (
                    type(reason) is not str or reason not in _QUARANTINE_REASONS
                ))
                or (state != DeliveryState.QUARANTINED.value and reason is not None)
            ):
                return HistoryAssessment(fault=HistoryFault(identity, IntegrityBlockReason.OUTBOX))
            delivery_state = DeliveryState(state)
            record = decode_persisted_record(payload, organization)
            if isinstance(record, InvalidPersistedAuditCandidate):
                unsupported = record.failure is PersistedIntegrityFailure.UNSUPPORTED_REPRESENTATION
                return HistoryAssessment(fault=HistoryFault(
                    identity,
                    IntegrityBlockReason.UNSUPPORTED if unsupported else IntegrityBlockReason.RECORD,
                    not unsupported and delivery_state is DeliveryState.PENDING,
                ))
            if record.previous_digest != previous_digest:
                return HistoryAssessment(fault=HistoryFault(
                    identity, IntegrityBlockReason.LINK, delivery_state is DeliveryState.PENDING
                ))
            previous_digest = record.integrity_digest
            if delivery_state is DeliveryState.QUARANTINED and reason == "integrity-verification-failed":
                return HistoryAssessment(fault=HistoryFault(identity, IntegrityBlockReason.HISTORICAL))
            # Never skip an earlier non-ACKed obligation, including a non-integrity quarantine.
            if earliest is None and delivery_state is not DeliveryState.ACKED:
                earliest = HistoricalObligation(record, delivery_state, attempts)
        if len(rows) < size:
            return HistoryAssessment(earliest=earliest)
