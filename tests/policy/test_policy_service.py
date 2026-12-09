import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from eaag_application.identity.session_ports import SessionInput
from eaag_application.policy.service import IssuedDecision
from eaag_domain.context import ScopeSelector
from eaag_domain.errors import (
    AuthorizationDenied,
    ConcurrencyConflict,
    DependencyUnavailable,
    InvalidValue,
)
from eaag_domain.governance import Scope
from eaag_domain.policy import Effect, Expression, Facts, Obligation, PolicyRevision, ResourceFacts
from eaag_domain.values import ConcurrencyVersion, OrganizationId, ResourceReference, WorkspaceId
from eaag_policy_engine.administration import InMemoryPolicies
from policy_fixtures import attr, equality, fixture, issue, literal
from slice_fixtures import BOB


class PolicyServiceTests(unittest.TestCase):
    def test_explicit_known_candidate_condition_reuses_resolver_permissions(self):
        condition = Expression(
            "in", (literal("membership.manage"), attr("permissionIds", kind="string-list"))
        )
        f = fixture(conditions=(condition,))
        self.assertEqual(issue(f)[1].result.effect, Effect.ALLOW)
        f.c.state.assignments = ()
        self.assertNotEqual(issue(f)[1].result.effect, Effect.ALLOW)

    def test_unknown_or_wrong_scope_permission_literal_is_invalid_policy(self):
        for value in ("unknown.permission", "workspace.manage"):
            condition = Expression(
                "in", (literal(value), attr("permissionIds", kind="string-list"))
            )
            with self.assertRaises(InvalidValue):
                fixture(conditions=(condition,))

    def test_missing_required_facts_cannot_allow_via_not_exists(self):
        condition = Expression("not", children=(Expression("exists", (attr("organizationId"),)),))
        f = fixture(conditions=(condition,))
        with patch.object(f.service, "facts", return_value=Facts(())):
            self.assert_blocked(f, issue(f)[0], Effect.INDETERMINATE, "missing-required-facts")

    def test_expired_authentication_denies_before_evaluation(self):
        f = fixture()
        f.c.clock.value = f.c.state.session.valid_until
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "authorization-input-unavailable")

    def test_unexpected_information_adapter_error_is_not_an_ordinary_denial(self):
        f = fixture()
        with patch.object(f.information, "resolve", side_effect=RuntimeError("synthetic-canary")):
            with self.assertRaises(RuntimeError):
                issue(f)
        self.assertEqual(f.operation.invocations, 0)

    def test_delegation_has_no_supported_invocation_api(self):
        f = fixture()
        with self.assertRaises(TypeError):
            f.service.evaluate(f.c.proof, f.request, delegation={"subject": "other"})
        self.assertEqual(f.operation.invocations, 0)

    def assert_blocked(self, f, handle, effect, reason):
        before = f.operation.invocations
        decision = f.service.inspect(handle)
        self.assertEqual((decision.result.effect, decision.result.reason), (effect, reason))
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, before)
        self.assertEqual(f.audit.events[-1][-1], "evaluation")

    def test_isolated_allow_reaches_only_synthetic_operation(self):
        f = fixture(conditions=(equality(value="org-a"),))
        handle, decision = issue(f)
        self.assertEqual(decision.result.effect, Effect.ALLOW)
        self.assertEqual(f.service.enforce(handle, f.c.proof, f.request), (1,))
        self.assertEqual(f.operation.invocations, 1)
        self.assertEqual([e[-1] for e in f.audit.events], ["evaluation", "enforcement"])

    def test_explicit_deny_blocks_even_with_rbac_candidates(self):
        f = fixture(effect="deny")
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "explicit-deny")

    def test_candidates_alone_do_not_allow(self):
        f = fixture(conditions=(equality(value="different"),))
        self.assert_blocked(f, issue(f)[0], Effect.NOT_APPLICABLE, "no-scoped-permit")

    def test_policy_permit_without_current_permission_denies(self):
        f = fixture()
        f.c.state.assignments = ()
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "missing-permission")

    def test_empty_policy_set_is_default_nonallow(self):
        f = fixture()
        f.service.policies = InMemoryPolicies(())
        f.request = replace(f.request, policies=())
        self.assert_blocked(f, issue(f)[0], Effect.NOT_APPLICABLE, "no-applicable-policy")

    def test_nonmatching_subject_resource_action_is_not_applicable(self):
        for field, value in (
            ("subjects", ("other",)),
            ("resources", ("other",)),
            ("actions", ("role.edit",)),
        ):
            f = fixture()
            rule = replace(f.rule, **{field: value})
            revision = replace(f.revision, definition=replace(f.definition, rules=(rule,)))
            f.service.policies = InMemoryPolicies((revision,))
            self.assert_blocked(f, issue(f)[0], Effect.NOT_APPLICABLE, "no-scoped-permit")

    def test_analytics_action_without_catalogue_mapping_denies(self):
        f = fixture()
        f.request = replace(f.request, action="query.execute")
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "unsupported-action")

    def test_missing_attribute_under_negation_blocks_allow(self):
        f = fixture(conditions=(Expression("not", children=(equality("workspaceId", "ws-a"),)),))
        self.assert_blocked(f, issue(f)[0], Effect.INDETERMINATE, "missing-required-facts")

    def test_explicit_deny_precedes_single_permit(self):
        base = fixture()
        permit = base.rule
        deny = replace(permit, rule_id="rule-deny", effect="deny")
        f = fixture(rules=(permit, deny))
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "explicit-deny")

    def test_unknown_applicable_condition_prevents_other_permit(self):
        base = fixture()
        unknown = replace(
            base.rule, rule_id="unknown-rule", conditions=(equality("workspaceId", "ws-a"),)
        )
        f = fixture(rules=(base.rule, unknown))
        self.assert_blocked(f, issue(f)[0], Effect.INDETERMINATE, "missing-required-facts")

    def test_multiple_permit_composition_is_not_invented(self):
        base = fixture()
        f = fixture(rules=(base.rule, replace(base.rule, rule_id="other-rule")))
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "unsupported-grant-composition")

    def test_reordered_equivalent_rules_produce_same_semantics(self):
        base = fixture()
        deny = replace(base.rule, rule_id="deny-rule", effect="deny")
        left, right = fixture(rules=(base.rule, deny)), fixture(rules=(deny, base.rule))
        self.assertEqual(issue(left)[1].result, issue(right)[1].result)

    def test_multiple_revisions_fail_closed_without_proposed_combiner(self):
        f = fixture()
        other = PolicyRevision(
            replace(f.definition, policy_id="other-policy"), ResourceReference("other-policy", "v1")
        )
        source = InMemoryPolicies((f.revision, other))
        f.service.policies = source
        f.request = replace(f.request, policies=source.required_references)
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "unsupported-policy-composition")

    def test_callers_cannot_omit_configured_constraints(self):
        f = fixture()
        f.request = replace(f.request, policies=())
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "authorization-input-unavailable")

    def test_duplicate_revision_and_invalid_reference_rejected(self):
        f = fixture()
        with self.assertRaises(InvalidValue):
            InMemoryPolicies((f.revision, f.revision))
        f.request = replace(f.request, policies=(ResourceReference("missing", "v1"),))
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "authorization-input-unavailable")

    def test_foreign_organization_policy_cannot_allow(self):
        f = fixture()
        foreign = Scope("organization", OrganizationId("foreign"))
        revision = replace(f.revision, definition=replace(f.definition, scope=foreign))
        f.service.policies = InMemoryPolicies((revision,))
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "policy-scope-mismatch")

    def test_sibling_workspace_policy_cannot_allow(self):
        f = fixture(workspace=True)
        sibling = Scope("workspace", f.scope.organization_id, WorkspaceId("sibling"))
        revision = replace(f.revision, definition=replace(f.definition, scope=sibling))
        f.service.policies = InMemoryPolicies((revision,))
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "policy-scope-mismatch")

    def test_workspace_positive_requires_independent_membership(self):
        f = fixture(workspace=True)
        handle, decision = issue(f)
        self.assertEqual(decision.result.effect, Effect.ALLOW)
        self.assertEqual(f.service.enforce(handle, f.c.proof, f.request), (1,))
        state = f.c.state.memberships[f.scope]
        f.c.state.memberships[f.scope] = replace(state, workspace=None)
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "authorization-input-unavailable")

    def test_organization_candidates_not_inherited_into_workspace(self):
        f = fixture(workspace=True)
        f.c.state.assignments = tuple(a for a in f.c.state.assignments if a.scope != f.scope)
        self.assert_blocked(f, issue(f)[0], Effect.DENY, "missing-permission")

    def test_foreign_resource_and_missing_resource_block(self):
        for resources in (
            (),
            (
                ResourceFacts(
                    fixture().request.resource,
                    Scope("organization", OrganizationId("foreign")),
                    "synthetic",
                ),
            ),
        ):
            f = fixture()
            f.resources.resources = resources
            self.assert_blocked(f, issue(f)[0], Effect.DENY, "authorization-input-unavailable")

    def test_unissued_serialized_or_manually_resolved_context_cannot_authenticate(self):
        for value in (
            SessionInput(),
            {"isAdmin": True},
            fixture().c.state.session.identity,
            object(),
        ):
            f = fixture()
            handle = f.service.evaluate(value, f.request)
            self.assertEqual(f.service.inspect(handle).result.effect, Effect.DENY)
            self.assertEqual(f.operation.invocations, 0)
        f = fixture()
        context = f.c.resolver.resolve(
            f.c.proof, ScopeSelector(f.scope), request_id="req", correlation_id="corr"
        )
        handle = f.service.evaluate(context, f.request)
        self.assertEqual(f.service.inspect(handle).result.effect, Effect.DENY)

    def test_client_attribute_injection_has_no_api(self):
        f = fixture()
        with self.assertRaises(TypeError):
            f.service.evaluate(f.c.proof, f.request, trusted_attributes={"isAdmin": True})
        self.assertEqual(f.operation.invocations, 0)

    def test_disabled_principal_and_revoked_session_block(self):
        for field in ("principal_active", "session_active"):
            f = fixture()
            setattr(f.c.state, field, False)
            self.assert_blocked(f, issue(f)[0], Effect.DENY, "authorization-input-unavailable")

    def test_dependency_outage_is_failure_not_ordinary_deny(self):
        f = fixture()
        with patch.object(f.information, "resolve", side_effect=DependencyUnavailable("private")):
            self.assert_blocked(f, issue(f)[0], Effect.FAILURE, "dependency-unavailable")

    def test_invalid_facts_are_indeterminate(self):
        f = fixture()
        with patch.object(f.resources, "resolve", side_effect=InvalidValue("private")):
            self.assert_blocked(f, issue(f)[0], Effect.INDETERMINATE, "invalid-policy-or-facts")

    def test_unexpected_evaluator_error_is_sanitized_failure(self):
        f = fixture()
        with patch.object(f.evaluator, "evaluate", side_effect=RuntimeError("private-canary")):
            handle, decision = issue(f)
            self.assertNotIn("private-canary", repr(decision))
            self.assert_blocked(f, handle, Effect.FAILURE, "evaluator-failure")

    def test_invalid_evaluator_response_is_failure(self):
        f = fixture()
        with patch.object(f.evaluator, "evaluate", return_value={"effect": "allow"}):
            self.assert_blocked(f, issue(f)[0], Effect.FAILURE, "evaluator-failure")

    def test_audit_failure_prevents_decision_issuance(self):
        f = fixture()
        f.audit.available = False
        with self.assertRaisesRegex(DependencyUnavailable, "Mandatory policy audit"):
            issue(f)
        self.assertEqual(f.operation.invocations, 0)


class EnforcementTests(unittest.TestCase):
    def test_outstanding_local_handles_are_bounded(self):
        f = fixture()
        handles = [issue(f)[0] for _ in range(128)]
        with self.assertRaises(DependencyUnavailable):
            issue(f)
        f.service.enforce(handles[0], f.c.proof, f.request)
        self.assertEqual(issue(f)[1].result.effect, Effect.ALLOW)

    def test_actor_subject_substitution_after_issuance_rejects(self):
        f = fixture()
        handle, _ = issue(f)
        old = f.c.state.session
        f.c.state.session = replace(
            old,
            identity=replace(
                old.identity,
                principal=BOB,
                authentication=replace(old.identity.authentication, subject=BOB.principal_id),
            ),
        )
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_workspace_scope_and_resource_revision_substitution_reject(self):
        for changes in (
            {"scope": Scope("workspace", fixture().scope.organization_id, WorkspaceId("other"))},
            {"resource": ResourceReference("synthetic-resource", "v2")},
        ):
            f = fixture(workspace=True)
            handle, _ = issue(f)
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, replace(f.request, **changes))
            self.assertEqual(f.operation.invocations, 0)

    def test_audit_delay_cannot_extend_decision_expiration(self):
        f = fixture()
        handle, decision = issue(f)
        original = f.audit.record

        def delayed(*args):
            result = original(*args)
            f.c.clock.value = decision.expires_at
            return result

        with patch.object(f.audit, "record", side_effect=delayed):
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_opaque_unissued_and_foreign_handles_reject(self):
        f = fixture()
        other = fixture()
        for value in (IssuedDecision(), {"effect": "allow"}, issue(other)[0], issue(other)[1]):
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(value, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_single_use_handle_cannot_replay(self):
        f = fixture()
        handle, _ = issue(f)
        f.service.enforce(handle, f.c.proof, f.request)
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 1)

    def test_binding_changes_and_equal_request_clone_reject(self):
        for change in (
            {},
            {"action": "role.edit"},
            {"request_id": "other"},
            {"correlation_id": "other"},
            {"resource": ResourceReference("other", "v1")},
            {"policies": (ResourceReference("other", "v1"),)},
            {"scope": Scope("organization", OrganizationId("foreign"))},
        ):
            f = fixture()
            handle, _ = issue(f)
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, replace(f.request, **change))
            self.assertEqual(f.operation.invocations, 0)

    def test_authentication_binding_cannot_be_substituted(self):
        f = fixture()
        handle, _ = issue(f)
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, fixture().c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_expired_decision_cannot_execute(self):
        f = fixture()
        handle, decision = issue(f)
        f.c.clock.value = decision.expires_at
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_revocation_between_evaluation_and_enforcement(self):
        for field in ("session_active", "principal_active"):
            f = fixture()
            handle, _ = issue(f)
            setattr(f.c.state, field, False)
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, f.request)
            self.assertEqual(f.operation.invocations, 0)

    def test_membership_revocation_between_evaluation_and_enforcement(self):
        f = fixture()
        handle, _ = issue(f)
        facts = f.c.state.memberships[f.scope]
        f.c.state.memberships[f.scope] = replace(
            facts, organization=facts.organization.revoke(facts.organization.version)
        )
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_role_assignment_change_between_evaluation_and_enforcement(self):
        f = fixture()
        handle, _ = issue(f)
        f.c.state.assignments = ()
        with self.assertRaises(ConcurrencyConflict):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_principal_substitution_and_version_change_reject(self):
        f = fixture()
        handle, _ = issue(f)
        f.c.state.session = replace(f.c.state.session, principal_version=ConcurrencyVersion(2))
        with self.assertRaises(ConcurrencyConflict):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_policy_revocation_and_resource_change_reject(self):
        for kind in ("policy", "resource"):
            f = fixture()
            handle, _ = issue(f)
            if kind == "policy":
                f.source.revoke_for_test(f.revision.reference)
            else:
                f.resources.resources = (
                    replace(f.resources.resources[0], classification="changed"),
                )
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, f.request)
            self.assertEqual(f.operation.invocations, 0)

    def test_enforcement_audit_failure_blocks_operation(self):
        f = fixture()
        handle, _ = issue(f)
        f.audit.available = False
        with self.assertRaises(DependencyUnavailable):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_revalidation_does_not_extend_original_decision_expiry(self):
        f = fixture()
        handle, decision = issue(f)
        f.c.clock.value += timedelta(seconds=1)
        f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(decision.expires_at, decision.evaluated_at + timedelta(seconds=30))

    def test_valid_max_rows_preserved_and_enforced(self):
        scope = fixture().scope
        obligation = Obligation("max-rows", 1, scope)
        f = fixture(obligations=(obligation,))
        handle, decision = issue(f)
        self.assertEqual(decision.result.obligations, (obligation,))
        self.assertEqual(f.service.enforce(handle, f.c.proof, f.request), (1,))

    def test_max_rows_blocks_before_synthetic_invocation(self):
        f = fixture(obligations=(Obligation("max-rows", 1, fixture().scope),))
        f.operation.rows = (1, 2)
        handle, decision = issue(f)
        self.assertEqual(decision.result.effect, Effect.ALLOW)
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_capability_missing_or_lost_blocks(self):
        for lose_after_issue in (False, True):
            f = fixture(obligations=(Obligation("max-rows", 1, fixture().scope),))
            if not lose_after_issue:
                f.operation.max_rows_capable = False
            handle, decision = issue(f)
            f.operation.max_rows_capable = False
            if not lose_after_issue:
                self.assertEqual(decision.result.reason, "unsupported-obligation")
                self.assertTrue(decision.result.obligations)
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, f.request)
            self.assertEqual(f.operation.invocations, 0)

    def test_unsupported_enforcement_point_fails_closed(self):
        f = fixture(obligations=(Obligation("max-rows", 1, fixture().scope, ("query-runtime",)),))
        handle, decision = issue(f)
        self.assertEqual(decision.result.reason, "unsupported-obligation")
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)
