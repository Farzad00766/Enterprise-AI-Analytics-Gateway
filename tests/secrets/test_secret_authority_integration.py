import pickle
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Event
from unittest.mock import patch

from context_fixtures import fixture
from eaag_application.audit.service import AuditService
from eaag_application.policy.service import PolicyService
from eaag_application.secrets.audit import (
    Admission,
    BlockedDurableSecretAudit,
    OrganizationAuditConfirmation,
)
from eaag_application.secrets.ports import AccessPhase, ProviderResult
from eaag_application.secrets.service import IsolatedSecretBroker, SecretOutcomeUncertain
from eaag_application.testing.audit import MemoryAuditStore, SyntheticAuditReferences
from eaag_application.testing.secret_authority import SyntheticWorkloadAuthority, WorkloadProof
from eaag_application.testing.secret_policy import (
    EnrolledSecretTarget,
    FixtureGrant,
    SecretAuthorizationOnly,
    SecretPolicyAuthority,
    SecretPolicyInformation,
    VolatileDualActorAudit,
)
from eaag_application.testing.secrets import OsHandleEntropy, SyntheticSecretProvider
from eaag_domain.audit import canonical_bytes
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.policy import (
    Expression,
    Obligation,
    Operand,
    PolicyDefinition,
    Rule,
    existing_actions,
    isolated_secret_actions,
)
from eaag_domain.secrets import SecretBinding, SecretOperation, SecretPurpose, SecretReference
from eaag_domain.values import PrincipalReference, PrincipalType, ResourceReference
from eaag_policy_engine.administration import InMemoryPolicies, validate_candidate
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_policy_engine.synthetic import SyntheticAudit
from slice_fixtures import ALICE, AT

WORKLOAD = PrincipalReference("fixture-analytics-adapter", PrincipalType.RUNTIME_IDENTITY)


class SecretAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.ctx = fixture()
        self.binding = SecretBinding(
            SecretReference(
                "fixture-secret",
                "fixture-provider",
                self.ctx.wsscope,
                "v1",
                SecretPurpose.SOURCE_READ,
            ),
            ResourceReference("fixture-source", "v1"),
            "fixture-analytics",
            SecretOperation.CONNECT_READ_ONLY,
        )
        self.workloads = SyntheticWorkloadAuthority(self.ctx.clock, synthetic_only=True)
        self.proof = self.workloads.enroll(
            WORKLOAD, self.ctx.wsscope, self.binding.audience, ttl_seconds=20
        )
        self.target = EnrolledSecretTarget(self.binding)
        self.grants = (
            FixtureGrant(ALICE, "resource.read", self.binding),
            FixtureGrant(WORKLOAD, "secret.use", self.binding),
        )
        self.info = SecretPolicyInformation(
            self.ctx.resolver, self.workloads, self.target, self.grants
        )
        self.pep = SecretAuthorizationOnly(self.target)
        self.policy_audit = SyntheticAudit(available=True)
        self.audit_store = MemoryAuditStore()
        self.refs = SyntheticAuditReferences()
        self.audit = AuditService(
            self.audit_store, self.audit_store, self.audit_store, self.refs, self.ctx.clock
        )
        self.dual_audit = VolatileDualActorAudit(self.audit)
        self.provider = SyntheticSecretProvider(self.binding, synthetic_only=True)
        self.compose()

    def rule(self, action, effect="permit", obligations=()):
        principal = ALICE if action == "resource.read" else WORKLOAD
        binding = self.binding
        return Rule(
            action + "." + effect,
            effect,
            (principal.principal_id,),
            (action,),
            (binding.target.resource_id,),
            (
                Expression(
                    "eq",
                    (
                        Operand("attribute", "string", "resource", "secretVersion"),
                        Operand("literal", "string", value=binding.reference.version),
                    ),
                ),
                Expression(
                    "eq",
                    (
                        Operand("attribute", "string", "resource", "targetKind"),
                        Operand("literal", "string", value=binding.target_kind),
                    ),
                ),
            ),
            obligations,
        )

    def compose(self, *, rules=None, audit=None):
        if rules is None:
            rules = (self.rule("resource.read"), self.rule("secret.use"))
        definition = PolicyDefinition(
            "fixture-credential-policy", self.ctx.wsscope, ALICE, rules, isolated_secret=True
        )
        revision = validate_candidate(
            definition, ResourceReference(definition.policy_id, "v1")
        ).revision
        self.assertIsNotNone(revision)
        self.pap = InMemoryPolicies((revision,))
        self.pdp = ReferenceEvaluator()
        self.policy = PolicyService(
            self.info,
            self.pap,
            self.target,
            self.pdp,
            self.pep,
            self.policy_audit,
            self.ctx.clock,
            self.ctx.tokens,
        )
        self.authority = SecretPolicyAuthority(
            self.policy,
            self.target,
            self.pap.required_references,
            request_id="fixture-request",
            correlation_id="fixture-correlation",
        )
        self.broker = IsolatedSecretBroker(
            self.binding,
            self.proof,
            self.authority,
            self.provider,
            self.audit,
            self.refs,
            self.ctx.clock,
            OsHandleEntropy(),
            dual_actor_audit=audit or self.dual_audit,
        )

    def args(self):
        return self.ctx.proof, self.proof, self.binding

    def issue(self):
        return self.broker.issue(*self.args())

    def use(self, handle):
        return self.broker.redeem(*self.args(), handle)

    def test_real_pdp_and_pep_authorize_two_subjects(self):
        with (
            patch.object(self.pdp, "evaluate", wraps=self.pdp.evaluate) as evaluate,
            patch.object(self.pep, "perform", wraps=self.pep.perform) as enforce,
        ):
            self.assertIsNone(self.use(self.issue()))
        seen = {(call.args[1].action, call.args[2]) for call in evaluate.call_args_list}
        self.assertEqual(seen, {("resource.read", ALICE), ("secret.use", WORKLOAD)})
        self.assertEqual(
            {call.args[0].action for call in enforce.call_args_list},
            {"resource.read", "secret.use"},
        )
        self.assertEqual(self.provider.calls, (1, 1))
        events = [entry.record.event for entry in self.audit_store.pending(100)]
        for event in events:
            self.assertEqual(event.principal, ALICE)
            self.assertEqual(event.scope, self.ctx.wsscope)
            self.assertEqual(event.resource.resource_id, self.binding.target.resource_id)
            self.assertEqual(event.resource.revision, self.binding.target.revision)
            self.assertEqual(self.dual_audit.workloads[event.audit_event_id], WORKLOAD)
            self.assertNotIn(b"eaag test plaintext canary 07", canonical_bytes(event))

    def test_registry_is_isolated_and_neither_grant_suffices(self):
        self.assertFalse(any(row.action == "secret.use" for row in existing_actions().declarations))
        self.assertTrue(
            isolated_secret_actions().eligible(
                "secret.use", self.ctx.wsscope, "isolated-synthetic-resource", True, True
            )
        )
        for grant in (
            self.grants[0],
            self.grants[1],
            replace(self.grants[1], action="secret.manage"),
            replace(self.grants[0], action="secret.use"),
        ):
            with self.subTest(action=grant.action):
                self.info.grants = (grant,)
                with self.assertRaises(AuthorizationDenied):
                    self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_explicit_deny_overrides_on_either_subject(self):
        for action in ("resource.read", "secret.use"):
            self.compose(
                rules=(
                    self.rule("resource.read"),
                    self.rule("secret.use"),
                    self.rule(action, "deny"),
                )
            )
            with self.assertRaises(AuthorizationDenied):
                self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_unresolved_obligation_in_either_decision(self):
        for action in ("resource.read", "secret.use"):
            obligation = Obligation("max-rows", 1, self.ctx.wsscope)
            self.compose(
                rules=tuple(
                    self.rule(use, obligations=(obligation,) if use == action else ())
                    for use in ("resource.read", "secret.use")
                )
            )
            with self.assertRaises(AuthorizationDenied):
                self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_forged_and_foreign_workload_proof_deny_without_using_provider(self):
        other = SyntheticWorkloadAuthority(self.ctx.clock, synthetic_only=True)
        other_proof = other.enroll(
            WORKLOAD, self.ctx.wsscope, self.binding.audience, ttl_seconds=30
        )
        for proof in (None, WORKLOAD.principal_id, self.ctx.proof, WorkloadProof(), other_proof):
            with self.assertRaises(AuthorizationDenied):
                self.authority.authorize(self.ctx.proof, proof, self.binding, AccessPhase.ISSUE)
        self.assertEqual(self.provider.calls, (0, 0))
        with self.assertRaises(TypeError):
            pickle.dumps(self.proof)

    def test_workload_revocation_and_reenrollment_invalidate_old_handle(self):
        handle = self.issue()
        revision = self.workloads.validate(self.proof).revision
        self.workloads.revoke(self.proof)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        new = self.workloads.enroll(
            WORKLOAD, self.ctx.wsscope, self.binding.audience, ttl_seconds=20
        )
        self.assertGreater(self.workloads.validate(new).revision, revision)
        self.proof = new
        self.compose()
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_workload_capacity_and_expiry_cleanup(self):
        controller = SyntheticWorkloadAuthority(self.ctx.clock, synthetic_only=True, capacity=1)
        proof = controller.enroll(WORKLOAD, self.ctx.wsscope, self.binding.audience, ttl_seconds=2)
        with self.assertRaises(DependencyUnavailable):
            controller.enroll(WORKLOAD, self.ctx.wsscope, self.binding.audience, ttl_seconds=2)
        self.ctx.clock.value = AT + timedelta(seconds=2)
        with self.assertRaises(AuthorizationDenied):
            controller.validate(proof)
        with self.assertRaises(InvalidValue):
            controller.enroll(ALICE, self.ctx.wsscope, self.binding.audience, ttl_seconds=2)
        self.assertGreater(
            controller.validate(
                controller.enroll(WORKLOAD, self.ctx.wsscope, self.binding.audience, ttl_seconds=2)
            ).revision,
            1,
        )

    def test_changed_requester_membership_policy_grant_and_target(self):
        handle = self.issue()
        membership = self.ctx.state.memberships.pop(self.ctx.wsscope)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.ctx.state.memberships[self.ctx.wsscope] = membership
        self.info.grants = (self.grants[0],)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.info.grants = self.grants
        self.target.binding = replace(
            self.binding, reference=replace(self.binding.reference, version="v2")
        )
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.target.binding = self.binding
        self.pap.revoke_for_test(self.pap.required_references[0])
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_expiry_and_revocation_during_admission_prevent_provider_access(self):
        for revoke in (False, True):
            handle = self.issue()
            confirm = self.dual_audit.confirm

            def after_intent(event, identity, confirm=confirm, revoke=revoke):
                result = confirm(event, identity)
                if revoke:
                    self.workloads.revoke(self.proof)
                else:
                    self.ctx.clock.value = AT + timedelta(seconds=20)
                return result

            with patch.object(self.dual_audit, "confirm", side_effect=after_intent):
                with self.assertRaises(AuthorizationDenied):
                    self.use(handle)
            self.ctx.clock.value = AT
        self.assertEqual(self.provider.calls, (2, 0))

    def test_handle_revocation_can_win_while_durable_admission_is_waiting(self):
        handle = self.issue()
        entered, release = Event(), Event()
        confirm = self.dual_audit.confirm

        def wait_for_revocation(event, identity):
            if event.reason_code == "handle-redeem-intent":
                entered.set()
                if not release.wait(5):
                    raise TimeoutError
            return confirm(event, identity)

        with (
            patch.object(self.dual_audit, "confirm", side_effect=wait_for_revocation),
            ThreadPoolExecutor(max_workers=1) as pool,
        ):
            redemption = pool.submit(self.use, handle)
            try:
                self.assertTrue(entered.wait(5))
                self.broker.revoke(*self.args(), handle)
            finally:
                release.set()
            with self.assertRaises(AuthorizationDenied):
                redemption.result(5)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_blocked_durable_attribution_and_unconfirmed_admission_fail_closed(self):
        self.compose(audit=BlockedDurableSecretAudit())
        with self.assertRaises(DependencyUnavailable):
            self.issue()
        self.assertEqual(self.audit_store.committed_count(), 0)
        self.compose()
        handle = self.issue()
        with patch.object(self.audit, "committed", return_value=None):
            with self.assertRaises(DependencyUnavailable):
                self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_terminal_failure_and_provider_ambiguity_have_typed_uncertain_result(self):
        handle = self.issue()
        confirm = self.dual_audit.confirm
        with patch.object(
            self.dual_audit,
            "confirm",
            side_effect=lambda event, identity: (
                False
                if event.reason_code == "synthetic-use-confirmed"
                else confirm(event, identity)
            ),
        ):
            with self.assertRaises(SecretOutcomeUncertain):
                self.use(handle)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        other = self.issue()
        self.provider.result = ProviderResult.AMBIGUOUS
        with self.assertRaises(SecretOutcomeUncertain):
            self.use(other)
        with self.assertRaises(AuthorizationDenied):
            self.use(other)
        self.assertEqual(self.provider.calls, (2, 2))

    def test_organization_confirmation_checks_independent_read_and_workspace_rejection(self):
        self.issue()
        ws = self.audit_store.pending(10)[0].record.event
        confirm = OrganizationAuditConfirmation(self.audit)
        self.assertIs(confirm.confirm(ws), Admission.UNSUPPORTED_ATTRIBUTION)
        org = replace(ws, scope=self.ctx.orgscope, audit_event_id="synthetic-new-event")
        with patch.object(self.audit, "committed", return_value=None):
            self.assertIs(confirm.confirm(org), Admission.UNCONFIRMED)
        self.assertIs(confirm.confirm(org), Admission.CONFIRMED)
        with patch.object(self.audit, "append_intent", side_effect=RuntimeError("test-only")):
            self.assertIs(confirm.confirm(org), Admission.UNCONFIRMED)
