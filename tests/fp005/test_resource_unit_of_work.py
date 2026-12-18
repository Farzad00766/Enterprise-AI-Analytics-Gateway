"""S02 source-level ownership tests; no actual PostgreSQL connection or SQL execution."""

import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, patch

from eaag_application.organizations.ports import AuditIntent, OrganizationScope
from eaag_domain.errors import (
    AuthorizationDenied,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    ScopeMismatch,
)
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
from eaag_persistence.fp005_target import FP005TargetVerifier
from eaag_persistence.fp005_unit_of_work import FP005ResourceUnitOfWork
from sqlalchemy import Connection, RootTransaction
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

_REAL_VERIFY_ON = FP005TargetVerifier.verify_on


class ResourceUnitOfWorkTests(unittest.TestCase):
    def setUp(self):
        self.scope = OrganizationScope(OrganizationId("org-a"))
        self.connection = Mock(spec=Connection)
        self.connection.engine = Mock()
        self.connection.engine.url = URL.create(
            "postgresql+psycopg", username="eaag_s03_identity", host="127.0.0.1",
            port=55485, database="eaag_fp005_controlled",
        )
        self.connection.closed = self.connection.invalidated = False
        self.connection.connection.driver_connection.autocommit = False
        self.root = Mock(spec=RootTransaction)
        self.root.is_active = True
        self.current = None
        self.connection.in_transaction.side_effect = lambda: self.current is not None
        self.connection.in_nested_transaction.return_value = False
        self.connection.get_transaction.side_effect = lambda: self.current
        self.connection.begin.side_effect = self.begin
        self.root.rollback.side_effect = self.end
        self.connection.execute.return_value.scalar_one.return_value = True
        self.verify = self.enterContext(patch(
            "eaag_persistence.fp005_unit_of_work.FP005TargetVerifier.verify_on",
            autospec=True,
        ))
        self.unit = FP005ResourceUnitOfWork(self.connection, self.scope)
        actor = PrincipalReference("synthetic-owner", PrincipalType.HUMAN_USER)
        self.org = Organization.create(
            self.scope.organization_id, ResourceName("Organization A"), actor,
            OrganizationSettings(BusinessTimezone("UTC"), "en"), datetime(2026, 1, 1, tzinfo=UTC),
        )
        settings = WorkspaceSettings()
        ws_id = WorkspaceId("default-a")
        self.ws = Workspace.create(
            ws_id, self.org, ResourceName("Default Workspace"), actor, settings,
            self.org.created_at, WorkspacePolicyCompatibility(
                self.org.organization_id, ws_id, self.org.version, settings, True,
            ),
        )

    def begin(self):
        self.current = self.root
        return self.root

    def end(self):
        self.root.is_active = False
        self.current = None

    def assert_no_commit(self):
        self.root.commit.assert_not_called()
        self.connection.commit.assert_not_called()
        self.connection.close.assert_not_called()
        self.connection.rollback.assert_not_called()

    def test_entry_uses_one_root_and_same_connection_for_both_repositories(self):
        with self.unit as unit:
            unit.organizations.add(self.org)
            unit.workspaces.add(self.ws)
            self.connection.begin.assert_called_once_with()
            _, connection = self.verify.call_args.args
            self.assertIs(connection, self.connection)
            self.assertEqual(
                self.verify.call_args.kwargs, {"require_management_capabilities": True},
            )
            calls = self.connection.execute.call_args_list
            self.assertEqual(len(calls), 3)
            self.assertIn("set_config('eaag.organization_id'", str(calls[0].args[0]))
            self.assertEqual(calls[0].args[1], {"organization": "org-a"})
            self.assertIn("fp005_resource_org_add", str(calls[1].args[0]))
            self.assertIn("fp005_resource_ws_add", str(calls[2].args[0]))
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_verifier_failure_rolls_back_before_any_resource_sql(self):
        self.verify.side_effect = AuthorizationDenied("Target unavailable")
        with self.assertRaises(AuthorizationDenied), self.unit:
            self.fail("Unexpected entry")
        self.connection.execute.assert_not_called()
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_scope_binding_failure_rolls_back(self):
        self.connection.execute.side_effect = SQLAlchemyError("synthetic failure")
        with self.assertRaises(DependencyUnavailable), self.unit:
            self.fail("Unexpected entry")
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_wrong_endpoint_rejected_before_begin(self):
        self.connection.engine.url = self.connection.engine.url.set(port=55484)
        with self.assertRaises(AuthorizationDenied), self.unit:
            self.fail("Unexpected entry")
        self.connection.begin.assert_not_called()
        self.verify.assert_not_called()
        self.root.rollback.assert_not_called()
        self.connection.execute.assert_not_called()

    def test_preexisting_root_not_adopted_or_rolled_back(self):
        self.current = self.root
        with self.assertRaises(InvariantViolation), self.unit:
            self.fail("Unexpected entry")
        self.connection.begin.assert_not_called()
        self.root.rollback.assert_not_called()
        self.verify.assert_not_called()

    def test_missing_scope_denied(self):
        with self.assertRaises(AuthorizationDenied):
            FP005ResourceUnitOfWork(self.connection, None)
        self.connection.begin.assert_not_called()

    def test_inactive_resources_and_commit_rejected(self):
        with self.assertRaises(InvariantViolation):
            _ = self.unit.organizations
        with self.assertRaises(InvariantViolation):
            self.unit.commit()
        self.assert_no_commit()

    def test_single_use_even_after_clean_exit(self):
        with self.unit:
            pass
        with self.assertRaises(InvariantViolation), self.unit:
            self.fail("Unexpected reuse")
        self.connection.begin.assert_called_once_with()
        self.root.rollback.assert_called_once_with()

    def test_caught_resource_failure_poisoned_all_participants(self):
        with self.unit as unit:
            organizations, workspaces = unit.organizations, unit.workspaces
            organizations.add(self.org)
            with self.assertRaises(InvalidValue):
                workspaces.add(None)
            count = self.connection.execute.call_count
            with self.assertRaises(InvariantViolation):
                organizations.get()
            with self.assertRaises(InvariantViolation):
                unit.commit()
            self.assertEqual(self.connection.execute.call_count, count)
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_commit_unavailable_even_after_both_resource_writes(self):
        with self.unit as unit:
            unit.organizations.add(self.org)
            unit.workspaces.add(self.ws)
            with self.assertRaises(DependencyUnavailable):
                unit.commit()
            with self.assertRaises(InvariantViolation):
                unit.workspaces.get(self.ws.workspace_id)
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_audit_registration_is_not_fake_success(self):
        with self.unit as unit:
            with self.assertRaises(DependencyUnavailable):
                unit.register_audit_intent(AuditIntent(
                    self.org.owner, self.org.organization_id, "organization.create",
                    self.org.organization_id.value,
                ))
            with self.assertRaises(InvariantViolation):
                unit.commit()
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_admin_registration_is_not_fake_success(self):
        with self.unit as unit:
            with self.assertRaises(DependencyUnavailable):
                unit.register_initial_administrator(None)
            with self.assertRaises(InvariantViolation):
                unit.organizations.get()
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_explicit_rollback_is_idempotent_and_invalidates_old_repository(self):
        with self.unit as unit:
            repository = unit.organizations
            unit.rollback()
            unit.rollback()
            with self.assertRaises(InvariantViolation):
                repository.get()
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_exception_after_first_write_rolls_back(self):
        with self.assertRaises(ScopeMismatch), self.unit as unit:
            unit.organizations.add(self.org)
            raise ScopeMismatch("synthetic second participant failure")
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_external_root_replacement_is_not_rolled_back(self):
        foreign = Mock(spec=RootTransaction)
        with self.assertRaises(InvariantViolation), self.unit as unit:
            self.current = foreign
            with self.assertRaises(InvariantViolation):
                unit.organizations.get()
        foreign.rollback.assert_not_called()
        self.root.rollback.assert_not_called()
        self.assert_no_commit()

    def test_rollback_failure_invalidates_connection(self):
        self.root.rollback.side_effect = SQLAlchemyError("synthetic rollback failure")
        with self.assertRaises(DependencyUnavailable), self.unit:
            pass
        self.connection.invalidate.assert_called_once_with()
        self.assert_no_commit()

    def test_autocommit_connection_is_denied_before_begin(self):
        self.connection.connection.driver_connection.autocommit = True
        with self.assertRaises(AuthorizationDenied), self.unit:
            self.fail("Unexpected entry")
        self.connection.begin.assert_not_called()
        self.connection.execute.assert_not_called()
        self.verify.assert_not_called()

    def test_closed_connection_does_not_begin(self):
        self.connection.closed = True
        with self.assertRaises(DependencyUnavailable), self.unit:
            self.fail("Unexpected entry")
        self.connection.begin.assert_not_called()
        self.verify.assert_not_called()

    def test_nested_transaction_not_adopted(self):
        self.connection.in_nested_transaction.return_value = True
        with self.assertRaises(InvariantViolation), self.unit:
            self.fail("Unexpected entry")
        self.connection.begin.assert_not_called()
        self.root.rollback.assert_not_called()

    def test_caught_reentry_poisoned_original_root(self):
        with self.unit as unit:
            with self.assertRaises(InvariantViolation):
                unit.__enter__()
            with self.assertRaises(InvariantViolation):
                unit.organizations.get()
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_current_verifier_rejects_new_revision_before_resource_sql(self):
        # Run the real verifier code against synthetic driver responses. The
        # current verifier is still pinned to fp005_001, not the S01 revision.
        self.verify.side_effect = _REAL_VERIFY_ON
        result = self.connection.exec_driver_sql.return_value
        result.one.return_value = (
            "eaag_fp005_controlled", "eaag_s03_identity", "eaag_s03_identity",
            170007, "eaag-fp005-controlled-synthetic-only-v1",
        )
        result.scalars.return_value.all.return_value = ["fp005_002"]
        with self.assertRaises(AuthorizationDenied), self.unit:
            self.fail("Unexpected entry")
        self.assertEqual(self.connection.exec_driver_sql.call_count, 2)
        self.connection.execute.assert_not_called()
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_second_resource_sql_failure_poisoned_root(self):
        with self.unit as unit:
            unit.organizations.add(self.org)
            self.connection.execute.side_effect = SQLAlchemyError("synthetic write failure")
            with self.assertRaises(DependencyUnavailable):
                unit.workspaces.add(self.ws)
            self.connection.execute.side_effect = None
            count = self.connection.execute.call_count
            with self.assertRaises(InvariantViolation):
                unit.organizations.get()
            self.assertEqual(self.connection.execute.call_count, count)
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()

    def test_driver_replacement_poisoned_root(self):
        with self.unit as unit:
            repository = unit.organizations
            self.connection.connection.driver_connection = Mock(autocommit=False)
            count = self.connection.execute.call_count
            with self.assertRaises(InvariantViolation):
                repository.get()
            self.assertEqual(self.connection.execute.call_count, count)
        self.root.rollback.assert_called_once_with()
        self.assert_no_commit()
