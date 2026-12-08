"""Product-owned participant capabilities; no database handles and no participant commit."""

from types import TracebackType
from typing import Protocol, Self, runtime_checkable

from eaag_domain.governance import Scope
from eaag_domain.values import ConcurrencyVersion, PrincipalReference

from eaag_application.governance.ports import Transaction
from eaag_application.identity.eligibility import IdentityEligibilityReader
from eaag_application.organizations.eligibility import ScopeEligibilityReader


class CoordinatedTransaction(IdentityEligibilityReader, ScopeEligibilityReader, Protocol):
    @property
    def access(self) -> Transaction: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
    def disable(self, principal: PrincipalReference, expected: ConcurrencyVersion) -> None: ...
    def stage_audit(self, action: str, actor: PrincipalReference) -> None: ...
    def finish(self) -> None: ...


class CoordinatorStore(Protocol):
    def begin(self, scope: Scope) -> CoordinatedTransaction: ...
    def close(self) -> None: ...


class CoordinationAudit(Protocol):
    def stage(self, tx: CoordinatedTransaction, action: str, actor: PrincipalReference) -> bool: ...


@runtime_checkable
class PlatformGrantStaging(Protocol):
    def stage_initial_platform_grant(self, principal_id: str) -> None: ...
