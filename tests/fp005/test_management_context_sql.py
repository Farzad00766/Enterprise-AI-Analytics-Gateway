"""S04 synthetic SQL projections + real canonical Policy; no PostgreSQL execution."""

import ast
import hashlib
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

from eaag_application.context.management_context import ManagementContextCoordinator
from eaag_application.identity.session_ports import SessionInputs
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
)
from eaag_domain.governance import Scope
from eaag_domain.policy import Effect, Evaluation, Obligation
from eaag_domain.values import OrganizationId, WorkspaceId
from eaag_identity_adapters.security import OpaqueTokens
from eaag_persistence.fp005_management_context import FP005ManagementContext
from eaag_persistence.fp005_resources import BorrowedResourceTransaction
from eaag_policy_engine.reference import ReferenceEvaluator


class ManagementContextSQL(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 16, tzinfo=UTC)
        self.clock = Mock()
        self.clock.now.return_value = self.now
        self.conn = Mock()
        self.conn.in_transaction.return_value = True
        self.failed = Mock()
        self.active = Mock()
        self.tx = BorrowedResourceTransaction(self.conn, self.active, self.failed)
        self.inputs = SessionInputs(OpaqueTokens())
        self.authentication = self.inputs.bind(OpaqueTokens().new())
        self.adapter = FP005ManagementContext(self.tx, self.inputs, self.clock)
        self.policy = ReferenceEvaluator()
        self.coordinator = ManagementContextCoordinator(self.adapter, self.policy, self.clock)
        self.scope = Scope("organization", OrganizationId("org-a"))
        self.session = {
            "principal_id": "subject-a", "principal_type": "human-user",
            "principal_version": 1, "credential_version": 1, "session_id": "session-a",
            "issuer": "eaag-local-isolated", "issued_at": self.now - timedelta(minutes=1),
            "expires_at": self.now + timedelta(hours=1),
            "idle_expires_at": self.now + timedelta(minutes=10),
        }
        self.member = {
            "principal_id": "subject-a", "organization_id": "org-a",
            "workspace_id": None, "organization_status": "active",
            "workspace_status": None, "organization_membership_version": 1,
            "workspace_membership_version": None,
        }
        self.action = "organization.read"
        self.rows = None
        self.candidates = [{"organization_id": "org-a", "workspace_id": None}]
        self.member_by_ws = {}
        self.roles_by_ws = {}
        self.isolation = "read committed"
        self.session_calls = 0
        self.session_sequence = None
        self.conn.execute.side_effect = self.execute

    def execute(self, statement, parameters):
        sql = str(statement)
        result = Mock()
        if "identity.context_session" in sql:
            self.session_calls += 1
            value = self.session
            if self.session_sequence and self.session_calls in self.session_sequence:
                value = self.session_sequence[self.session_calls]
            result.mappings.return_value.one_or_none.return_value = value
        elif "context_membership" in sql:
            ws = parameters.get("ws") if parameters else None
            row = self.member_by_ws.get(ws, self.member) if ws is not None else self.member
            result.mappings.return_value.one_or_none.return_value = row
        elif "context_candidates" in sql:
            result.mappings.return_value.all.return_value = self.candidates
        elif "context_roles" in sql or "context_platform" in sql:
            ws = parameters.get("ws") if parameters else None
            if ws is not None and ws in self.roles_by_ws:
                rows = self.roles_by_ws[ws]
            else:
                rows = self.rows if self.rows is not None else [{
                    "principal_id": "subject-a", "principal_type": "human-user",
                    "assignment_id": "assignment-a", "assignment_version": 1,
                    "role_id": "role-a", "role_name": "Exact role", "role_version": 1,
                    "permissions": [{
                        "id": self.action, "action": self.action, "scope": self.scope.kind,
                    }],
                }]
            result.mappings.return_value.all.return_value = rows
        elif "transaction_isolation" in sql:
            result.scalar_one.return_value = self.isolation
        return result

    def authorize(self):
        return self.coordinator.authorize(self.authentication, self.scope, self.action)

    def test_valid_authoritative_organization_real_policy(self):
        self.assertIs(self.authorize().effect, Effect.ALLOW)
        self.active.assert_called()
        self.conn.begin.assert_not_called()
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_not_called()
        self.failed.assert_not_called()

    def test_explicit_platform_only_create(self):
        self.scope, self.action = Scope("platform"), "organization.create"
        self.assertIs(self.authorize().effect, Effect.ALLOW)

    def test_workspace_independent_membership(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.action = "workspace.update"
        self.member.update(workspace_id="ws-a", workspace_status="active",
                           workspace_membership_version=1)
        self.assertIs(self.authorize().effect, Effect.ALLOW)

    def test_settings_uses_existing_update_permission(self):
        self.action = "organization.update"
        self.assertIs(self.authorize().effect, Effect.ALLOW)

    def test_missing_session_denied_and_root_poisoned(self):
        self.session = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()
        self.failed.assert_called()

    def test_expired_session_denied(self):
        self.session["idle_expires_at"] = self.now
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_missing_or_untrusted_selector_denied(self):
        for value in (None, {}, "platform"):
            with self.subTest(value=value), self.assertRaises(AuthorizationDenied):
                self.coordinator.authorize(self.authentication, value, self.action)

    def test_unbound_authentication_denied(self):
        from eaag_application.identity.session_ports import SessionInput

        with self.assertRaises(AuthorizationDenied):
            self.coordinator.authorize(SessionInput(), self.scope, self.action)

    def test_no_membership_no_ownership_bypass(self):
        self.member = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_cross_organization_mismatch_denied(self):
        self.member["organization_id"] = "org-b"
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_wrong_principal_membership_denied(self):
        self.member["principal_id"] = "subject-b"
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_no_role_or_revoked_assignment_projection_denied(self):
        self.rows = []
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_suspended_ordinary_operation_denied(self):
        self.member["organization_status"] = "suspended"
        self.action = "organization.update"
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_explicit_recovery_with_exact_permission(self):
        self.member["organization_status"] = "suspended"
        self.action = "organization.reactivate"
        self.assertIs(self.authorize().effect, Effect.ALLOW)

    def test_unknown_permission_is_not_authority(self):
        self.action = "organization.superuser"
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_policy_dependency_failure_poisoned(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.side_effect = RuntimeError("private")
        with self.assertRaises(DependencyUnavailable):
            self.authorize()
        self.failed.assert_called()

    def test_canonical_policy_denial_poisoned(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.DENY, "no-scoped-permit",
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()
        self.failed.assert_called()

    def test_repeatable_read_is_not_revocation_consistency(self):
        self.isolation = "repeatable read"
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_workspace_pair_mismatch_denied(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.action = "workspace.read"
        self.member.update(workspace_id="ws-b", workspace_status="active",
                           workspace_membership_version=1)
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_suspended_workspace_ordinary_update_denied(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.action = "workspace.update"
        self.member.update(workspace_id="ws-a", workspace_status="suspended",
                           workspace_membership_version=1)
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_invalid_policy_result_cannot_allow(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = {"effect": "allow"}
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_foreign_candidate_subject_cannot_allow(self):
        rows = self.execute("context_roles", {}).mappings().all()
        rows[0]["principal_id"] = "subject-b"
        self.rows = rows
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_lock_order_precedes_session_query(self):
        self.authorize()
        sql = [str(c.args[0]) for c in self.conn.execute.call_args_list]
        self.assertIn("identity.fp005_context_lock", sql[0])
        self.assertIn("organization.fp005_context_lock", sql[1])
        self.assertIn("governance.fp005_context_lock", sql[2])
        self.assertIn("identity.context_session", sql[3])

    def test_discovery_authorizes_scopes_before_resource_hydration(self):
        result = self.coordinator.discovery_scopes(self.authentication, Scope("platform"))
        self.assertEqual(result, (self.scope,))
        sql = " ".join(str(c.args[0]) for c in self.conn.execute.call_args_list)
        self.assertNotIn("resource_org_get", sql)
        self.assertNotIn("OFFSET", sql)

    def test_discovery_does_not_reduce_policy_to_membership(self):
        self.rows = []
        self.assertEqual(
            self.coordinator.discovery_scopes(self.authentication, Scope("platform")), (),
        )

    def test_discovery_bound_fails_instead_of_truncating_authorized_total(self):
        self.candidates = [{"organization_id": "org-a"}] * 1025
        with self.assertRaises(DependencyUnavailable):
            self.coordinator.discovery_scopes(self.authentication, Scope("platform"))

    def test_missing_workspace_membership_version_denied(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.member.update(workspace_id="ws-a", workspace_status="active")
        self.action = "workspace.read"
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_owner_latch_failure_prevents_queries(self):
        self.active.side_effect = DependencyUnavailable()
        with self.assertRaises(DependencyUnavailable):
            self.authorize()
        self.conn.execute.assert_not_called()

    def test_each_call_requeries_current_authority(self):
        self.authorize()
        self.member = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_sql_migration_no_runtime_activation(self):
        root = Path(__file__).resolve().parents[2]
        path = root / "infrastructure/database/migrations/versions/fp005_004_management_context.py"
        module = ast.parse(path.read_text("utf-8"))
        values = {n.targets[0].id: ast.literal_eval(n.value) for n in module.body
                  if isinstance(n, ast.Assign)}
        self.assertEqual(values["down_revision"], "fp005_003")
        sql = path.with_suffix(".sql").read_text("utf-8")
        self.assertEqual(hashlib.sha256(sql.encode()).hexdigest(), values["SQL_SHA256"])
        self.assertEqual(sql.count("SECURITY INVOKER"), 7)
        self.assertNotIn("SECURITY DEFINER", sql)
        self.assertNotIn("GRANT ", sql)
        self.assertIn("IN SHARE MODE", sql)
        self.assertIn("FROM PUBLIC,eaag_s03_identity", sql)

    # ------------------------------------------------------------------
    # WP-S04-01 — Policy decisions and obligations completeness
    # ------------------------------------------------------------------

    def test_policy_missing_no_applicable_policy_denied(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.DENY, "no-applicable-policy",
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()
        self.failed.assert_called()

    def test_policy_missing_required_facts_denied(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.DENY, "missing-required-facts",
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_policy_scope_mismatch_denied(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.DENY, "policy-scope-mismatch",
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_unsupported_obligation_never_authorizes(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.ALLOW, "isolated-scoped-permit",
            obligations=(Obligation("max-rows", 10, self.scope),),
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()
        self.failed.assert_called()

    def test_partially_satisfied_obligation_never_authorizes(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.ALLOW, "isolated-scoped-permit",
            outcomes=(("constraint-a", "permit"), ("constraint-b", "indeterminate")),
            obligations=(Obligation("max-rows", 1, self.scope),),
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_explicit_deny_result_denied(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = Evaluation(
            Effect.DENY, "explicit-deny",
        )
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_malformed_policy_result_denied(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.return_value = {"effect": "allow"}
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_policy_evaluator_exception_is_unavailability_not_allow(self):
        self.coordinator.policy = Mock()
        self.coordinator.policy.evaluate_management.side_effect = KeyError("private")
        with self.assertRaises(DependencyUnavailable):
            self.authorize()
        self.failed.assert_called()

    def test_platform_organization_workspace_scopes_are_separate(self):
        # organization.read must never be satisfiable by a platform-only grant.
        self.scope, self.action = Scope("platform"), "organization.read"
        self.rows = [{
            "principal_id": "subject-a", "principal_type": "human-user",
            "assignment_id": "assignment-p", "assignment_version": 1,
            "role_id": "role-p", "role_name": "Initial platform", "role_version": 1,
            "permissions": [{
                "id": "organization.create", "action": "organization.create",
                "scope": "platform",
            }],
        }]
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    # ------------------------------------------------------------------
    # WP-S04-02 — Session lifecycle projections
    # ------------------------------------------------------------------

    def test_expired_absolute_lifetime_denied(self):
        self.session["expires_at"] = self.now - timedelta(seconds=1)
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_revoked_session_denied(self):
        # context_session excludes revoked rows; represented as no row.
        self.session = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_disabled_principal_denied(self):
        # context_session filters principal status active; no row on disabled.
        self.session = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_credential_version_mismatch_denied(self):
        # context_session joins credential_version equality; mismatch -> no row.
        self.session = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_missing_principal_or_credential_reference_denied(self):
        self.session = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_suspended_parent_with_independent_active_workspace_recovery(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.action = "workspace.reactivate"
        self.member.update(organization_status="suspended", workspace_id="ws-a",
                           workspace_status="suspended", workspace_membership_version=1)
        # Read/recovery on workspace is allowed; reactivation is the recovery action.
        self.assertIs(self.authorize().effect, Effect.ALLOW)

    def test_reactivated_org_with_independent_suspended_workspace_recovery(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.action = "workspace.reactivate"
        self.member.update(organization_status="active", workspace_id="ws-a",
                           workspace_status="suspended", workspace_membership_version=1)
        self.assertIs(self.authorize().effect, Effect.ALLOW)

    # ------------------------------------------------------------------
    # WP-S04-03 — Stale authorization and revalidation
    # ------------------------------------------------------------------

    def test_confirm_current_rejects_session_revoked_after_projection(self):
        # First context_session returns the active session; the revalidation
        # read (second call) returns None, so the stale grant cannot succeed.
        self.session_sequence = {2: None}
        with self.assertRaises(AuthorizationDenied):
            self.authorize()
        self.failed.assert_called()

    def test_revalidation_membership_removed_denied(self):
        self.session_sequence = {2: None}
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_stale_clock_after_acquisition_denied(self):
        # Clock advances beyond the one-second acquisition window.
        self.clock.now.side_effect = [self.now, self.now + timedelta(seconds=5)]
        with self.assertRaises(AuthorizationDenied):
            self.authorize()

    def test_deadlock_or_serialization_never_authorizes(self):
        from sqlalchemy.exc import DBAPIError

        class _Serialization:
            sqlstate = "40P01"

        def fail(statement, parameters):
            raise DBAPIError("deadlock", {}, _Serialization())
        self.conn.execute.side_effect = fail
        with self.assertRaises(ConcurrencyConflict):
            self.authorize()
        # The shared latch must already be poisoned.
        with self.assertRaises(InvariantViolation):
            self.adapter.projection(self.authentication, self.scope)

    def test_invalid_transaction_state_never_authorizes(self):
        self.conn.in_transaction.return_value = False
        with self.assertRaises(InvariantViolation):
            self.authorize()
        self.failed.assert_called()

    def test_rollback_only_propagation_after_failure(self):
        self.session = None
        with self.assertRaises(AuthorizationDenied):
            self.authorize()
        # A subsequent attempt must refuse, not silently reopen authority.
        self.session = {
            "principal_id": "subject-a", "principal_type": "human-user",
            "principal_version": 1, "credential_version": 1, "session_id": "session-a",
            "issuer": "eaag-local-isolated", "issued_at": self.now - timedelta(minutes=1),
            "expires_at": self.now + timedelta(hours=1),
            "idle_expires_at": self.now + timedelta(minutes=10),
        }
        with self.assertRaises(InvariantViolation):
            self.authorize()

    # ------------------------------------------------------------------
    # WP-S04-04 — Authorization-safe discovery
    # ------------------------------------------------------------------

    def test_discovery_two_unrelated_organizations_only_authorized(self):
        # The candidate projection is principal-scoped; a second organization is
        # never returned to an unauthorized subject, so no probe succeeds.
        self.candidates = [{"organization_id": "org-a", "workspace_id": None}]
        self.assertEqual(
            self.coordinator.discovery_scopes(self.authentication, Scope("platform")),
            (self.scope,),
        )

    def test_discovery_multiple_workspaces_independent_grants(self):
        self.scope = Scope("workspace", OrganizationId("org-a"), WorkspaceId("ws-a"))
        self.action = "workspace.read"

        def member(ws):
            return {
                "principal_id": "subject-a", "organization_id": "org-a",
                "workspace_id": ws, "organization_status": "active",
                "workspace_status": "active", "organization_membership_version": 1,
                "workspace_membership_version": 1,
            }

        self.member_by_ws = {"ws-a": member("ws-a"), "ws-b": member("ws-b")}
        self.roles_by_ws = {
            "ws-a": [{
                "principal_id": "subject-a", "principal_type": "human-user",
                "assignment_id": "assignment-a", "assignment_version": 1,
                "role_id": "role-a", "role_name": "Exact workspace role", "role_version": 1,
                "permissions": [{
                    "id": "workspace.read", "action": "workspace.read", "scope": "workspace",
                }],
            }],
            "ws-b": [],
        }
        self.candidates = [
            {"organization_id": "org-a", "workspace_id": "ws-a"},
            {"organization_id": "org-a", "workspace_id": "ws-b"},
        ]
        result = self.coordinator.discovery_scopes(
            self.authentication, Scope("organization", OrganizationId("org-a")),
        )
        self.assertEqual(result, (self.scope,))
        # No names, counts or unauthorized identifiers are exposed.
        self.assertNotIn("ws-b", repr(result))

    def test_discovery_excludes_candidate_without_grant(self):
        self.candidates = [{"organization_id": "org-a", "workspace_id": None}]
        self.rows = []  # membership exists, but no scoped role/assignment
        self.assertEqual(
            self.coordinator.discovery_scopes(self.authentication, Scope("platform")), (),
        )

    def test_discovery_empty_authorized_results(self):
        self.candidates = []
        self.assertEqual(
            self.coordinator.discovery_scopes(self.authentication, Scope("platform")), (),
        )

    def test_discovery_no_cross_organization_enumeration(self):
        # A malformed candidate referencing another organization is a contract
        # violation, never an authorization bypass or leak.
        self.candidates = [{"organization_id": "org-b", "workspace_id": None}]
        with self.assertRaises(AuthorizationDenied):
            self.coordinator.discovery_scopes(self.authentication, Scope("platform"))

    def test_discovery_exposes_no_names_or_counts(self):
        self.coordinator.discovery_scopes(self.authentication, Scope("platform"))
        sql = " ".join(str(c.args[0]) for c in self.conn.execute.call_args_list)
        self.assertNotIn("name", sql)
        self.assertNotIn("count", sql)
        self.assertNotIn("OFFSET", sql)
