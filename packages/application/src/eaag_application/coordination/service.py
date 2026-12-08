"""One outer transaction; existing AccessService owns its business rules and audit checks."""

from collections.abc import Callable
from typing import TypeVar

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvariantViolation
from eaag_domain.governance import Scope
from eaag_domain.values import ConcurrencyVersion, PrincipalReference

from eaag_application.coordination.ports import (
    CoordinatedTransaction,
    CoordinationAudit,
    CoordinatorStore,
    PlatformGrantStaging,
)
from eaag_application.governance import AccessService, CandidatePermissions
from eaag_application.governance.ports import Audit, Authority, Clock, MutationDecision, Transaction
from eaag_application.identity.ports import IdentityTransaction, OperatorAuthorization

T = TypeVar("T")


class BoundFacts:
    def __init__(self, tx: CoordinatedTransaction) -> None:
        self.tx = tx

    def principal_active(self, principal: PrincipalReference) -> bool:
        projection = self.tx.principal_eligibility(principal)
        return projection is not None and projection.active

    def scope_active(self, scope: Scope) -> bool:
        if scope.organization_id is None:
            return False
        projection = self.tx.scope_eligibility(scope.organization_id, scope.workspace_id)
        return projection is not None and projection.active


class BorrowedStore:
    """The existing command may request commit; it cannot end the physical transaction."""

    def __init__(self, tx: CoordinatedTransaction, scope: Scope) -> None:
        self.tx, self.scope = tx, scope

    def begin(self, scope: Scope) -> Transaction:
        if scope != self.scope:
            raise AuthorizationDenied("Cross-scope transaction reuse denied")
        return self.tx.access

    def close(self) -> None:
        raise InvariantViolation("Participant cannot close the coordinator")


class Coordinator:
    def resolve(
        self, actor: PrincipalReference, target: PrincipalReference, scope: Scope
    ) -> CandidatePermissions:
        # Resolution is also transaction-bound; candidate permissions never mean final Allow.
        with self.store.begin(scope) as tx:
            service = AccessService(
                BorrowedStore(tx, scope), BoundFacts(tx), self.authority, self.audit, self.clock
            )
            result = service.resolve(actor, target, scope)
            if self.audit.stage(tx.access, "rbac.resolve", actor) is not True:
                raise DependencyUnavailable("Mandatory audit intent unavailable")
            tx.access.commit_isolated()
            tx.finish()
            return result

    def __init__(
        self,
        store: CoordinatorStore,
        authority: Authority,
        audit: Audit,
        security_audit: CoordinationAudit,
        operator: OperatorAuthorization,
        clock: Clock,
    ) -> None:
        self.store, self.authority, self.audit = store, authority, audit
        self.security_audit, self.operator, self.clock = security_audit, operator, clock

    def access(self, scope: Scope, command: Callable[[AccessService], T]) -> T:
        # Internal typed use-case callback only, never supplied by a protocol or string.
        if scope.kind not in {"organization", "workspace"}:
            raise AuthorizationDenied("Explicit tenant scope required")
        with self.store.begin(scope) as tx:
            service = AccessService(
                BorrowedStore(tx, scope), BoundFacts(tx), self.authority, self.audit, self.clock
            )
            result = command(service)
            tx.finish()
            return result

    def disable(
        self, actor: PrincipalReference, target: PrincipalReference, expected: ConcurrencyVersion
    ) -> None:
        # This is a separately approved platform security operation, not tenant enumeration.
        if self.operator.permit("identity.coordinated.disable", target.principal_id) is not True:
            raise AuthorizationDenied("Security operator approval required")
        decision = self.authority.decide(
            actor, "identity.coordinated.disable", Scope("platform"), frozenset()
        )
        if (
            not isinstance(decision, MutationDecision)
            or decision.allowed is not True
            or decision.obligations
        ):
            raise AuthorizationDenied("Explicit security decision required")
        with self.store.begin(Scope("platform")) as tx:
            actor_fact = tx.principal_eligibility(actor)
            target_fact = tx.principal_eligibility(target)
            if (
                actor_fact is None
                or not actor_fact.active
                or target_fact is None
                or not target_fact.active
            ):
                raise AuthorizationDenied("Identity unavailable")
            target_fact.version.require(expected)
            tx.disable(target, expected)
            if self.security_audit.stage(tx, "identity.coordinated.disable", actor) is not True:
                raise DependencyUnavailable("Mandatory audit intent unavailable")
            tx.finish()


class ActualInitialGrant:
    """Actual grant staging is a participant capability, not generic Identity SQL access."""

    def __init__(self, operator: OperatorAuthorization) -> None:
        self.operator = operator

    def stage(self, transaction: IdentityTransaction, principal_id: str) -> bool:
        if self.operator.permit("identity.coordinated.bootstrap", principal_id) is not True:
            raise AuthorizationDenied("Bootstrap operator approval required")
        if not isinstance(transaction, PlatformGrantStaging):
            raise DependencyUnavailable("Atomic Governance participant required")
        transaction.stage_initial_platform_grant(principal_id)
        return True
