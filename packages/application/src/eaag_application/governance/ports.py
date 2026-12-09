"""Owned repository facades and narrow cross-context facts, no SQLAlchemy objects."""

from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Protocol, Self

from eaag_domain.governance import Role, RoleAssignment, RoleRepository, Scope
from eaag_domain.organizations import MembershipRepository
from eaag_domain.values import PrincipalReference


class Eligibility(Protocol):
    def principal_active(self, principal: PrincipalReference) -> bool: ...
    def scope_active(self, scope: Scope) -> bool: ...


@dataclass(frozen=True)
class MutationDecision:
    allowed: bool = False
    delegable: frozenset[str] = frozenset()
    obligations: tuple[str, ...] = ()


class Authority(Protocol):
    def decide(
        self, actor: PrincipalReference, action: str, scope: Scope, permissions: frozenset[str]
    ) -> MutationDecision: ...


class CoverageRoles(Protocol):
    """Read-only owning-organization view; not mutation authority or inheritance."""

    def role(self, role_id: str) -> Role | None: ...
    def assignments(self, principal_id: str | None = None) -> tuple[RoleAssignment, ...]: ...


class Transaction(Protocol):
    @property
    def memberships(self) -> MembershipRepository: ...
    @property
    def roles(self) -> RoleRepository: ...
    @property
    def organization_coverage_roles(self) -> CoverageRoles: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def required_coverage(self) -> frozenset[str]:
        """Existing explicitly enrolled organization requirement, never workspace coverage."""
        ...

    def enroll_coverage(self, permissions: frozenset[str]) -> None: ...
    def evidence(self, action: str, actor: PrincipalReference) -> None: ...
    def commit_isolated(self) -> None: ...


class Store(Protocol):
    def begin(self, scope: Scope) -> Transaction: ...
    def close(self) -> None: ...


class Audit(Protocol):
    def stage(self, tx: Transaction, action: str, actor: PrincipalReference) -> bool: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


@dataclass(frozen=True)
class CandidatePermissions:
    principal: PrincipalReference
    scope: Scope
    permissions: frozenset[str]
    assignments: tuple[tuple[str, int], ...]
    roles: tuple[tuple[str, int], ...]
    memberships: tuple[int, ...]
    evaluated_at: datetime
    status: str = "candidate-only-not-policy-allow"
