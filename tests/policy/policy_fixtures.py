"""Synthetic owning facts through the actual Slice05.1 resolver; not production identity."""

from types import SimpleNamespace

from context_fixtures import fixture as context_fixture
from eaag_application.policy.service import PolicyService
from eaag_domain.policy import (
    Expression,
    Invocation,
    Operand,
    PolicyDefinition,
    PolicyRevision,
    ResourceFacts,
    Rule,
)
from eaag_domain.values import ResourceReference
from eaag_policy_engine.administration import InMemoryPolicies
from eaag_policy_engine.information import ResolverInformation, SyntheticResources
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_policy_engine.synthetic import SyntheticAudit, SyntheticOperation
from slice_fixtures import ALICE


def attr(path="organizationId", namespace="subject", kind="string"):
    return Operand("attribute", kind, namespace, path)


def literal(value, kind="string"):
    return Operand("literal", kind, value=value)


def equality(path="organizationId", value="org-a", namespace="subject"):
    return Expression("eq", (attr(path, namespace), literal(value)))


def fixture(*, workspace=False, effect="permit", conditions=(), obligations=(), rules=None):
    c = context_fixture()
    scope = c.wsscope if workspace else c.orgscope
    action = "workspace.edit" if workspace else "membership.edit"
    resource = ResourceReference("synthetic-resource", "v1")
    rule = Rule(
        "rule-one",
        effect,
        (ALICE.principal_id,),
        (action,),
        (resource.resource_id,),
        conditions,
        obligations,
    )
    definition = PolicyDefinition("synthetic-policy", scope, ALICE, rules or (rule,))
    revision = PolicyRevision(definition, ResourceReference(definition.policy_id, "v1"))
    source = InMemoryPolicies((revision,))
    request = Invocation(
        "policy-request", "policy-correlation", action, scope, resource, source.required_references
    )
    resources = SyntheticResources((ResourceFacts(resource, scope, "synthetic"),))
    operation = SyntheticOperation(resource, action)
    audit = SyntheticAudit(available=True)
    information = ResolverInformation(c.resolver)
    evaluator = ReferenceEvaluator()
    service = PolicyService(
        information, source, resources, evaluator, operation, audit, c.clock, c.tokens
    )
    return SimpleNamespace(
        c=c,
        scope=scope,
        rule=rule,
        definition=definition,
        revision=revision,
        source=source,
        request=request,
        resources=resources,
        operation=operation,
        audit=audit,
        information=information,
        evaluator=evaluator,
        service=service,
    )


def issue(f):
    handle = f.service.evaluate(f.c.proof, f.request)
    return handle, f.service.inspect(handle)
