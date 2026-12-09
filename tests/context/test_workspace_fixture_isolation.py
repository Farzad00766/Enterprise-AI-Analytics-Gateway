"""Execute the actual PG helper with explicit fakes, not PostgreSQL-security evidence."""

import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

import test_context_postgresql as pg
from context_fixtures import fixture
from eaag_application.governance.service import AccessService
from eaag_domain.errors import InvariantViolation
from eaag_domain.values import OrganizationId
from slice_fixtures import AT, organization


class WorkspaceFixtureTests(unittest.TestCase):
    def make_case(self, org, rows):
        case = pg.ContextPostgresTests()
        case.fixture = SimpleNamespace(
            org=OrganizationId(org),
            engines={"runtime": object()},
            clock=SimpleNamespace(now=lambda: AT),
            allow=Mock(),
            call=Mock(),
        )
        case.membership_state = Mock()

        class Unit:
            def __init__(self, engine, scope):
                self.organizations = SimpleNamespace(
                    get=lambda: organization(scope.organization_id)
                )
                self.workspaces = SimpleNamespace(add=self.add, get=lambda ws: rows[ws.value])

            def add(self, value):
                if value.workspace_id.value in rows:
                    raise RuntimeError("Synthetic global primary key conflict")
                rows[value.workspace_id.value] = replace(value, pending_events=())

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def commit_persistence_for_test(self):
                pass

        return case, Unit

    def test_distinct_methods_runs_and_reverse_order_preserve_global_workspace_identity(self):
        rows = {"context-workspace": "retained historical fixture"}
        for name in ("coord-11-workspace-b", "coord-11-workspace-a", "coord-12-workspace-a"):
            case, unit = self.make_case(name, rows)
            with patch.object(pg, "PostgresUnitOfWork", unit):
                scope = case.workspace()
            self.assertEqual(scope.workspace_id.value, name)
            self.assertEqual(rows[name].organization_id, case.fixture.org)
            case.fixture.call.assert_called_once()
            case.membership_state.assert_called_once()
        self.assertEqual(len(rows), 4)

    def test_reusing_same_run_method_does_not_hide_duplicates_or_delete_retained_rows(self):
        rows = {}
        case, unit = self.make_case("coord-11-workspace-a", rows)
        with patch.object(pg, "PostgresUnitOfWork", unit):
            case.workspace()
            with self.assertRaises(RuntimeError):
                case.workspace()
        self.assertEqual(len(rows), 1)

    def test_workspace_coverage_mismatch_remains_fail_closed(self):
        state = fixture().state
        tx = SimpleNamespace(
            required_coverage=lambda: frozenset({"membership.manage"}),
            roles=SimpleNamespace(assignments=lambda: state.assignments[:1]),
            organization_coverage_roles=SimpleNamespace(assignments=lambda: state.assignments[1:]),
        )
        service = AccessService(None, None, None, None, None)
        with self.assertRaises(InvariantViolation):
            service._continuity(tx, state.assignments[1].scope)

    def test_borrowed_cleanup_errors_are_not_silently_discarded(self):
        case = pg.ContextPostgresTests()
        case.fixture = SimpleNamespace(
            _cleanups=[(Mock(side_effect=RuntimeError("synthetic")), (), {})]
        )
        with self.assertRaises(RuntimeError):
            case.cleanup_fixture()
