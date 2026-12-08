"""Owned repository facades and narrow cross-context facts, no SQLAlchemy objects."""

from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Protocol, Self

from eaag_domain.governance import RoleRepository, Scope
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


class Transaction(Protocol):
    @property
    def memberships(self) -> MembershipRepository: ...
    @property
    def roles(self) -> RoleRepository: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def required_coverage(self) -> frozenset[str]: ...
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
