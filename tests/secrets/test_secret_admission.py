"""Integrity-aware protected admission and fail-safe emergency revocation (offline)."""

import unittest
from unittest.mock import patch

from context_fixtures import fixture
from eaag_application.audit.service import AuditService
from eaag_application.policy.service import PolicyService
from eaag_application.secrets.ports import AccessPhase, AdmissionStatus
from eaag_application.secrets.service import (
    IsolatedSecretBroker,
    RevocationState,
    SecretHandle,
)
from eaag_application.testing.audit import MemoryAuditStore, SyntheticAuditReferences
from eaag_application.testing.secret_authority import SyntheticWorkloadAuthority
from eaag_application.testing.secret_policy import (
    EnrolledSecretTarget,
    FixtureGrant,
    SecretAuthorizationOnly,
    SecretPolicyAuthority,
    SecretPolicyInformation,
)
from eaag_application.testing.secrets import (
    IntegrityAwareAuditAdmission,
    OsHandleEntropy,
    SyntheticSecretProvider,
)
from eaag_domain.audit import DualActorAuditEvent
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_domain.policy import (
    Expression,
    Operand,
    PolicyDefinition,
    Rule,
)
from eaag_domain.secrets import SecretBinding, SecretOperation, SecretPurpose, SecretReference
from eaag_domain.values import PrincipalReference, PrincipalType, ResourceReference
from eaag_policy_engine.administration import InMemoryPolicies, validate_candidate
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_policy_engine.synthetic import SyntheticAudit
from slice_fixtures import ALICE

WORKLOAD = PrincipalReference("fixture-analytics-adapter", PrincipalType.RUNTIME_IDENTITY)


class SecretAdmissionTests(unittest.TestCase):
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
        self.audit_store = MemoryAuditStore()
        self.audit_store.enroll_workspace(
            self.ctx.wsscope.organization_id, self.ctx.wsscope.workspace_id
        )
        self.refs = SyntheticAuditReferences()
        self.audit = AuditService(
            self.audit_store, self.audit_store, self.audit_store, self.refs, self.ctx.clock
        )
        self.admission = IntegrityAwareAuditAdmission(self.audit_store)
        self.provider = SyntheticSecretProvider(self.binding, synthetic_only=True)
        self.compose()

    def rule(self, action, effect="permit", obligations=()):
        principal = ALICE if action == "resource.read" else WORKLOAD
        return Rule(
            action + "." + effect,
            effect,
            (principal.principal_id,),
            (action,),
            (self.binding.target.resource_id,),
            (
                Expression(
                    "eq",
                    (
                        Operand("attribute", "string", "resource", "secretVersion"),
                        Operand("literal", "string", value=self.binding.reference.version),
                    ),
                ),
                Expression(
                    "eq",
                    (
                        Operand("attribute", "string", "resource", "targetKind"),
                        Operand("literal", "string", value=self.binding.target_kind),
                    ),
                ),
            ),
            obligations,
        )

    def compose(self):
        definition = PolicyDefinition(
            "fixture-credential-policy",
            self.ctx.wsscope,
            ALICE,
            (self.rule("resource.read"), self.rule("secret.use")),
            isolated_secret=True,
        )
        revision = validate_candidate(
            definition, ResourceReference(definition.policy_id, "v1")
        ).revision
        pap = InMemoryPolicies((revision,))
        self.policy_audit = SyntheticAudit(available=True)
        policy = PolicyService(
            self.info,
            pap,
            self.target,
            ReferenceEvaluator(),
            self.pep,
            self.policy_audit,
            self.ctx.clock,
            self.ctx.tokens,
        )
        authority = SecretPolicyAuthority(
            policy,
            self.target,
            pap.required_references,
            request_id="fixture-request",
            correlation_id="fixture-correlation",
        )
        self.broker = IsolatedSecretBroker(
            self.binding,
            self.proof,
            authority,
            self.provider,
            self.audit,
            self.refs,
            self.ctx.clock,
            OsHandleEntropy(),
            protected_admission=self.admission,
        )

    def issue(self):
        return self.broker.issue(self.ctx.proof, self.proof, self.binding)

    def use(self, handle):
        return self.broker.redeem(self.ctx.proof, self.proof, self.binding, handle)

    def test_positive_dual_actor_composition_records_versioned_events(self):
        handle = self.issue()
        self.use(handle)
        self.assertEqual(self.provider.calls, (1, 1))
        records = [self.audit_store.committed(eid) for eid in self.audit_store._committed]
        self.assertTrue(records)
        for record in records:
            self.assertIsInstance(record.event, DualActorAuditEvent)
            self.assertEqual(record.event.initiator.principal, ALICE)
            self.assertEqual(record.event.executor.principal, WORKLOAD)
            self.assertEqual(record.event.scope, self.ctx.wsscope)
            self.assertEqual(record.event.resource.resource_id, self.binding.target.resource_id)

    def test_known_integrity_block_denies_admission_without_provider(self):
        self.admission.block(self.ctx.wsscope.organization_id)
        with self.assertRaises(DependencyUnavailable):
            self.issue()
        self.assertEqual(self.provider.calls, (0, 0))
        self.assertEqual(self.audit_store.committed_count(), 0)

    def test_missing_integrity_status_denies_admission(self):
        failing = IntegrityAwareAuditAdmission(self.audit_store, fail_status=True)
        self.broker._protected_admission = failing
        with self.assertRaises(DependencyUnavailable):
            self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_healthy_organization_independent_of_blocked_organization(self):
        self.admission.block(self.ctx.wsscope.organization_id)
        # A separate store/admission for a distinct organization is unaffected.
        other_store = MemoryAuditStore()
        other_store.enroll_workspace(
            self.ctx.wsscope.organization_id, self.ctx.wsscope.workspace_id
        )
        other = IntegrityAwareAuditAdmission(other_store)
        self.assertFalse(other.is_blocked(self.ctx.wsscope.organization_id))

    def test_authorized_revocation_is_audited(self):
        handle = self.issue()
        outcome = self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.REVOKED_AUDITED)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_revocation_during_audit_outage_completes_locally_and_reports_gap(self):
        handle = self.issue()
        self.admission._fail_status = True
        outcome = self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.REVOKED_UNAUDITED)
        with self.assertRaises((AuthorizationDenied, DependencyUnavailable)):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))
        self.assertEqual(len(self.broker.reconciliation()), 1)
        self.assertEqual(
            self.broker.reconciliation()[0].organization_id,
            self.ctx.wsscope.organization_id.value,
        )

    def test_unauthorized_revocation_is_denied(self):
        handle = self.issue()
        wrong_proof = object()
        outcome = self.broker.revoke_failsafe(self.ctx.proof, wrong_proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.DENIED)
        # The handle remains active because revocation was denied, not silently applied.
        self.use(handle)
        self.assertEqual(self.provider.calls, (1, 1))

    def test_authority_unavailable_is_not_an_audit_bypass(self):
        handle = self.issue()
        with patch.object(
            self.broker, "_authorize", side_effect=DependencyUnavailable("authority-down")
        ):
            outcome = self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.AUTHORITY_UNAVAILABLE)
        # Handle remains active; no privilege-reducing transition occurred without authority.
        self.use(handle)
        self.assertEqual(self.provider.calls, (1, 1))

    def test_unknown_handle_and_already_inactive(self):
        outcome = self.broker.revoke_failsafe(
            self.ctx.proof, self.proof, self.binding, SecretHandle(b"\x00" * 32)
        )
        self.assertIs(outcome.state, RevocationState.UNKNOWN)
        handle = self.issue()
        self.assertIs(
            self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle).state,
            RevocationState.REVOKED_AUDITED,
        )
        self.assertIs(
            self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle).state,
            RevocationState.ALREADY_INACTIVE,
        )

    def test_revocation_lost_to_prior_consumption(self):
        handle = self.issue()
        self.use(handle)
        outcome = self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.LOST_TO_CONSUMPTION)
        self.assertEqual(self.provider.calls, (1, 1))

    def test_reconciliation_capacity_is_bounded(self):
        permit = self.broker._authorize(
            self.ctx.proof, self.proof, self.binding, AccessPhase.REVOKE
        )
        for _ in range(self.broker._capacity + 20):
            self.broker._reconcile(permit, "audit-unavailable", self.ctx.clock.now())
        self.assertEqual(len(self.broker.reconciliation()), self.broker._capacity)
        self.assertEqual(self.broker.reconciliation()[0].failure_category, "audit-unavailable")

    def test_real_policy_audit_outage_allows_only_protective_revocation(self):
        handle = self.issue()
        self.policy_audit.available = False
        outcome = self.broker.revoke(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.REVOKED_AUDITED)
        self.assertFalse(outcome.policy_audit_confirmed)
        self.assertTrue(outcome.reconciliation_recorded)
        with self.assertRaises((AuthorizationDenied, DependencyUnavailable)):
            self.issue()
        self.policy_audit.available = True
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_block_after_confirmed_intent_burns_handle_before_provider(self):
        handle = self.issue()
        admit = self.admission.admit

        def append_then_block(event):
            status = admit(event)
            self.admission.block(self.ctx.wsscope.organization_id)
            return status

        with patch.object(self.admission, "admit", side_effect=append_then_block):
            with self.assertRaises(DependencyUnavailable):
                self.use(handle)
        self.admission.unblock(self.ctx.wsscope.organization_id)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_malformed_final_status_prevents_probe(self):
        with patch.object(self.admission, "check_integrity", return_value="confirmed"):
            with self.assertRaises(DependencyUnavailable):
                self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_reconciliation_keeps_transition_time_and_closed_audit_outcome(self):
        from datetime import timedelta

        handle = self.issue()
        now = self.ctx.clock.now()

        def reject(event):
            self.assertEqual(event.occurred_at, now)
            self.ctx.clock.value = now + timedelta(seconds=2)
            return AdmissionStatus.REJECTED

        with patch.object(self.admission, "terminal", side_effect=reject):
            outcome = self.broker.revoke(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.audit_status, AdmissionStatus.REJECTED)
        self.assertTrue(outcome.reconciliation_recorded)
        record = self.broker.reconciliation()[0]
        self.assertEqual(record.local_time, now)
        self.assertEqual(record.recorded_at, now + timedelta(seconds=2))
        self.assertEqual((record.requester, record.workload), (ALICE, WORKLOAD))

    def test_foreign_inactive_record_is_indistinguishable_from_unknown(self):
        handle = self.issue()
        self.broker.revoke(self.ctx.proof, self.proof, self.binding, handle)
        with patch.object(self.broker, "_matches_issue", return_value=False):
            outcome = self.broker.revoke_failsafe(self.ctx.proof, self.proof, self.binding, handle)
        self.assertIs(outcome.state, RevocationState.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
