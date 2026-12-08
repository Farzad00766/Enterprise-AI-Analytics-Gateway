"""Offline mapping/configuration regressions; no PostgreSQL guarantees claimed."""

import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from eaag_application.organizations.ports import OrganizationScope
from eaag_control_plane.postgresql_test import compose_postgresql_test
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.organizations import Workspace, WorkspacePolicyCompatibility, WorkspaceSettings
from eaag_domain.values import BusinessTimezone, ResourceName, ResourceReference
from eaag_persistence.configuration import MARKER, TestDatabase
from eaag_persistence.mapping import (
    organization_domain,
    organization_record,
    workspace_domain,
    workspace_record,
)
from eaag_persistence.repositories import PostgresOrganizationRepository
from eaag_persistence.unit_of_work import PostgresUnitOfWork
from jsonschema import Draft202012Validator
from slice_fixtures import ALICE, AT, ORG_A, WS_A, organization
from sqlalchemy import create_mock_engine

ROOT = Path(__file__).resolve().parents[2]


class MappingTests(unittest.TestCase):
    def test_organization_fidelity_and_no_events_in_records(self):
        value = organization()
        record = organization_record(value)
        self.assertNotIn("pending_events", record)
        self.assertEqual(organization_domain(record), replace(value, pending_events=()))

    def test_workspace_optional_and_policy_revision_fidelity(self):
        org = organization()
        for settings in (
            WorkspaceSettings(),
            WorkspaceSettings(
                (ResourceReference("policy-test", "rev-1"),), BusinessTimezone("Europe/London")
            ),
        ):
            value = Workspace.create(
                WS_A,
                org,
                ResourceName("Analytics"),
                ALICE,
                settings,
                AT,
                WorkspacePolicyCompatibility(ORG_A, WS_A, org.version, settings, True),
            )
            self.assertEqual(
                workspace_domain(workspace_record(value)), replace(value, pending_events=())
            )

    def test_invalid_stored_state_rejects(self):
        record = organization_record(organization())
        for invalid in (
            {"version": 0},
            {"owner_type": "root"},
            {"organization_id": "org-a\n"},
            {"business_timezone": "Not/AZone"},
            {"status": "deleted"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(InvalidValue):
                organization_domain(record | invalid)

    def test_core_contract_identifier_newline_regression(self):
        schema = json.loads((ROOT / "schemas/platform/foundation.schema.json").read_text())
        for definition, fields in {
            "Organization": ("organizationId",),
            "Workspace": ("organizationId", "workspaceId"),
            "PrincipalReference": ("principalId",),
            "ResourceReference": ("resourceId", "revision"),
            "OrganizationSettings": ("retentionPolicyRef", "localityPolicyRef"),
        }.items():
            for field in fields:
                validator = Draft202012Validator(schema["$defs"][definition]["properties"][field])
                for bad in ("valid-id\n", "valid-id\r\n", "valid-id\u2028"):
                    with self.subTest(definition=definition, field=field, bad=bad):
                        self.assertFalse(validator.is_valid(bad))
                self.assertTrue(validator.is_valid("a" * 128))


class ConfigurationTests(unittest.TestCase):
    def test_scope_establishment_failure_releases_connection(self):
        engine = Mock()
        connection = engine.connect.return_value
        connection.execute.side_effect = RuntimeError("synthetic context establishment failure")
        unit = PostgresUnitOfWork(engine, OrganizationScope(ORG_A))
        with patch("eaag_persistence.unit_of_work.verify_target"), self.assertRaises(RuntimeError):
            unit.__enter__()
        connection.rollback.assert_called_once()
        connection.close.assert_called_once()

    def test_explicit_target_and_opt_in_required(self):
        url = "postgresql+psycopg://eaag_s02_runtime:synthetic@127.0.0.1:55432/eaag_slice02_test"
        self.assertEqual(TestDatabase(url, MARKER).parsed().database, "eaag_slice02_test")
        for value in (
            TestDatabase(url),
            TestDatabase(url.replace("127.0.0.1", "enterprise-db"), MARKER),
            TestDatabase(url.replace("eaag_slice02_test", "production"), MARKER),
            TestDatabase(url.replace("eaag_s02_runtime", "postgres"), MARKER),
            TestDatabase(url + "?options=unsafe", MARKER),
            TestDatabase(url, MARKER, sql_logging=True),
        ):
            with self.subTest(value=repr(value)), self.assertRaises(AuthorizationDenied):
                value.parsed()
        self.assertNotIn(url, repr(TestDatabase(url, MARKER)))

    def test_production_composition_rejects_before_connect(self):
        with patch("eaag_persistence.configuration.create_engine") as factory:
            for mode in ("production", "development", "", None):
                with self.assertRaises(AuthorizationDenied):
                    compose_postgresql_test(mode=mode, database=TestDatabase("invalid"))
            factory.assert_not_called()

    def test_protected_uow_effects_stay_disabled(self):
        engine = create_mock_engine("postgresql+psycopg://", lambda *a, **k: None)
        unit = PostgresUnitOfWork(engine, OrganizationScope(ORG_A))
        for operation, argument in (
            (unit.commit, None),
            (unit.register_audit_intent, Mock()),
            (unit.register_initial_administrator, Mock()),
        ):
            with self.assertRaises(DependencyUnavailable):
                operation() if argument is None else operation(argument)

    def test_runtime_repository_cannot_insert_organization(self):
        repository = PostgresOrganizationRepository(Mock(), OrganizationScope(ORG_A), lambda: None)
        with self.assertRaises(AuthorizationDenied):
            repository.add(organization())
