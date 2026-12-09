"""Substantive domain/application/parity cases; synthetic provenance is always explicit."""

import json
import unittest
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from context_fixtures import fixture
from eaag_application.context.mapping import tenant_context_contract
from eaag_application.context.service import ContextResolver, DenyDelegation
from eaag_application.identity.session_ports import SessionInput
from eaag_domain.context import FactOrigin, ScopeSelector
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
)
from eaag_domain.governance import Scope
from eaag_domain.organizations import MembershipStatus
from eaag_domain.values import (
    ConcurrencyVersion,
    OrganizationId,
    PrincipalReference,
    PrincipalType,
    WorkspaceId,
)
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from slice_fixtures import ALICE, AT, BOB, ORG_A


class ContextTests(unittest.TestCase):
    def test_workspace_versions_and_membership_versions_are_revalidated(self):
        for kind in ("workspace", "workspace-membership"):
            self.f = fixture()
            old = self.resolve(self.f.wsscope)
            m = self.f.state.memberships[self.f.wsscope]
            if kind == "workspace":
                self.change_membership(
                    self.f.wsscope,
                    eligibility=replace(m.eligibility, workspace_version=ConcurrencyVersion(2)),
                )
            else:
                self.change_membership(
                    self.f.wsscope, workspace=replace(m.workspace, version=ConcurrencyVersion(2))
                )
            with self.assertRaises(ConcurrencyConflict):
                self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.wsscope))

    def test_missing_authentication_and_membership_facts_fail_closed(self):
        for method in ("authentication", "membership"):
            with patch("context_fixtures.SyntheticSnapshot." + method, return_value=None):
                with self.assertRaises(DependencyUnavailable):
                    self.resolve()

    def test_incomplete_or_stale_candidate_envelope_denies(self):
        from eaag_application.governance.ports import CandidatePermissions

        candidate = CandidatePermissions(ALICE, self.f.orgscope, frozenset(), (), (), (1,), AT)
        for bad in (
            replace(candidate, evaluated_at=AT - timedelta(seconds=1)),
            replace(candidate, status="allow"),
            replace(candidate, memberships=()),
        ):
            with patch("context_fixtures.SyntheticSnapshot.candidates", return_value=bad):
                with self.assertRaises(AuthorizationDenied):
                    self.resolve()

    def setUp(self):
        self.f = fixture()

    def resolve(self, scope=None, **kwargs):
        return self.f.resolver.resolve(
            self.f.proof,
            ScopeSelector(scope or self.f.orgscope),
            request_id="request-test",
            correlation_id="correlation-test",
            **kwargs,
        )

    def change_membership(self, scope, **kwargs):
        old = self.f.state.memberships[scope]
        self.f.state.memberships[scope] = replace(old, **kwargs)

    def test_organization_candidates_are_not_policy_allow(self):
        result = self.resolve()
        self.assertEqual(result.permissions, frozenset({"membership.manage"}))
        self.assertEqual(result.origin, FactOrigin.SYNTHETIC)
        self.assertFalse(
            any(hasattr(result, name) for name in ("allow", "is_authorized", "can_execute"))
        )
        self.assertEqual(self.f.store.entered, self.f.store.closed)

    def test_workspace_has_only_exact_workspace_candidates(self):
        result = self.resolve(self.f.wsscope)
        self.assertEqual(result.permissions, frozenset({"workspace.manage"}))
        self.assertNotIn("membership.manage", result.permissions)

    def test_missing_platform_and_resource_scope_deny(self):
        for value in (
            {},
            {"type": "organization"},
            {"type": "workspace", "organizationId": ORG_A.value},
            {"type": "platform", "organizationId": ORG_A.value},
            {"type": "resource"},
        ):
            with self.subTest(value=value), self.assertRaises(InvalidValue):
                ScopeSelector.parse(value)
        with self.assertRaises(AuthorizationDenied):
            self.resolve(Scope("platform"))

    def test_forged_selector_fields_reject(self):
        for field in (
            "principal",
            "roles",
            "permissions",
            "membershipStatus",
            "isAdmin",
            "authenticationContext",
            "versions",
            "resolvedAt",
            "effectiveSubject",
        ):
            with self.subTest(field=field), self.assertRaises(InvalidValue):
                ScopeSelector.parse(
                    {"type": "organization", "organizationId": ORG_A.value, field: "forged"}
                )

    def test_identifier_input_parity_rejects_normalization(self):
        for value in ("ORG-A", " org-a", "org-a ", "org-a\n", "org-a\r\n", "org-a\u2028", None):
            with self.subTest(value=value), self.assertRaises(InvalidValue):
                ScopeSelector.parse({"type": "organization", "organizationId": value})

    def test_opaque_unissued_and_serialized_identity_deny(self):
        for value in (
            ALICE,
            SessionInput(),
            {"principalId": ALICE.principal_id},
            self.f.state.session.identity,
        ):
            with self.subTest(kind=type(value).__name__), self.assertRaises(AuthorizationDenied):
                self.f.resolver.resolve(
                    value, ScopeSelector(self.f.orgscope), request_id="req", correlation_id="corr"
                )

    def test_all_unsupported_principal_types_deny(self):
        for kind in PrincipalType:
            if kind is PrincipalType.HUMAN_USER:
                continue
            old = self.f.state.session
            self.f.state.session = replace(
                old,
                identity=replace(
                    old.identity, principal=PrincipalReference(ALICE.principal_id, kind)
                ),
            )
            with self.subTest(kind=kind), self.assertRaises(AuthorizationDenied):
                self.resolve()

    def test_oidc_or_forged_assurance_deny(self):
        old = self.f.state.session
        for methods, strength, issuer in (
            (("oidc",), "multi-factor", "provider"),
            (("password",), "multi-factor", "eaag-local-isolated"),
        ):
            self.f.state.session = replace(
                old,
                identity=replace(
                    old.identity,
                    authentication=replace(
                        old.identity.authentication,
                        methods=methods,
                        strength=strength,
                        issuer=issuer,
                    ),
                ),
            )
            with self.assertRaises(AuthorizationDenied):
                self.resolve()

    def test_authentication_subject_mismatch_deny(self):
        old = self.f.state.session
        self.f.state.session = replace(old, identity=replace(old.identity, principal=BOB))
        with self.assertRaises(AuthorizationDenied):
            self.resolve()

    def test_disabled_principal_and_revoked_session_deny(self):
        self.f.state.principal_active = False
        with self.assertRaises(AuthorizationDenied):
            self.resolve()
        self.f.state.principal_active = True
        self.f.state.session_active = False
        with self.assertRaises(AuthorizationDenied):
            self.resolve()

    def test_unknown_organization_and_foreign_workspace_deny(self):
        for scope in (
            Scope("organization", OrganizationId("foreign")),
            Scope("workspace", ORG_A, WorkspaceId("foreign")),
        ):
            with self.assertRaises(AuthorizationDenied):
                self.resolve(scope)

    def test_suspended_organization_and_archived_workspace_deny(self):
        for scope in (self.f.orgscope, self.f.wsscope):
            old = self.f.state.memberships[scope]
            self.change_membership(scope, eligibility=replace(old.eligibility, active=False))
            with self.assertRaises(AuthorizationDenied):
                self.resolve(scope)

    def test_workspace_ownership_mismatch_deny(self):
        old = self.f.state.memberships[self.f.wsscope]
        self.change_membership(
            self.f.wsscope,
            eligibility=replace(old.eligibility, organization_id=OrganizationId("foreign")),
        )
        with self.assertRaises(AuthorizationDenied):
            self.resolve(self.f.wsscope)

    def test_missing_organization_membership_deny(self):
        del self.f.state.memberships[self.f.orgscope]
        with self.assertRaises(AuthorizationDenied):
            self.resolve()

    def test_revoked_organization_blocks_retained_workspace_membership(self):
        old = self.f.state.memberships[self.f.wsscope]
        self.change_membership(
            self.f.wsscope, organization=old.organization.revoke(old.organization.version)
        )
        self.assertEqual(old.workspace.status, MembershipStatus.ACTIVE)
        with self.assertRaises(AuthorizationDenied):
            self.resolve(self.f.wsscope)

    def test_missing_or_revoked_workspace_membership_deny(self):
        old = self.f.state.memberships[self.f.wsscope]
        for workspace in (None, old.workspace.revoke(old.workspace.version)):
            self.change_membership(self.f.wsscope, workspace=workspace)
            with self.assertRaises(AuthorizationDenied):
                self.resolve(self.f.wsscope)

    def test_empty_permissions_valid_but_missing_candidates_not_valid(self):
        self.f.state.assignments = ()
        self.assertFalse(self.resolve().permissions)
        with patch("context_fixtures.SyntheticSnapshot.candidates", return_value=None):
            with self.assertRaises(DependencyUnavailable):
                self.resolve()

    def test_missing_role_and_unknown_permissions_fail_closed(self):
        self.f.state.roles = ()
        with self.assertRaises(AuthorizationDenied):
            self.resolve()
        with self.assertRaises(AuthorizationDenied):
            replace(fixture().state.roles[0], permissions=("unknown.permission",))

    def test_immutable_context_collections(self):
        result = self.resolve()
        with self.assertRaises(FrozenInstanceError):
            result.permissions = frozenset()
        with self.assertRaises(AttributeError):
            result.permissions.add("role.manage")
        with self.assertRaises(InvalidValue):
            replace(result, permissions={"membership.manage"})
        with self.assertRaises(InvalidValue):
            replace(result, versions=list(result.versions))

    def test_invalid_freshness_order_and_utc_deny(self):
        result = self.resolve()
        for values in (
            {"expires_at": AT},
            {"resolved_at": AT + timedelta(days=1)},
            {"authentication_valid_until": AT + timedelta(days=1)},
            {"resolved_at": datetime(2026, 1, 1)},
        ):
            with self.assertRaises(InvalidValue):
                replace(result, **values)

    def test_exact_context_expiration_boundary(self):
        result = self.resolve()
        result.require_current_time(result.expires_at - timedelta(microseconds=1))
        for value in (result.expires_at, result.expires_at + timedelta(seconds=1)):
            with self.assertRaises(AuthorizationDenied):
                result.require_current_time(value)

    def test_idle_and_absolute_authentication_expiry_cap_context(self):
        old = self.f.state.session
        self.f.state.session = replace(old, valid_until=AT + timedelta(seconds=5))
        result = self.resolve()
        self.assertEqual(result.expires_at, self.f.state.session.valid_until)
        self.f.clock.value = result.expires_at
        with self.assertRaises(AuthorizationDenied):
            self.resolve()

    def test_future_authentication_and_backwards_clock_deny(self):
        old = self.f.state.session
        self.f.state.session = replace(
            old,
            identity=replace(
                old.identity,
                authentication=replace(
                    old.identity.authentication, authenticated_at=AT + timedelta(seconds=1)
                ),
            ),
        )
        with self.assertRaises(AuthorizationDenied):
            self.resolve()
        self.f = fixture()
        result = self.resolve()
        with self.assertRaises(AuthorizationDenied):
            result.require_current_time(AT - timedelta(seconds=1))

    def test_lifetime_configuration_is_bounded(self):
        for value in (0, 61, True, 1.5):
            with self.assertRaises(InvalidValue):
                ContextResolver(
                    self.f.store,
                    self.f.clock,
                    self.f.tokens,
                    DenyDelegation(),
                    lifetime_seconds=value,
                )

    def test_revalidation_is_fresh_and_has_new_reference(self):
        old = self.resolve()
        self.f.clock.value = AT + timedelta(seconds=1)
        new = self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))
        self.assertNotEqual(
            old.authorization_context_reference, new.authorization_context_reference
        )
        self.assertEqual(old.versions, new.versions)

    def test_principal_session_and_membership_revocation_revalidation(self):
        for field in ("principal_active", "session_active"):
            self.f = fixture()
            old = self.resolve()
            setattr(self.f.state, field, False)
            with self.assertRaises(AuthorizationDenied):
                self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))
        self.f = fixture()
        old = self.resolve()
        m = self.f.state.memberships[self.f.orgscope]
        self.change_membership(
            self.f.orgscope, organization=m.organization.revoke(m.organization.version)
        )
        with self.assertRaises(AuthorizationDenied):
            self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))

    def test_role_assignment_and_permission_changes_are_stale(self):
        for operation in ("assignment", "role"):
            self.f = fixture()
            old = self.resolve()
            if operation == "assignment":
                self.f.state.assignments = tuple(
                    a.revoke(a.version) for a in self.f.state.assignments
                )
            else:
                self.f.state.roles = (
                    self.f.state.roles[0].change(("role.manage",), ConcurrencyVersion(1)),
                    self.f.state.roles[1],
                )
            with self.assertRaises(ConcurrencyConflict):
                self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))

    def test_all_authoritative_version_changes_are_stale(self):
        for changed in ("principal", "organization", "membership", "credential"):
            self.f = fixture()
            old = self.resolve()
            s = self.f.state.session
            m = self.f.state.memberships[self.f.orgscope]
            if changed == "principal":
                self.f.state.session = replace(s, principal_version=ConcurrencyVersion(2))
            elif changed == "credential":
                self.f.state.session = replace(s, credential_version=ConcurrencyVersion(2))
            elif changed == "organization":
                self.change_membership(
                    self.f.orgscope,
                    eligibility=replace(m.eligibility, organization_version=ConcurrencyVersion(2)),
                )
            else:
                self.change_membership(
                    self.f.orgscope,
                    organization=replace(m.organization, version=ConcurrencyVersion(2)),
                )
            with self.assertRaises(ConcurrencyConflict):
                self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))

    def test_provider_failure_never_reuses_old_context(self):
        old = self.resolve()
        with patch.object(
            self.f.store, "begin", side_effect=RuntimeError("sensitive provider detail")
        ):
            with self.assertRaises(DependencyUnavailable) as failure:
                self.resolve()
            self.assertNotIn("sensitive", str(failure.exception))
            with self.assertRaises(DependencyUnavailable):
                self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))

    def test_scope_and_principal_substitution_revalidation_rejects(self):
        old = self.resolve()
        with self.assertRaises(AuthorizationDenied):
            self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.wsscope))
        s = self.f.state.session
        self.f.state.session = replace(
            s,
            identity=replace(
                s.identity,
                principal=BOB,
                authentication=replace(s.identity.authentication, subject=BOB.principal_id),
            ),
        )
        with self.assertRaises(AuthorizationDenied):
            self.f.resolver.revalidate(self.f.proof, old, ScopeSelector(self.f.orgscope))

    def test_delegation_denies_even_if_adapter_returns(self):
        for value in (
            {"subject": BOB.principal_id},
            "unverified",
            {"expiresAt": "past", "revoked": True},
        ):
            with self.assertRaises(AuthorizationDenied):
                self.resolve(delegation=value)
        with patch.object(self.f.resolver.delegation, "require_unsupported", return_value=None):
            with self.assertRaises(AuthorizationDenied):
                self.resolve(delegation={})

    def test_canonical_contract_mapping_excludes_private_evidence(self):
        root = Path(__file__).resolve().parents[2]
        schema = json.loads((root / "schemas/platform/foundation.schema.json").read_text())
        registry = Registry().with_resource(schema["$id"], Resource.from_contents(schema))
        for scope in (self.f.orgscope, self.f.wsscope):
            mapped = tenant_context_contract(self.resolve(scope))
            Draft202012Validator(
                {"$ref": schema["$id"] + "#/$defs/TenantContext"}, registry=registry
            ).validate(mapped)
            self.assertFalse(
                {"permissions", "versions", "origin", "expiresAt", "digest", "token", "allow"}
                & mapped.keys()
            )
        for name in ("TenantContext.json", "invalid-TenantContext.json"):
            data = json.loads((root / "examples/platform" / name).read_text())
            validator = Draft202012Validator(
                {"$ref": schema["$id"] + "#/$defs/TenantContext"}, registry=registry
            )
            self.assertEqual(validator.is_valid(data), not name.startswith("invalid"))
