"""Immutable internal context facts. None of these values is a policy decision."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import Scope, permission
from eaag_domain.identity import AuthenticatedIdentity
from eaag_domain.values import OrganizationId, WorkspaceId, aware_timestamp, identifier


def security_time(value: datetime) -> None:
    aware_timestamp(value)
    if value.utcoffset() != timedelta(0):
        raise InvalidValue("Security timestamps must be UTC")


class FactOrigin(StrEnum):
    POSTGRESQL = "isolated-authoritative-postgresql"
    SYNTHETIC = "isolated-synthetic"


@dataclass(frozen=True)
class ScopeSelector:
    scope: Scope

    @classmethod
    def parse(cls, values: Mapping[str, object]) -> "ScopeSelector":
        if not isinstance(values, Mapping) or set(values) - {
            "type",
            "organizationId",
            "workspaceId",
        }:
            raise InvalidValue("Only explicit scope selectors are accepted")
        kind = values.get("type")
        if not isinstance(kind, str):
            raise InvalidValue("Explicit scope type required")
        org, ws = values.get("organizationId"), values.get("workspaceId")
        if ("organizationId" in values and not isinstance(org, str)) or (
            "workspaceId" in values and not isinstance(ws, str)
        ):
            raise InvalidValue("Selector identifiers must be canonical strings")
        return cls(
            Scope(
                kind,
                OrganizationId(org) if isinstance(org, str) else None,
                WorkspaceId(ws) if isinstance(ws, str) else None,
            )
        )


@dataclass(frozen=True)
class ResolvedTenantContext:
    identity: AuthenticatedIdentity
    scope: Scope
    permissions: frozenset[str]
    versions: tuple[tuple[str, str, int], ...]
    origin: FactOrigin
    resolved_at: datetime
    expires_at: datetime
    authentication_valid_until: datetime
    request_id: str
    correlation_id: str
    authorization_context_reference: str
    catalogue: tuple[tuple[str, str, str], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.identity, AuthenticatedIdentity) or not isinstance(
            self.scope, Scope
        ):
            raise InvalidValue("Typed identity/scope facts required")
        if self.identity.authentication.subject != self.identity.principal.principal_id:
            raise InvalidValue("Authentication subject mismatch")
        if self.scope.kind not in {"organization", "workspace"}:
            raise AuthorizationDenied("Platform/resource context resolution unsupported")
        if not isinstance(self.origin, FactOrigin) or not isinstance(self.permissions, frozenset):
            raise InvalidValue("Immutable known context facts required")
        if (
            not isinstance(self.versions, tuple)
            or not self.versions
            or any(
                not isinstance(item, tuple)
                or len(item) != 3
                or type(item[2]) is not int
                or item[2] < 1
                for item in self.versions
            )
        ):
            raise InvalidValue("Complete immutable version evidence required")
        for kind, ref, _ in self.versions:
            identifier(kind)
            identifier(ref)
        if len({(kind, ref) for kind, ref, _ in self.versions}) != len(self.versions):
            raise InvalidValue("Duplicate version evidence")
        if not isinstance(self.catalogue, tuple) or any(
            not isinstance(item, tuple) for item in self.catalogue
        ):
            raise InvalidValue("Immutable catalogue evidence required")
        for value in self.permissions:
            permission(value, self.scope)
        for timestamp in (
            self.resolved_at,
            self.expires_at,
            self.authentication_valid_until,
            self.identity.authentication.authenticated_at,
            self.identity.authentication.expires_at,
        ):
            security_time(timestamp)
        if not (
            self.identity.authentication.authenticated_at
            <= self.resolved_at
            < self.expires_at
            <= self.authentication_valid_until
            <= self.identity.authentication.expires_at
        ):
            raise InvalidValue("Inconsistent context/authentication validity")
        for value in (self.request_id, self.correlation_id, self.authorization_context_reference):
            identifier(value)

    def require_current_time(self, now: datetime) -> None:
        security_time(now)
        if now < self.resolved_at or now >= self.expires_at:
            raise AuthorizationDenied("Context expired or clock moved backwards")
