"""D01–D08: explicit complete selection, positive constraints, restrictive limits and local PEP."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from itertools import permutations
from threading import Barrier
from unittest.mock import patch

from eaag_control_plane.policy_test import compose_selection_policy_test
from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.policy import (
    ActionDeclaration,
    ConstraintRevision,
    Effect,
    Evaluation,
    Expression,
    GrantPolicy,
    LimitContribution,
    Obligation,
    PolicySelection,
    PolicyTarget,
    compose_obligations,
    existing_actions,
)
from eaag_domain.values import OrganizationId, ResourceReference, WorkspaceId
from eaag_policy_engine.administration import PlannedPolicies
from eaag_policy_engine.mapping import decision_contract
from policy_fixtures import attr, fixture, issue, literal


def yes():
    return Expression("eq", (literal("same"), literal("same")))


def planned(workspace=False, constraints=(), grant=True):
    f = fixture(workspace=workspace)
    f.target = PolicyTarget(f.scope, f.request.action, f.request.resource)
    policies = (GrantPolicy(f.revision, f.target),) if grant else ()
    policies += constraints
    f.selection = PolicySelection(
        ResourceReference("fixture-selection", "v1"),
        f.target,
        tuple(p.reference for p in policies),
        policies,
    )
    f.source = PlannedPolicies(f.selection)
    f.service.policies = f.source
    f.request = replace(f.request, policies=f.source.required_references)
    return f


def constraint(f, name="constraint-one", requirements=None, limit=None, owner_scope=None):
    return ConstraintRevision(
        ResourceReference(name, "v1"),
        owner_scope or f.scope,
        f.definition.owner,
        f.target,
        (yes(),) if requirements is None else requirements,
        () if limit is None else (Obligation("max-rows", limit, f.scope),),
    )


def install(f, policies, required=None):
    selection = replace(
        f.selection,
        policies=tuple(policies),
        required=tuple(p.reference for p in policies) if required is None else required,
    )
    f.source = PlannedPolicies(selection)
    f.service.policies = f.source
    f.request = replace(f.request, policies=f.source.required_references)
    return f


class CombiningTests(unittest.TestCase):
    def test_complete_empty_set_has_no_grant(self):
        f = planned(grant=False)
        self.assertEqual(issue(f)[1].result.effect, Effect.NOT_APPLICABLE)

    def test_constraint_satisfaction_alone_cannot_authorize(self):
        f = planned(grant=False)
        install(f, (constraint(f),))
        handle, d = issue(f)
        self.assertEqual(d.result.effect, Effect.NOT_APPLICABLE)
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_grant_without_restrictions_reaches_synthetic_operation(self):
        f = planned()
        handle, d = issue(f)
        self.assertEqual(d.result.effect, Effect.ALLOW)
        self.assertEqual(f.service.enforce(handle, f.c.proof, f.request), (1,))

    def test_explicit_organization_constraint_restricts_workspace_grant(self):
        f = planned(workspace=True)
        org = Scope("organization", f.scope.organization_id)
        install(f, f.selection.policies + (constraint(f, limit=1, owner_scope=org),))
        handle, d = issue(f)
        self.assertEqual(d.result.effect, Effect.ALLOW)
        self.assertEqual(d.result.obligations[0].value, 1)
        self.assertEqual(f.service.enforce(handle, f.c.proof, f.request), (1,))

    def test_violated_higher_level_constraint_blocks_narrower_grant(self):
        f = planned(workspace=True)
        org = Scope("organization", f.scope.organization_id)
        false = Expression("ne", (literal("same"), literal("same")))
        install(f, f.selection.policies + (constraint(f, requirements=(false,), owner_scope=org),))
        handle, d = issue(f)
        self.assertEqual((d.result.effect, d.result.reason), (Effect.DENY, "selection-denied"))
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_indeterminate_mandatory_constraint_blocks_grant(self):
        f = planned()
        unknown = Expression("eq", (attr("workspaceId"), literal("missing")))
        install(f, f.selection.policies + (constraint(f, requirements=(unknown,)),))
        self.assertEqual(issue(f)[1].result.effect, Effect.INDETERMINATE)

    def test_positive_requirement_cannot_be_omitted_or_reclassified(self):
        f = planned()
        for changes in ({"requirements": ()}, {"category": "grant"}, {"category": "unknown"}):
            with self.assertRaises(InvalidValue):
                replace(constraint(f), **changes)
        with self.assertRaises(InvalidValue):
            replace(f.selection.policies[0], category="constraint")

    def test_missing_revision_is_incomplete_not_empty(self):
        f = planned()
        missing = constraint(f).reference
        install(f, f.selection.policies, required=(f.revision.reference, missing))
        handle, d = issue(f)
        self.assertEqual(
            (d.result.effect, d.result.reason), (Effect.INDETERMINATE, "selection-incomplete")
        )
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_caller_cannot_assert_completeness_or_omit_restriction(self):
        f = planned()
        install(f, f.selection.policies + (constraint(f),))
        with self.assertRaises(TypeError):
            replace(f.selection, complete=True)
        f.request = replace(f.request, policies=(f.revision.reference,))
        self.assertEqual(issue(f)[1].result.effect, Effect.DENY)

    def test_unavailable_source_is_failure_not_no_policy(self):
        f = planned()
        f.source.available = False
        self.assertEqual(issue(f)[1].result.effect, Effect.FAILURE)

    def test_multiple_grants_and_constraints_combine_deterministically(self):
        f = planned()
        other = replace(
            f.revision,
            reference=ResourceReference("grant-two", "v1"),
            definition=replace(f.definition, policy_id="grant-two"),
        )
        policies = f.selection.policies + (
            GrantPolicy(other, f.target),
            constraint(f, limit=3),
            constraint(f, "constraint-two", limit=1),
        )
        results = []
        for order in permutations(policies):
            install(f, order)
            results.append(issue(f)[1].result)
        self.assertTrue(all(result == results[0] for result in results))
        self.assertEqual(results[0].effect, Effect.ALLOW)
        self.assertEqual(results[0].obligations[0].value, 1)
        self.assertEqual(len(results[0].composition.contributions), 2)

    def test_explicit_deny_overrides_other_revision_permit(self):
        f = planned()
        deny = replace(
            f.revision,
            reference=ResourceReference("denial", "v1"),
            definition=replace(
                f.definition, policy_id="denial", rules=(replace(f.rule, effect="deny"),)
            ),
        )
        install(f, f.selection.policies + (GrantPolicy(deny, f.target),))
        self.assertEqual(issue(f)[1].result.effect, Effect.DENY)

    def test_foreign_organization_and_sibling_constraints_reject(self):
        f = planned(workspace=True)
        for scope in (
            Scope("organization", OrganizationId("foreign")),
            Scope("workspace", f.scope.organization_id, WorkspaceId("sibling")),
        ):
            with self.assertRaises(InvalidValue):
                constraint(f, owner_scope=scope)

    def test_organization_or_platform_grant_cannot_inherit(self):
        f = planned(workspace=True)
        with self.assertRaises(InvalidValue):
            GrantPolicy(fixture().revision, f.target)
        with self.assertRaises(InvalidValue):
            replace(constraint(f), owner_scope=Scope("platform"))

    def test_ownership_does_not_imply_applicability(self):
        f = planned()
        unrelated = replace(f.target, resource=ResourceReference("unrelated", "v1"))
        with self.assertRaises(InvalidValue):
            replace(f.selection, policies=(replace(constraint(f), target=unrelated),))

    def test_unknown_category_and_multiple_revisions_of_one_policy_reject(self):
        f = planned()
        with self.assertRaises(InvalidValue):
            replace(f.selection, policies=({"category": "grant"},))
        with self.assertRaises(InvalidValue):
            replace(
                f.selection,
                required=(
                    f.revision.reference,
                    ResourceReference(f.revision.reference.resource_id, "v2"),
                ),
            )

    def test_exact_permission_candidates_still_required(self):
        f = planned(workspace=True)
        f.c.state.assignments = ()
        self.assertEqual(issue(f)[1].result.effect, Effect.DENY)

    def test_manifest_target_cannot_change_invocation(self):
        f = planned()
        f.request = replace(f.request, resource=ResourceReference("other", "v1"))
        self.assertEqual(issue(f)[1].result.effect, Effect.DENY)


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.f = planned()

    def contribution(self, name="policy-one", value=5, **changes):
        return LimitContribution(
            ResourceReference(name, "v1"),
            self.f.target,
            replace(Obligation("max-rows", value, self.f.scope), **changes),
        )

    def test_minimum_and_all_contributing_references_preserved(self):
        values = (self.contribution("first", 5), self.contribution("second", 2))
        result = compose_obligations(self.f.target, values)
        self.assertEqual(result.obligations[0].value, 2)
        self.assertEqual({c.policy for c in result.contributions}, {c.policy for c in values})

    def test_commutativity_associativity_idempotence_and_monotonicity(self):
        a, b, c = self.contribution("a", 9), self.contribution("b", 5), self.contribution("c", 1)
        all_results = [
            compose_obligations(self.f.target, order) for order in permutations((a, b, c))
        ]
        self.assertTrue(all(r == all_results[0] for r in all_results))
        ab = compose_obligations(self.f.target, (a, b))
        self.assertEqual(
            compose_obligations(self.f.target, ab.contributions + (c,)), all_results[0]
        )
        self.assertEqual(
            compose_obligations(self.f.target, (a, a)), compose_obligations(self.f.target, (a,))
        )
        self.assertLessEqual(all_results[0].obligations[0].value, ab.obligations[0].value)

    def test_absence_zero_invalid_values_and_no_unlimited_default(self):
        self.assertEqual(compose_obligations(self.f.target, ()).obligations, ())
        for value in (0, -1, True, 1.0, "1", 10001, None):
            with self.assertRaises(InvalidValue):
                self.contribution(value=value)
        self.assertEqual(self.contribution(value=10000).obligation.value, 10000)

    def test_wrong_property_units_scope_action_resource_or_phase_reject(self):
        a = self.contribution()
        with self.assertRaises(InvalidValue):
            Obligation("query-timeout", 5, self.f.scope)
        for changes in ({"action": "role.edit"}, {"resource": ResourceReference("other", "v1")}):
            with self.assertRaises(InvalidValue):
                compose_obligations(
                    self.f.target, (replace(a, target=replace(a.target, **changes)),)
                )
        with self.assertRaises(InvalidValue):
            compose_obligations(
                self.f.target, (a, self.contribution("other", enforcement_points=("rest",)))
            )
        with self.assertRaises(InvalidValue):
            replace(a, obligation=Obligation("max-rows", 1, fixture(workspace=True).scope))

    def test_conflicting_duplicate_identity_rejects(self):
        with self.assertRaises(InvalidValue):
            compose_obligations(
                self.f.target, (self.contribution(value=2), self.contribution(value=5))
            )

    def test_unsupported_families_empty_sets_and_unknown_parameters_not_implemented(self):
        for kind in ("column-allowlist", "row-filter", "column-mask", "ai-exposure", "max-bytes"):
            with self.assertRaises(InvalidValue):
                Obligation(kind, 1, self.f.scope)
        with self.assertRaises(TypeError):
            Obligation("max-rows", 1, self.f.scope, columns=())

    def test_composed_limit_cannot_lose_or_weaken_bound(self):
        composition = compose_obligations(self.f.target, (self.contribution(value=1),))
        with self.assertRaises(InvalidValue):
            replace(composition, obligations=())
        with self.assertRaises(InvalidValue):
            Evaluation(Effect.ALLOW, "isolated-scoped-permit", composition=composition)


class SelectionPepTests(unittest.TestCase):
    def test_actual_minimum_applied_before_operation(self):
        f = planned()
        install(
            f, f.selection.policies + (constraint(f, limit=1), constraint(f, "limit-two", limit=3))
        )
        f.operation.rows = (1, 2)
        handle, d = issue(f)
        self.assertEqual(d.result.obligations[0].value, 1)
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_manifest_change_incompleteness_or_capability_loss_after_issuance_blocks(self):
        for kind in ("manifest", "incomplete", "capability"):
            f = planned()
            install(f, f.selection.policies + (constraint(f, limit=1),))
            handle, _ = issue(f)
            if kind == "manifest":
                f.source._selection = replace(
                    f.source._selection, manifest=ResourceReference("fixture-selection", "v2")
                )
            elif kind == "incomplete":
                f.source._selection = replace(f.source._selection, policies=())
            else:
                f.operation.max_rows_capable = False
            with self.assertRaises(AuthorizationDenied):
                f.service.enforce(handle, f.c.proof, f.request)
            self.assertEqual(f.operation.invocations, 0)

    def test_lost_mandatory_obligation_result_is_rejected_by_re_evaluation(self):
        f = planned()
        install(f, f.selection.policies + (constraint(f, limit=1),))
        with patch.object(
            f.evaluator, "evaluate", return_value=Evaluation(Effect.ALLOW, "isolated-scoped-permit")
        ):
            handle, _ = issue(f)
        with self.assertRaises(AuthorizationDenied):
            f.service.enforce(handle, f.c.proof, f.request)
        self.assertEqual(f.operation.invocations, 0)

    def test_synthetic_application_failure_and_audit_outage_prevent_operation(self):
        for kind in ("audit", "application"):
            f = planned()
            handle, _ = issue(f)
            if kind == "audit":
                f.audit.available = False
                with self.assertRaises(DependencyUnavailable):
                    f.service.enforce(handle, f.c.proof, f.request)
            else:
                with patch.object(
                    f.operation, "perform", side_effect=RuntimeError("synthetic-failure")
                ):
                    with self.assertRaises(RuntimeError):
                        f.service.enforce(handle, f.c.proof, f.request)
            self.assertEqual(f.operation.invocations, 0)

    def test_concurrent_local_consumption_at_most_one_operation(self):
        f = planned()
        handle, _ = issue(f)
        barrier = Barrier(2, timeout=5)

        def consume():
            barrier.wait()
            try:
                return f.service.enforce(handle, f.c.proof, f.request)
            except AuthorizationDenied as e:
                self.assertEqual(str(e), "Unissued or consumed policy decision")
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(consume) for _ in range(2)]
            results = [v.result(timeout=10) for v in futures]
        self.assertEqual(results.count((1,)), 1)
        self.assertEqual(results.count(None), 1)
        self.assertEqual(f.operation.invocations, 1)

    def test_explicit_host_and_canonical_mapping(self):
        f = planned()
        f.service = compose_selection_policy_test(
            mode="isolated-policy-selection-test",
            resolver=f.c.resolver,
            clock=f.c.clock,
            references=f.c.tokens,
            selection=f.selection,
            resources=f.resources.resources,
            operation=f.operation,
            audit=f.audit,
        )
        handle, d = issue(f)
        mapped = decision_contract(d)
        self.assertEqual(mapped["effect"], "allow")
        self.assertEqual(f.service.enforce(handle, f.c.proof, f.request), (1,))
        with self.assertRaises(AuthorizationDenied):
            compose_selection_policy_test(
                mode="production",
                resolver=None,
                clock=None,
                references=None,
                selection=None,
                resources=None,
                operation=None,
                audit=None,
            )


class ActionRegistryTests(unittest.TestCase):
    def test_existing_mapping_is_isolated_only_not_enabled(self):
        f = planned()
        registry = existing_actions()
        self.assertTrue(
            registry.eligible(f.request.action, f.scope, "isolated-synthetic-resource", True, True)
        )
        self.assertTrue(
            all(
                not d.enabled and not d.production_facts and not d.production_enforcement
                for d in registry.declarations
            )
        )

    def test_known_analytics_declaration_does_not_register_executable_mapping(self):
        f = planned()
        registry = existing_actions().declare(
            ActionDeclaration("query.execute", "organization", "Analytical Query", None)
        )
        self.assertFalse(
            registry.eligible("query.execute", f.scope, "isolated-synthetic-resource", True, True)
        )
        f.request = replace(f.request, action="query.execute")
        self.assertNotEqual(issue(f)[1].result.effect, Effect.ALLOW)

    def test_unknown_action_mapping_and_activation_injection_rejected(self):
        for args in (
            ("unknown.action", "organization", "unknown", None),
            ("query.execute", "organization", "Analytical Query", "membership.manage"),
        ):
            with self.assertRaises(InvalidValue):
                ActionDeclaration(*args)
        with self.assertRaises(InvalidValue):
            ActionDeclaration(
                "query.execute", "organization", "Analytical Query", None, enabled=True
            )

    def test_registry_cannot_supply_missing_fact_scope_resource_or_capability(self):
        f = planned()
        registry = existing_actions()
        for scope, kind, facts, cap in (
            (f.scope, "foreign-resource", True, True),
            (f.scope, "isolated-synthetic-resource", False, True),
            (f.scope, "isolated-synthetic-resource", True, False),
            (fixture(workspace=True).scope, "isolated-synthetic-resource", True, True),
        ):
            self.assertFalse(registry.eligible(f.request.action, scope, kind, facts, cap))
