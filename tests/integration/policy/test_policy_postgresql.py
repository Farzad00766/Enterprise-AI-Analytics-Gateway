"""User-only real resolver→typed selection→synthetic operation; existing destructive fixtures."""

import os
import unittest

from eaag_application.policy.service import PolicyService
from eaag_domain.errors import AuthorizationDenied
from eaag_domain.policy import (
    ConstraintRevision,
    Effect,
    Expression,
    GrantPolicy,
    Invocation,
    Obligation,
    Operand,
    PolicyDefinition,
    PolicyRevision,
    PolicySelection,
    PolicyTarget,
    ResourceFacts,
    Rule,
)
from eaag_domain.values import (
    ConcurrencyVersion,
    ResourceReference,
)
from eaag_persistence.diagnostics import capture_test_failures
from eaag_policy_engine.administration import PlannedPolicies
from eaag_policy_engine.information import ResolverInformation, SyntheticResources
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_policy_engine.synthetic import SyntheticAudit, SyntheticOperation
from policy_session_fixture import prepare
from slice051_diagnostics import stage
from slice0726_target import ROLES, current_target


@unittest.skipUnless(
    os.environ.get("EAAG_SLICE0521_RUN_POSTGRESQL") == "1", "User PostgreSQL opt-in required"
)
class PolicyPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        target = current_target()
        cls.engines = {}
        for key in ROLES:
            engine = target.engine(key)
            cls.addClassCleanup(engine.dispose)
            cls.engines[key] = engine

    def setUp(self):
        with stage("fixture-initialization"):
            prepare(self)
        scope = self.case.fixture.scope
        resource = ResourceReference("synthetic-policy-resource", "v1")
        target = PolicyTarget(scope, "membership.edit", resource)
        rule = Rule(
            "grant", "permit", (self.bob.principal_id,), (target.action,), (resource.resource_id,)
        )
        revision = PolicyRevision(
            PolicyDefinition("pg-policy", scope, self.alice, (rule,)),
            ResourceReference("pg-policy", "v1"),
        )
        yes = Expression(
            "eq",
            (Operand("literal", "boolean", value=True), Operand("literal", "boolean", value=True)),
        )
        constraint = ConstraintRevision(
            ResourceReference("pg-constraint", "v1"),
            scope,
            self.alice,
            target,
            (yes,),
            (Obligation("max-rows", 1, scope),),
        )
        policies = (GrantPolicy(revision, target), constraint)
        source = PlannedPolicies(
            PolicySelection(
                ResourceReference("pg-selection", "v1"),
                target,
                tuple(p.reference for p in policies),
                policies,
            )
        )
        self.request = Invocation(
            "pg-policy-request",
            "pg-policy-correlation",
            target.action,
            scope,
            resource,
            source.required_references,
        )
        self.operation = SyntheticOperation(resource, target.action)
        self.service = PolicyService(
            ResolverInformation(self.case.resolver),
            source,
            SyntheticResources((ResourceFacts(resource, scope, "synthetic"),)),
            ReferenceEvaluator(),
            self.operation,
            SyntheticAudit(available=True),
            self.case.fixture.clock,
            self.case.fixture.tokens,
        )

    def test_real_resolver_allows_only_composed_synthetic_result(self):
        with stage("policy-evaluation"):
            handle = self.service.evaluate(self.case.proof, self.request)
        decision = self.service.inspect(handle)
        self.assertEqual(decision.result.effect, Effect.ALLOW)
        self.assertEqual(decision.result.obligations[0].value, 1)
        with stage("policy-revalidation"):
            self.assertEqual(self.service.enforce(handle, self.case.proof, self.request), (1,))
        self.assertEqual(self.operation.invocations, 1)

    def test_real_membership_revocation_blocks_issued_policy_handle(self):
        with stage("policy-evaluation"):
            handle = self.service.evaluate(self.case.proof, self.request)
        self.assertEqual(self.service.inspect(handle).result.effect, Effect.ALLOW)
        with stage("policy-revocation"):
            fixture = self.case.fixture
            fixture.allow("membership.revoke", actor=self.alice)
            fixture.call(
                lambda service: service.revoke_membership(
                    self.alice, fixture.scope, self.bob.principal_id, ConcurrencyVersion(1)
                )
            )
        with stage("policy-revalidation"), capture_test_failures() as events:
            with self.assertRaises(AuthorizationDenied) as rejected:
                self.service.enforce(handle, self.case.proof, self.request)
        self.assertEqual(str(rejected.exception), "Scoped context unavailable")
        self.assertEqual(events, [])
        self.assertEqual(self.operation.invocations, 0)
