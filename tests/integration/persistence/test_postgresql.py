"""Real PostgreSQL-only integration suite. Explicit opt-in; no SQLite substitute."""

import json
import os
import unittest
from dataclasses import replace
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from eaag_application.organizations.mapping import organization_to_contract, workspace_to_contract
from eaag_application.organizations.ports import OrganizationScope, PlatformScope
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
)
from eaag_domain.organizations import (
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
)
from eaag_domain.values import BusinessTimezone, OrganizationId, ResourceName, WorkspaceId
from eaag_persistence.configuration import MARKER, TestDatabase, verify_target
from eaag_persistence.mapping import workspace_record
from eaag_persistence.tables import workspaces
from eaag_persistence.unit_of_work import PostgresUnitOfWork
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from repository_contract import RepositoryContract
from slice_fixtures import ALICE, AT, BOB, organization
from sqlalchemy import insert, inspect, select, text, update
from sqlalchemy.exc import DBAPIError

ROOT = Path(__file__).resolve().parents[3]
OPTED_IN = os.environ.get("EAAG_SLICE02_RUN_POSTGRESQL") == "1"


@unittest.skipUnless(
    OPTED_IN, "PostgreSQL not executed: set EAAG_SLICE02_RUN_POSTGRESQL=1 after test setup"
)
class PostgresIntegration(RepositoryContract, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # With explicit opt-in, bad setup is an ERROR, not a silently skipped test.
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        if data["marker"] != MARKER:
            raise RuntimeError("Invalid local test marker")
        cls.runtime = TestDatabase(data["runtime"], MARKER, pool_size=2).engine()
        cls.platform = TestDatabase(data["platform"], MARKER).engine()
        cls.migrator = TestDatabase(data["migrator"], MARKER).engine()
        cls.addClassCleanup(cls.runtime.dispose)
        cls.addClassCleanup(cls.platform.dispose)
        cls.addClassCleanup(cls.migrator.dispose)
        verify_target(cls.runtime, "eaag_s02_runtime")
        verify_target(cls.platform, "eaag_s02_platform")
        verify_target(cls.migrator, "eaag_s02_migrator")

    def setUp(self):
        from slice0726_fixture import require_legacy_fixture

        run = require_legacy_fixture(self.migrator, self._testMethodName)
        suffix = self._testMethodName.replace("_", "-")
        self.org_id = OrganizationId(f"org-r{run}-{suffix}")
        self.other_id = OrganizationId(f"other-r{run}-{suffix}")
        self.workspace_id = WorkspaceId(f"ws-r{run}-{suffix}")
        self.org = organization(self.org_id)
        self.other = organization(self.other_id, BOB)
        for org in (self.org, self.other):
            with PostgresUnitOfWork(
                self.platform,
                OrganizationScope(org.organization_id),
                platform_scope=PlatformScope(),
            ) as unit:
                unit.organizations.add(org)
                unit.commit_persistence_for_test()
        settings = WorkspaceSettings()
        self.workspace = Workspace.create(
            self.workspace_id,
            self.org,
            ResourceName("Analytics"),
            ALICE,
            settings,
            AT,
            WorkspacePolicyCompatibility(
                self.org_id, self.workspace_id, self.org.version, settings, True
            ),
        )
        with self.org_unit() as unit:
            unit.workspaces.add(self.workspace)
            unit.commit_persistence_for_test()

    def org_unit(self):
        return PostgresUnitOfWork(self.runtime, OrganizationScope(self.org_id))

    def other_unit(self):
        return PostgresUnitOfWork(self.runtime, OrganizationScope(self.other_id))

    def missing_unit(self):
        return PostgresUnitOfWork(
            self.runtime, OrganizationScope(OrganizationId(self.other_id.value + "-missing"))
        )

    def scoped(self, connection, organization_id):
        connection.execute(
            text("SELECT set_config('eaag.organization_id', :scope, true)"),
            {"scope": organization_id.value},
        )

    def test_roundtrip_matches_canonical_schemas(self):
        schema = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        registry = Registry().with_resource(schema["$id"], Resource.from_contents(schema))
        with self.org_unit() as unit:
            for kind, value in (
                ("Organization", organization_to_contract(unit.organizations.get())),
                ("Workspace", workspace_to_contract(unit.workspaces.get(self.workspace_id))),
            ):
                Draft202012Validator(
                    {"$ref": schema["$id"] + "#/$defs/" + kind},
                    registry=registry,
                    format_checker=FormatChecker(),
                ).validate(value)

    def test_workspace_override_policy_settings_and_update(self):
        from eaag_domain.values import ResourceReference

        settings = WorkspaceSettings(
            (ResourceReference("policy-synthetic", "rev-1"),), BusinessTimezone("Europe/London")
        )
        changed = self.workspace.change_settings(
            self.org,
            settings,
            self.workspace.version,
            AT,
            WorkspacePolicyCompatibility(
                self.org_id, self.workspace_id, self.org.version, settings, True
            ),
        )
        with self.org_unit() as unit:
            unit.workspaces.save(changed, self.workspace.version)
            unit.commit_persistence_for_test()
        with self.org_unit() as unit:
            self.assertEqual(
                unit.workspaces.get(self.workspace_id), replace(changed, pending_events=())
            )

    def test_two_tenants_both_have_distinct_workspaces(self):
        second_id = WorkspaceId(self.workspace_id.value + "-b")
        second = Workspace.create(
            second_id,
            self.other,
            self.workspace.name,
            BOB,
            WorkspaceSettings(),
            AT,
            WorkspacePolicyCompatibility(
                self.other_id, second_id, self.other.version, WorkspaceSettings(), True
            ),
        )
        with self.other_unit() as unit:
            unit.workspaces.add(second)
            unit.commit_persistence_for_test()
        for org_id, own_id in ((self.org_id, self.workspace_id), (self.other_id, second_id)):
            with self.runtime.begin() as connection:
                self.scoped(connection, org_id)
                self.assertEqual(
                    connection.execute(select(workspaces.c.workspace_id)).scalars().all(),
                    [own_id.value],
                )

    def test_caught_database_error_cannot_commit_partial_state(self):
        with self.org_unit() as unit:
            unit.organizations.save(self.org.suspend(self.org.version, AT), self.org.version)
            with self.assertRaises(ConcurrencyConflict):
                unit.workspaces.add(self.workspace)
            with self.assertRaises(InvariantViolation):
                unit.commit_persistence_for_test()
        with self.org_unit() as unit:
            self.assertEqual(unit.organizations.get().status, OrganizationStatus.ACTIVE)

    def test_concurrent_scoped_connections_do_not_share_context(self):
        with self.runtime.connect() as first, self.runtime.connect() as second:
            self.scoped(first, self.org_id)
            self.scoped(second, self.other_id)
            self.assertNotEqual(
                first.execute(text("SELECT pg_backend_pid()")).scalar_one(),
                second.execute(text("SELECT pg_backend_pid()")).scalar_one(),
            )
            self.assertEqual(len(first.execute(select(workspaces)).all()), 1)
            self.assertEqual(second.execute(select(workspaces)).all(), [])

    def test_timezone_inheritance_after_organization_change(self):
        changed = self.org.change_settings(
            OrganizationSettings(BusinessTimezone("Europe/London"), "en"), self.org.version, AT
        )
        with self.org_unit() as unit:
            unit.organizations.save(changed, self.org.version)
            unit.commit_persistence_for_test()
        with self.org_unit() as unit:
            value = unit.workspaces.get(self.workspace_id)
            self.assertIsNone(value.settings.business_timezone)
            self.assertEqual(
                value.effective_timezone(unit.organizations.get()).value, "Europe/London"
            )

    def test_suspension_state_persists(self):
        with self.org_unit() as unit:
            unit.organizations.save(self.org.suspend(self.org.version, AT), self.org.version)
            unit.commit_persistence_for_test()
        with self.org_unit() as unit:
            self.assertEqual(unit.organizations.get().status, OrganizationStatus.SUSPENDED)
            self.assertIsNotNone(unit.workspaces.get(self.workspace_id))

    def test_direct_unfiltered_select_is_rls_scoped(self):
        with self.runtime.begin() as connection:
            self.scoped(connection, self.org_id)
            rows = connection.execute(select(workspaces)).mappings().all()
            self.assertEqual([row["workspace_id"] for row in rows], [self.workspace_id.value])
        with self.runtime.begin() as connection:
            self.scoped(connection, self.other_id)
            self.assertEqual(connection.execute(select(workspaces)).all(), [])

    def test_missing_and_invalid_context_do_not_expose_rows(self):
        for context in (None, "", "bad\ntenant", "unknown-tenant"):
            with self.runtime.begin() as connection:
                if context is not None:
                    connection.execute(
                        text("SELECT set_config('eaag.organization_id', :scope, true)"),
                        {"scope": context},
                    )
                self.assertEqual(connection.execute(select(workspaces)).all(), [])

    def test_direct_cross_scope_insert_denied(self):
        with self.assertRaises(DBAPIError) as denied, self.runtime.begin() as connection:
            self.scoped(connection, self.other_id)
            connection.execute(
                insert(workspaces).values(
                    workspace_record(self.workspace)
                    | {"workspace_id": self.workspace_id.value + "-foreign"}
                )
            )
        self.assertEqual(denied.exception.orig.sqlstate, "42501")

    def test_direct_foreign_update_has_zero_rows(self):
        with self.runtime.begin() as connection:
            self.scoped(connection, self.other_id)
            result = connection.execute(
                update(workspaces)
                .where(workspaces.c.workspace_id == self.workspace_id.value)
                .values(name="forbidden", version=2)
            )
            self.assertEqual(result.rowcount, 0)

    def test_direct_ownership_mutation_denied(self):
        with self.assertRaises(DBAPIError), self.runtime.begin() as connection:
            self.scoped(connection, self.org_id)
            connection.execute(
                update(workspaces)
                .where(workspaces.c.workspace_id == self.workspace_id.value)
                .values(organization_id=self.other_id.value, version=2)
            )

    def test_identifier_version_and_json_constraints(self):
        for invalid in (
            {"workspace_id": "invalid-id\n"},
            {"version": 0},
            {"policy_refs": [{"resourceId": "good", "revision": "bad\n"}]},
            {"policy_refs": [{"resourceId": "good", "revision": "rev-1", "extra": True}]},
        ):
            with (
                self.subTest(invalid=invalid),
                self.assertRaises(DBAPIError) as denied,
                self.runtime.begin() as connection,
            ):
                self.scoped(connection, self.org_id)
                row = workspace_record(self.workspace) | {"workspace_id": "constraint-test"}
                connection.execute(insert(workspaces).values(row | invalid))
            self.assertEqual(denied.exception.orig.sqlstate, "23514")

    def test_tenant_composite_fk_fixture(self):
        # Test-only referencing table is NOT part of the candidate schema/migrations.
        # PostgreSQL TEMP tables cannot reference permanent tables. This probe lives
        # in the test-only migration namespace and its entire DDL transaction rolls back.
        with self.runtime.connect() as connection:
            self.scoped(connection, self.other_id)
            with self.assertRaises(DBAPIError):
                connection.execute(text("CREATE TABLE organization.forbidden_test(id int)"))
            connection.rollback()
        with self.migrator.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(
                    text(
                        "CREATE TABLE s02_migrations.s02_fk_probe "
                        "(organization_id varchar(128), workspace_id varchar(128), "
                        "FOREIGN KEY (organization_id,workspace_id) REFERENCES "
                        "organization.workspaces(organization_id,workspace_id))"
                    )
                )
                connection.execute(
                    text("INSERT INTO s02_migrations.s02_fk_probe VALUES (:org,:ws)"),
                    {"org": self.org_id.value, "ws": self.workspace_id.value},
                )
                with connection.begin_nested() as nested:
                    with self.assertRaises(DBAPIError) as denied:
                        connection.execute(
                            text("INSERT INTO s02_migrations.s02_fk_probe VALUES (:org,:ws)"),
                            {"org": self.other_id.value, "ws": self.workspace_id.value},
                        )
                    self.assertEqual(denied.exception.orig.sqlstate, "23503")
                    nested.rollback()
            finally:
                transaction.rollback()
        with self.migrator.connect() as connection:
            self.assertIsNone(
                connection.execute(
                    text("SELECT to_regclass('s02_migrations.s02_fk_probe')")
                ).scalar_one()
            )

    def test_runtime_actual_privileges_and_rls_metadata(self):
        with self.runtime.connect() as connection:
            role = connection.execute(
                text(
                    "SELECT rolsuper,rolbypassrls,rolcreaterole,rolcreatedb "
                    "FROM pg_roles WHERE rolname=current_user"
                )
            ).one()
            self.assertEqual(tuple(role), (False, False, False, False))
            rows = connection.execute(
                text(
                    "SELECT c.relrowsecurity,c.relforcerowsecurity, "
                    "r.rolname FROM pg_class c JOIN pg_roles r ON r.oid=c.relowner "
                    "WHERE c.relnamespace='organization'::regnamespace AND c.relkind='r' "
                    "AND c.relname IN ('organizations','workspaces')"
                )
            ).all()
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(tuple(row) == (True, True, "eaag_s02_owner") for row in rows))

    def test_runtime_privilege_escalation_and_deletion_denied(self):
        for statement in (
            "SET ROLE eaag_s02_owner",
            "SET ROLE eaag_s02_migrator",
            "ALTER TABLE organization.workspaces DISABLE ROW LEVEL SECURITY",
            "ALTER ROLE eaag_s02_runtime SUPERUSER",
            "GRANT eaag_s02_owner TO eaag_s02_runtime",
            "DELETE FROM organization.workspaces",
            "TRUNCATE organization.workspaces",
            "INSERT INTO organization.organizations SELECT * FROM organization.organizations",
        ):
            with (
                self.subTest(statement=statement),
                self.assertRaises(DBAPIError),
                self.runtime.begin() as connection,
            ):
                self.scoped(connection, self.org_id)
                connection.execute(text(statement))

    def test_commit_and_rollback_clear_same_physical_connection(self):
        data = json.loads((ROOT / ".slice02-test/connections.json").read_text())
        pool = TestDatabase(data["runtime"], MARKER, pool_size=1).engine()
        try:
            pid = None
            for finish in ("commit", "rollback"):
                with pool.connect() as connection:
                    current_pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
                    pid = pid or current_pid
                    self.assertEqual(current_pid, pid)
                    self.scoped(connection, self.org_id)
                    self.assertEqual(len(connection.execute(select(workspaces)).all()), 1)
                    getattr(connection, finish)()
                with pool.connect() as connection:
                    self.assertEqual(
                        connection.execute(text("SELECT pg_backend_pid()")).scalar_one(), pid
                    )
                    self.assertEqual(connection.execute(select(workspaces)).all(), [])
                    self.scoped(connection, self.other_id)
                    self.assertEqual(connection.execute(select(workspaces)).all(), [])
            try:
                with pool.begin() as connection:
                    self.scoped(connection, self.org_id)
                    raise RuntimeError("synthetic application failure")
            except RuntimeError:
                pass
            with pool.connect() as connection:
                self.assertEqual(connection.execute(select(workspaces)).all(), [])
        finally:
            pool.dispose()

    def test_independent_transactions_reject_stale_update(self):
        changed = self.org.change_settings(
            OrganizationSettings(BusinessTimezone("UTC"), "en-GB"), self.org.version, AT
        )
        with self.org_unit() as first, self.org_unit() as second:
            self.assertEqual(first.organizations.get().version, second.organizations.get().version)
            first.organizations.save(changed, self.org.version)
            first.commit_persistence_for_test()
            with self.assertRaises(ConcurrencyConflict):
                second.organizations.save(changed, self.org.version)
        with self.org_unit() as unit:
            self.assertEqual(unit.organizations.get().settings.locale, "en-GB")

    def test_rollback_after_constraint_failure_is_atomic(self):
        changed = self.org.change_settings(
            OrganizationSettings(BusinessTimezone("UTC"), "en-GB"), self.org.version, AT
        )
        with self.assertRaises(ConcurrencyConflict), self.org_unit() as unit:
            unit.organizations.save(changed, self.org.version)
            unit.workspaces.add(self.workspace)
        with self.org_unit() as unit:
            self.assertEqual(unit.organizations.get().version, self.org.version)

    def test_explicit_rollback_and_application_failure(self):
        for fail in (False, True):
            try:
                with self.org_unit() as unit:
                    unit.organizations.save(
                        self.org.suspend(self.org.version, AT), self.org.version
                    )
                    if fail:
                        raise RuntimeError("synthetic")
                    unit.rollback()
            except RuntimeError:
                pass
            with self.org_unit() as unit:
                self.assertEqual(unit.organizations.get().status, OrganizationStatus.ACTIVE)

    def test_protected_commit_never_uses_fake_audit(self):
        with self.org_unit() as unit:
            with self.assertRaises(DependencyUnavailable):
                unit.commit()

    def test_closed_uow_repository_and_missing_scope_rejected(self):
        with self.assertRaises(AuthorizationDenied):
            PostgresUnitOfWork(self.runtime, None)
        with self.org_unit() as unit:
            repository = unit.workspaces
        with self.assertRaises(InvariantViolation):
            repository.get(self.workspace_id)

    def test_migration_revision_constraints_drift_and_repeat_upgrade(self):
        config = Config(str(ROOT / "infrastructure/database/migrations/alembic.ini"))
        with self.migrator.begin() as connection:
            config.attributes["connection"] = connection
            self.assertEqual(
                connection.execute(
                    text("SELECT version_num FROM s02_migrations.alembic_version")
                ).scalar_one(),
                ScriptDirectory.from_config(config).get_current_head(),
            )
            before = inspect(connection).get_columns("workspaces", schema="organization")
            command.upgrade(config, "head")
            after = inspect(connection).get_columns("workspaces", schema="organization")
            self.assertEqual(
                [(item["name"], str(item["type"]), item["nullable"]) for item in before],
                [(item["name"], str(item["type"]), item["nullable"]) for item in after],
            )
            self.assertEqual({column["name"] for column in before}, set(workspaces.c.keys()))
            unique = inspect(connection).get_unique_constraints("workspaces", schema="organization")
            self.assertIn(
                ["organization_id", "workspace_id"], [item["column_names"] for item in unique]
            )
            self.assertTrue(
                inspect(connection).get_foreign_keys("workspaces", schema="organization")
            )

    def test_failed_migration_ddl_rolls_back(self):
        with self.assertRaises(DBAPIError), self.migrator.begin() as connection:
            connection.execute(text("CREATE TABLE s02_migrations.rollback_probe(id int)"))
            connection.execute(text("SELECT 1/0"))
        with self.migrator.connect() as connection:
            self.assertIsNone(
                connection.execute(
                    text("SELECT to_regclass('s02_migrations.rollback_probe')")
                ).scalar_one()
            )
