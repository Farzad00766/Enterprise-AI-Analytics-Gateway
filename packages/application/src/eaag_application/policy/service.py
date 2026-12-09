"""Trusted acquisition, normalized PDP results and single-use local synthetic PEP binding."""

from dataclasses import dataclass
from threading import Lock
from weakref import WeakKeyDictionary

from eaag_domain.context import ResolvedTenantContext
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
)
from eaag_domain.policy import (
    Decision,
    Effect,
    Evaluation,
    Facts,
    Invocation,
    PolicyInput,
    PolicySelection,
    ResourceFacts,
    selected_references,
)

from eaag_application.policy.ports import (
    AuditIntent,
    Clock,
    ContextInformation,
    Enforcement,
    Evaluator,
    PolicySource,
    References,
    ResourceInformation,
)


class IssuedDecision:
    """Opaque local invocation handle. Arbitrary Decision DTOs confer no execution capability."""

    __slots__ = ("__weakref__",)


@dataclass(frozen=True)
class Binding:
    authentication: object
    invocation: Invocation
    context: ResolvedTenantContext | None
    resource: ResourceFacts | None
    revisions: PolicyInput
    decision: Decision


class PolicyService:
    def __init__(
        self,
        information: ContextInformation,
        policies: PolicySource,
        resources: ResourceInformation,
        evaluator: Evaluator,
        enforcement: Enforcement,
        audit: AuditIntent,
        clock: Clock,
        references: References,
    ) -> None:
        self.information, self.policies, self.resources = information, policies, resources
        self.evaluator, self.enforcement, self.audit = evaluator, enforcement, audit
        self.clock, self.references = clock, references
        self._issued: WeakKeyDictionary[IssuedDecision, Binding] = WeakKeyDictionary()
        self._lock = Lock()

    def evaluate(self, authentication: object, invocation: Invocation) -> IssuedDecision:
        with self._lock:
            if len(self._issued) >= 128:
                raise DependencyUnavailable("Isolated policy invocation capacity exceeded")
        if type(invocation) is not Invocation:
            raise InvalidValue("typed-invocation-required")
        invocation.__post_init__()
        now = self.clock.now()
        context = None
        resource = None
        revisions: PolicyInput = ()
        try:
            context = self.information.resolve(authentication, invocation)
            context.require_current_time(now)
            if context.scope != invocation.scope:
                raise AuthorizationDenied("Scoped context unavailable")
            resource = self.resources.resolve(invocation)
            resource.__post_init__()
            if resource.scope != context.scope or resource.reference != invocation.resource:
                raise AuthorizationDenied("Scoped resource unavailable")
            revisions = self.policies.select(invocation.policies)
            if selected_references(revisions) != invocation.policies:
                raise InvalidValue("policy-selection-mismatch")
            if isinstance(revisions, PolicySelection):
                revisions.__post_init__()
            else:
                for revision in revisions:
                    revision.__post_init__()
            facts = self.facts(context, resource)
            try:
                result = self.evaluator.evaluate(
                    revisions, invocation, context.identity.principal, context.permissions, facts
                )
                if type(result) is not Evaluation or type(result.effect) is not Effect:
                    raise InvalidValue("invalid-evaluator-response")
                result.__post_init__()
            except Exception:
                # Distinct failure, never an ordinary successful denial; no arbitrary details.
                result = Evaluation(Effect.FAILURE, "evaluator-failure")
            if self.enforcement.supports(result.obligations) is not True:
                result = Evaluation(
                    Effect.DENY, "unsupported-obligation", result.outcomes, result.obligations
                )
            context.require_current_time(self.clock.now())
        except AuthorizationDenied:
            result = Evaluation(Effect.DENY, "authorization-input-unavailable")
        except ConcurrencyConflict:
            result = Evaluation(Effect.INDETERMINATE, "stale-context")
        except InvalidValue:
            result = Evaluation(Effect.INDETERMINATE, "invalid-policy-or-facts")
        except DependencyUnavailable:
            result = Evaluation(Effect.FAILURE, "dependency-unavailable")
        from datetime import timedelta

        expiry = context.expires_at if context is not None else now + timedelta(seconds=1)
        # A non-allow still needs a well-formed timestamp for canonical mapping.
        if expiry <= now:
            expiry = now + timedelta(seconds=1)
        decision = Decision(
            self.references.identifier(),
            result,
            selected_references(revisions),
            now,
            expiry,
            invocation.correlation_id,
        )
        principal = context.identity.principal if context is not None else None
        if self.audit.record(decision, invocation, principal, "evaluation") is not True:
            raise DependencyUnavailable("Mandatory policy audit intent unavailable")
        handle = IssuedDecision()
        with self._lock:
            if len(self._issued) >= 128:
                raise DependencyUnavailable("Isolated policy invocation capacity exceeded")
            self._issued[handle] = Binding(
                authentication, invocation, context, resource, revisions, decision
            )
        return handle

    @staticmethod
    def facts(context: ResolvedTenantContext, resource: ResourceFacts) -> Facts:
        org = context.scope.organization_id
        assert org is not None
        values: list[tuple[str, str, object]] = [
            ("subject", "principalId", context.identity.principal.principal_id),
            ("subject", "organizationId", org.value),
            ("subject", "authenticationStrength", context.identity.authentication.strength),
            ("subject", "permissionIds", tuple(sorted(context.permissions))),
            ("resource", "organizationId", org.value),
            ("resource", "classification", resource.classification),
            ("context", "consumerType", "human"),
            ("context", "environmentId", "isolated-synthetic"),
        ]
        if context.scope.workspace_id is not None:
            values += [
                ("subject", "workspaceId", context.scope.workspace_id.value),
                ("resource", "workspaceId", context.scope.workspace_id.value),
            ]
        return Facts(tuple(values))

    def inspect(self, handle: IssuedDecision) -> Decision:
        with self._lock:
            binding = self._issued.get(handle) if type(handle) is IssuedDecision else None
        if binding is None:
            raise AuthorizationDenied("Unissued or consumed policy decision")
        return binding.decision

    def enforce(
        self, handle: IssuedDecision, authentication: object, invocation: Invocation
    ) -> tuple[int, ...]:
        with self._lock:
            binding = self._issued.pop(handle, None) if type(handle) is IssuedDecision else None
        if binding is None:
            raise AuthorizationDenied("Unissued or consumed policy decision")
        if binding.authentication is not authentication or binding.invocation is not invocation:
            raise AuthorizationDenied("Policy invocation binding mismatch")
        decision = binding.decision
        if decision.result.effect is not Effect.ALLOW or binding.context is None:
            raise AuthorizationDenied("Current policy Allow required")
        now = self.clock.now()
        binding.context.require_current_time(now)
        if not decision.evaluated_at <= now < decision.expires_at:
            raise AuthorizationDenied("Policy decision expired")
        context = self.information.revalidate(authentication, binding.context, invocation)
        if (
            context.identity != binding.context.identity
            or context.scope != invocation.scope
            or context.versions != binding.context.versions
            or context.permissions != binding.context.permissions
        ):
            raise AuthorizationDenied("Policy context binding mismatch")
        if self.policies.select(invocation.policies) != binding.revisions:
            raise AuthorizationDenied("Policy revision unavailable")
        if self.resources.resolve(invocation) != binding.resource:
            raise AuthorizationDenied("Scoped resource unavailable")
        assert binding.resource is not None
        fresh_result = self.evaluator.evaluate(
            binding.revisions,
            invocation,
            context.identity.principal,
            context.permissions,
            self.facts(context, binding.resource),
        )
        if fresh_result != decision.result:
            raise AuthorizationDenied("Policy decision requirements changed")
        if self.enforcement.supports(decision.result.obligations) is not True:
            raise AuthorizationDenied("Mandatory obligation unavailable")
        context.require_current_time(self.clock.now())
        binding.context.require_current_time(self.clock.now())
        if (
            self.audit.record(decision, invocation, context.identity.principal, "enforcement")
            is not True
        ):
            raise DependencyUnavailable("Mandatory policy audit intent unavailable")
        binding.context.require_current_time(self.clock.now())
        # No caller callback/SQL/network effect; only the composed synthetic port.
        return self.enforcement.perform(invocation, decision.result.obligations)
