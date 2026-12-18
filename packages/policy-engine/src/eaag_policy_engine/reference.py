"""Deterministic bounded evaluator. Multi-revision/obligation composition stays unsupported."""

from eaag_domain.errors import InvalidValue
from eaag_domain.policy import (
    ATTRIBUTES,
    SECRET_ACTIONS,
    SECRET_RESOURCE_ATTRIBUTES,
    ConstraintRevision,
    Effect,
    Evaluation,
    Facts,
    GrantPolicy,
    Invocation,
    LimitContribution,
    PolicyInput,
    PolicySelection,
    Truth,
    action_permission,
    compose_obligations,
    evaluate_expression,
)
from eaag_domain.values import PrincipalReference, PrincipalType


class ReferenceEvaluator:
    def evaluate_initial_administration(
        self, actor_facts, organization_candidates, workspace_candidates, now,
    ) -> Evaluation:
        """SEC01 staged grants; never fabricate the selected subject's session."""
        actor = self.evaluate_management(actor_facts, "organization.create", now)
        allowed = (
            actor.effect is Effect.ALLOW and not actor.obligations
            and organization_candidates.scope.kind == "organization"
            and workspace_candidates.scope.kind == "workspace"
            and organization_candidates.scope.organization_id
            == workspace_candidates.scope.organization_id
            and organization_candidates.principal == workspace_candidates.principal
            and organization_candidates.evaluated_at == workspace_candidates.evaluated_at == now
            and "organization.read" in organization_candidates.permissions
            and "workspace.read" in workspace_candidates.permissions
            and bool(organization_candidates.memberships) and bool(workspace_candidates.memberships)
        )
        return Evaluation(
            Effect.ALLOW if allowed else Effect.DENY,
            "isolated-scoped-permit" if allowed else "no-scoped-permit",
        )

    def evaluate_management(self, facts, action, now, recovery=False) -> Evaluation:
        from eaag_policy_engine.management import evaluate_management

        return evaluate_management(facts, action, now, recovery)

    def evaluate_organization_settings(self, organization, settings) -> Evaluation:
        from eaag_policy_engine.management import evaluate_organization_settings

        return evaluate_organization_settings(organization, settings)

    def evaluate_workspace_settings(self, organization, workspace_id, settings):
        from eaag_policy_engine.management import evaluate_workspace_settings

        return evaluate_workspace_settings(organization, workspace_id, settings)

    def evaluate_current_principal(self, identity, now) -> Evaluation:
        """Identity-owned principal-self port, never arbitrary caller context."""
        from eaag_policy_engine.identity_self import PrincipalSelfContext

        return self.evaluate_identity_self(
            PrincipalSelfContext(
                identity, identity.principal.principal_id,
                "identity.read-self", "controlled-development",
            ), now,
        )

    def evaluate_identity_self(self, context, now) -> Evaluation:
        """Closed additive entrypoint approved in FP004-SEC-01; no tenant fallback."""
        from eaag_policy_engine.identity_self import PrincipalSelfContext

        if type(context) is not PrincipalSelfContext:
            return Evaluation(Effect.DENY, "authorization-input-unavailable")
        return context.evaluate(now)

    def evaluate(
        self,
        revisions: PolicyInput,
        invocation: Invocation,
        principal: PrincipalReference,
        permissions: frozenset[str],
        facts: Facts,
    ) -> Evaluation:
        invocation.__post_init__()
        facts.__post_init__()
        if invocation.action in SECRET_ACTIONS:
            workload = invocation.action == "secret.use"
            supplied = {
                (namespace, path) for namespace, path, value in facts.values if value is not None
            }
            if (
                invocation.credential is None
                or principal.principal_type
                is not (PrincipalType.RUNTIME_IDENTITY if workload else PrincipalType.HUMAN_USER)
                or not all(("resource", path) in supplied for path in SECRET_RESOURCE_ATTRIBUTES)
            ):
                return Evaluation(Effect.DENY, "missing-required-facts")
            if workload and ("subject", "workloadRevision") not in supplied:
                return Evaluation(Effect.DENY, "missing-required-facts")
        if isinstance(revisions, PolicySelection):
            return self.evaluate_selection(revisions, invocation, principal, permissions, facts)
        if type(revisions) is not tuple or len(revisions) > 1:
            return Evaluation(Effect.DENY, "unsupported-policy-composition")
        try:
            required = action_permission(
                invocation.action,
                invocation.scope,
                isolated_secret=invocation.credential is not None,
            )
        except InvalidValue:
            return Evaluation(Effect.DENY, "unsupported-action")
        if not revisions:
            return Evaluation(Effect.NOT_APPLICABLE, "no-applicable-policy")
        revision = revisions[0]
        revision.__post_init__()
        if (
            revision.reference not in invocation.policies
            or revision.definition.scope != invocation.scope
            or revision.definition.isolated_secret != (invocation.credential is not None)
        ):
            return Evaluation(Effect.DENY, "policy-scope-mismatch")
        for definition in ATTRIBUTES:
            if not definition.optional and not any(
                (namespace, path) == (definition.namespace, definition.path) and value is not None
                for namespace, path, value in facts.values
            ):
                return Evaluation(Effect.INDETERMINATE, "missing-required-facts")
        outcomes = []
        permits = []
        for rule in sorted(revision.definition.rules, key=lambda r: r.rule_id):
            if (
                principal.principal_id not in rule.subjects
                or invocation.action not in rule.actions
                or invocation.resource.resource_id not in rule.resources
            ):
                outcome = "not-applicable"
            else:
                values = tuple(evaluate_expression(e, facts) for e in rule.conditions)
                if Truth.UNKNOWN in values:
                    outcome = "indeterminate"
                elif Truth.FALSE in values:
                    outcome = "not-applicable"
                else:
                    outcome = rule.effect
                    if outcome == "permit":
                        permits.append(rule)
            outcomes.append((rule.rule_id, outcome))
        rows = tuple(outcomes)
        if any(outcome == "deny" for _, outcome in rows):
            return Evaluation(Effect.DENY, "explicit-deny", rows)
        if any(outcome == "indeterminate" for _, outcome in rows):
            return Evaluation(Effect.INDETERMINATE, "missing-required-facts", rows)
        if required not in permissions:
            return Evaluation(Effect.DENY, "missing-permission", rows)
        if not permits:
            return Evaluation(Effect.NOT_APPLICABLE, "no-scoped-permit", rows)
        if len(permits) != 1:
            return Evaluation(Effect.DENY, "unsupported-grant-composition", rows)
        return Evaluation(Effect.ALLOW, "isolated-scoped-permit", rows, permits[0].obligations)

    def evaluate_selection(
        self,
        selection: PolicySelection,
        invocation: Invocation,
        principal: PrincipalReference,
        permissions: frozenset[str],
        facts: Facts,
    ) -> Evaluation:
        selection.__post_init__()
        if not selection.target.matches(invocation) or selection.references != invocation.policies:
            return Evaluation(Effect.DENY, "policy-scope-mismatch")
        if not selection.complete:
            return Evaluation(Effect.INDETERMINATE, "selection-incomplete")
        for definition in ATTRIBUTES:
            if not definition.optional and not any(
                (ns, path) == (definition.namespace, definition.path) and value is not None
                for ns, path, value in facts.values
            ):
                return Evaluation(Effect.INDETERMINATE, "missing-required-facts")
        results = []
        contributions: list[LimitContribution] = []
        permits = 0
        for policy in sorted(
            selection.policies, key=lambda p: (p.reference.resource_id, p.reference.revision)
        ):
            if isinstance(policy, GrantPolicy):
                result = self.evaluate(
                    (policy.revision,), invocation, principal, permissions, facts
                )
                if result.effect is Effect.ALLOW:
                    permits += 1
            elif isinstance(policy, ConstraintRevision):
                values = tuple(evaluate_expression(e, facts) for e in policy.requirements)
                if Truth.UNKNOWN in values:
                    result = Evaluation(Effect.INDETERMINATE, "missing-required-facts")
                elif Truth.FALSE in values:
                    result = Evaluation(Effect.DENY, "constraint-violated")
                else:
                    result = Evaluation(
                        Effect.ALLOW, "isolated-scoped-permit", obligations=policy.obligations
                    )
            else:
                raise InvalidValue("unknown-policy-category")
            results.append((policy.reference.resource_id, result))
            if result.effect is Effect.ALLOW:
                contributions.extend(
                    LimitContribution(policy.reference, selection.target, o)
                    for o in result.obligations
                )
        outcomes = tuple(
            (
                ref,
                "permit"
                if r.effect is Effect.ALLOW
                else "deny"
                if r.effect is Effect.DENY
                else "indeterminate"
                if r.effect in {Effect.INDETERMINATE, Effect.FAILURE}
                else "not-applicable",
            )
            for ref, r in results
        )
        if any(r.effect is Effect.DENY for _, r in results):
            return Evaluation(Effect.DENY, "selection-denied", outcomes)
        if any(r.effect in {Effect.INDETERMINATE, Effect.FAILURE} for _, r in results):
            return Evaluation(Effect.INDETERMINATE, "missing-required-facts", outcomes)
        if permits == 0:
            return Evaluation(Effect.NOT_APPLICABLE, "no-scoped-permit", outcomes)
        try:
            composition = compose_obligations(selection.target, tuple(contributions))
        except InvalidValue:
            return Evaluation(Effect.DENY, "composition-incompatible", outcomes)
        return Evaluation(
            Effect.ALLOW, "isolated-scoped-permit", outcomes, composition.obligations, composition
        )
