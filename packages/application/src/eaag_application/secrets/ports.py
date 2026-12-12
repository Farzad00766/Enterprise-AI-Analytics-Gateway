"""Narrow ports for isolated orchestration. No adapter or transport types."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from eaag_domain.audit import AuditEvent
from eaag_domain.context import ResolvedTenantContext
from eaag_domain.policy import Decision
from eaag_domain.secrets import SecretBinding, WorkloadIdentity

from eaag_application.audit import AdmissionStatus as AdmissionStatus
from eaag_application.audit import VersionedAuditAdmission as VersionedAuditAdmission


class AccessPhase(StrEnum):
    ISSUE = "issue"
    REDEEM = "redeem"
    REVOKE = "revoke"


@dataclass(frozen=True, slots=True)
class SecretPermit:
    context: ResolvedTenantContext
    decision: Decision
    workload: WorkloadIdentity | None = None
    workload_decision: Decision | None = None
    policy_audit_confirmed: bool = True


class SecretAuthorization(Protocol):
    """Trusted authority. Scripted single-subject permits are for existing unit fixtures."""

    def authorize(
        self, authentication: object, proof: object, binding: SecretBinding, phase: AccessPhase
    ) -> SecretPermit: ...


class DualActorAuditIntent(Protocol):
    def confirm(self, event: AuditEvent, workload: WorkloadIdentity) -> bool:
        """Return True only after confirmation with attribution for both actors."""


class WorkloadAuthority(Protocol):
    """Only proof validation is exposed to the authorization boundary."""

    def validate(self, proof: object) -> WorkloadIdentity: ...


class ProviderResult(StrEnum):
    OK = "ok"
    MISSING = "missing"
    VERSION_UNAVAILABLE = "version-unavailable"
    UNAVAILABLE = "unavailable"
    AMBIGUOUS = "ambiguous"


class SecretProvider(Protocol):
    def probe(self, binding: SecretBinding) -> ProviderResult:
        """Check exact version availability without retrieving material."""

    def use(self, binding: SecretBinding) -> ProviderResult:
        """Use material within the trusted adapter at the exact pinned target."""


class Clock(Protocol):
    def now(self) -> datetime: ...


class HandleEntropy(Protocol):
    def token(self) -> bytes: ...
