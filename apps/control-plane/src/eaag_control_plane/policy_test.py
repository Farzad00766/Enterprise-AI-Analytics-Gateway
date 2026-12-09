"""Test-only composition. No startup hook, endpoint, configuration flag or Governance wiring."""

from eaag_application.context.service import ContextResolver
from eaag_application.policy.ports import Clock, References
from eaag_application.policy.service import PolicyService
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.policy import PolicyRevision, PolicySelection, ResourceFacts
from eaag_policy_engine.administration import InMemoryPolicies, PlannedPolicies
from eaag_policy_engine.information import ResolverInformation, SyntheticResources
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_policy_engine.synthetic import SyntheticAudit, SyntheticOperation


def compose_policy_test(
    *,
    mode: str,
    resolver: ContextResolver,
    clock: Clock,
    references: References,
    revisions: tuple[PolicyRevision, ...],
    resources: tuple[ResourceFacts, ...],
    operation: SyntheticOperation,
    audit: SyntheticAudit,
) -> PolicyService:
    if mode != "isolated-policy-reference-test":
        raise AuthorizationDenied("Production policy composition disabled")
    if type(operation) is not SyntheticOperation or type(audit) is not SyntheticAudit:
        raise AuthorizationDenied("Synthetic policy adapters required")
    return PolicyService(
        ResolverInformation(resolver),
        InMemoryPolicies(revisions),
        SyntheticResources(resources),
        ReferenceEvaluator(),
        operation,
        audit,
        clock,
        references,
    )


def compose_selection_policy_test(
    *,
    mode: str,
    resolver: ContextResolver,
    clock: Clock,
    references: References,
    selection: PolicySelection,
    resources: tuple[ResourceFacts, ...],
    operation: SyntheticOperation,
    audit: SyntheticAudit,
) -> PolicyService:
    if mode != "isolated-policy-selection-test":
        raise AuthorizationDenied("Production policy composition disabled")
    if type(operation) is not SyntheticOperation or type(audit) is not SyntheticAudit:
        raise AuthorizationDenied("Synthetic policy adapters required")
    return PolicyService(
        ResolverInformation(resolver),
        PlannedPolicies(selection),
        SyntheticResources(resources),
        ReferenceEvaluator(),
        operation,
        audit,
        clock,
        references,
    )
