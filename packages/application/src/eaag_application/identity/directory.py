"""P01 authorized directory query contract; no runtime adapter or ambient authority.

FR-IDENT-003 / AC-IDENT-002, IAM-AD-011. The transaction's authorization and
visible-page projection must share current authoritative identity/Policy facts.
This module deliberately does not implement a second identity store.
"""

from dataclasses import dataclass
from types import TracebackType
from typing import Protocol, Self

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, SecretText
from eaag_domain.organizations import MembershipStatus
from eaag_domain.policy import Evaluation, Effect
from eaag_domain.values import ConcurrencyVersion, PrincipalReference, PrincipalType, ResourceName


@dataclass(frozen=True)
class DirectoryQuery:
    search: str = ""
    identity_status: AccountStatus | None = None
    membership_status: MembershipStatus | None = None
    sort: str = "principalId"
    descending: bool = False
    offset: int = 0
    limit: int = 25

    def __post_init__(self) -> None:
        if (
            type(self.search) is not str
            or len(self.search) > 128
            or any(ord(char) < 32 or ord(char) == 127 for char in self.search)
            or (self.identity_status is not None and not isinstance(self.identity_status, AccountStatus))
            or (self.membership_status is not None and not isinstance(self.membership_status, MembershipStatus))
            or type(self.sort) is not str
            or self.sort not in {"principalId", "displayName", "identityStatus"}
            or type(self.descending) is not bool
            or type(self.offset) is not int
            or not 0 <= self.offset <= 10000
            or type(self.limit) is not int
            or not 1 <= self.limit <= 25
        ):
            raise InvalidValue("Invalid bounded identity directory query")


@dataclass(frozen=True)
class IdentitySummary:
    principal: PrincipalReference
    display_name: ResourceName
    identity_status: AccountStatus
    identity_version: ConcurrencyVersion
    membership_status: MembershipStatus | None = None
    membership_version: ConcurrencyVersion | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.principal, PrincipalReference)
            or self.principal.principal_type is not PrincipalType.HUMAN_USER
            or not isinstance(self.display_name, ResourceName)
            or not isinstance(self.identity_status, AccountStatus)
            or not isinstance(self.identity_version, ConcurrencyVersion)
            or (
                self.membership_status is not None
                and not isinstance(self.membership_status, MembershipStatus)
            )
            or (
                self.membership_version is not None
                and not isinstance(self.membership_version, ConcurrencyVersion)
            )
            or (self.membership_status is None) != (self.membership_version is None)
        ):
            raise InvalidValue("Invalid minimal identity summary")


@dataclass(frozen=True)
class DirectoryPage:
    scope: Scope
    items: tuple[IdentitySummary, ...]
    total: int
    offset: int
    limit: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.scope, Scope)
            or self.scope.kind not in {"platform", "organization"}
            or type(self.items) is not tuple
            or any(not isinstance(item, IdentitySummary) for item in self.items)
            or type(self.total) is not int
            or self.total < 0
            or type(self.offset) is not int
            or not 0 <= self.offset <= 10000
            or type(self.limit) is not int
            or not 1 <= self.limit <= 25
            or len(self.items) > self.limit
            or len(self.items) != min(self.limit, max(0, self.total - self.offset))
            or len({item.principal.principal_id for item in self.items}) != len(self.items)
            or any(
                (item.membership_status is not None) != (self.scope.kind == "organization")
                for item in self.items
            )
        ):
            raise InvalidValue("Invalid scoped directory page")


class DirectoryTransaction(Protocol):
    """Owning read capability, not a SQL connection or caller-supplied identity.

    authorize authenticates the opaque session and evaluates explicit platform or
    Organization directory Policy. visible_page must apply that authorized scope
    BEFORE search/filter/count/sort/page, with principalId as stable tie-breaker.
    No email, provider subject, credentials, session material or foreign identity
    may be included. Read denial/success Audit follows canonical owning policy.
    """

    def __enter__(self) -> Self: ...
    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def authorize(self, scope: Scope) -> Evaluation: ...
    def visible_page(self, scope: Scope, query: DirectoryQuery) -> DirectoryPage: ...


class DirectoryStore(Protocol):
    def begin(self, authentication: SecretText) -> DirectoryTransaction: ...


class IdentityDirectory:
    def __init__(self, store: DirectoryStore):
        self.store = store

    def discover(
        self, authentication: SecretText, scope: Scope, query: DirectoryQuery
    ) -> DirectoryPage:
        if (
            not isinstance(authentication, SecretText)
            or not isinstance(scope, Scope)
            or scope.kind not in {"platform", "organization"}
            or not isinstance(query, DirectoryQuery)
            or (scope.kind == "platform" and query.membership_status is not None)
        ):
            raise InvalidValue("Explicit directory scope and query required")
        with self.store.begin(authentication) as tx:
            decision = tx.authorize(scope)
            if (
                not isinstance(decision, Evaluation)
                or decision.effect is not Effect.ALLOW
                or decision.obligations
                or decision.composition is not None
            ):
                raise AuthorizationDenied("Identity directory unavailable")
            page = tx.visible_page(scope, query)
            if (
                not isinstance(page, DirectoryPage)
                or page.scope != scope
                or page.offset != query.offset
                or page.limit != query.limit
            ):
                raise DependencyUnavailable("Invalid authorized directory projection")
            # Recheck immutable projection invariants even for adapter-built values.
            page.__post_init__()
            return page
