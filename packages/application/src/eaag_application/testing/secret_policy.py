"""Explicit isolated composition using the actual PAP/PIP/PDP/PEP interfaces."""

from dataclasses import dataclass

from eaag_domain.audit import AuditEvent
from eaag_domain.context import ResolvedTenantContext, ScopeSelector
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.policy import (
    Decision,
    Invocation,
    IsolatedSecretSubject,
    Obligation,
    PolicyContext,
    ResourceFacts,
)
from eaag_domain.secrets import SecretBinding, WorkloadIdentity
from eaag_domain.values import PrincipalReference, ResourceReference

from eaag_application.audit.service import AuditService
from eaag_application.context.service import ContextResolver
from eaag_application.identity.session_ports import SessionInput
from eaag_application.policy.service import PolicyService
from eaag_application.secrets.ports import AccessPhase, SecretPermit, WorkloadAuthority


class EnrolledSecretTarget:
    def __init__(self, binding: SecretBinding) -> None:
        self.binding = binding

    def require(self, binding: SecretBinding) -> None:
        if binding != self.binding:
            raise AuthorizationDenied("Enrolled target unavailable")

    def resolve(self, invocation: Invocation) -> ResourceFacts:
        binding = self.binding
        if (
            invocation.action not in {"resource.read", "secret.use"}
            or invocation.resource != binding.target
            or invocation.scope != binding.reference.scope
            or invocation.credential != binding
        ):
            raise AuthorizationDenied("Enrolled target unavailable")
        return ResourceFacts(
            binding.target, binding.reference.scope, "synthetic", secret_binding=binding
        )


@dataclass(frozen=True)
class FixtureGrant:
    principal: PrincipalReference
    action: str
    binding: SecretBinding


class SecretPolicyInformation:
    def __init__(
        self,
        requester: ContextResolver,
        workload: WorkloadAuthority,
        target: EnrolledSecretTarget,
        grants: tuple[FixtureGrant, ...],
    ) -> None:
        self.requester = requester
        self.workload = workload
        self.target = target
        self.grants = grants

    def resolve(self, authentication: object, invocation: Invocation) -> IsolatedSecretSubject:
        binding = self.target.resolve(invocation).secret_binding
        assert binding is not None
        if invocation.action == "resource.read" and type(authentication) is SessionInput:
            requester = self.requester.resolve(
                authentication,
                ScopeSelector(invocation.scope),
                request_id=invocation.request_id,
                correlation_id=invocation.correlation_id,
            )
            return self._subject(requester, invocation.action, binding)
        if invocation.action == "secret.use":
            workload = self.workload.validate(authentication)
            if workload.scope == invocation.scope and workload.audience == binding.audience:
                return self._subject(workload, invocation.action, binding)
        raise AuthorizationDenied("Scoped authority unavailable")

    def _subject(
        self,
        evidence: ResolvedTenantContext | WorkloadIdentity,
        action: str,
        binding: SecretBinding,
    ) -> IsolatedSecretSubject:
        principal = (
            evidence.principal
            if isinstance(evidence, WorkloadIdentity)
            else (evidence.identity.principal)
        )
        permitted = FixtureGrant(principal, action, binding) in self.grants
        return IsolatedSecretSubject(evidence, frozenset((action,)) if permitted else frozenset())

    def revalidate(
        self, authentication: object, previous: PolicyContext, invocation: Invocation
    ) -> IsolatedSecretSubject:
        if not isinstance(previous, IsolatedSecretSubject):
            raise AuthorizationDenied("Scoped authority unavailable")
        current = self.resolve(authentication, invocation)
        if isinstance(previous.evidence, ResolvedTenantContext) and (
            isinstance(current.evidence, WorkloadIdentity)
            or current.evidence.catalogue != previous.evidence.catalogue
            or current.evidence.authentication_valid_until
            != previous.evidence.authentication_valid_until
        ):
            raise AuthorizationDenied("Scoped authority changed")
        # PolicyService performs the stable identity, scope, revision and grant comparison.
        return current


class SecretAuthorizationOnly:
    """PEP supports authority checks, with no general execution callback."""

    def __init__(self, target: EnrolledSecretTarget) -> None:
        self._target = target

    def supports(self, obligations: tuple[Obligation, ...]) -> bool:
        return not obligations

    def perform(
        self, invocation: Invocation, obligations: tuple[Obligation, ...]
    ) -> tuple[int, ...]:
        if obligations:
            raise AuthorizationDenied("Unenforceable secret authorization obligation")
        self._target.resolve(invocation)
        return ()


class SecretPolicyAuthority:
    def __init__(
        self,
        service: PolicyService,
        target: EnrolledSecretTarget,
        policy_references: tuple[ResourceReference, ...],
        *,
        request_id: str,
        correlation_id: str,
    ) -> None:
        self._service = service
        self._target = target
        self._policy_references = policy_references
        self._request_id = request_id
        self._correlation_id = correlation_id

    def _decide(
        self, authentication: object, binding: SecretBinding, action: str, *, protective: bool
    ) -> tuple[IsolatedSecretSubject, Decision, bool]:
        invocation = Invocation(
            self._request_id,
            self._correlation_id,
            action,
            binding.reference.scope,
            binding.target,
            self._policy_references,
            binding,
        )
        if protective:
            context, decision, recorded = self._service.authorize_protective_revocation(
                authentication, invocation
            )
        else:
            handle = self._service.evaluate(authentication, invocation)
            decision = self._service.inspect(handle)
            context = self._service.inspect_context(handle)
            self._service.enforce(handle, authentication, invocation)
            recorded = True
        if not isinstance(context, IsolatedSecretSubject):
            raise AuthorizationDenied("Scoped authority unavailable")
        return context, decision, recorded

    def authorize(
        self, authentication: object, proof: object, binding: SecretBinding, phase: AccessPhase
    ) -> SecretPermit:
        self._target.require(binding)
        protective = phase is AccessPhase.REVOKE
        requester, target_decision, target_audit = self._decide(
            authentication, binding, "resource.read", protective=protective
        )
        workload, use_decision, use_audit = self._decide(
            proof, binding, "secret.use", protective=protective
        )
        if not isinstance(requester.evidence, ResolvedTenantContext) or not isinstance(
            workload.evidence, WorkloadIdentity
        ):
            raise AuthorizationDenied("Scoped authority unavailable")
        self._target.require(binding)
        return SecretPermit(
            requester.evidence,
            target_decision,
            workload.evidence,
            use_decision,
            target_audit and use_audit,
        )


class VolatileDualActorAudit:
    """Offline sidecar for workload attribution. It is not a canonical durable representation."""

    def __init__(self, audit: AuditService) -> None:
        self._audit = audit
        self.workloads: dict[str, PrincipalReference] = {}

    def confirm(self, event: AuditEvent, workload: WorkloadIdentity) -> bool:
        if workload.scope != event.scope or event.principal == workload.principal:
            return False
        record = self._audit.append_intent(event)
        if self._audit.committed(event.audit_event_id) != record or record.event != event:
            return False
        self.workloads[event.audit_event_id] = workload.principal
        return True
