import copy
import pickle
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from threading import Barrier, Event
from unittest.mock import patch

from context_fixtures import fixture
from eaag_application.audit.service import AuditService
from eaag_application.secrets.ports import AccessPhase, ProviderResult, SecretPermit
from eaag_application.secrets.service import IsolatedSecretBroker, SecretHandle
from eaag_application.testing.audit import MemoryAuditStore, SyntheticAuditReferences
from eaag_application.testing.secrets import OsHandleEntropy, SyntheticSecretProvider
from eaag_domain.audit import EventType, canonical_bytes
from eaag_domain.context import ScopeSelector
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope, permission
from eaag_domain.policy import Decision, Effect, Evaluation, Obligation
from eaag_domain.secrets import SecretBinding, SecretOperation, SecretPurpose, SecretReference
from eaag_domain.values import ResourceReference, WorkspaceId
from policy_fixtures import fixture as policy_fixture
from slice_fixtures import AT, ORG_B


class FixtureAuthority:
    """Uses real context resolution over fixture facts. Only the permit is scripted."""

    def __init__(self, context):
        self.context = context
        self.effect = Effect.ALLOW
        self.reason = "isolated-scoped-permit"
        self.obligations = ()
        self.policy_revision = "v1"

    def authorize(self, authentication, proof, binding, phase):
        context = self.context.resolver.resolve(
            authentication,
            ScopeSelector(binding.reference.scope),
            request_id="synthetic-secret-request",
            correlation_id="synthetic-secret-correlation",
        )
        return SecretPermit(
            context,
            Decision(
                self.context.tokens.identifier(),
                Evaluation(self.effect, self.reason, obligations=self.obligations),
                (ResourceReference("test-secret-policy", self.policy_revision),),
                context.resolved_at,
                context.expires_at,
                context.correlation_id,
            ),
        )


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.context = fixture()
        self.authority = FixtureAuthority(self.context)
        self.binding = SecretBinding(
            SecretReference(
                "fixture-secret",
                "fixture-provider",
                self.context.wsscope,
                "v1",
                SecretPurpose.SOURCE_READ,
            ),
            ResourceReference("fixture-destination", "v1"),
            "fixture-workload",
            SecretOperation.CONNECT_READ_ONLY,
        )
        self.workload = object()
        self.store = MemoryAuditStore()
        self.references = SyntheticAuditReferences()
        self.audit = AuditService(
            self.store, self.store, self.store, self.references, self.context.clock
        )
        self.provider = SyntheticSecretProvider(self.binding, synthetic_only=True)
        self.entropy = OsHandleEntropy()
        self.broker = self.compose()

    def compose(self, *, capacity=128):
        return IsolatedSecretBroker(
            self.binding,
            self.workload,
            self.authority,
            self.provider,
            self.audit,
            self.references,
            self.context.clock,
            self.entropy,
            capacity=capacity,
            scripted_unit_test=True,
        )

    def arguments(self):
        return self.context.proof, self.workload, self.binding

    def issue(self):
        return self.broker.issue(*self.arguments())

    def use(self, handle):
        return self.broker.redeem(*self.arguments(), handle)

    def records(self):
        return tuple(entry.record.event for entry in self.store.pending(100))

    def test_reference_fields_are_closed_and_bounded(self):
        for field, value in (
            ("secret_id", ""),
            ("version", "secret://vault/path"),
            ("provider_id", "x" * 129),
            ("purpose", "source-read"),
            ("scope", "workspace"),
        ):
            with self.subTest(field=field), self.assertRaises(InvalidValue):
                replace(self.binding.reference, **{field: value})
        with self.assertRaises(TypeError):
            replace(self.binding, credentials="synthetic-input")
        with self.assertRaises(InvalidValue):
            replace(self.binding, operation="exec")
        with self.assertRaises(InvalidValue):
            Scope("workspace", self.context.orgscope.organization_id)

    def test_exact_binding_denies_scope_audience_purpose_target_operation_and_version(self):
        ref = self.binding.reference
        alternatives = (
            replace(self.binding, reference=replace(ref, secret_id="guessed-secret")),
            replace(self.binding, reference=replace(ref, scope=self.context.orgscope)),
            replace(self.binding, reference=replace(ref, scope=Scope("platform"))),
            replace(
                self.binding,
                reference=replace(
                    ref,
                    scope=Scope(
                        "workspace",
                        ORG_B,
                        ref.scope.workspace_id,
                    ),
                ),
            ),
            replace(
                self.binding,
                reference=replace(
                    ref,
                    scope=replace(
                        ref.scope,
                        workspace_id=WorkspaceId("another-workspace"),
                    ),
                ),
            ),
            replace(self.binding, reference=replace(ref, purpose=SecretPurpose.IDENTITY_SIGNING)),
            replace(self.binding, reference=replace(ref, version="v2")),
            replace(self.binding, audience="other-workload"),
            replace(self.binding, operation=SecretOperation.SIGN),
            replace(self.binding, target=replace(self.binding.target, revision="v2")),
        )
        handle = self.issue()
        for other in alternatives:
            with self.subTest(binding=other), self.assertRaises(AuthorizationDenied):
                self.broker.redeem(self.context.proof, self.workload, other, handle)
        self.assertEqual(self.provider.calls, (1, 0))
        self.use(handle)

    def test_workload_proof_and_authoritative_membership_required(self):
        with self.assertRaises(AuthorizationDenied):
            self.broker.issue(self.context.proof, object(), self.binding)
        with self.assertRaises(AuthorizationDenied):
            self.broker.issue(object(), self.workload, self.binding)
        self.context.state.principal_active = False
        with self.assertRaises(AuthorizationDenied):
            self.issue()
        self.context.state.principal_active = True
        del self.context.state.memberships[self.context.wsscope]
        with self.assertRaises(AuthorizationDenied):
            self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_missing_policy_permission_and_explicit_denial_never_invoke_provider(self):
        self.authority.effect = Effect.DENY
        for reason in ("unsupported-action", "explicit-deny", "missing-permission"):
            self.authority.reason = reason
            with self.assertRaises(AuthorizationDenied):
                self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_management_permission_does_not_enable_typed_policy_action(self):
        policy = policy_fixture(workspace=True)
        invocation = replace(policy.request, action="secret.use")
        handle = policy.service.evaluate(policy.c.proof, invocation)
        decision = policy.service.inspect(handle)
        self.assertIs(decision.result.effect, Effect.DENY)
        with self.assertRaises(AuthorizationDenied):
            policy.service.enforce(handle, policy.c.proof, invocation)
        with self.assertRaises(AuthorizationDenied):
            permission("secret.manage", self.context.wsscope)

    def test_unresolved_obligation_even_with_permit(self):
        self.authority.obligations = (Obligation("max-rows", 3, self.context.wsscope),)
        with self.assertRaises(AuthorizationDenied):
            self.issue()
        self.assertEqual(self.provider.calls, (0, 0))

    def test_changed_authority_context_and_policy_cannot_use_an_issued_handle(self):
        handle = self.issue()
        self.authority.effect = Effect.DENY
        self.authority.reason = "explicit-deny"
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.authority.effect = Effect.ALLOW
        self.authority.reason = "isolated-scoped-permit"
        self.authority.policy_revision = "v2"
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.authority.policy_revision = "v1"
        session = self.context.state.session
        self.context.state.session = replace(
            session, principal_version=session.principal_version.next()
        )
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_handle_is_single_use_and_audit_orders_intent_before_provider(self):
        handle = self.issue()
        provider_use = self.provider.use

        def verify_intent(binding):
            event = self.records()[-1]
            self.assertEqual(event.reason_code, "handle-redeem-intent")
            return provider_use(binding)

        with patch.object(self.provider, "use", side_effect=verify_intent):
            self.assertIsNone(self.use(handle))
        self.assertEqual(self.records()[-1].reason_code, "synthetic-use-confirmed")
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 1))

    def test_invalid_forged_expired_and_revoked_handles(self):
        handle = self.issue()
        for other in (object(), SecretHandle(b"x" * 32)):
            with self.assertRaises(AuthorizationDenied):
                self.use(other)
        self.broker.revoke(*self.arguments(), handle)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        handle = self.issue()
        self.context.clock.value = AT + timedelta(seconds=30)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (2, 0))

    def test_unavailable_missing_and_version_failure_prevent_issuance(self):
        for result in (
            ProviderResult.UNAVAILABLE,
            ProviderResult.MISSING,
            ProviderResult.VERSION_UNAVAILABLE,
        ):
            self.provider.result = result
            with self.subTest(result=result), self.assertRaises(DependencyUnavailable):
                self.issue()
        self.assertEqual(self.provider.calls, (3, 0))
        self.assertEqual(len(self.broker._records), 0)

    def test_ambiguous_provider_failure_is_detached_and_spends_handle(self):
        handle = self.issue()
        canary = "eaag test plaintext canary 07"
        with patch.object(self.provider, "use", side_effect=RuntimeError(canary)):
            with self.assertRaises(DependencyUnavailable) as caught:
                self.use(handle)
        self.assertIsNone(caught.exception.__context__)
        self.assertNotIn(canary, repr(caught.exception))
        self.assertTrue(
            all(canary.encode() not in canonical_bytes(item) for item in self.records())
        )
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)

    def test_capacity_blocks_probe_or_use_and_denies_unaudited_transition(self):
        with patch.object(self.store, "max_pending", 0):
            with self.assertRaises(DependencyUnavailable):
                self.issue()
        self.assertEqual(self.provider.calls, (0, 0))
        handle = self.issue()
        with patch.object(self.store, "max_pending", self.store.pending_count()):
            with self.assertRaises(DependencyUnavailable):
                self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))
        self.use(handle)

    def test_commit_confirmation_failure_leaves_handle_unconsumed(self):
        handle = self.issue()
        with patch.object(self.audit, "committed", return_value=None):
            with self.assertRaises(DependencyUnavailable):
                self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))
        self.use(handle)

    def test_terminal_audit_failure_cannot_unspend_handle(self):
        handle = self.issue()
        with patch.object(self.store, "max_pending", self.store.pending_count() + 1):
            with self.assertRaises(DependencyUnavailable):
                self.use(handle)
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 1))

    def test_denial_arriving_during_audit_burns_without_use(self):
        handle = self.issue()
        append = self.audit.append_intent

        def withdraw(event):
            accepted = append(event)
            self.authority.effect = Effect.DENY
            self.authority.reason = "explicit-deny"
            return accepted

        with patch.object(self.audit, "append_intent", side_effect=withdraw):
            with self.assertRaises(AuthorizationDenied):
                self.use(handle)
        self.assertEqual(self.records()[-1].reason_code, "provider-use-cancelled")
        self.authority.effect = Effect.ALLOW
        self.authority.reason = "isolated-scoped-permit"
        with self.assertRaises(AuthorizationDenied):
            self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_expiration_after_intent_does_not_invoke_provider(self):
        handle = self.issue()
        real_append = self.audit.append_intent

        def advance(event):
            result = real_append(event)
            self.context.clock.value = AT + timedelta(seconds=30)
            return result

        with patch.object(self.audit, "append_intent", side_effect=advance):
            with self.assertRaises(AuthorizationDenied):
                self.use(handle)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_revocation_wins_while_redemption_is_waiting_on_authority(self):
        handle = self.issue()
        evaluating, release = Event(), Event()
        authorize = self.authority.authorize

        def pause(authentication, proof, binding, phase):
            permit = authorize(authentication, proof, binding, phase)
            if phase is AccessPhase.REDEEM:
                evaluating.set()
                if not release.wait(5):
                    raise TimeoutError
            return permit

        with (
            patch.object(self.authority, "authorize", side_effect=pause),
            ThreadPoolExecutor(max_workers=1) as pool,
        ):
            redemption = pool.submit(self.use, handle)
            try:
                self.assertTrue(evaluating.wait(5))
                self.broker.revoke(*self.arguments(), handle)
            finally:
                release.set()
            with self.assertRaises(AuthorizationDenied):
                redemption.result(5)
        self.assertEqual(self.provider.calls, (1, 0))

    def test_double_redemption_race_admits_one(self):
        handle = self.issue()
        gate = Barrier(2)

        def worker():
            gate.wait(5)
            try:
                self.use(handle)
            except AuthorizationDenied:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            left, right = pool.submit(worker), pool.submit(worker)
            self.assertEqual(sorted([left.result(5), right.result(5)]), [False, True])
        self.assertEqual(self.provider.calls, (1, 1))

    def test_consumption_wins_before_provider_finishes(self):
        handle = self.issue()
        started, release = Event(), Event()
        provider_use = self.provider.use

        def pause(binding):
            started.set()
            if not release.wait(5):
                raise TimeoutError
            return provider_use(binding)

        with (
            patch.object(self.provider, "use", side_effect=pause),
            ThreadPoolExecutor(max_workers=1) as pool,
        ):
            redemption = pool.submit(self.use, handle)
            try:
                self.assertTrue(started.wait(5))
                with self.assertRaises(AuthorizationDenied):
                    self.broker.revoke(*self.arguments(), handle)
            finally:
                release.set()
            self.assertIsNone(redemption.result(5))
        self.assertEqual(self.provider.calls, (1, 1))

    def test_handle_is_opaque_and_ledger_key_is_a_verifier(self):
        raw = b"synthetic bearer fixture 0000000"
        self.assertEqual(len(raw), 32)
        with patch.object(self.entropy, "token", return_value=raw):
            handle = self.issue()
        self.assertNotIn(raw.decode(), repr(handle))
        self.assertNotIn(raw, self.broker._records)
        self.assertIn(sha256(raw).digest(), self.broker._records)
        for encode in (pickle.dumps, copy.deepcopy):
            with self.assertRaises(TypeError):
                encode(handle)
        self.use(handle)
        events = self.records()
        self.assertTrue(all(e.event_type is EventType.SECRET_ACCESS for e in events))
        self.assertTrue(all(raw not in canonical_bytes(e) for e in events))

    def test_bounded_handle_capacity_recovers_after_expiration(self):
        self.broker = self.compose(capacity=1)
        self.issue()
        with self.assertRaises(DependencyUnavailable):
            self.issue()
        self.assertEqual(self.provider.calls, (1, 0))
        self.context.clock.value = AT + timedelta(seconds=30)
        self.use(self.issue())

    def test_synthetic_provider_requires_explicit_activation(self):
        with self.assertRaises(InvalidValue):
            SyntheticSecretProvider(self.binding, synthetic_only=False)
