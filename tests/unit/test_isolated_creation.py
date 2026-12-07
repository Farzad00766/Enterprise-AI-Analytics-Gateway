"""Synthetic two-tenant and rollback evidence; not production RBAC, RLS or durable audit."""

import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from eaag_application.organizations import CreateOrganization
from eaag_application.organizations.ports import (
    AuditIntent,
    Decision,
    MembershipFact,
    OrganizationScope,
    PlatformScope,
    PrincipalFact,
)
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvariantViolation,
    MissingReference,
    ScopeMismatch,
)
from eaag_domain.organizations import AdministratorFact, OrganizationSettings
from eaag_domain.values import BusinessTimezone, ConcurrencyVersion
from slice_fixtures import (
    ALICE,
    AT,
    BOB,
    NAME,
    ORG_A,
    ORG_B,
    SETTINGS,
    WS_A,
    WS_B,
    create_organization,
    isolated,
    organization,
    prepare_organization,
    prepare_workspace,
)


class IsolatedCreationTests(unittest.TestCase):
    def setUp(self):
        self.c = isolated()
        self.command = CreateOrganization(NAME, ALICE, SETTINGS)

    def test_explicit_positive_creation_stages_admin_and_audit(self):
        org = create_organization(self.c)
        self.assertEqual(org.organization_id, ORG_A)
        snapshot = self.c.store.snapshot()
        self.assertEqual(snapshot.organization_count, 1)
        self.assertEqual(snapshot.administrators, (AdministratorFact(ORG_A, ALICE, True),))
        self.assertEqual(snapshot.audit_intents[0].action, "organization.create")

    def test_unknown_principal_and_default_policy_deny(self):
        for configured_identity in (False, True):
            c = isolated()
            if configured_identity:
                c.principals.facts[ALICE] = PrincipalFact(ALICE, True)
            with self.assertRaises(AuthorizationDenied):
                c.service.create_organization(ALICE, PlatformScope(), self.command)
            self.assertEqual(c.store.snapshot().organization_count, 0)

    def test_missing_platform_scope_denies(self):
        prepare_organization(self.c)
        for scope in (None, OrganizationScope(ORG_A)):
            with self.assertRaises(ScopeMismatch):
                self.c.service.create_organization(ALICE, scope, self.command)

    def test_disabled_or_mismatched_principal_fact_denies(self):
        for fact in (PrincipalFact(ALICE, False), PrincipalFact(BOB, True)):
            c = isolated()
            prepare_organization(c)
            c.principals.facts[ALICE] = fact
            with self.assertRaises(AuthorizationDenied):
                c.service.create_organization(ALICE, PlatformScope(), self.command)
            self.assertEqual(c.store.snapshot().organization_count, 0)

    def test_unknown_owner_denies_even_if_actor_is_allowed(self):
        prepare_organization(self.c)
        with self.assertRaises(AuthorizationDenied):
            self.c.service.create_organization(
                ALICE, PlatformScope(), replace(self.command, owner=BOB)
            )

    def test_missing_inactive_and_foreign_administrator_facts(self):
        for fact, failure in (
            (None, AuthorizationDenied),
            (AdministratorFact(ORG_A, ALICE, False), InvariantViolation),
            (AdministratorFact(ORG_B, BOB, True), ScopeMismatch),
        ):
            c = isolated()
            prepare_organization(c)
            c.memberships.administrators.clear()
            if fact is not None:
                c.memberships.administrators[ORG_A] = fact
            with self.subTest(fact=fact), self.assertRaises(failure):
                c.service.create_organization(ALICE, PlatformScope(), self.command)
            self.assertEqual(c.store.snapshot().organization_count, 0)

    def test_nonallow_and_unsupported_mandatory_obligations_deny(self):
        for decision in (
            Decision("deny"),
            Decision("not-applicable"),
            Decision("indeterminate"),
            Decision("evaluation-failure"),
            Decision("unknown"),
            Decision("allow", ("max-rows",)),
            Decision("allow", ("unknown-obligation",)),
        ):
            c = isolated()
            prepare_organization(c)
            c.policy.decisions[(ALICE, "organization.create", PlatformScope())] = decision
            with self.subTest(decision=decision), self.assertRaises(AuthorizationDenied):
                c.service.create_organization(ALICE, PlatformScope(), self.command)
            self.assertEqual(c.store.snapshot().organization_count, 0)

    def test_policy_dependency_failure_denies(self):
        prepare_organization(self.c)
        self.c.policy.fail = True
        with self.assertRaises(DependencyUnavailable):
            self.c.service.create_organization(ALICE, PlatformScope(), self.command)
        self.assertEqual(self.c.store.snapshot().organization_count, 0)

    def test_unexpected_and_malformed_policy_failures_deny(self):
        for response in (None, RuntimeError("synthetic failure")):
            c = isolated()
            prepare_organization(c)
            kwargs = (
                {"side_effect": response}
                if isinstance(response, Exception)
                else {"return_value": response}
            )
            with (
                patch.object(c.policy, "decide", **kwargs),
                self.assertRaises(DependencyUnavailable),
            ):
                c.service.create_organization(ALICE, PlatformScope(), self.command)
            self.assertEqual(c.store.snapshot().organization_count, 0)

    def test_missing_organization_policy_approval_denies(self):
        prepare_organization(self.c)
        self.c.policy.organization_approvals.clear()
        with self.assertRaises(AuthorizationDenied):
            self.c.service.create_organization(ALICE, PlatformScope(), self.command)

    def test_audit_default_and_outage_roll_back_every_staged_effect(self):
        prepare_organization(self.c)
        self.c.audit.available = False
        before = self.c.store.snapshot()
        with self.assertRaises(DependencyUnavailable):
            self.c.service.create_organization(ALICE, PlatformScope(), self.command)
        self.assertEqual(self.c.store.snapshot(), before)

    def test_unexpected_audit_failure_cannot_commit(self):
        prepare_organization(self.c)
        with (
            patch.object(self.c.audit, "require_available", side_effect=RuntimeError),
            self.assertRaises(DependencyUnavailable),
        ):
            self.c.service.create_organization(ALICE, PlatformScope(), self.command)
        self.assertEqual(self.c.store.snapshot().organization_count, 0)

    def test_audit_invalid_return_value_is_not_success(self):
        prepare_organization(self.c)
        with (
            patch.object(self.c.audit, "require_available", return_value=False),
            self.assertRaises(DependencyUnavailable),
        ):
            self.c.service.create_organization(ALICE, PlatformScope(), self.command)
        self.assertEqual(self.c.store.snapshot().organization_count, 0)

    def test_workspace_default_policy_denial_has_no_effect(self):
        org = create_organization(self.c)
        command = prepare_workspace(self.c, org)
        del self.c.policy.decisions[(ALICE, "workspace.create", OrganizationScope(ORG_A))]
        before = self.c.store.snapshot()
        with self.assertRaises(AuthorizationDenied):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)
        self.assertEqual(self.c.store.snapshot(), before)

    def test_secret_resolution_is_always_disabled(self):
        with self.assertRaises(AuthorizationDenied):
            self.c.secrets.resolve(OrganizationScope(ORG_A), "synthetic-reference")

    def test_scoped_positive_workspace_creation(self):
        org = create_organization(self.c)
        command = prepare_workspace(self.c, org)
        work = self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)
        self.assertEqual(work.organization_id, ORG_A)
        self.assertIsNone(work.settings.business_timezone)
        self.assertEqual(self.c.store.snapshot().workspace_count, 1)

    def test_missing_and_foreign_membership_deny(self):
        for foreign in (False, True):
            c = isolated()
            org = create_organization(c)
            command = prepare_workspace(c, org)
            c.memberships.facts.clear()
            if foreign:
                c.memberships.facts[(ORG_A, ALICE)] = MembershipFact(ORG_B, ALICE, True)
            with self.assertRaises(ScopeMismatch if foreign else AuthorizationDenied):
                c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)
            self.assertEqual(c.store.snapshot().workspace_count, 0)

    def test_owner_requires_separate_active_membership(self):
        org = create_organization(self.c)
        command = prepare_workspace(self.c, org, owner=BOB)
        del self.c.memberships.facts[(ORG_A, BOB)]
        with self.assertRaises(AuthorizationDenied):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)

    def test_unknown_owning_organization(self):
        command = prepare_workspace(self.c, organization())
        with self.assertRaises(MissingReference):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)

    def test_suspended_owning_organization(self):
        org = create_organization(self.c)
        with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            unit.organizations.save(org.suspend(org.version, AT), org.version)
            unit.register_audit_intent(
                AuditIntent(ALICE, ORG_A, "organization.suspend", ORG_A.value)
            )
            unit.commit()
        command = prepare_workspace(self.c, org.suspend(org.version, AT))
        with self.assertRaises(InvariantViolation):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)
        self.assertEqual(self.c.store.snapshot().workspace_count, 0)

    def test_unverified_policy_references_and_cross_scope_requests_deny(self):
        org = create_organization(self.c)
        command = prepare_workspace(self.c, org)
        self.c.policy.workspace_approvals.clear()
        with self.assertRaises(AuthorizationDenied):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)
        with self.assertRaises(ScopeMismatch):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_B), command)

    def test_audit_failure_rolls_back_workspace_creation(self):
        org = create_organization(self.c)
        command = prepare_workspace(self.c, org)
        before = self.c.store.snapshot()
        self.c.audit.available = False
        with self.assertRaises(DependencyUnavailable):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_A), command)
        self.assertEqual(self.c.store.snapshot(), before)

    def test_two_tenants_with_identical_display_names_are_isolated(self):
        org_a = create_organization(self.c)
        org_b = create_organization(self.c, ORG_B, BOB, BOB)
        a = self.c.service.create_workspace(
            ALICE, OrganizationScope(ORG_A), prepare_workspace(self.c, org_a, WS_A)
        )
        b = self.c.service.create_workspace(
            BOB, OrganizationScope(ORG_B), prepare_workspace(self.c, org_b, WS_B, BOB, BOB)
        )
        self.assertEqual(org_a.name, org_b.name)
        self.assertEqual(a.name, b.name)
        with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            with self.assertRaises(MissingReference):
                unit.workspaces.get(WS_B)
            self.assertEqual(unit.workspaces.get(WS_A).organization_id, ORG_A)
            with self.assertRaises(ScopeMismatch):
                unit.workspaces.add(b)
        with self.c.units.begin(OrganizationScope(ORG_B)) as unit:
            with self.assertRaises(ScopeMismatch):
                unit.organizations.add(org_a)
        # Even an explicitly allowed action is insufficient without matching membership.
        self.c.policy.decisions[(ALICE, "workspace.create", OrganizationScope(ORG_B))] = Decision(
            "allow"
        )
        command = replace(prepare_workspace(self.c, org_b, WS_B, BOB, BOB), owner=ALICE)
        with self.assertRaises(AuthorizationDenied):
            self.c.service.create_workspace(ALICE, OrganizationScope(ORG_B), command)


class MemoryUnitOfWorkTests(unittest.TestCase):
    def setUp(self):
        self.c = isolated()

    def test_missing_scope_is_not_platform_authority(self):
        for scope in (None, PlatformScope()):
            with self.assertRaises(ScopeMismatch):
                self.c.units.begin(scope)

    def test_duplicate_identifier_and_missing_reference(self):
        org = create_organization(self.c)
        with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            with self.assertRaises(ConcurrencyConflict):
                unit.organizations.add(org)
        with self.c.units.begin(OrganizationScope(ORG_B)) as unit:
            self.assertIsNone(unit.organizations.get())

    def test_implicit_and_explicit_rollback(self):
        for explicit in (False, True):
            with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
                unit.organizations.add(organization())
                if explicit:
                    unit.rollback()
            self.assertEqual(self.c.store.snapshot().organization_count, 0)

    def test_exception_rolls_back(self):
        with self.assertRaises(RuntimeError), self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            unit.organizations.add(organization())
            raise RuntimeError("synthetic")
        self.assertEqual(self.c.store.snapshot().organization_count, 0)

    def test_missing_initial_admin_or_audit_intent_prevents_commit(self):
        self.c.audit.available = True
        with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            unit.organizations.add(organization())
            with self.assertRaises(InvariantViolation):
                unit.commit()
            unit.register_initial_administrator(AdministratorFact(ORG_A, ALICE, True))
            with self.assertRaises(DependencyUnavailable):
                unit.commit()
        self.assertEqual(self.c.store.snapshot().organization_count, 0)

    def test_foreign_audit_intent_denied(self):
        with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            with self.assertRaises(ScopeMismatch):
                unit.register_audit_intent(AuditIntent(ALICE, ORG_B, "test", "synthetic"))

    def test_expected_version_conflict_and_no_ownership_mutation(self):
        org = create_organization(self.c)
        changed = org.change_settings(
            OrganizationSettings(BusinessTimezone("UTC"), "en-GB"), org.version, AT
        )
        with self.c.units.begin(OrganizationScope(ORG_A)) as unit:
            with self.assertRaises(ConcurrencyConflict):
                unit.organizations.save(changed, ConcurrencyVersion(3))
            with self.assertRaises(InvariantViolation):
                unit.organizations.save(replace(changed, owner=BOB), org.version)

    def test_stale_unit_cannot_overwrite_committed_state_or_append_audit(self):
        org = create_organization(self.c)
        settings = OrganizationSettings(BusinessTimezone("UTC"), "en-GB")
        changed = org.change_settings(settings, org.version, AT + timedelta(seconds=1))
        with self.c.units.begin(OrganizationScope(ORG_A)) as stale:
            stale.organizations.save(changed, org.version)
            stale.register_audit_intent(AuditIntent(ALICE, ORG_A, "organization.edit", ORG_A.value))
            with self.c.units.begin(OrganizationScope(ORG_A)) as fresh:
                fresh.organizations.save(changed, org.version)
                fresh.register_audit_intent(
                    AuditIntent(ALICE, ORG_A, "organization.edit", ORG_A.value)
                )
                fresh.commit()
            snapshot = self.c.store.snapshot()
            with self.assertRaises(ConcurrencyConflict):
                stale.commit()
            self.assertEqual(self.c.store.snapshot(), snapshot)


if __name__ == "__main__":
    unittest.main()
