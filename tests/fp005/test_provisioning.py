"""SEC01 orchestration/port contract, not actual runtime or persisted grant evidence."""

import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, call

from eaag_application.coordination.initial_administration import InitialAdministrationCoordinator
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, ScopeMismatch
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
    Workspace,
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


class Provisioning(unittest.TestCase):
    def setUp(self):
        self.admin = PrincipalReference("synthetic-admin", PrincipalType.HUMAN_USER)
        self.actor = PrincipalReference("synthetic-creator", PrincipalType.HUMAN_USER)
        self.org = Organization.create(
            OrganizationId("org-synthetic"), ResourceName("Synthetic"), self.admin,
            OrganizationSettings(BusinessTimezone("UTC"), "en"), datetime.now(UTC),
        )
        settings, ws_id = WorkspaceSettings(), WorkspaceId("ws-synthetic")
        self.ws = Workspace.create(
            ws_id, self.org, ResourceName("Default Workspace"), self.admin, settings,
            self.org.created_at,
            WorkspacePolicyCompatibility(self.org.organization_id, ws_id, self.org.version,
                                         settings, True),
        )
        self.operator = Mock()
        self.operator.permit.return_value = True
        self.tx = Mock()
        self.tx.stage_initial_audit.return_value = True
        self.coordinator = InitialAdministrationCoordinator(self.operator)

    def stage(self):
        return self.coordinator.stage(self.tx, self.actor, self.org, self.ws, self.admin)

    def test_explicit_scopes_and_owner_and_no_participant_commit(self):
        result = self.stage()
        self.assertEqual(result.organization_scope.organization_id, self.org.organization_id)
        self.assertEqual(result.workspace_scope.workspace_id, self.ws.workspace_id)
        self.assertEqual(self.tx.method_calls, [
            call.require_active_principal(self.actor),
            call.require_active_principal(self.admin),
            call.require_create_authority(self.actor),
            call.stage_initial_administration(self.actor, result),
            call.require_initial_policy(result),
            call.stage_initial_audit(self.actor, result),
        ])
        self.tx.commit.assert_not_called()

    def test_no_operator_no_side_effects(self):
        self.operator.permit.return_value = False
        with self.assertRaises(AuthorizationDenied):
            self.stage()
        self.assertEqual(self.tx.method_calls, [])

    def test_missing_audit_cannot_confirm_success(self):
        self.tx.stage_initial_audit.return_value = False
        with self.assertRaises(DependencyUnavailable):
            self.stage()
        self.tx.commit.assert_not_called()

    def test_policy_failure_does_not_stage_success_audit(self):
        self.tx.require_initial_policy.side_effect = AuthorizationDenied()
        with self.assertRaises(AuthorizationDenied):
            self.stage()
        self.tx.stage_initial_audit.assert_not_called()

    def test_foreign_administrator_denied_before_effects(self):
        foreign = PrincipalReference("foreign-admin", PrincipalType.HUMAN_USER)
        with self.assertRaises(ScopeMismatch):
            self.coordinator.stage(self.tx, self.actor, self.org, self.ws, foreign)
        self.assertEqual(self.tx.method_calls, [])
