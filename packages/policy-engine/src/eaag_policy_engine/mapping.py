"""Explicit canonical mappings; internal request bindings are never serialized as credentials."""

from eaag_domain.errors import InvalidValue
from eaag_domain.governance import Scope
from eaag_domain.policy import Decision, Expression, Obligation, Operand, PolicyDefinition


def scope_contract(scope: Scope) -> dict[str, object]:
    value: dict[str, object] = {"type": scope.kind}
    if scope.organization_id is not None:
        value["organizationId"] = scope.organization_id.value
    if scope.workspace_id is not None:
        value["workspaceId"] = scope.workspace_id.value
    return value


def obligation_contract(value: Obligation) -> dict[str, object]:
    value.__post_init__()
    return {
        "type": value.kind,
        "parameters": {"value": value.value},
        "mandatory": True,
        "scope": scope_contract(value.scope),
        "enforcementPoints": list(value.enforcement_points),
        "failureBehavior": "deny",
        "auditRequired": True,
    }


def operand_contract(value: Operand) -> dict[str, object]:
    if value.kind == "attribute":
        return {
            "kind": "attribute",
            "namespace": value.namespace,
            "path": value.path,
            "valueType": value.value_type,
        }
    literal = list(value.value) if isinstance(value.value, tuple) else value.value
    return {"kind": "literal", "valueType": value.value_type, "value": literal}


def expression_contract(value: Expression) -> dict[str, object]:
    from eaag_domain.policy import validate_expression

    validate_expression(value)
    if value.op in {"and", "or"}:
        return {"op": value.op, "args": [expression_contract(c) for c in value.children]}
    if value.op == "not":
        return {"op": "not", "arg": expression_contract(value.children[0])}
    if value.op == "exists":
        return {"op": "exists", "operand": operand_contract(value.operands[0])}
    return {
        "op": value.op,
        "left": operand_contract(value.operands[0]),
        "right": operand_contract(value.operands[1]),
    }


def policy_contract(value: PolicyDefinition) -> dict[str, object]:
    value.__post_init__()
    if len(value.rules) != 1:
        raise InvalidValue("canonical-policy-has-single-spec-rule")
    rule = value.rules[0]
    metadata: dict[str, object] = {
        "id": value.policy_id,
        "name": value.policy_id,
        "organizationId": value.scope.organization_id.value if value.scope.organization_id else "",
        "ownerId": value.owner.principal_id,
    }
    if value.scope.workspace_id is not None:
        metadata["workspaceId"] = value.scope.workspace_id.value
    return {
        "apiVersion": "analytics.gateway/v1alpha1",
        "kind": "Policy",
        "metadata": metadata,
        "spec": {
            "effect": rule.effect,
            "subjects": list(rule.subjects),
            "actions": list(rule.actions),
            "resources": list(rule.resources),
            "conditions": [expression_contract(c) for c in rule.conditions],
            "obligations": [obligation_contract(o) for o in rule.obligations],
        },
    }


def decision_contract(value: Decision) -> dict[str, object]:
    value.__post_init__()
    return {
        "decisionId": value.decision_id,
        "effect": value.result.effect.value,
        "reasonCodes": [value.result.reason],
        "policies": [{"resourceId": p.resource_id, "revision": p.revision} for p in value.policies],
        "evaluatedAt": value.evaluated_at.isoformat(),
        "expiresAt": value.expires_at.isoformat(),
        "obligations": [obligation_contract(o) for o in value.result.obligations],
        "enforcementRequirements": sorted(
            {p for o in value.result.obligations for p in o.enforcement_points}
        ),
        "correlationId": value.correlation_id,
    }
