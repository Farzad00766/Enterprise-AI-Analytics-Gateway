"""Application-port transaction tests, explicitly fake Policy/Audit; not runtime evidence."""

import unittest
from datetime import UTC, datetime
from unittest.mock import patch

from eaag_application.organizations.creation import CreateOrganization, CreationService
from eaag_application.organizations.ports import Decision, PlatformScope, PrincipalFact
from eaag_application.testing.memory import (
    MemoryStore,
    MemoryUnitOfWorkFactory,
    MemoryWorkspaceRepository,
)
from eaag_application.testing.security import (
    DeterministicClock,
    DeterministicIdentifiers,
    FakeAuditIntent,
    FakeAuthorization,
    FakeMembershipLookup,
    FakePrincipalLookup,
)
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable
from eaag_domain.organizations import (
    AdministratorFact,
    Organization,
    OrganizationSettings,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.values import (
    BusinessTimezone,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)


class AtomicCreation(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.org_id, self.ws_id = OrganizationId("org-synthetic"), WorkspaceId("ws-synthetic")
        self.actor = PrincipalReference("synthetic-owner", PrincipalType.HUMAN_USER)
        self.command = CreateOrganization(
            ResourceName("Synthetic"), self.actor,
            OrganizationSettings(BusinessTimezone("UTC"), "en"),
        )
        self.expected = Organization.create(
            self.org_id, self.command.name, self.actor, self.command.settings, self.now,
        )
        self.audit, self.store = FakeAuditIntent(True), MemoryStore()
        self.policy = FakeAuthorization(
            decisions={(self.actor, "organization.create", PlatformScope()): Decision("allow")},
            organization_approvals={self.expected},
            workspace_approvals={WorkspacePolicyCompatibility(
                self.org_id, self.ws_id, self.expected.version, WorkspaceSettings(), True,
            )},
        )
        self.members = FakeMembershipLookup(administrators={
            self.org_id: AdministratorFact(self.org_id, self.actor, True),
        })
        self.service = CreationService(
            FakePrincipalLookup({self.actor: PrincipalFact(self.actor, True)}),
            self.members, self.policy, MemoryUnitOfWorkFactory(self.store, self.audit),
            DeterministicClock(self.now),
            DeterministicIdentifiers((self.org_id,), (self.ws_id,)),
        )

    def create(self):
        return self.service.create_organization_with_default(
            self.actor, PlatformScope(), self.command,
        )

    def test_both_aggregates_and_bounded_intents_commit_together(self):
        org, ws = self.create()
        self.assertEqual(ws.organization_id, org.organization_id)
        snapshot = self.store.snapshot()
        self.assertEqual((snapshot.organization_count, snapshot.workspace_count), (1, 1))
        self.assertEqual({i.action for i in snapshot.audit_intents},
                         {"organization.create", "workspace.create"})

    def test_audit_failure_publishes_neither_aggregate(self):
        self.audit.available = False
        with self.assertRaises(DependencyUnavailable):
            self.create()
        self.assertEqual(self.store.snapshot().organization_count, 0)
        self.assertEqual(self.store.snapshot().workspace_count, 0)

    def test_workspace_failure_rolls_back_organization(self):
        with patch.object(MemoryWorkspaceRepository, "add", side_effect=DependencyUnavailable()):
            with self.assertRaises(DependencyUnavailable):
                self.create()
        self.assertEqual(self.store.snapshot().organization_count, 0)
        self.assertEqual(self.store.snapshot().workspace_count, 0)

    def test_no_membership_or_policy_authority_is_invented(self):
        self.members.administrators.clear()
        with self.assertRaises(AuthorizationDenied):
            self.create()
        self.assertEqual(self.store.snapshot().organization_count, 0)

    def test_unauthorized_platform_create_denies_before_any_write(self):
        self.policy.decisions.clear()
        with self.assertRaises(AuthorizationDenied):
            self.create()
        self.assertEqual(self.store.snapshot().organization_count, 0)
