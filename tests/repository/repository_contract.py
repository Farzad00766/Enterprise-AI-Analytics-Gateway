"""Reusable observable repository expectations; no database equivalence assertion."""

from dataclasses import replace

from eaag_domain.errors import ConcurrencyConflict, MissingReference, ScopeMismatch
from eaag_domain.organizations import OrganizationSettings
from eaag_domain.values import BusinessTimezone, ConcurrencyVersion


class RepositoryContract:
    """Backend subclasses supply scoped units and seeded aggregate fixtures."""

    def test_organization_roundtrip(self):
        with self.org_unit() as unit:
            loaded = unit.organizations.get()
            self.assertEqual(loaded, replace(self.org, pending_events=()))

    def test_workspace_roundtrip(self):
        with self.org_unit() as unit:
            self.assertEqual(
                unit.workspaces.get(self.workspace.workspace_id),
                replace(self.workspace, pending_events=()),
            )

    def test_duplicate_workspace(self):
        with self.org_unit() as unit:
            with self.assertRaises(ConcurrencyConflict):
                unit.workspaces.add(self.workspace)

    def test_missing_organization(self):
        with self.missing_unit() as unit:
            self.assertIsNone(unit.organizations.get())

    def test_foreign_workspace_is_concealed(self):
        with self.other_unit() as unit:
            try:
                self.assertIsNone(unit.workspaces.get(self.workspace.workspace_id))
            except MissingReference:
                pass  # Both None and sanitized MissingReference conceal unavailable IDs.

    def test_foreign_workspace_insertion(self):
        with self.other_unit() as unit:
            with self.assertRaises(ScopeMismatch):
                unit.workspaces.add(self.workspace)

    def test_organization_update_and_stale_version(self):
        changed = self.org.change_settings(
            OrganizationSettings(BusinessTimezone("UTC"), "en-GB"),
            self.org.version,
            self.org.updated_at,
        )
        with self.org_unit() as unit:
            unit.organizations.save(changed, self.org.version)
            with self.assertRaises(ConcurrencyConflict):
                unit.organizations.save(changed, ConcurrencyVersion(3))
