"""Identity Management public pure model. Authentication never conveys tenant rights."""

import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from eaag_domain.errors import AuthorizationDenied, InvalidValue, InvariantViolation
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    aware_timestamp,
    bounded_text,
    identifier,
)


class AccountStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


@dataclass(frozen=True)
class IdentityPreferences:
    """Supported product regional preferences; never authorization attributes."""

    locale: str = "en"
    timezone: BusinessTimezone = BusinessTimezone("UTC")

    def __post_init__(self) -> None:
        if type(self.locale) is not str or self.locale not in {"en", "fa"} or not isinstance(self.timezone, BusinessTimezone):
            raise InvalidValue("Supported locale and typed IANA timezone required")


@dataclass(frozen=True)
class Principal:
    reference: PrincipalReference
    display_name: ResourceName
    status: AccountStatus
    version: ConcurrencyVersion
    preferences: IdentityPreferences = IdentityPreferences()

    def __post_init__(self) -> None:
        if not isinstance(self.reference, PrincipalReference) or not isinstance(
            self.display_name, ResourceName
        ):
            raise InvalidValue("Typed principal reference and display name required")
        if not isinstance(self.status, AccountStatus) or not isinstance(
            self.version, ConcurrencyVersion
        ) or not isinstance(self.preferences, IdentityPreferences):
            raise InvalidValue("Typed principal status and version required")

    def require_active(self, *, human: bool = False) -> None:
        if self.status is not AccountStatus.ACTIVE or (
            human and self.reference.principal_type is not PrincipalType.HUMAN_USER
        ):
            raise AuthorizationDenied("Authentication failed")

    def disable(self, expected: ConcurrencyVersion) -> "Principal":
        self.version.require(expected)
        if self.status is AccountStatus.DISABLED:
            raise InvariantViolation("Principal is already disabled")
        return replace(self, status=AccountStatus.DISABLED, version=self.version.next())

    def rename(self, name: ResourceName, expected: ConcurrencyVersion) -> "Principal":
        """Change supported profile metadata without changing eligibility or grants."""
        return self.edit_profile(name, self.preferences, expected)

    def edit_profile(
        self, name: ResourceName, preferences: IdentityPreferences, expected: ConcurrencyVersion,
    ) -> "Principal":
        self.version.require(expected)
        if not isinstance(name, ResourceName) or not isinstance(preferences, IdentityPreferences):
            raise InvalidValue("Typed principal profile required")
        if name == self.display_name and preferences == self.preferences:
            raise InvariantViolation("Principal profile is unchanged")
        return replace(self, display_name=name, preferences=preferences, version=self.version.next())

    def reactivate(self, expected: ConcurrencyVersion) -> "Principal":
        """Pure transition only; callers must coordinate authority, Audit and sessions."""
        self.version.require(expected)
        if self.status is not AccountStatus.DISABLED:
            raise InvariantViolation("Principal is not disabled")
        return replace(self, status=AccountStatus.ACTIVE, version=self.version.next())


@dataclass(frozen=True)
class ExternalIdentityReference:
    issuer: str
    subject: str

    def __post_init__(self) -> None:
        bounded_text(self.issuer)
        bounded_text(self.subject)
        if any(ord(char) < 32 for char in self.issuer + self.subject):
            raise InvalidValue("External identity contains control characters")


@dataclass(frozen=True)
class AuthenticationContext:
    issuer: str
    subject: str
    session_id: str
    authenticated_at: datetime
    expires_at: datetime
    methods: tuple[str, ...]
    strength: str

    def __post_init__(self) -> None:
        bounded_text(self.issuer)
        bounded_text(self.subject)
        identifier(self.session_id)
        aware_timestamp(self.authenticated_at)
        aware_timestamp(self.expires_at)
        if self.expires_at <= self.authenticated_at:
            raise InvalidValue("Authentication expiry must follow issuance")
        if (
            not isinstance(self.methods, tuple)
            or not 1 <= len(self.methods) <= 256
            or any(
                method not in {"password", "oidc", "certificate", "service-token"}
                for method in self.methods
            )
            or self.strength not in {"single-factor", "multi-factor", "workload"}
        ):
            raise InvalidValue("Invalid authentication assurance")


@dataclass(frozen=True)
class AuthenticatedIdentity:
    principal: PrincipalReference
    authentication: AuthenticationContext

    def __post_init__(self) -> None:
        if not isinstance(self.principal, PrincipalReference) or not isinstance(
            self.authentication, AuthenticationContext
        ):
            raise InvalidValue("Typed authentication evidence required")


@dataclass(frozen=True)
class SecretText:
    """Explicit in-memory boundary only; repr never discloses material."""

    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.value, str):
            raise InvalidValue("Secret input must be text")


@dataclass(frozen=True)
class Credential:
    principal_id: str
    verifier: SecretText = field(repr=False)
    version: int = 1
    revoked: bool = False

    def __post_init__(self) -> None:
        identifier(self.principal_id)
        if (
            not isinstance(self.verifier, SecretText)
            or type(self.version) is not int
            or self.version < 1
            or type(self.revoked) is not bool
        ):
            raise InvalidValue("Invalid credential record")


@dataclass(frozen=True)
class Session:
    principal_id: str
    context: AuthenticationContext
    digest: str = field(repr=False)
    credential_version: int = 1
    idle_expires_at: datetime | None = None
    revoked: bool = False

    def __post_init__(self) -> None:
        identifier(self.principal_id)
        if (
            not isinstance(self.context, AuthenticationContext)
            or self.context.subject != self.principal_id
            or not isinstance(self.digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", self.digest) is None
            or type(self.credential_version) is not int
            or self.credential_version < 1
            or type(self.revoked) is not bool
        ):
            raise InvalidValue("Invalid session record")
        if self.idle_expires_at is None:
            raise InvalidValue("Explicit idle expiration required")
        aware_timestamp(self.idle_expires_at)
        if not self.context.authenticated_at < self.idle_expires_at <= self.context.expires_at:
            raise InvalidValue("Invalid idle expiry")

    def require_live(self, now: datetime, principal: Principal, credential: Credential) -> None:
        aware_timestamp(now)
        principal.require_active(human=True)
        if (
            self.revoked
            or credential.revoked
            or self.principal_id != principal.reference.principal_id
            or credential.principal_id != self.principal_id
            or self.credential_version != credential.version
            or now < self.context.authenticated_at
            or now >= self.context.expires_at
            or (self.idle_expires_at is not None and now >= self.idle_expires_at)
        ):
            raise AuthorizationDenied("Authentication failed")


class PrincipalRepository(Protocol):
    def principal(self, principal_id: str) -> Principal | None: ...
    def external(self, reference: ExternalIdentityReference) -> Principal | None: ...


class ServiceIdentityProvider(Protocol):
    """No credential issuance or permissions are implied by this future boundary."""

    def authenticate(self, evidence: SecretText) -> AuthenticatedIdentity: ...
