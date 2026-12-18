"""FP005 pure aggregate lifecycle; no authority, runtime or PostgreSQL claim."""

import unittest
from datetime import UTC, datetime, timedelta

from eaag_domain.errors import ConcurrencyConflict, InvariantViolation, ScopeMismatch
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
    WorkspaceStatus,
)
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    ResourceName,
    WorkspaceId,
)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.owner = PrincipalReference("synthetic-owner", PrincipalType.HUMAN_USER)
        self.org = Organization.create(
            OrganizationId("org-a"), ResourceName("Synthetic"), self.owner,
            OrganizationSettings(BusinessTimezone("UTC"), "en"), self.now,
        )
        self.settings = WorkspaceSettings()
        self.ws = Workspace.create(
            WorkspaceId("default"), self.org, ResourceName("Default"), self.owner,
            self.settings, self.now, WorkspacePolicyCompatibility(
                self.org.organization_id, WorkspaceId("default"), self.org.version,
                self.settings, True,
            ),
        )

    def test_suspend_org_does_not_mutate_child_or_reactivate_independent_workspace(self):
        child = self.ws.suspend(self.org, self.ws.version, self.now)
        parent = self.org.suspend(self.org.version, self.now)
        with self.assertRaises(InvariantViolation):
            self.ws.require_effective_active(parent)
        active = parent.reactivate(parent.version, self.now + timedelta(seconds=1))
        self.assertIs(active.status, OrganizationStatus.ACTIVE)
        self.assertIs(child.status, WorkspaceStatus.SUSPENDED)
        with self.assertRaises(InvariantViolation):
            child.require_effective_active(active)

    def test_workspace_transition_revision_and_repetition(self):
        child = self.ws.suspend(self.org, self.ws.version, self.now)
        with self.assertRaises(InvariantViolation):
            child.suspend(self.org, child.version, self.now)
        with self.assertRaises(ConcurrencyConflict):
            child.reactivate(self.org, ConcurrencyVersion(1), self.now)
        restored = child.reactivate(self.org, child.version, self.now)
        restored.require_effective_active(self.org)
        self.assertEqual(restored.organization_id, self.ws.organization_id)
        self.assertEqual(restored.workspace_id, self.ws.workspace_id)

    def test_cross_organization_and_inactive_parent_deny(self):
        foreign = Organization.create(
            OrganizationId("org-b"), ResourceName("Foreign"), self.owner,
            self.org.settings, self.now,
        )
        with self.assertRaises(ScopeMismatch):
            self.ws.suspend(foreign, self.ws.version, self.now)
        with self.assertRaises(InvariantViolation):
            self.ws.suspend(self.org.suspend(self.org.version, self.now), self.ws.version, self.now)

    def test_active_organization_cannot_be_reactivated(self):
        with self.assertRaises(InvariantViolation):
            self.org.reactivate(self.org.version, self.now)
