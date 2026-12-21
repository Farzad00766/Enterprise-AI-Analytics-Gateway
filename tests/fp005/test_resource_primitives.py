"""S01 private adapter and migration source contracts, not SQL execution evidence."""

import ast
import hashlib
import re
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from eaag_application.organizations.ports import OrganizationScope
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    Organization,
    OrganizationSettings,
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
    ResourceReference,
    WorkspaceId,
)
from eaag_persistence.fp005_resources import (
    BorrowedResourceTransaction,
    FP005OrganizationRepository,
    FP005WorkspaceRepository,
)
from eaag_persistence.mapping import organization_record, workspace_record
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError, IntegrityError, MultipleResultsFound

ROOT = Path(__file__).resolve().parents[2]
SQL = ROOT / "infrastructure/database/migrations/versions/fp005_002_resource_primitives.sql"


class ResourceAdapters(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, tzinfo=UTC)
        self.later = self.now + timedelta(seconds=1)
        self.actor = PrincipalReference("synthetic-owner", PrincipalType.HUMAN_USER)
        self.org = Organization.create(
            OrganizationId("org-a"), ResourceName("Organization A"), self.actor,
            OrganizationSettings(BusinessTimezone("UTC"), "en", "retention-a", "locality-a"),
            self.now,
        )
        self.ws_id = WorkspaceId("ws-a")
        self.settings = WorkspaceSettings(
            (ResourceReference("policy-a", "revision-a"),), BusinessTimezone("UTC"),
        )
        self.ws = Workspace.create(
            self.ws_id, self.org, ResourceName("Workspace A"), self.actor,
            self.settings, self.now, WorkspacePolicyCompatibility(
                self.org.organization_id, self.ws_id, self.org.version, self.settings, True,
            ),
        )
        self.connection = Mock()
        self.connection.in_transaction.return_value = True
        self.active, self.failed = Mock(), Mock()
        self.borrowed = BorrowedResourceTransaction(self.connection, self.active, self.failed)
        self.scope = OrganizationScope(self.org.organization_id)
        self.organizations = FP005OrganizationRepository(self.borrowed, self.scope)
        self.workspaces = FP005WorkspaceRepository(self.borrowed, self.scope)
        self.result = self.connection.execute.return_value
        self.result.scalar_one.return_value = True

    def last_call(self, function):
        statement, parameters = self.connection.execute.call_args.args
        self.assertIn("organization." + function + "(", str(statement))
        compiled = statement.compile(dialect=postgresql.dialect())
        self.assertEqual(set(compiled.params), set(parameters))
        return parameters

    def assert_owner_controls_transaction(self):
        for name in ("begin", "commit", "rollback", "close"):
            getattr(self.connection, name).assert_not_called()

    def test_organization_roundtrip_preserves_settings_and_identity(self):
        self.result.mappings.return_value.one_or_none.return_value = organization_record(self.org)
        result = self.organizations.get()
        self.assertEqual(organization_record(result), organization_record(self.org))
        self.assertEqual(result.pending_events, ())
        self.assertEqual(self.last_call("fp005_resource_org_get"), {"organization_id": "org-a"})
        self.assert_owner_controls_transaction()

    def test_workspace_roundtrip_preserves_settings_and_scope(self):
        self.result.mappings.return_value.one_or_none.return_value = workspace_record(self.ws)
        result = self.workspaces.get(self.ws_id)
        self.assertEqual(workspace_record(result), workspace_record(self.ws))
        self.assertEqual(self.last_call("fp005_resource_ws_get"), {
            "organization_id": "org-a", "workspace_id": "ws-a",
        })

    def test_add_both_aggregates_uses_same_borrowed_connection(self):
        self.organizations.add(self.org)
        self.assertEqual(self.last_call("fp005_resource_org_add"), organization_record(self.org))
        self.workspaces.add(self.ws)
        self.assertEqual(
            self.last_call("fp005_resource_ws_add"),
            {key: value for key, value in workspace_record(self.ws).items()
             if key != "parent_workspace_id"},
        )
        self.assertEqual(self.connection.execute.call_count, 2)
        self.assertEqual(self.active.call_count, 2)
        self.failed.assert_not_called()
        self.assert_owner_controls_transaction()

    def test_organization_settings_and_cas_parameters(self):
        updated = self.org.change_settings(
            OrganizationSettings(BusinessTimezone("UTC"), "fa", None, "locality-b"),
            self.org.version, self.later,
        )
        self.organizations.save(updated, self.org.version)
        params = self.last_call("fp005_resource_org_save")
        self.assertEqual(params, organization_record(updated) | {"expected": 1})
        self.assertIsNone(params["retention_policy_ref"])
        self.assertEqual(params["version"], 2)
        self.assertEqual(params["owner_id"], self.actor.principal_id)

    def test_workspace_settings_and_cas_parameters(self):
        settings = WorkspaceSettings((ResourceReference("policy-b", "revision-b"),))
        updated = self.ws.change_settings(
            self.org, settings, self.ws.version, self.later,
            WorkspacePolicyCompatibility(
                self.org.organization_id, self.ws_id, self.org.version, settings, True,
            ),
        )
        self.workspaces.save(updated, self.ws.version)
        params = self.last_call("fp005_resource_ws_save")
        self.assertEqual(
            params,
            {key: value for key, value in workspace_record(updated).items()
             if key != "parent_workspace_id"} | {"expected": 1},
        )
        self.assertIsNone(params["business_timezone"])
        self.assertEqual(
            params["policy_refs"], [{"resourceId": "policy-b", "revision": "revision-b"}],
        )

    def test_lifecycle_save_roundtrip_for_both_aggregates(self):
        suspended_ws = self.ws.suspend(self.org, self.ws.version, self.later)
        self.workspaces.save(suspended_ws, self.ws.version)
        self.assertEqual(self.last_call("fp005_resource_ws_save")["status"], "suspended")
        active_ws = suspended_ws.reactivate(self.org, suspended_ws.version, self.later)
        self.workspaces.save(active_ws, suspended_ws.version)
        self.assertEqual(self.last_call("fp005_resource_ws_save")["status"], "active")
        suspended_org = self.org.suspend(self.org.version, self.later)
        self.organizations.save(suspended_org, self.org.version)
        self.assertEqual(self.last_call("fp005_resource_org_save")["status"], "suspended")
        self.organizations.save(
            suspended_org.reactivate(suspended_org.version, self.later), suspended_org.version,
        )
        self.assertEqual(self.last_call("fp005_resource_org_save")["status"], "active")

    def test_foreign_scope_rejected_before_sql_and_latches_shared_transaction(self):
        foreign = replace(self.ws, organization_id=OrganizationId("org-b"), pending_events=())
        with self.assertRaises(ScopeMismatch):
            self.workspaces.add(foreign)
        self.connection.execute.assert_not_called()
        self.failed.assert_called_once_with()
        with self.assertRaises(InvariantViolation):
            self.organizations.get()
        self.connection.execute.assert_not_called()
        self.assert_owner_controls_transaction()

    def test_wrong_workspace_projection_fails_closed(self):
        self.result.mappings.return_value.one_or_none.return_value = workspace_record(self.ws)
        with self.assertRaises(ScopeMismatch):
            self.workspaces.get(WorkspaceId("ws-b"))
        self.failed.assert_called_once_with()

    def test_missing_or_concealed_resource_returns_none(self):
        self.result.mappings.return_value.one_or_none.return_value = None
        self.assertIsNone(self.workspaces.get(self.ws_id))
        self.assertIsNone(self.organizations.get())
        self.failed.assert_not_called()

    def test_selected_workspace_hydration_binds_only_requested_ids_and_org(self):
        self.result.mappings.return_value.all.return_value = [workspace_record(self.ws)]
        result = self.workspaces.get_selected((self.ws_id, WorkspaceId("ws-b")))
        self.assertEqual(tuple(item.workspace_id for item in result), (self.ws_id,))
        self.assertEqual(self.last_call("fp005_resource_ws_selected"), {
            "organization_id": "org-a", "workspace_ids": ["ws-a", "ws-b"],
        })

    def test_selected_workspace_hydration_rejects_extra_unrequested_rows(self):
        self.result.mappings.return_value.all.return_value = [workspace_record(self.ws)]
        with self.assertRaises(DependencyUnavailable):
            self.workspaces.get_selected((WorkspaceId("ws-b"),))
        self.failed.assert_called_once_with()

    def test_empty_selection_does_not_issue_query(self):
        self.assertEqual(self.workspaces.get_selected(()), ())
        self.connection.execute.assert_not_called()

    def test_duplicate_selection_is_rejected(self):
        with self.assertRaises(InvalidValue):
            self.workspaces.get_selected((self.ws_id, self.ws_id))
        self.connection.execute.assert_not_called()

    def test_stale_revision_is_rejected_before_sql(self):
        with self.assertRaises(ConcurrencyConflict):
            self.organizations.save(self.org, self.org.version)
        self.connection.execute.assert_not_called()
        self.failed.assert_called_once_with()

    def test_zero_row_compare_and_swap_poisoned(self):
        self.result.scalar_one.return_value = False
        with self.assertRaises(ConcurrencyConflict):
            self.workspaces.save(
                self.ws.suspend(self.org, self.ws.version, self.later), self.ws.version,
            )
        self.failed.assert_called_once_with()
        with self.assertRaises(InvariantViolation):
            self.organizations.add(self.org)
        self.assertEqual(self.connection.execute.call_count, 1)
        self.assert_owner_controls_transaction()

    def test_invalid_insert_state_rejected_before_sql(self):
        with self.assertRaises(InvariantViolation):
            self.organizations.add(self.org.suspend(self.org.version, self.later))
        self.connection.execute.assert_not_called()

    def test_archived_workspace_is_not_a_writable_lifecycle_state(self):
        archived = replace(self.ws, status=WorkspaceStatus.ARCHIVED, version=ConcurrencyVersion(2))
        with self.assertRaises(InvariantViolation):
            self.workspaces.save(archived, self.ws.version)
        self.connection.execute.assert_not_called()

    def test_inactive_outer_transaction_rejected_without_implicit_begin(self):
        self.connection.in_transaction.return_value = False
        with self.assertRaises(InvariantViolation):
            self.organizations.get()
        self.failed.assert_called_once_with()
        self.connection.execute.assert_not_called()
        self.assert_owner_controls_transaction()

    def test_fetch_failure_is_sanitized_and_marks_transaction_failed(self):
        self.result.mappings.return_value.one_or_none.side_effect = MultipleResultsFound("private")
        with self.assertRaisesRegex(
            DependencyUnavailable, "Persistence operation failed",
        ) as raised:
            self.organizations.get()
        self.assertNotIn("private", str(raised.exception))
        self.failed.assert_called_once_with()

    def test_duplicate_key_is_mapped_without_disclosing_driver_data(self):
        self.connection.execute.side_effect = IntegrityError(
            "private statement", {"private": "secret"}, SimpleNamespace(sqlstate="23505"),
        )
        with self.assertRaisesRegex(ConcurrencyConflict, "Resource conflict") as raised:
            self.organizations.add(self.org)
        self.assertNotIn("private", str(raised.exception))
        self.failed.assert_called_once_with()

    def test_missing_foreign_key_is_mapped(self):
        self.connection.execute.side_effect = IntegrityError(
            "private", {}, SimpleNamespace(sqlstate="23503"),
        )
        with self.assertRaises(MissingReference):
            self.workspaces.add(self.ws)
        self.failed.assert_called_once_with()

    def test_sql_permission_failure_is_sanitized(self):
        self.connection.execute.side_effect = DBAPIError(
            "private", {}, SimpleNamespace(sqlstate="42501"),
        )
        with self.assertRaisesRegex(AuthorizationDenied, "Database operation denied"):
            self.organizations.get()
        self.failed.assert_called_once_with()


class ResourceMigrationSource(unittest.TestCase):
    def test_new_revision_is_forward_only_guarded_and_hash_bound(self):
        wrapper = SQL.with_suffix(".py").read_text("utf-8")
        tree = ast.parse(wrapper)
        values = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in tree.body if isinstance(node, ast.Assign)
        }
        self.assertEqual(values["revision"], "fp005_002")
        self.assertEqual(values["down_revision"], "fp005_001")
        self.assertEqual(
            values["SQL_SHA256"], hashlib.sha256(SQL.read_text("utf-8").encode()).hexdigest(),
        )
        self.assertIn('"fp005_resource_primitives"', wrapper)
        self.assertIn('"fp005-controlled-v1"', wrapper)
        self.assertIn('"eaag_fp005_controlled"', wrapper)
        self.assertIn('"eaag-fp005-controlled-synthetic-only-v1"', wrapper)
        self.assertIn("revisions != [down_revision]", wrapper)
        downgrade = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                         and node.name == "downgrade")
        self.assertIsInstance(downgrade.body[0], ast.Raise)

    def test_all_private_primitives_invoker_only_and_public_revoked(self):
        source = SQL.read_text("utf-8")
        sql = "\n".join(line for line in source.splitlines() if not line.startswith("--"))
        names = re.findall(r"CREATE FUNCTION organization\.(fp005_resource_\w+)\(", sql)
        self.assertEqual(len(set(names)), 7)
        self.assertEqual(sql.count("SECURITY INVOKER SET search_path=pg_catalog"), 7)
        self.assertEqual(sql.count("FROM PUBLIC;"), 7)
        self.assertEqual(sql.count("OWNER TO eaag_s02_owner;"), 7)
        for name in names:
            self.assertIn(f"REVOKE ALL ON FUNCTION organization.{name}(", sql)
            self.assertIn(f"ALTER FUNCTION organization.{name}(", sql)
        for forbidden in (
            "SECURITY DEFINER", "GRANT ", "CREATE ROLE", "ALTER ROLE", "ALTER TABLE",
            "DISABLE ", "TRUNCATE ", "DELETE ", "DROP ", "COMMIT", "ROLLBACK",
        ):
            self.assertNotIn(forbidden, sql.upper())

    def test_update_sql_preserves_immutable_metadata_and_scope_cas(self):
        source = SQL.read_text("utf-8")
        for alias, table in (("o", "organizations"), ("w", "workspaces")):
            match = re.search(
                rf"UPDATE organization\.{table} {alias} SET (.*?)\n  WHERE (.*?)\n  RETURNING",
                source, re.S,
            )
            self.assertIsNotNone(match)
            assignments, predicates = match.groups()
            for field in (
                "organization_id", "workspace_id", "owner_id", "owner_type", "created_at",
            ):
                self.assertNotRegex(assignments, rf"\b{field}\s*=")
            for field, parameter in (("organization_id", "p_org"), ("owner_id", "p_owner"),
                                     ("owner_type", "p_owner_type"), ("created_at", "p_created"),
                                     ("version", "p_expected")):
                self.assertIn(f"{alias}.{field}={parameter}", predicates)
            if alias == "w":
                self.assertIn("w.workspace_id=p_ws", predicates)
                self.assertIn("o.status='active'", predicates)

    def test_selected_query_requires_exact_org_and_bounded_requested_ids(self):
        source = SQL.read_text("utf-8")
        self.assertIn("w.organization_id=p_org AND cardinality(p_ids) BETWEEN 1 AND 100", source)
        self.assertIn("w.workspace_id=ANY(p_ids)", source)


if __name__ == "__main__":
    unittest.main()
