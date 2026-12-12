"""Owner-only tests of the existing organization Audit capability, no provider effect."""

import os
import unittest
from dataclasses import replace
from uuid import uuid4

from audit_validation import load_config
from context_fixtures import fixture
from eaag_application.secrets.audit import (
    Admission,
    BlockedDurableSecretAudit,
    OrganizationAuditConfirmation,
)
from eaag_application.testing.secret_authority import SyntheticWorkloadAuthority
from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome, compute_digest
from eaag_domain.context import ScopeSelector
from eaag_domain.governance import Scope
from eaag_domain.values import OrganizationId, PrincipalReference, PrincipalType, WorkspaceId
from eaag_persistence.audit import PostgresAuditStore
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from sqlalchemy import text


@unittest.skipUnless(os.environ.get("EAAG_SLICE071_RUN_POSTGRESQL") == "1", "Owner-only")
class SecretAuditPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("EAAG_AUDIT_FIXTURES_AUTHORIZED") != "1":
            raise RuntimeError("Explicit fixture mutation authorization required")
        config = load_config()
        cls.appender = TestDatabase(config["audit"], MARKER).engine()
        cls.reader = TestDatabase(config["audit_read"], MARKER).engine()
        for engine, role in (
            (cls.appender, "eaag_s06_audit"),
            (cls.reader, "eaag_s06_read"),
        ):
            cls.addClassCleanup(engine.dispose)
            verify_target(engine, role)

    def setUp(self):
        org = OrganizationId("secret71-" + uuid4().hex)
        scope = Scope("organization", org)
        context = fixture()
        membership = context.state.memberships[context.orgscope]
        context.state.memberships[scope] = replace(
            membership,
            eligibility=replace(membership.eligibility, organization_id=org),
            organization=replace(membership.organization, organization_id=org),
        )
        requester = context.resolver.resolve(
            context.proof,
            ScopeSelector(scope),
            request_id="fixture-request",
            correlation_id="fixture-correlation",
        )
        authority = SyntheticWorkloadAuthority(context.clock, synthetic_only=True)
        self.workload = authority.validate(
            authority.enroll(
                PrincipalReference("fixture-workload", PrincipalType.RUNTIME_IDENTITY),
                scope,
                "fixture-workload",
                ttl_seconds=30,
            )
        )
        # No dispatcher credential is acquired. Only append and read capabilities are exercised.
        self.store = PostgresAuditStore(
            self.appender, org, reader=self.reader, delivery=self.appender
        )
        self.confirmation = OrganizationAuditConfirmation(self.store)
        self.event = AuditEvent(
            org.value + "-event",
            EventType.SECRET_ACCESS,
            context.clock.now(),
            requester.scope,
            "secret.audit-fixture",
            Outcome.SUCCEEDED,
            "audit-capability-test",
            requester.request_id,
            requester.correlation_id,
            "security",
            ActorResolution.AUTHENTICATED,
            requester.identity.principal,
        )

    def test_committed_confirmation_uses_independent_reader_and_creates_outbox(self):
        self.assertIs(self.confirmation.confirm(self.event), Admission.CONFIRMED)
        record = self.store.committed(self.event.audit_event_id)
        self.assertEqual(record.event, self.event)
        self.assertEqual(record.integrity_digest, compute_digest(self.event))
        self.assertEqual(self.store.counts(), {"events": 1, "undelivered": 1, "pending": 1})

    def test_rollback_prevents_independent_visibility(self):
        with self.assertRaisesRegex(RuntimeError, "^synthetic rollback$"):
            with self.store.transaction() as connection:
                self.store.append_intent_on(connection, self.event)
                raise RuntimeError("synthetic rollback")
        self.assertIsNone(self.store.committed(self.event.audit_event_id))
        self.assertEqual(self.store.counts()["undelivered"], 0)

    def test_workspace_and_dual_actor_admission_do_not_append(self):
        workspace = Scope("workspace", self.event.scope.organization_id, WorkspaceId("fixture-ws"))
        self.assertIs(
            self.confirmation.confirm(replace(self.event, scope=workspace)),
            Admission.UNSUPPORTED_ATTRIBUTION,
        )
        self.assertFalse(BlockedDurableSecretAudit().confirm(self.event, self.workload))
        self.assertEqual(self.store.counts()["events"], 0)

    def test_existing_roles_do_not_gain_direct_audit_table_access(self):
        with self.appender.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT has_table_privilege(current_user, "
                    "'audit.events', 'INSERT,SELECT,UPDATE,DELETE'), "
                    "has_table_privilege(current_user, "
                    "'audit.outbox', 'INSERT,SELECT,UPDATE,DELETE')"
                )
            ).one()
        self.assertEqual(tuple(row), (False, False))
