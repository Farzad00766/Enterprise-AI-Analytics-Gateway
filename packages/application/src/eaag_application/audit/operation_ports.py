"""Bounded S05 orchestration contracts; not public API or a second Audit model."""

import re
from contextvars import ContextVar
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from eaag_domain.audit import AuditEvent
from eaag_domain.errors import DomainError, InvalidValue
from eaag_domain.values import identifier

_SAFE_CONTEXT_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_REQUEST_CORRELATION: ContextVar[str | None] = ContextVar(
    "eaag_request_correlation", default=None,
)
_MANAGEMENT_OPERATION: ContextVar[str | None] = ContextVar(
    "eaag_management_operation", default=None,
)


def _safe_context_token(value: str | None) -> str | None:
    return value if isinstance(value, str) and _SAFE_CONTEXT_TOKEN.fullmatch(value) else None


def set_request_correlation(value: str):
    return _REQUEST_CORRELATION.set(_safe_context_token(value))


def reset_request_correlation(token) -> None:
    _REQUEST_CORRELATION.reset(token)


def current_request_correlation() -> str:
    return _REQUEST_CORRELATION.get() or "unavailable"


def set_management_operation(value: str):
    return _MANAGEMENT_OPERATION.set(_safe_context_token(value))


def reset_management_operation(token) -> None:
    _MANAGEMENT_OPERATION.reset(token)


def current_management_operation() -> str:
    return _MANAGEMENT_OPERATION.get() or "unknown"


class OperationalDiagnosticCode(StrEnum):
    MANDATORY_AUDIT_FAILED = "MANDATORY_AUDIT_FAILED"
    BUSINESS_COMMIT_INDETERMINATE = "BUSINESS_COMMIT_INDETERMINATE"
    BUSINESS_ROLLBACK_INDETERMINATE = "BUSINESS_ROLLBACK_INDETERMINATE"
    AUDIT_COMMIT_INDETERMINATE = "AUDIT_COMMIT_INDETERMINATE"
    AUDIT_ROLLBACK_INDETERMINATE = "AUDIT_ROLLBACK_INDETERMINATE"


@dataclass(frozen=True, slots=True)
class OperationalDiagnostic:
    code: OperationalDiagnosticCode
    correlation_id: str

    def __post_init__(self):
        if type(self.code) is not OperationalDiagnosticCode:
            raise InvalidValue("Unsupported operational diagnostic")
        # AuditEvent correlation_id already uses the canonical identifier
        # validator. There is no separate CorrelationId type or optional
        # correlation in this operation's established contract.
        identifier(self.correlation_id)


class OperationalDiagnostics(Protocol):
    def report(self, diagnostic: OperationalDiagnostic) -> None: ...


class ReportingStatus(StrEnum):
    RETURNED_DELIVERY_UNCONFIRMED = "returned-delivery-unconfirmed"
    FAILED_DELIVERY_UNCONFIRMED = "failed-delivery-unconfirmed"


@dataclass(frozen=True, slots=True)
class DiagnosticReport:
    diagnostic: OperationalDiagnostic
    status: ReportingStatus


class Completion(StrEnum):
    COMMITTED = "committed"
    ROLLED_BACK = "rolled-back"
    INDETERMINATE = "indeterminate"


class AuditPersistence(StrEnum):
    NOT_ATTEMPTED = "not-attempted"
    COMMITTED = "committed"
    FAILED = "failed"
    INDETERMINATE = "indeterminate"


class AuditRootStartFailure(Exception):
    """Internal startup/cleanup evidence; never a public error or raw cause."""

    def __init__(self, cleanup: Completion):
        if type(cleanup) is not Completion or cleanup is Completion.COMMITTED:
            raise InvalidValue("Invalid Audit startup cleanup")
        self.cleanup = cleanup
        super().__init__("Audit root unavailable")


class AuditRoot(Protocol):
    def append(self, event: AuditEvent) -> None: ...
    def commit(self) -> Completion: ...
    def rollback(self) -> Completion: ...
    def terminated(self) -> bool: ...


class BusinessAuditRoot(AuditRoot, Protocol):
    def ensure(self, event: AuditEvent) -> None: ...
    def mark_failed(self) -> None: ...


class AuditOperationRoots(Protocol):
    def begin_business(self) -> BusinessAuditRoot: ...
    def begin_audit_only(self) -> AuditRoot: ...


@dataclass(frozen=True, slots=True)
class OperationResult:
    """Internal orchestration evidence, never serialize this as a public DTO."""

    business: Completion
    audit: AuditPersistence
    error: DomainError | None
    diagnostics: tuple[DiagnosticReport, ...] = ()
    value: object = None

    @property
    def succeeded(self) -> bool:
        return (
            self.business is Completion.COMMITTED and self.audit is AuditPersistence.COMMITTED
            and self.error is None
        )
