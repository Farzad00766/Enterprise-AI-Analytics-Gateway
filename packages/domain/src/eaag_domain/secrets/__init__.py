"""Provider-independent Secret Management values."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.values import (
    PrincipalReference,
    PrincipalType,
    ResourceReference,
    aware_timestamp,
    identifier,
)


class SecretPurpose(StrEnum):
    SOURCE_READ = "source-read"
    IDENTITY_SIGNING = "identity-signing"
    SERVICE_AUTH = "service-auth"
    LLM_PROVIDER = "llm-provider"
    ANALYTICAL_EXPORT = "analytical-export"


class SecretOperation(StrEnum):
    CONNECT_READ_ONLY = "connect-read-only"
    SIGN = "sign"
    AUTHENTICATE_PROVIDER = "authenticate-provider"


@dataclass(frozen=True, slots=True)
class SecretReference:
    secret_id: str
    provider_id: str
    scope: Scope
    version: str
    purpose: SecretPurpose

    def __post_init__(self) -> None:
        for value in (self.secret_id, self.provider_id, self.version):
            identifier(value)
        if type(self.scope) is not Scope or type(self.purpose) is not SecretPurpose:
            raise InvalidValue("Invalid secret scope or purpose")
        self.scope.__post_init__()


@dataclass(frozen=True, slots=True)
class SecretBinding:
    """Authoritative metadata for one version and destination. Provisioned outside the broker."""

    reference: SecretReference
    target: ResourceReference
    audience: str
    operation: SecretOperation
    target_kind: str = "synthetic-read-only-source"

    def __post_init__(self) -> None:
        if (
            type(self.reference) is not SecretReference
            or type(self.target) is not ResourceReference
            or type(self.operation) is not SecretOperation
        ):
            raise InvalidValue("Invalid secret binding")
        identifier(self.audience)
        if self.target_kind != "synthetic-read-only-source":
            raise InvalidValue("Unsupported isolated secret target type")


@dataclass(frozen=True, slots=True)
class WorkloadIdentity:
    principal: PrincipalReference
    scope: Scope
    audience: str
    revision: int
    issued_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        if (
            type(self.principal) is not PrincipalReference
            or self.principal.principal_type is not PrincipalType.RUNTIME_IDENTITY
            or type(self.scope) is not Scope
            or self.scope.kind not in {"organization", "workspace"}
            or type(self.revision) is not int
            or self.revision < 1
        ):
            raise InvalidValue("Invalid isolated workload enrollment")
        identifier(self.audience)
        aware_timestamp(self.issued_at)
        aware_timestamp(self.expires_at)
        if self.issued_at >= self.expires_at:
            raise InvalidValue("Invalid workload lifetime")

    def require_current_time(self, now: datetime) -> None:
        if not self.issued_at <= now < self.expires_at:
            raise AuthorizationDenied("Workload authority unavailable")
