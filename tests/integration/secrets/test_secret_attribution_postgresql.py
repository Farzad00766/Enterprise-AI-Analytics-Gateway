"""Owner-only candidate tests for versioned attribution, Workspace scope and protected admission.

Depends on the unapplied s072_001 migration. Never executed by the agent; no provider effect,
no dispatcher credential, and no direct audit table access. Fresh synthetic namespaces only.
"""

import os
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from audit_validation import load_config
from context_fixtures import fixture
from eaag_application.audit.ports import AdmissionStatus
from eaag_application.audit.scoped_delivery import ScopedIntegrityDeliveryWorker
from eaag_application.organizations.ports import OrganizationScope, PlatformScope
from eaag_application.policy.service import PolicyService
from eaag_application.secrets.service import IsolatedSecretBroker, RevocationState
from eaag_application.testing.audit import (
    FixedAuditClock,
    SyntheticAuditReferences,
    SyntheticTransport,
)
from eaag_application.testing.secret_authority import SyntheticWorkloadAuthority
from eaag_application.testing.secret_policy import (
    EnrolledSecretTarget,
    FixtureGrant,
    SecretAuthorizationOnly,
    SecretPolicyAuthority,
    SecretPolicyInformation,
)
from eaag_application.testing.secrets import OsHandleEntropy, SyntheticSecretProvider
from eaag_domain.audit import (
    ActorResolution,
    ActorRole,
    AuditActor,
    AuditEvent,
    DualActorAuditEvent,
    EventType,
    Outcome,
    compute_digest_v2,
)
from eaag_domain.context import ScopeSelector
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable
from eaag_domain.governance import Scope
from eaag_domain.organizations import Workspace, WorkspacePolicyCompatibility, WorkspaceSettings
from eaag_domain.policy import PolicyDefinition, PolicyRevision, Rule
from eaag_domain.secrets import SecretBinding, SecretOperation, SecretPurpose, SecretReference
from eaag_domain.values import (
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    ResourceReference,
    WorkspaceId,
)
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.audit_integrity import PostgresIntegrityDeliveryStore
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.unit_of_work import PostgresUnitOfWork
from eaag_policy_engine.administration import InMemoryPolicies
from eaag_policy_engine.reference import ReferenceEvaluator
from eaag_policy_engine.synthetic import SyntheticAudit
from slice0723_race import (
    admission_worker,
    boundary,
    dispatch_transaction,
    observe,
    preserve_primary,
    reporting,
)
from slice_fixtures import ALICE, organization
from sqlalchemy import text

WORKLOAD = PrincipalReference("fixture-workload", PrincipalType.RUNTIME_IDENTITY)


@unittest.skipUnless(os.environ.get("EAAG_SLICE072_RUN_POSTGRESQL") == "1", "Owner-only")
class SecretAttributionPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("EAAG_AUDIT_FIXTURES_AUTHORIZED") != "1":
            raise RuntimeError("Explicit fixture mutation authorization required")
        config = load_config()
        cls.appender = TestDatabase(config["audit"], MARKER).engine()
        cls.reader = TestDatabase(config["audit_read"], MARKER).engine()
        cls.platform = TestDatabase(config["platform"], MARKER).engine()
        cls.runtime = TestDatabase(config["runtime"], MARKER).engine()
        cls.dispatch = TestDatabase(config["audit_delivery"], MARKER).engine()
        cls.migrator = TestDatabase(config["migrator"], MARKER).engine()
        for engine, role in (
            (cls.appender, "eaag_s06_audit"),
            (cls.reader, "eaag_s06_read"),
            (cls.platform, "eaag_s02_platform"),
            (cls.runtime, "eaag_s02_runtime"),
            (cls.dispatch, "eaag_s06_dispatch"),
            (cls.migrator, "eaag_s02_migrator"),
        ):
            cls.addClassCleanup(engine.dispose)
            verify_target(engine, role)
        with cls.migrator.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            if (
                connection.execute(
                    text("SELECT version_num FROM s02_migrations.alembic_version")
                ).scalar_one()
                != "s072_001"
            ):
                raise AuthorizationDenied("Unexpected attribution fixture revision")

    def setUp(self):
        self.org = OrganizationId("secret72-" + uuid4().hex)
        self.ws = WorkspaceId("ws72-" + uuid4().hex)
        self.store = PostgresAuditStore(self.appender, self.org, reader=self.reader)
        self.ctx = fixture()
        org_scope = Scope("organization", self.org)
        ws_scope = Scope("workspace", self.org, self.ws)
        for old_scope, new_scope in ((self.ctx.orgscope, org_scope), (self.ctx.wsscope, ws_scope)):
            facts = self.ctx.state.memberships[old_scope]
            self.ctx.state.memberships[new_scope] = replace(
                facts,
                eligibility=replace(
                    facts.eligibility, organization_id=self.org, workspace_id=new_scope.workspace_id
                ),
                organization=replace(facts.organization, organization_id=self.org),
                workspace=replace(facts.workspace, organization_id=self.org, workspace_id=self.ws)
                if facts.workspace is not None
                else None,
            )
        self.requester = self.ctx.resolver.resolve(
            self.ctx.proof,
            ScopeSelector(org_scope),
            request_id="fixture-request",
            correlation_id="fixture-correlation",
        )
        self.workloads = SyntheticWorkloadAuthority(self.ctx.clock, synthetic_only=True)
        self.proof = self.workloads.enroll(WORKLOAD, ws_scope, "fixture-workload", ttl_seconds=30)

    def create_workspace(self, org, ws):
        owner = organization(org)
        with PostgresUnitOfWork(
            self.platform, OrganizationScope(org), platform_scope=PlatformScope()
        ) as unit:
            unit.organizations.add(owner)
            unit.commit_persistence_for_test()
        settings = WorkspaceSettings()
        value = Workspace.create(
            ws,
            owner,
            ResourceName("Synthetic"),
            ALICE,
            settings,
            self.ctx.clock.now(),
            WorkspacePolicyCompatibility(org, ws, owner.version, settings, True),
        )
        with PostgresUnitOfWork(self.runtime, OrganizationScope(org)) as unit:
            unit.workspaces.add(value)
            unit.commit_persistence_for_test()

    def dual(self, event_id, scope, **changes):
        defaults = dict(
            audit_event_id=event_id,
            event_type=EventType.SECRET_ACCESS,
            occurred_at=self.ctx.clock.now(),
            scope=scope,
            action="secret.source-read.redeem",
            outcome=Outcome.SUCCEEDED,
            reason_code="handle-redeem-intent",
            request_id="fixture-request",
            correlation_id="fixture-correlation",
            classification="security",
            initiator=AuditActor(
                ActorRole.INITIATOR,
                self.requester.identity.principal,
                ActorResolution.AUTHENTICATED,
            ),
            executor=AuditActor(
                ActorRole.EXECUTOR,
                self.workloads.validate(self.proof).principal,
                ActorResolution.AUTHENTICATED,
            ),
        )
        defaults.update(changes)
        return DualActorAuditEvent(**defaults)

    def test_organization_versioned_append_and_readback(self):
        event = self.dual(self.org.value + "-org", Scope("organization", self.org))
        self.store.append_versioned_intent(event)
        record = self.store.committed(event.audit_event_id)
        self.assertEqual(record.event, event)
        self.assertEqual(record.integrity_digest, compute_digest_v2(event))
        self.assertEqual(self.store.counts()["events"], 1)

    def test_workspace_versioned_append_requires_owned_workspace(self):
        event = self.dual(self.org.value + "-ws", Scope("workspace", self.org, self.ws))
        # Workspace ownership is authoritative; an un-enrolled workspace must be rejected.
        with self.assertRaises(AuthorizationDenied):
            self.store.append_versioned_intent(event)
        self.create_workspace(self.org, self.ws)
        self.assertEqual(self.store.append_versioned_intent(event).event, event)
        self.assertEqual(self.store.committed(event.audit_event_id).event.scope, event.scope)
        foreign = WorkspaceId("foreign-" + uuid4().hex)
        self.create_workspace(OrganizationId("foreign-" + uuid4().hex), foreign)
        with self.assertRaises(AuthorizationDenied):
            self.store.append_versioned_intent(
                replace(
                    event,
                    audit_event_id=self.org.value + "-foreign",
                    scope=Scope("workspace", self.org, foreign),
                )
            )

    def test_conflicting_duplicate_rejected_and_equivalent_replay_idempotent(self):
        event = self.dual(self.org.value + "-dup", Scope("organization", self.org))
        first = self.store.append_versioned_intent(event)
        self.assertEqual(self.store.append_versioned_intent(event), first)
        conflicting = self.dual(
            self.org.value + "-dup", Scope("organization", self.org), outcome=Outcome.DENIED
        )
        with self.assertRaises(ConcurrencyConflict):
            self.store.append_versioned_intent(conflicting)

    def test_mixed_version_chain_is_consistent(self):
        self.create_workspace(self.org, self.ws)
        legacy = self.store.append_intent(
            AuditEvent(
                self.org.value + "-v1",
                EventType.AUDIT_READ,
                self.ctx.clock.now(),
                Scope("organization", self.org),
                "audit.read",
                Outcome.SUCCEEDED,
                "fixture-read",
                "fixture-request",
                "fixture-correlation",
                "security",
                ActorResolution.AUTHENTICATED,
                principal=self.requester.identity.principal,
            )
        )
        event = self.dual(self.org.value + "-v2", Scope("workspace", self.org, self.ws))
        record = self.store.append_versioned_intent(event)
        self.assertIsNone(legacy.previous_digest)
        self.assertEqual(record.previous_digest, legacy.integrity_digest)
        self.assertEqual(self.store.committed(legacy.event.audit_event_id), legacy)
        self.assertEqual(self.store.committed(event.audit_event_id), record)
        dispatch = PostgresAuditStore(
            self.appender, self.org, reader=self.reader, delivery=self.dispatch
        )
        transport = SyntheticTransport()
        worker = ScopedIntegrityDeliveryWorker(
            PostgresIntegrityDeliveryStore(dispatch),
            transport,
            FixedAuditClock(datetime.now(UTC)),
            SyntheticAuditReferences(),
        )
        self.assertEqual(worker.run().delivered, 2)
        self.assertEqual(transport.sent, [legacy.event, event])
        self.assertEqual(self.store.counts()["undelivered"], 0)

    def test_existing_roles_do_not_gain_direct_audit_table_access(self):
        with self.appender.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT has_table_privilege(current_user, 'audit.events', "
                    "'INSERT,SELECT,UPDATE,DELETE'), "
                    "has_table_privilege(current_user, 'audit.integrity_blocks', 'SELECT')"
                )
            ).one()
        self.assertEqual(tuple(row), (False, False))

    def test_workspace_ownership_capability_is_narrow_and_public_revoked(self):
        with self.reader.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT has_function_privilege(current_user, "
                    "'audit.workspace_owned(text,text)', 'EXECUTE')"
                )
            ).one()
            public = connection.execute(
                text(
                    "SELECT EXISTS(SELECT 1 FROM pg_proc p,LATERAL aclexplode(p.proacl) a "
                    "WHERE p.oid=to_regprocedure('audit.workspace_owned(text,text)') "
                    "AND a.grantee=0 AND a.privilege_type='EXECUTE')"
                )
            ).scalar_one()
        self.assertEqual(row[0], False)
        self.assertIs(public, False)

    def test_committed_latch_wins_independent_protected_admission_race(self):
        seed = self.dual(self.org.value + "-seed", Scope("organization", self.org))
        with boundary("seed"):
            record = self.store.append_versioned_intent(seed)
        candidate = replace(seed, audit_event_id=self.org.value + "-blocked")
        contender = PostgresAuditStore(self.appender, self.org, reader=self.reader)
        pid = Future()
        original_transaction = contender.transaction
        original_append = contender._append_v2
        original_readback = contender.committed

        @contextmanager
        def worker_transaction(engine=None, role="eaag_s06_audit"):
            with original_transaction(engine, role) as connection:
                if role == "eaag_s06_audit":
                    pid.set_result(connection.connection.driver_connection.info.backend_pid)
                yield connection

        def append(*args, **kwargs):
            with boundary("worker-append"):
                return original_append(*args, **kwargs)

        def readback(event_id):
            with boundary("worker-readback"):
                return original_readback(event_id)

        def admit():
            with (
                patch.object(contender, "transaction", worker_transaction),
                patch.object(contender, "_append_v2", append),
                patch.object(contender, "committed", readback),
            ):
                return contender.admit(candidate)

        with preserve_primary(ThreadPoolExecutor(1)) as pool:
            with dispatch_transaction(
                self.store.transaction(self.dispatch, "eaag_s06_dispatch")
            ) as writer:
                with boundary("latch"):
                    reason = writer.execute(
                        text("SELECT audit.integrity_block(:org,:event,:seq,'chain-link-invalid')"),
                        {
                            "org": self.org.value,
                            "event": seed.audit_event_id,
                            "seq": record.sequence,
                        },
                    ).scalar_one()
                    reporting("fact", "latchReasonMatches", reason == "chain-link-invalid")
                    self.assertEqual(reason == "chain-link-invalid", True)
                with boundary("submission"):
                    pending = pool.submit(admission_worker(admit))
                with boundary("observer"), preserve_primary(self.migrator.connect()) as observer:
                    observe(
                        observer,
                        writer.connection.driver_connection.info.backend_pid,
                        lambda: pid.result() if pid.done() else None,
                        self.org.value,
                    )
            # Explicit durable latch confirmation through the existing restricted capability,
            # after the dispatch transaction committed. A rolled-back dispatch can never satisfy
            # this, so a contender that confirms after rollback remains a failed security proof.
            with boundary("durable-latch"):
                self.assertIs(self.store.check_integrity(self.org), AdmissionStatus.BLOCKED)
            with boundary("worker-result"):
                status = pending.result(6)
            with boundary("blocked-assertion"):
                self.assertIs(status, AdmissionStatus.BLOCKED)
        with boundary("candidate-absence"):
            self.assertIsNone(self.store.committed(candidate.audit_event_id))
        other = PostgresAuditStore(
            self.appender, OrganizationId("secret72-" + uuid4().hex), reader=self.reader
        )
        with boundary("unrelated-scope"):
            self.assertIs(other.check_integrity(other.organization_id), AdmissionStatus.CONFIRMED)

    def compose_broker(self):
        self.create_workspace(self.org, self.ws)
        scope = Scope("workspace", self.org, self.ws)
        binding = SecretBinding(
            SecretReference(
                "fixture-secret", "fixture-provider", scope, "v1", SecretPurpose.SOURCE_READ
            ),
            ResourceReference("fixture-resource", "v1"),
            "fixture-workload",
            SecretOperation.CONNECT_READ_ONLY,
        )
        target = EnrolledSecretTarget(binding)
        grants = (
            FixtureGrant(ALICE, "resource.read", binding),
            FixtureGrant(WORKLOAD, "secret.use", binding),
        )
        definition = PolicyDefinition(
            "fixture-secret-policy",
            scope,
            ALICE,
            tuple(
                Rule(
                    action, "permit", (user.principal_id,), (action,), ("fixture-resource",), (), ()
                )
                for user, action in ((ALICE, "resource.read"), (WORKLOAD, "secret.use"))
            ),
            isolated_secret=True,
        )
        pap = InMemoryPolicies(
            (PolicyRevision(definition, ResourceReference(definition.policy_id, "v1")),)
        )
        policy_audit = SyntheticAudit(available=True)
        policy = PolicyService(
            SecretPolicyInformation(self.ctx.resolver, self.workloads, target, grants),
            pap,
            target,
            ReferenceEvaluator(),
            SecretAuthorizationOnly(target),
            policy_audit,
            self.ctx.clock,
            self.ctx.tokens,
        )
        authority = SecretPolicyAuthority(
            policy,
            target,
            pap.required_references,
            request_id="fixture-request",
            correlation_id="fixture-correlation",
        )
        refs = SyntheticAuditReferences()
        refs.audit_event_id = lambda: self.org.value + "-" + uuid4().hex
        provider = SyntheticSecretProvider(binding, synthetic_only=True)
        broker = IsolatedSecretBroker(
            binding,
            self.proof,
            authority,
            provider,
            self.store,
            refs,
            self.ctx.clock,
            OsHandleEntropy(),
            protected_admission=self.store,
        )
        return broker, (self.ctx.proof, self.proof, binding), provider, policy_audit

    def test_broker_confirmation_visible_before_protected_use(self):
        broker, args, provider, _ = self.compose_broker()
        handle = broker.issue(*args)
        admit = self.store.admit
        admitted = []
        use = provider.use

        def capture(event):
            status = admit(event)
            if status is AdmissionStatus.CONFIRMED:
                admitted.append(event)
            return status

        def assert_committed(binding):
            self.assertEqual(len(admitted), 1)
            self.assertEqual(self.store.committed(admitted[0].audit_event_id).event, admitted[0])
            return use(binding)

        with (
            patch.object(self.store, "admit", side_effect=capture),
            patch.object(provider, "use", side_effect=assert_committed),
        ):
            broker.redeem(*args, handle)
        self.assertEqual(provider.calls, (1, 1))

    def test_broker_readback_failure_has_zero_provider_calls(self):
        broker, args, provider, _ = self.compose_broker()
        with patch.object(self.store, "committed", return_value=None):
            with self.assertRaises(DependencyUnavailable):
                broker.issue(*args)
        self.assertEqual(provider.calls, (0, 0))

    def latch(self, event_id, sequence):
        with self.store.transaction(self.dispatch, "eaag_s06_dispatch") as connection:
            return connection.execute(
                text("SELECT audit.integrity_block(:org,:event,:seq,'chain-link-invalid')"),
                {"org": self.org.value, "event": event_id, "seq": sequence},
            ).scalar_one()

    def test_broker_final_durable_block_denies_and_never_reactivates(self):
        broker, args, provider, _ = self.compose_broker()
        handle = broker.issue(*args)
        original = self.store.admit

        def append_then_latch(event):
            status = original(event)
            self.assertIs(status, AdmissionStatus.CONFIRMED)
            committed = self.store.committed(event.audit_event_id)
            self.latch(event.audit_event_id, committed.sequence)
            return status

        with patch.object(self.store, "admit", side_effect=append_then_latch):
            with self.assertRaises(DependencyUnavailable):
                broker.redeem(*args, handle)
        self.assertEqual(provider.calls, (1, 0))
        self.assertIs(
            broker.revoke_failsafe(*args, handle).state, RevocationState.LOST_TO_CONSUMPTION
        )

    def test_broker_revocation_during_admission_and_policy_audit_outage(self):
        broker, args, provider, policy_audit = self.compose_broker()
        handle = broker.issue(*args)
        started, released = Event(), Event()
        admit = self.store.admit

        def pause(event):
            started.set()
            if not released.wait(5):
                raise TimeoutError
            return admit(event)

        with patch.object(self.store, "admit", side_effect=pause), ThreadPoolExecutor(1) as pool:
            pending = pool.submit(broker.redeem, *args, handle)
            try:
                self.assertTrue(started.wait(5))
                policy_audit.available = False
                revoked = broker.revoke(*args, handle)
                self.assertIs(revoked.state, RevocationState.REVOKED_AUDITED)
                self.assertFalse(revoked.policy_audit_confirmed)
            finally:
                released.set()
            with self.assertRaises(AuthorizationDenied):
                pending.result(5)
        self.assertEqual(provider.calls, (1, 0))


if __name__ == "__main__":
    unittest.main()
