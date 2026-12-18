"""Fresh management authorization on an externally owned transaction.

No runtime factory, transport authority, commit or Audit bypass. The owning
participant acquires persisted projections; canonical ContextResolver and PDP
remain independent gates. A returned evaluation is not a reusable capability.
"""

from datetime import timedelta
from typing import Protocol

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, DomainError
from eaag_domain.governance import Scope
from eaag_domain.policy import Effect, Evaluation

from eaag_application.context.service import ContextResolver
from eaag_application.identity.session_ports import SessionInput
from eaag_application.policy.ports import ManagementFacts


class ManagementContextParticipant(Protocol):
    def projection(self, authentication: SessionInput, scope: Scope) -> ManagementFacts: ...
    def discovery_candidates(self, authentication: SessionInput, parent: Scope): ...
    def confirm_current(self, authentication: SessionInput) -> None: ...
    def mark_failed(self) -> None: ...


class ManagementPolicy(Protocol):
    def evaluate_management(self, facts, action, now, recovery=False) -> Evaluation: ...


class ManagementContextCoordinator:
    def __init__(self, participant: ManagementContextParticipant, policy: ManagementPolicy, clock):
        self.participant, self.policy, self.clock = participant, policy, clock

    def discovery_scopes(self, authentication: SessionInput, parent: Scope) -> tuple[Scope, ...]:
        """Bounded preparation: authorize IDs before names/search/count/pagination.

        S06 must hydrate only these scopes on the same root. This is not a public
        page DTO or a membership-only replacement for resource Policy.
        """
        try:
            if not isinstance(parent, Scope) or parent.kind not in {"platform", "organization"}:
                raise AuthorizationDenied("Scoped resource unavailable")
            result = []
            for scope in self.participant.discovery_candidates(authentication, parent):
                facts = self.participant.projection(authentication, scope)
                now = facts.candidates.evaluated_at
                ContextResolver.require_management_projection(
                    facts, now, scope.kind + ".read", recovery=True,
                )
                decision = self.policy.evaluate_management(
                    facts, scope.kind + ".read", now, True,
                )
                if not isinstance(decision, Evaluation) or decision.obligations:
                    raise DependencyUnavailable("Management discovery Policy unavailable")
                if decision.effect is Effect.ALLOW:
                    result.append(scope)
            self.participant.confirm_current(authentication)
            return tuple(result)
        except BaseException:
            self.participant.mark_failed()
            raise

    def authorize(self, authentication: SessionInput, scope: Scope, action: str) -> Evaluation:
        try:
            if type(authentication) is not SessionInput or not isinstance(scope, Scope):
                raise AuthorizationDenied("Scoped resource unavailable")
            # Recovery is selected by the closed operation, never a caller flag.
            recovery = action in {
                "organization.read", "organization.list", "organization.reactivate",
                "workspace.read", "workspace.list", "workspace.reactivate",
            }
            facts = self.participant.projection(authentication, scope)
            completed = self.clock.now()
            now = facts.candidates.evaluated_at
            if not now <= completed < min(
                now + timedelta(seconds=1), facts.identity.authentication.expires_at,
            ):
                raise AuthorizationDenied("Scoped resource unavailable")
            ContextResolver.require_management_projection(
                facts, now, action, recovery=recovery,
            )
            result = self.policy.evaluate_management(facts, action, now, recovery)
            if (
                not isinstance(result, Evaluation) or result.effect is not Effect.ALLOW
                or result.obligations
            ):
                raise AuthorizationDenied("Scoped resource unavailable")
            self.participant.confirm_current(authentication)
            return result
        except BaseException as error:
            self.participant.mark_failed()
            # Semantic domain failures (denied, conflict, unavailable, invalid
            # transaction) propagate unchanged and fail closed. Unexpected
            # evaluator/infrastructure exceptions become uniform unavailability;
            # they can never surface as authorization success.
            if isinstance(error, DomainError):
                raise
            if not isinstance(error, Exception):
                raise
            raise DependencyUnavailable("Management authorization unavailable") from None
