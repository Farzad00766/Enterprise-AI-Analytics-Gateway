"""Real Identity/Argon2/ReferenceEvaluator/canonical Memory Audit, not fake-port grants."""

import unittest
from datetime import UTC, datetime

from eaag_application.coordination.organization_management import ManagementService, Page
from eaag_application.organizations.creation import CreateOrganization
from eaag_domain.errors import AuthorizationDenied, ConcurrencyConflict, DependencyUnavailable
from eaag_domain.governance import Scope
from eaag_domain.identity import AccountStatus, Principal
from eaag_domain.organizations import OrganizationSettings
from eaag_domain.values import (
    BusinessTimezone,
    ConcurrencyVersion,
    PrincipalReference,
    PrincipalType,
    ResourceName,
)
from eaag_identity_adapters.controlled import compose, operator_channel
from eaag_identity_adapters.security import OpaqueTokens
from eaag_persistence.memory_management import MemoryManagementStore
from eaag_policy_engine.reference import ReferenceEvaluator


class Clock:
    def __init__(self):
        self.value = datetime.now(UTC)

    def now(self):
        return self.value


class MemoryIntegration(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.identity, self.identity_store, participant = compose(clock=self.clock)
        self.password = OpaqueTokens().new()
        with operator_channel():
            proof = self.identity.arm("bootstrap")
            self.identity.bootstrap(
                proof, "synthetic-creator", ResourceName("Creator"), self.password,
            )
            self.identity.create_local(Principal(
                PrincipalReference("synthetic-admin", PrincipalType.HUMAN_USER),
                ResourceName("Explicit Admin"), AccountStatus.ACTIVE, ConcurrencyVersion(1),
            ), self.password)
        self.creator = PrincipalReference("synthetic-creator", PrincipalType.HUMAN_USER)
        self.admin = PrincipalReference("synthetic-admin", PrincipalType.HUMAN_USER)
        self.creator_session = self.identity.login("synthetic-creator", self.password).token
        self.admin_session = self.identity.login("synthetic-admin", self.password).token
        self.store = MemoryManagementStore(
            self.identity, ReferenceEvaluator(), OpaqueTokens(), self.clock, participant,
            lambda tx: tx.initial_platform_assignment(),
        )
        self.service = ManagementService(self.store, self.clock)
        self.command = CreateOrganization(
            ResourceName("Synthetic Organization"), self.admin,
            OrganizationSettings(BusinessTimezone("UTC"), "en"),
        )

    def tearDown(self):
        self.identity.close()

    def create(self):
        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        return self.service.create_organization(self.creator_session, self.command)

    def test_explicit_selected_admin_real_policy_and_canonical_audit(self):
        org, ws = self.create()
        self.assertEqual(self.service.read(
            self.admin_session, Scope("organization", org.organization_id),
        ).organization_id, org.organization_id)
        self.assertEqual(self.service.read(
            self.admin_session, Scope("workspace", org.organization_id, ws.workspace_id),
        ).workspace_id, ws.workspace_id)
        with self.assertRaises(AuthorizationDenied):
            self.service.read(self.creator_session, Scope("organization", org.organization_id))
        events = [entry.record.event for entry in self.identity_store.audit.pending(100)]
        created = [e for e in events if e.action == "organization.create"]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0].scope, Scope("platform"))
        self.assertEqual(created[0].principal, self.creator)
        self.assertNotIn(self.password.value, repr(events))
        self.assertNotIn(self.creator_session.value, repr(events))

    def test_authenticated_subject_cannot_create_or_self_approve(self):
        with self.assertRaises(AuthorizationDenied):
            self.store.approve_initial_administrator(self.admin)
        with self.assertRaises(AuthorizationDenied):
            self.service.create_organization(self.admin_session, self.command)
        self.assertEqual(len(self.store.state.organizations), 0)

    def test_without_explicit_operator_approval_no_implicit_owner_grant(self):
        with self.assertRaises(AuthorizationDenied):
            self.service.create_organization(self.creator_session, self.command)
        self.assertEqual(len(self.store.state.organizations), 0)
        self.assertEqual(len(self.store.state.assignments), 0)

    def test_mandatory_canonical_audit_failure_rolls_back_all_participants(self):
        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        self.identity_store.audit_available = False
        with self.assertRaises(DependencyUnavailable):
            self.service.create_organization(self.creator_session, self.command)
        self.assertEqual(len(self.store.state.organizations), 0)
        self.assertEqual(len(self.store.state.workspaces), 0)
        self.assertEqual(len(self.store.state.organization_members), 0)
        self.assertEqual(len(self.store.state.assignments), 0)

    def test_list_filters_before_count_and_lifecycle_authority_is_current(self):
        org, ws = self.create()
        scopes = Scope("organization", org.organization_id)
        values, count = self.service.discover(self.admin_session, Scope("platform"), Page())
        self.assertEqual(count, 1)
        self.assertEqual(values[0].organization_id, org.organization_id)
        self.assertEqual(
            self.service.discover(self.creator_session, Scope("platform"), Page())[1], 0,
        )
        suspended = self.service.lifecycle(self.admin_session, scopes, org.version, "suspend")
        restored = self.service.lifecycle(
            self.admin_session, scopes, suspended.version, "reactivate",
        )
        renamed = self.service.rename(
            self.admin_session, scopes, restored.version, ResourceName("Renamed"),
        )
        self.assertEqual(renamed.name.value, "Renamed")
        self.identity.logout(self.admin_session)
        with self.assertRaises(AuthorizationDenied):
            self.service.read(self.admin_session, scopes)

    def test_fresh_composition_does_not_restore_memory_organizations(self):
        self.create()
        fresh = MemoryManagementStore(
            self.identity, ReferenceEvaluator(), OpaqueTokens(), self.clock,
            self.identity.audit, lambda tx: tx.initial_platform_assignment(),
        )
        self.assertEqual(len(fresh.state.organizations), 0)

    def test_capacity_boundary_rejects_batch_without_audit_or_business_prefix(self):
        # Authorized synthetic in-process environment, not a retained SQL target.
        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        audit = self.identity_store.audit
        before = audit.committed_count()
        from eaag_domain.audit import ActorResolution, AuditEvent, EventType, Outcome

        # Fill the actual accepted 4096 bound, without changing its configuration.
        for index in range(4096 - before - 2):
            audit.append_intent(AuditEvent(
                f"synthetic-capacity-{index}", EventType.AUTHENTICATION, self.clock.now(),
                Scope("platform"), "identity.read-self", Outcome.SUCCEEDED,
                "controlled-identity", "synthetic-request", "synthetic-request", "internal",
                ActorResolution.AUTHENTICATED, principal=self.creator,
            ))
        self.assertEqual(audit.committed_count(), 4094)
        with self.assertRaises(DependencyUnavailable):
            self.service.create_organization(self.creator_session, self.command)
        self.assertEqual(audit.committed_count(), 4094)
        self.assertEqual(len(self.store.state.organizations), 0)
        self.assertEqual(len(self.store.state.workspaces), 0)
        self.assertEqual(len(self.store.state.assignments), 0)

    def test_workspace_create_does_not_inherit_grant_and_foreign_owner_denies(self):
        org, default = self.create()
        scope = Scope("organization", org.organization_id)
        created = self.service.create_workspace(
            self.admin_session, scope, ResourceName("Independent Workspace"),
        )
        with self.assertRaises(AuthorizationDenied):
            self.service.read(self.admin_session, Scope(
                "workspace", org.organization_id, created.workspace_id,
            ))
        self.assertEqual(self.service.discover(self.admin_session, scope, Page())[1], 1)
        self.assertEqual(default.organization_id, created.organization_id)

    def test_workspace_revision_lifecycle_and_parent_suspension_are_independent(self):
        org, ws = self.create()
        scope = Scope("workspace", org.organization_id, ws.workspace_id)
        renamed = self.service.rename(
            self.admin_session, scope, ws.version, ResourceName("Renamed Workspace"),
        )
        self.assertEqual(renamed.organization_id, org.organization_id)
        with self.assertRaises(ConcurrencyConflict):
            self.service.rename(self.admin_session, scope, ws.version, ResourceName("Stale"))
        suspended = self.service.lifecycle(
            self.admin_session, scope, renamed.version, "suspend",
        )
        self.assertNotIn(scope, self.service.contexts(self.admin_session))
        org_scope = Scope("organization", org.organization_id)
        parent = self.service.lifecycle(self.admin_session, org_scope, org.version, "suspend")
        self.assertNotIn(org_scope, self.service.contexts(self.admin_session))
        with self.assertRaises(AuthorizationDenied):
            self.service.rename(
                self.admin_session, scope, suspended.version, ResourceName("Forbidden"),
            )
        self.service.lifecycle(self.admin_session, org_scope, parent.version, "reactivate")
        self.assertNotIn(scope, self.service.contexts(self.admin_session))
        restored = self.service.lifecycle(
            self.admin_session, scope, suspended.version, "reactivate",
        )
        self.assertIn(scope, self.service.contexts(self.admin_session))
        self.assertEqual(restored.workspace_id, ws.workspace_id)

    def test_concurrent_same_revision_has_one_winner_and_one_canonical_mutation(self):
        from concurrent.futures import ThreadPoolExecutor

        org, _ = self.create()
        scope = Scope("organization", org.organization_id)

        def rename(name):
            try:
                self.service.rename(self.admin_session, scope, org.version, ResourceName(name))
                return "success"
            except ConcurrencyConflict:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(rename, ("First", "Second")))
        self.assertEqual(sorted(results), ["conflict", "success"])
        events = [entry.record.event for entry in self.identity_store.audit.pending(100)]
        self.assertEqual(sum(event.action == "organization.update" for event in events), 1)

    def test_security_denial_is_canonical_platform_event_not_a_dummy_organization(self):
        org, _ = self.create()
        with self.assertRaises(AuthorizationDenied):
            self.service.read(self.creator_session, Scope("organization", org.organization_id))
        events = [entry.record.event for entry in self.identity_store.audit.pending(100)]
        denied = [event for event in events if event.event_type.value == "authorization-denied"]
        self.assertEqual(len(denied), 1)
        self.assertEqual(denied[0].scope, Scope("platform"))
        self.assertEqual(denied[0].outcome.value, "denied")

    def test_expired_session_never_reads_or_mutates_existing_organization(self):
        from datetime import timedelta

        org, _ = self.create()
        self.clock.value += timedelta(hours=2)
        with self.assertRaises(AuthorizationDenied):
            self.service.read(self.admin_session, Scope("organization", org.organization_id))
        with self.assertRaises(AuthorizationDenied):
            self.service.lifecycle(
                self.admin_session, Scope("organization", org.organization_id),
                org.version, "suspend",
            )

    def test_sec01_participant_failures_rollback_all_business_and_success_audit(self):
        from unittest.mock import patch

        from eaag_persistence.memory_management import MemoryManagementTransaction

        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        before = self.identity_store.audit.committed_count()
        for stage in (
            "require_active_principal", "stage_initial_administration",
            "require_initial_policy", "stage_initial_audit",
        ):
            with self.subTest(stage=stage):
                with patch.object(
                    MemoryManagementTransaction, stage, side_effect=DependencyUnavailable(),
                ):
                    with self.assertRaises(DependencyUnavailable):
                        self.service.create_organization(self.creator_session, self.command)
                self.assertEqual(len(self.store.state.organizations), 0)
                self.assertEqual(len(self.store.state.workspaces), 0)
                self.assertEqual(len(self.store.state.organization_members), 0)
                self.assertEqual(len(self.store.state.workspace_members), 0)
                self.assertEqual(len(self.store.state.roles), 0)
                self.assertEqual(self.identity_store.audit.committed_count(), before)

    def test_organization_and_workspace_settings_revision_policy_and_audit(self):
        from eaag_domain.organizations import WorkspaceSettings
        from eaag_domain.values import ResourceReference

        org, ws = self.create()
        org_scope = Scope("organization", org.organization_id)
        settings = OrganizationSettings(
            BusinessTimezone("Asia/Tehran"), "fa", "retention-policy-1", None,
        )
        updated = self.service.update_settings(
            self.admin_session, org_scope, org.version, settings,
        )
        self.assertEqual(updated.settings, settings)
        self.assertEqual(updated.owner, org.owner)
        with self.assertRaises(ConcurrencyConflict):
            self.service.update_settings(
                self.admin_session, org_scope, org.version, org.settings,
            )
        ws_scope = Scope("workspace", org.organization_id, ws.workspace_id)
        ws_settings = WorkspaceSettings(
            (ResourceReference("resource-1", "rev-1"),), BusinessTimezone("UTC"),
        )
        changed = self.service.update_settings(
            self.admin_session, ws_scope, ws.version, ws_settings,
        )
        self.assertEqual(changed.settings, ws_settings)
        self.assertEqual(changed.organization_id, ws.organization_id)
        events = [entry.record.event.action for entry in self.identity_store.audit.pending(100)]
        self.assertIn("organization.settings.update", events)
        self.assertIn("workspace.settings.update", events)

    def test_settings_update_requires_update_permission_and_active_context(self):
        from eaag_domain.organizations import WorkspaceSettings

        org, default = self.create()
        scope = Scope("organization", org.organization_id)
        settings = OrganizationSettings(BusinessTimezone("UTC"), "fa")
        with self.assertRaises(AuthorizationDenied):
            self.service.update_settings(
                self.creator_session, scope, org.version, settings,
            )
        suspended = self.service.lifecycle(
            self.admin_session, scope, org.version, "suspend",
        )
        with self.assertRaises(AuthorizationDenied):
            self.service.update_settings(
                self.admin_session, scope, suspended.version, settings,
            )
        with self.assertRaises(AuthorizationDenied):
            self.service.update_settings(
                self.admin_session,
                Scope("workspace", org.organization_id, default.workspace_id),
                default.version, WorkspaceSettings(),
            )

    def test_actual_staged_role_inconsistency_is_denied_by_existing_candidate_assembly(self):
        from unittest.mock import patch

        from eaag_persistence.memory_management import MemoryManagementTransaction

        original = MemoryManagementTransaction.stage_initial_administration

        def broken_grants(tx, actor, administration):
            original(tx, actor, administration)
            tx.state.roles.clear()

        with operator_channel():
            self.store.approve_initial_administrator(self.admin)
        with patch.object(
            MemoryManagementTransaction, "stage_initial_administration", broken_grants,
        ):
            with self.assertRaises(AuthorizationDenied):
                self.service.create_organization(self.creator_session, self.command)
        self.assertEqual(len(self.store.state.organizations), 0)
        self.assertEqual(len(self.store.state.assignments), 0)
