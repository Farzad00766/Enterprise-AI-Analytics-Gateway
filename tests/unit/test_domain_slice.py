"""Aggregate invariants only; no claims about production authorization or database isolation."""

import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
    InvariantViolation,
    ScopeMismatch,
)
from eaag_domain.organizations import (
    AdministratorFact,
    OrganizationSettings,
    OrganizationStatus,
    Workspace,
    WorkspacePolicyCompatibility,
    WorkspaceSettings,
    require_administrator_continuity,
)
from eaag_domain.organizations.events import EventType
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
from slice_fixtures import ALICE, AT, BOB, ORG_A, ORG_B, SETTINGS, WS_A, organization


class DomainValueTests(unittest.TestCase):
    def test_identifier_grammar_and_no_uuid_requirement(self):
        for value in ("a", "org-synthetic", "a.b_2", "a" * 128):
            self.assertEqual(OrganizationId(value).value, value)
            self.assertEqual(WorkspaceId(value).value, value)

    def test_invalid_identifiers(self):
        for kind in (OrganizationId, WorkspaceId):
            for value in ("", "UPPER", "1a", "a b", "a/b", "a" * 129, "org-a\n", None):
                with self.subTest(kind=kind, value=value), self.assertRaises(InvalidValue):
                    kind(value)

    def test_invalid_names(self):
        for value in ("", "x" * 513, None, 123):
            with self.subTest(value=value), self.assertRaises(InvalidValue):
                ResourceName(value)

    def test_invalid_versions_including_bool(self):
        for value in (0, -1, True, 1.0, "1"):
            with self.subTest(value=value), self.assertRaises(InvalidValue):
                ConcurrencyVersion(value)

    def test_principal_reference_and_type(self):
        for kind in PrincipalType:
            self.assertEqual(PrincipalReference("synthetic", kind).principal_type, kind)
        with self.assertRaises(InvalidValue):
            PrincipalReference("bad/user", PrincipalType.HUMAN_USER)
        with self.assertRaises(InvalidValue):
            PrincipalReference("synthetic", "root")

    def test_invalid_and_missing_timezone_data_are_explicit(self):
        with self.assertRaises(InvalidValue):
            BusinessTimezone("Not/A_Real_Zone")
        with (
            patch("eaag_domain.values.ZoneInfo", side_effect=ZoneInfoNotFoundError),
            patch("eaag_domain.values.available_timezones", return_value=set()),
            self.assertRaises(DependencyUnavailable),
        ):
            BusinessTimezone("UTC")

    def test_locale_and_policy_reference_constraints(self):
        for locale in ("", "x" * 513):
            with self.assertRaises(InvalidValue):
                OrganizationSettings(BusinessTimezone("UTC"), locale)
        with self.assertRaises(InvalidValue):
            OrganizationSettings(BusinessTimezone("UTC"), "en", retention_policy_ref="../secret")

    def test_workspace_settings_are_typed_and_immutable(self):
        with self.assertRaises(InvalidValue):
            WorkspaceSettings(policy_refs=[])
        with self.assertRaises(InvalidValue):
            WorkspaceSettings(policy_refs=("unvalidated",))
        with self.assertRaises(InvalidValue):
            WorkspaceSettings(policy_refs=(ResourceReference("policy", "rev-1"),) * 257)
        with self.assertRaises(InvalidValue):
            WorkspaceSettings(business_timezone="invalid")

    def test_ambiguous_and_nonexistent_local_timestamps_require_explicit_instant(self):
        for value in (
            datetime(2026, 11, 1, 1, 30, tzinfo=ZoneInfo("America/New_York")),
            datetime(2026, 3, 8, 2, 30, tzinfo=ZoneInfo("America/New_York")),
        ):
            with self.subTest(value=value), self.assertRaises(InvalidValue):
                replace(organization(), created_at=value, updated_at=value, pending_events=())


class OrganizationAggregateTests(unittest.TestCase):
    def test_create_and_event(self):
        org = organization()
        self.assertEqual(org.version, ConcurrencyVersion(1))
        self.assertEqual(org.status, OrganizationStatus.ACTIVE)
        self.assertEqual(
            [e.event_type for e in org.pending_events], [EventType.ORGANIZATION_CREATED]
        )

    def test_identity_owner_and_settings_immutable(self):
        org = organization()
        for name, value in (("organization_id", ORG_B), ("owner", BOB), ("settings", SETTINGS)):
            with self.subTest(name=name), self.assertRaises(FrozenInstanceError):
                setattr(org, name, value)

    def test_settings_update_preserves_identity_and_creation(self):
        org = organization()
        changed = org.change_settings(
            OrganizationSettings(BusinessTimezone("Europe/London"), "en-GB"),
            org.version,
            AT + timedelta(seconds=1),
        )
        self.assertEqual(changed.organization_id, org.organization_id)
        self.assertEqual(changed.owner, org.owner)
        self.assertEqual(changed.created_at, org.created_at)
        self.assertEqual(changed.version, ConcurrencyVersion(2))
        self.assertEqual(
            changed.pending_events[-1].event_type, EventType.ORGANIZATION_SETTINGS_CHANGED
        )

    def test_expected_version_conflict_even_on_noop(self):
        with self.assertRaises(ConcurrencyConflict):
            organization().change_settings(SETTINGS, ConcurrencyVersion(2), AT)

    def test_noop_does_not_fabricate_event(self):
        org = organization()
        self.assertIs(org.change_settings(SETTINGS, org.version, AT), org)

    def test_suspension_retains_data_and_has_no_delete(self):
        org = organization()
        suspended = org.suspend(org.version, AT)
        self.assertEqual(suspended.status, OrganizationStatus.SUSPENDED)
        self.assertEqual(suspended.settings, org.settings)
        self.assertEqual(suspended.organization_id, org.organization_id)
        self.assertEqual(suspended.pending_events[-1].event_type, EventType.ORGANIZATION_SUSPENDED)
        self.assertFalse(hasattr(suspended, "delete"))
        self.assertIs(suspended.suspend(suspended.version, AT), suspended)

    def test_invalid_record_fields_and_timestamps(self):
        org = organization()
        for fields in (
            {"organization_id": None},
            {"owner": None},
            {"status": "active"},
            {"version": 1},
            {"settings": {}},
            {"created_at": datetime(2026, 1, 1)},
            {"updated_at": AT - timedelta(seconds=1)},
        ):
            with self.subTest(fields=fields), self.assertRaises((InvalidValue, InvariantViolation)):
                replace(org, **fields)
        with self.assertRaises(InvariantViolation):
            org.change_settings(SETTINGS, org.version, AT - timedelta(seconds=1))

    def test_last_administrator_and_foreign_facts(self):
        require_administrator_continuity(ORG_A, (AdministratorFact(ORG_A, ALICE, True),))
        for remaining in ((), (AdministratorFact(ORG_A, ALICE, False),)):
            with self.assertRaises(InvariantViolation):
                require_administrator_continuity(ORG_A, remaining)
        with self.assertRaises(ScopeMismatch):
            require_administrator_continuity(ORG_A, (AdministratorFact(ORG_B, BOB, True),))


class WorkspaceAggregateTests(unittest.TestCase):
    def workspace(self, settings=None):
        settings = settings or WorkspaceSettings()
        org = organization()
        return Workspace.create(
            WS_A,
            org,
            ResourceName("Analytics"),
            ALICE,
            settings,
            AT,
            WorkspacePolicyCompatibility(ORG_A, WS_A, org.version, settings, True),
        )

    def test_creation_and_immutable_organization(self):
        work = self.workspace()
        self.assertEqual(work.organization_id, ORG_A)
        self.assertEqual(work.pending_events[-1].event_type, EventType.WORKSPACE_CREATED)
        with self.assertRaises(FrozenInstanceError):
            work.organization_id = ORG_B
        self.assertFalse(hasattr(work, "move"))
        self.assertFalse(hasattr(work, "delete"))
        self.assertFalse(hasattr(work, "archive"))

    def test_missing_organization_and_invalid_settings(self):
        for fields in ({"organization_id": None}, {"workspace_id": None}, {"settings": {}}):
            with self.subTest(fields=fields), self.assertRaises(InvalidValue):
                replace(self.workspace(), **fields)

    def test_dynamic_timezone_inheritance_and_override(self):
        work = self.workspace()
        org = organization()
        changed = org.change_settings(
            OrganizationSettings(BusinessTimezone("Europe/London"), "en"), org.version, AT
        )
        self.assertIsNone(work.settings.business_timezone)
        self.assertEqual(work.effective_timezone(changed).value, "Europe/London")
        explicit = self.workspace(WorkspaceSettings(business_timezone=BusinessTimezone("UTC")))
        self.assertEqual(explicit.effective_timezone(changed).value, "UTC")

    def test_foreign_organization_reference(self):
        with self.assertRaises(ScopeMismatch):
            self.workspace().effective_timezone(organization(ORG_B, BOB))

    def test_policy_denial_and_wrong_scope_or_revision(self):
        org = organization()
        for approval, error in (
            (
                WorkspacePolicyCompatibility(ORG_A, WS_A, org.version, WorkspaceSettings(), False),
                AuthorizationDenied,
            ),
            (
                WorkspacePolicyCompatibility(ORG_B, WS_A, org.version, WorkspaceSettings(), True),
                ScopeMismatch,
            ),
            (
                WorkspacePolicyCompatibility(
                    ORG_A, WS_A, ConcurrencyVersion(2), WorkspaceSettings(), True
                ),
                AuthorizationDenied,
            ),
        ):
            with self.subTest(approval=approval), self.assertRaises(error):
                Workspace.create(
                    WS_A, org, ResourceName("Test"), ALICE, WorkspaceSettings(), AT, approval
                )

    def test_valid_update_and_expected_version_conflict(self):
        work = self.workspace()
        settings = WorkspaceSettings((ResourceReference("policy-a", "rev-1"),))
        approval = WorkspacePolicyCompatibility(ORG_A, WS_A, organization().version, settings, True)
        changed = work.change_settings(organization(), settings, work.version, AT, approval)
        self.assertEqual(changed.version, ConcurrencyVersion(2))
        self.assertEqual(
            changed.pending_events[-1].event_type, EventType.WORKSPACE_SETTINGS_CHANGED
        )
        with self.assertRaises(ConcurrencyConflict):
            work.change_settings(organization(), settings, ConcurrencyVersion(3), AT, approval)


if __name__ == "__main__":
    unittest.main()
