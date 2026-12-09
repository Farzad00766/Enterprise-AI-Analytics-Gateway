"""Fixture PAP validation/versioning and pinned source, never production publication authority."""

from dataclasses import dataclass

from eaag_domain.errors import AuthorizationDenied, DependencyUnavailable, InvalidValue
from eaag_domain.policy import (
    Expression,
    Operand,
    PolicyDefinition,
    PolicyRevision,
    PolicySelection,
)
from eaag_domain.values import ResourceReference


def expression_from_contract(
    value: object, depth: int = 1, budget: list[int] | None = None
) -> Expression:
    if budget is None:
        budget = [256]
    budget[0] -= 1
    if depth > 16 or budget[0] < 0 or type(value) is not dict or len(value) > 4:
        raise InvalidValue("expression-limit-or-shape")
    op = value.get("op")
    if type(op) is not str:
        raise InvalidValue("unsupported-operator-or-fields")
    if op in {"and", "or"} and set(value) == {"op", "args"}:
        children = value["args"]
        if type(children) is not list or not 2 <= len(children) <= 32:
            raise InvalidValue("operator-arity")
        return Expression(
            op, children=tuple(expression_from_contract(c, depth + 1, budget) for c in children)
        )
    if op == "not" and set(value) == {"op", "arg"}:
        return Expression(op, children=(expression_from_contract(value["arg"], depth + 1, budget),))
    if op == "exists" and set(value) == {"op", "operand"}:
        return Expression(op, (operand_from_contract(value["operand"]),))
    if op in {"eq", "ne", "in", "not_in"} and set(value) == {"op", "left", "right"}:
        return Expression(
            op, (operand_from_contract(value["left"]), operand_from_contract(value["right"]))
        )
    raise InvalidValue("unsupported-operator-or-fields")


def operand_from_contract(value: object) -> Operand:
    if type(value) is not dict or len(value) > 5:
        raise InvalidValue("invalid-operand")
    if value.get("kind") == "attribute" and set(value) == {
        "kind",
        "namespace",
        "path",
        "valueType",
    }:
        if not all(type(v) is str for v in value.values()):
            raise InvalidValue("invalid-operand")
        return Operand("attribute", value["valueType"], value["namespace"], value["path"])
    if value.get("kind") == "literal" and set(value) == {"kind", "valueType", "value"}:
        literal = value["value"]
        if type(literal) is list:
            if len(literal) > 256 or any(type(v) is not str for v in literal):
                raise InvalidValue("invalid-literal")
            literal = tuple(literal)
        return Operand("literal", value["valueType"], value=literal)
    raise InvalidValue("invalid-operand")


@dataclass(frozen=True)
class Validation:
    revision: PolicyRevision | None
    findings: tuple[str, ...]


def validate_candidate(definition: PolicyDefinition, reference: ResourceReference) -> Validation:
    try:
        return Validation(PolicyRevision(definition, reference), ())
    except InvalidValue:
        return Validation(None, ("invalid-or-unsupported-policy",))


class InMemoryPolicies:
    """Closed fixture selection: callers cannot omit constraints or choose another grant set."""

    def __init__(self, revisions: tuple[PolicyRevision, ...]) -> None:
        if type(revisions) is not tuple or len(revisions) > 32:
            raise InvalidValue("invalid-policy-source")
        for revision in revisions:
            revision.__post_init__()
        if len({r.reference for r in revisions}) != len(revisions):
            raise InvalidValue("duplicate-policy-revision")
        self._revisions = tuple(
            sorted(revisions, key=lambda r: (r.reference.resource_id, r.reference.revision))
        )
        self._revoked: set[ResourceReference] = set()

    @property
    def required_references(self) -> tuple[ResourceReference, ...]:
        return tuple(r.reference for r in self._revisions)

    def revoke_for_test(self, reference: ResourceReference) -> None:
        self._revoked.add(reference)

    def select(self, references: tuple[ResourceReference, ...]) -> tuple[PolicyRevision, ...]:
        if references != self.required_references or any(r in self._revoked for r in references):
            raise AuthorizationDenied("Policy revision unavailable")
        return self._revisions


class PlannedPolicies:
    """Trusted immutable fixture manifest; completeness is derived, never asserted by a caller."""

    def __init__(self, selection: PolicySelection) -> None:
        selection.__post_init__()
        from dataclasses import replace

        self._selection = replace(
            selection,
            required=selection.references,
            policies=tuple(
                sorted(
                    selection.policies,
                    key=lambda p: (p.reference.resource_id, p.reference.revision),
                )
            ),
        )
        self.available = True

    @property
    def required_references(self) -> tuple[ResourceReference, ...]:
        return self._selection.references

    def select(self, references: tuple[ResourceReference, ...]) -> PolicySelection:
        if self.available is not True:
            raise DependencyUnavailable("Mandatory policy source unavailable")
        if references != self.required_references:
            raise AuthorizationDenied("Policy selection unavailable")
        return self._selection
