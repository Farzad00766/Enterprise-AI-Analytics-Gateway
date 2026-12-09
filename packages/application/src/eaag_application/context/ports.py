"""Consistent read participants; owning projections expose no database handles or secrets."""

from datetime import datetime
from types import TracebackType
from typing import Protocol, Self

from eaag_domain.context import FactOrigin
from eaag_domain.governance import Scope

from eaag_application.governance.ports import CandidatePermissions
from eaag_application.identity.session_ports import SessionFacts, SessionInput
from eaag_application.organizations.context_ports import MembershipFacts


class ContextSnapshot(Protocol):
    @property
    def origin(self) -> FactOrigin: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def authentication(self, value: SessionInput) -> SessionFacts: ...
    def membership(self, value: SessionInput, scope: Scope) -> MembershipFacts: ...
    def candidates(
        self, value: SessionInput, scope: Scope, membership_versions: tuple[int, ...], now: datetime
    ) -> CandidatePermissions: ...


class ContextStore(Protocol):
    def begin(self) -> ContextSnapshot: ...
    def close(self) -> None: ...


class ContextClock(Protocol):
    def now(self) -> datetime: ...


class ContextReferences(Protocol):
    def identifier(self) -> str: ...


class DelegationVerifier(Protocol):
    def require_unsupported(self, evidence: object) -> None: ...
