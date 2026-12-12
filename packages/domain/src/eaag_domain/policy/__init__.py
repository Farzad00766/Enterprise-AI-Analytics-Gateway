"""Data Governance policy values. No engine, persistence, framework or effect dependencies."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from eaag_domain.context import FactOrigin, ResolvedTenantContext, security_time
from eaag_domain.errors import AuthorizationDenied, InvalidValue
from eaag_domain.governance import ISOLATED_SECRET_PERMISSIONS, PERMISSIONS, Scope, permission
from eaag_domain.secrets import SecretBinding, WorkloadIdentity
from eaag_domain.values import PrincipalReference, ResourceReference, identifier

SECRET_ACTIONS = frozenset(entry.action for entry in ISOLATED_SECRET_PERMISSIONS)
SECRET_RESOURCE_ATTRIBUTES = (
    "secretId",
    "providerId",
    "secretVersion",
    "purpose",
    "audience",
    "capability",
    "targetId",
    "targetRevision",
    "targetKind",
    "targetAction",
)


class Effect(StrEnum):
    ALLOW = "allow"
    DENY = "deny"
    NOT_APPLICABLE = "not-applicable"
    INDETERMINATE = "indeterminate"
    FAILURE = "evaluation-failure"


class Truth(StrEnum):
    TRUE = "true"
    FALSE = "false"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Attribute:
    namespace: str
    path: str
    value_type: str
    owner: str
    origin: str
    optional: bool = False
    sensitivity: str = "internal-authorization-metadata"
    operations: tuple[str, ...] = ("eq", "ne", "exists", "in", "not_in")
    scopes: tuple[str, ...] = ("organization", "workspace")


ATTRIBUTES = (
    Attribute("subject", "principalId", "string", "Identity", "verified-session"),
    Attribute("subject", "organizationId", "string", "Organization", "resolved-membership"),
    Attribute("subject", "workspaceId", "string", "Organization", "resolved-membership", True),
    Attribute("subject", "authenticationStrength", "string", "Identity", "verified-session"),
    Attribute(
        "subject",
        "permissionIds",
        "string-list",
        "Governance",
        "exact-scope-candidates",
        operations=("eq", "ne", "exists", "in", "not_in"),
    ),
    Attribute("resource", "organizationId", "string", "Data Governance", "synthetic-resource"),
    Attribute("resource", "workspaceId", "string", "Data Governance", "synthetic-resource", True),
    Attribute("resource", "classification", "string", "Data Governance", "synthetic-resource"),
    Attribute("context", "consumerType", "string", "Composition", "fixed-isolated-request"),
    Attribute("context", "environmentId", "string", "Composition", "fixed-isolated-request"),
    Attribute("subject", "workloadRevision", "integer", "Secret Management", "enrolled", True),
    *(
        Attribute("resource", path, "string", "Secret Management", "enrolled-target", True)
        for path in SECRET_RESOURCE_ATTRIBUTES
    ),
)


def attribute(namespace: str, path: str) -> Attribute:
    for item in ATTRIBUTES:
        if (item.namespace, item.path) == (namespace, path):
            return item
    raise InvalidValue("unknown-attribute")


def literal_valid(kind: str, value: object) -> bool:
    if kind == "string":
        return type(value) is str and 1 <= len(value) <= 512
    if kind == "integer":
        return type(value) is int and -(2**63) <= value < 2**63
    if kind == "boolean":
        return type(value) is bool
    if kind == "string-list":
        return (
            type(value) is tuple
            and len(value) <= 256
            and all(literal_valid("string", v) for v in value)
        )
    return False


@dataclass(frozen=True)
class Operand:
    kind: str
    value_type: str
    namespace: str = ""
    path: str = ""
    value: str | int | bool | tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if self.kind == "attribute":
            item = attribute(self.namespace, self.path)
            if item.value_type != self.value_type or self.value is not None:
                raise InvalidValue("attribute-type-mismatch")
        elif (
            self.kind != "literal"
            or self.namespace
            or self.path
            or not literal_valid(self.value_type, self.value)
        ):
            raise InvalidValue("invalid-literal")


@dataclass(frozen=True)
class Expression:
    op: str
    operands: tuple[Operand, ...] = ()
    children: tuple["Expression", ...] = ()


def validate_expression(root: Expression) -> int:
    """Iterative validation bounds even manually assembled trees before recursion/evaluation."""
    stack = [(root, 1)]
    nodes = 0
    while stack:
        node, depth = stack.pop()
        nodes += 1
        if depth > 16 or nodes > 256:
            raise InvalidValue("expression-limit")
        if (
            type(node) is not Expression
            or type(node.operands) is not tuple
            or type(node.children) is not tuple
        ):
            raise InvalidValue("unsupported-expression")
        if node.op in {"and", "or", "not"}:
            low, high = (1, 1) if node.op == "not" else (2, 32)
            if node.operands or not low <= len(node.children) <= high:
                raise InvalidValue("operator-arity")
            stack.extend((child, depth + 1) for child in node.children)
        else:
            count = 1 if node.op == "exists" else 2
            if node.op not in {"eq", "ne", "in", "not_in", "exists"}:
                raise InvalidValue("unsupported-operator")
            if node.children or len(node.operands) != count:
                raise InvalidValue("operator-arity")
            for operand in node.operands:
                if type(operand) is not Operand:
                    raise InvalidValue("invalid-operand")
                operand.__post_init__()
                if (
                    operand.kind == "attribute"
                    and node.op not in attribute(operand.namespace, operand.path).operations
                ):
                    raise InvalidValue("attribute-operator")
            if count == 2:
                left, right = node.operands
                if node.op in {"in", "not_in"}:
                    if (left.value_type, right.value_type) != ("string", "string-list"):
                        raise InvalidValue("operand-type-mismatch")
                elif left.value_type != right.value_type:
                    raise InvalidValue("operand-type-mismatch")
    return nodes


@dataclass(frozen=True)
class Facts:
    values: tuple[tuple[str, str, object], ...]

    def __post_init__(self) -> None:
        if type(self.values) is not tuple or len(self.values) > len(ATTRIBUTES):
            raise InvalidValue("invalid-facts")
        seen = set()
        for item in self.values:
            if type(item) is not tuple or len(item) != 3:
                raise InvalidValue("invalid-facts")
            namespace, path, value = item
            definition = attribute(namespace, path)
            if (namespace, path) in seen or (
                value is not None and not literal_valid(definition.value_type, value)
            ):
                raise InvalidValue("invalid-facts")
            seen.add((namespace, path))

    def get(self, operand: Operand) -> object:
        if operand.kind == "literal":
            return operand.value
        return next(
            (v for ns, path, v in self.values if (ns, path) == (operand.namespace, operand.path)),
            None,
        )


def evaluate_expression(root: Expression, facts: Facts) -> Truth:
    validate_expression(root)
    facts.__post_init__()

    def visit(node: Expression) -> Truth:
        if node.children:
            values = tuple(visit(c) for c in node.children)
            # Conservative unknown propagation; negation/OR cannot erase missing information.
            if Truth.UNKNOWN in values:
                return Truth.UNKNOWN
            if node.op == "not":
                value = values[0] is Truth.FALSE
            elif node.op == "and":
                value = all(v is Truth.TRUE for v in values)
            else:
                value = any(v is Truth.TRUE for v in values)
        else:
            values_raw = tuple(facts.get(o) for o in node.operands)
            if node.op == "exists":
                return Truth.FALSE if values_raw[0] is None else Truth.TRUE
            if any(v is None for v in values_raw):
                return Truth.UNKNOWN
            left, right = values_raw
            if node.op in {"eq", "ne"}:
                value = left == right
            else:
                # Validated in/not_in only accepts string vs immutable string tuple.
                value = isinstance(right, tuple) and left in right
            if node.op in {"ne", "not_in"}:
                value = not value
        return Truth.TRUE if value else Truth.FALSE

    return visit(root)


def tenant_scope(scope: Scope) -> None:
    if type(scope) is not Scope or scope.kind not in {"organization", "workspace"}:
        raise InvalidValue("unsupported-policy-scope")


def action_permission(action: str, scope: Scope, *, isolated_secret: bool = False) -> str:
    declarations = ISOLATED_SECRET_PERMISSIONS if isolated_secret else PERMISSIONS
    for item in declarations:
        if item.action == action and item.scope_type == scope.kind:
            return item.permission_id
    raise InvalidValue("unsupported-action-mapping")


@dataclass(frozen=True)
class Obligation:
    kind: str
    value: int
    scope: Scope
    enforcement_points: tuple[str, ...] = ("result-manager",)

    def __post_init__(self) -> None:
        tenant_scope(self.scope)
        if self.kind != "max-rows" or type(self.value) is not int or not 1 <= self.value <= 10000:
            raise InvalidValue("unsupported-obligation")
        if (
            type(self.enforcement_points) is not tuple
            or not self.enforcement_points
            or len(set(self.enforcement_points)) != len(self.enforcement_points)
            or any(p not in ENFORCEMENT_POINTS for p in self.enforcement_points)
        ):
            raise InvalidValue("invalid-enforcement-points")


ENFORCEMENT_POINTS = (
    "rest",
    "mcp",
    "query-planner",
    "query-runtime",
    "native-sql",
    "pipeline-runtime",
    "result-manager",
    "assistant",
    "bi-gateway",
    "cache",
    "analytical-storage",
    "extension-runtime",
)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    effect: str
    subjects: tuple[str, ...]
    actions: tuple[str, ...]
    resources: tuple[str, ...]
    conditions: tuple[Expression, ...] = ()
    obligations: tuple[Obligation, ...] = ()


@dataclass(frozen=True)
class PolicyDefinition:
    policy_id: str
    scope: Scope
    owner: PrincipalReference
    rules: tuple[Rule, ...]
    isolated_secret: bool = False

    def __post_init__(self) -> None:
        identifier(self.policy_id)
        tenant_scope(self.scope)
        if (
            type(self.owner) is not PrincipalReference
            or type(self.isolated_secret) is not bool
            or type(self.rules) is not tuple
            or not (1 <= len(self.rules) <= 32)
        ):
            raise InvalidValue("invalid-policy-definition")
        seen = set()
        nodes = 0
        for rule in self.rules:
            if type(rule) is not Rule:
                raise InvalidValue("invalid-rule")
            identifier(rule.rule_id)
            if rule.rule_id in seen or rule.effect not in {"permit", "deny"}:
                raise InvalidValue("invalid-rule-identity-or-effect")
            seen.add(rule.rule_id)
            for items in (rule.subjects, rule.actions, rule.resources):
                if (
                    type(items) is not tuple
                    or not 1 <= len(items) <= 256
                    or len(set(items)) != len(items)
                ):
                    raise InvalidValue("invalid-rule-target")
                for value in items:
                    identifier(value)
            for action in rule.actions:
                action_permission(action, self.scope, isolated_secret=self.isolated_secret)
            if type(rule.conditions) is not tuple or len(rule.conditions) > 256:
                raise InvalidValue("invalid-conditions")
            for expression in rule.conditions:
                nodes += validate_expression(expression)
                if nodes > 256:
                    raise InvalidValue("policy-work-limit")
                pending = [expression]
                while pending:
                    node = pending.pop()
                    pending.extend(node.children)
                    if any(
                        o.kind == "attribute"
                        and (o.namespace, o.path) == ("subject", "permissionIds")
                        for o in node.operands
                    ):
                        for operand in node.operands:
                            if operand.kind == "literal":
                                refs = (
                                    operand.value
                                    if isinstance(operand.value, tuple)
                                    else (operand.value,)
                                )
                                for ref in refs:
                                    if not isinstance(ref, str):
                                        raise InvalidValue("invalid-permission-reference")
                                    try:
                                        permission(ref, self.scope)
                                    except AuthorizationDenied:
                                        raise InvalidValue("unknown-policy-permission") from None
            if type(rule.obligations) is not tuple or len(rule.obligations) > 1:
                raise InvalidValue("unsupported-obligation-composition")
            if rule.effect == "deny" and rule.obligations:
                raise InvalidValue("deny-obligations-unsupported")
            for obligation in rule.obligations:
                if type(obligation) is not Obligation:
                    raise InvalidValue("unsupported-obligation")
                obligation.__post_init__()
                if obligation.scope != self.scope:
                    raise InvalidValue("obligation-scope-mismatch")


@dataclass(frozen=True)
class PolicyRevision:
    definition: PolicyDefinition
    reference: ResourceReference

    def __post_init__(self) -> None:
        if (
            type(self.definition) is not PolicyDefinition
            or type(self.reference) is not ResourceReference
        ):
            raise InvalidValue("invalid-policy-revision")
        self.definition.__post_init__()
        if self.definition.policy_id != self.reference.resource_id:
            raise InvalidValue("revision-identity-mismatch")


@dataclass(frozen=True)
class ResourceFacts:
    reference: ResourceReference
    scope: Scope
    classification: str
    origin: str = "isolated-synthetic-resource"
    secret_binding: SecretBinding | None = None

    def __post_init__(self) -> None:
        tenant_scope(self.scope)
        if (
            type(self.reference) is not ResourceReference
            or self.origin != "isolated-synthetic-resource"
        ):
            raise InvalidValue("unsupported-resource-origin")
        identifier(self.classification)
        if self.secret_binding is not None and (
            type(self.secret_binding) is not SecretBinding
            or self.secret_binding.reference.scope != self.scope
            or self.secret_binding.target != self.reference
        ):
            raise InvalidValue("invalid-credential-use-facts")


@dataclass(frozen=True)
class IsolatedSecretSubject:
    """Verified authority plus explicit fixture grants, outside the durable role catalogue."""

    evidence: ResolvedTenantContext | WorkloadIdentity
    permissions: frozenset[str]

    def __post_init__(self) -> None:
        if type(self.evidence) is ResolvedTenantContext:
            if self.evidence.origin is not FactOrigin.SYNTHETIC:
                raise InvalidValue("Synthetic requester authority required")
            possible = {"resource.read"}
        elif type(self.evidence) is WorkloadIdentity:
            possible = {"secret.use"}
        else:
            raise InvalidValue("Invalid secret subject evidence")
        if type(self.permissions) is not frozenset or not self.permissions <= possible:
            raise InvalidValue("Invalid isolated secret grants")

    @property
    def principal(self) -> PrincipalReference:
        if isinstance(self.evidence, WorkloadIdentity):
            return self.evidence.principal
        return self.evidence.identity.principal

    @property
    def scope(self) -> Scope:
        return self.evidence.scope

    @property
    def expires_at(self) -> datetime:
        return self.evidence.expires_at

    def require_current_time(self, now: datetime) -> None:
        security_time(now)
        self.evidence.require_current_time(now)


PolicyContext = ResolvedTenantContext | IsolatedSecretSubject


@dataclass(frozen=True)
class Invocation:
    request_id: str
    correlation_id: str
    action: str
    scope: Scope
    resource: ResourceReference
    policies: tuple[ResourceReference, ...]
    credential: SecretBinding | None = None

    def __post_init__(self) -> None:
        for value in (self.request_id, self.correlation_id, self.action):
            identifier(value)
        tenant_scope(self.scope)
        if (
            type(self.resource) is not ResourceReference
            or type(self.policies) is not tuple
            or len(self.policies) > 32
            or any(type(p) is not ResourceReference for p in self.policies)
        ):
            raise InvalidValue("invalid-invocation")
        if len(set(self.policies)) != len(self.policies):
            raise InvalidValue("duplicate-policy-selection")
        if self.credential is not None and (
            type(self.credential) is not SecretBinding
            or self.action not in SECRET_ACTIONS
            or self.credential.target != self.resource
            or self.credential.reference.scope != self.scope
        ):
            raise InvalidValue("invalid-credential-invocation")


@dataclass(frozen=True)
class Evaluation:
    effect: Effect
    reason: str
    outcomes: tuple[tuple[str, str], ...] = ()
    obligations: tuple[Obligation, ...] = ()
    composition: "ComposedLimit | None" = None

    def __post_init__(self) -> None:
        if type(self.effect) is not Effect or self.reason not in {
            "evaluator-failure",
            "unsupported-obligation",
            "authorization-input-unavailable",
            "stale-context",
            "invalid-policy-or-facts",
            "dependency-unavailable",
            "unsupported-policy-composition",
            "unsupported-action",
            "no-applicable-policy",
            "policy-scope-mismatch",
            "explicit-deny",
            "missing-required-facts",
            "missing-permission",
            "no-scoped-permit",
            "unsupported-grant-composition",
            "isolated-scoped-permit",
            "selection-incomplete",
            "constraint-violated",
            "selection-denied",
            "composition-incompatible",
        }:
            raise InvalidValue("invalid-evaluation-result")
        if type(self.outcomes) is not tuple or len(self.outcomes) > 32:
            raise InvalidValue("invalid-rule-outcomes")
        for item in self.outcomes:
            if (
                type(item) is not tuple
                or len(item) != 2
                or item[1] not in {"permit", "deny", "not-applicable", "indeterminate"}
            ):
                raise InvalidValue("invalid-rule-outcomes")
            identifier(item[0])
        if type(self.obligations) is not tuple or len(self.obligations) > 1:
            raise InvalidValue("invalid-evaluation-obligations")
        for obligation in self.obligations:
            if type(obligation) is not Obligation:
                raise InvalidValue("invalid-evaluation-obligations")
            obligation.__post_init__()
        if self.composition is not None:
            self.composition.__post_init__()
            if self.obligations != self.composition.obligations:
                raise InvalidValue("composition-obligation-loss")


@dataclass(frozen=True)
class Decision:
    decision_id: str
    result: Evaluation
    policies: tuple[ResourceReference, ...]
    evaluated_at: datetime
    expires_at: datetime
    correlation_id: str

    def __post_init__(self) -> None:
        identifier(self.decision_id)
        identifier(self.correlation_id)
        security_time(self.evaluated_at)
        security_time(self.expires_at)
        if self.expires_at <= self.evaluated_at or type(self.result) is not Evaluation:
            raise InvalidValue("invalid-decision")
        self.result.__post_init__()
        if (
            type(self.policies) is not tuple
            or len(self.policies) > 32
            or any(type(p) is not ResourceReference for p in self.policies)
        ):
            raise InvalidValue("invalid-decision-policies")


@dataclass(frozen=True)
class PolicyTarget:
    scope: Scope
    action: str
    resource: ResourceReference

    def __post_init__(self) -> None:
        tenant_scope(self.scope)
        action_permission(self.action, self.scope)
        if type(self.resource) is not ResourceReference:
            raise InvalidValue("invalid-policy-target")

    def matches(self, invocation: Invocation) -> bool:
        return (self.scope, self.action, self.resource) == (
            invocation.scope,
            invocation.action,
            invocation.resource,
        )


@dataclass(frozen=True)
class GrantPolicy:
    revision: PolicyRevision
    target: PolicyTarget
    category: str = "grant"

    @property
    def reference(self) -> ResourceReference:
        return self.revision.reference

    def __post_init__(self) -> None:
        if type(self.revision) is not PolicyRevision or type(self.target) is not PolicyTarget:
            raise InvalidValue("invalid-grant-binding")
        self.revision.__post_init__()
        self.target.__post_init__()
        if self.category != "grant" or self.revision.definition.scope != self.target.scope:
            raise InvalidValue("grant-inheritance-prohibited")


@dataclass(frozen=True)
class ConstraintRevision:
    reference: ResourceReference
    owner_scope: Scope
    owner: PrincipalReference
    target: PolicyTarget
    requirements: tuple[Expression, ...]
    obligations: tuple[Obligation, ...] = ()
    category: str = "constraint"

    def __post_init__(self) -> None:
        tenant_scope(self.owner_scope)
        if (
            type(self.reference) is not ResourceReference
            or type(self.owner) is not PrincipalReference
            or type(self.target) is not PolicyTarget
            or self.category != "constraint"
        ):
            raise InvalidValue("invalid-constraint")
        self.target.__post_init__()
        if self.owner_scope != self.target.scope and not (
            self.owner_scope.kind == "organization"
            and self.target.scope.kind == "workspace"
            and self.owner_scope.organization_id == self.target.scope.organization_id
        ):
            raise InvalidValue("constraint-scope-mismatch")
        if type(self.requirements) is not tuple or not 1 <= len(self.requirements) <= 256:
            raise InvalidValue("positive-constraint-required")
        if sum(validate_expression(e) for e in self.requirements) > 256:
            raise InvalidValue("policy-work-limit")
        # Reuse policy semantic validation, including known exact-scope permission literals.
        PolicyDefinition(
            self.reference.resource_id,
            self.target.scope,
            self.owner,
            (
                Rule(
                    "constraint-validation",
                    "permit",
                    (self.owner.principal_id,),
                    (self.target.action,),
                    (self.target.resource.resource_id,),
                    self.requirements,
                    self.obligations,
                ),
            ),
        )


@dataclass(frozen=True)
class PolicySelection:
    manifest: ResourceReference
    target: PolicyTarget
    required: tuple[ResourceReference, ...]
    policies: tuple[GrantPolicy | ConstraintRevision, ...]

    def __post_init__(self) -> None:
        if type(self.manifest) is not ResourceReference or type(self.target) is not PolicyTarget:
            raise InvalidValue("invalid-selection-manifest")
        self.target.__post_init__()
        if (
            type(self.required) is not tuple
            or len(self.required) > 32
            or any(type(r) is not ResourceReference for r in self.required)
            or len({r.resource_id for r in self.required}) != len(self.required)
        ):
            raise InvalidValue("invalid-selection-references")
        if type(self.policies) is not tuple or len(self.policies) > 32:
            raise InvalidValue("invalid-selection-policies")
        seen = set()
        for policy in self.policies:
            if type(policy) not in {GrantPolicy, ConstraintRevision}:
                raise InvalidValue("unknown-policy-category")
            policy.__post_init__()
            if policy.target != self.target or policy.reference not in self.required:
                raise InvalidValue("unverifiable-policy-applicability")
            if policy.reference in seen:
                raise InvalidValue("duplicate-selected-policy")
            seen.add(policy.reference)

    @property
    def complete(self) -> bool:
        return set(self.required) == {p.reference for p in self.policies}

    @property
    def references(self) -> tuple[ResourceReference, ...]:
        return tuple(sorted(self.required, key=lambda r: (r.resource_id, r.revision)))


PolicyInput = tuple[PolicyRevision, ...] | PolicySelection


def selected_references(value: PolicyInput) -> tuple[ResourceReference, ...]:
    return (
        value.references
        if isinstance(value, PolicySelection)
        else tuple(r.reference for r in value)
    )


@dataclass(frozen=True)
class LimitContribution:
    policy: ResourceReference
    target: PolicyTarget
    obligation: Obligation

    def __post_init__(self) -> None:
        if (
            type(self.policy) is not ResourceReference
            or type(self.target) is not PolicyTarget
            or type(self.obligation) is not Obligation
        ):
            raise InvalidValue("invalid-limit-contribution")
        self.target.__post_init__()
        self.obligation.__post_init__()
        if self.obligation.scope != self.target.scope:
            raise InvalidValue("limit-target-mismatch")


@dataclass(frozen=True)
class ComposedLimit:
    target: PolicyTarget
    contributions: tuple[LimitContribution, ...]
    obligations: tuple[Obligation, ...]

    def __post_init__(self) -> None:
        expected = compose_limits(self.target, self.contributions)
        if self.obligations != expected:
            raise InvalidValue("invalid-composed-limit")


def compose_limits(
    target: PolicyTarget, contributions: tuple[LimitContribution, ...]
) -> tuple[Obligation, ...]:
    target.__post_init__()
    if type(contributions) is not tuple or len(contributions) > 32:
        raise InvalidValue("composition-limit")
    if not contributions:
        return ()
    seen: dict[ResourceReference, Obligation] = {}
    points = None
    for item in contributions:
        if type(item) is not LimitContribution:
            raise InvalidValue("invalid-limit-contribution")
        item.__post_init__()
        if item.target != target:
            raise InvalidValue("incompatible-limit-target")
        current_points = tuple(sorted(item.obligation.enforcement_points))
        if points is not None and current_points != points:
            raise InvalidValue("incompatible-enforcement-phase")
        points = current_points
        if item.policy in seen and seen[item.policy] != item.obligation:
            raise InvalidValue("conflicting-limit-identity")
        seen[item.policy] = item.obligation
    return (
        Obligation("max-rows", min(o.value for o in seen.values()), target.scope, points or ()),
    )


def compose_obligations(
    target: PolicyTarget, contributions: tuple[LimitContribution, ...]
) -> ComposedLimit:
    obligations = compose_limits(target, contributions)
    normalized = tuple(
        sorted(set(contributions), key=lambda c: (c.policy.resource_id, c.policy.revision))
    )
    return ComposedLimit(target, normalized, obligations)


KNOWN_ANALYTICS_ACTIONS = (
    "resource.discover",
    "resource.read",
    "resource.create",
    "resource.edit",
    "resource.delete",
    "query.execute",
    "pipeline.execute",
    "tool.discover",
    "tool.execute",
    "data.sample",
    "data.export",
    "ai.expose",
    "bi.expose",
    "data.materialize",
    "resource.publish",
    "extension.install",
)


@dataclass(frozen=True)
class ActionDeclaration:
    action: str
    scope_kind: str
    owner: str
    permission_id: str | None
    resource_kind: str = "isolated-synthetic-resource"
    required_facts: tuple[str, ...] = ("verified-context", "exact-resource", "current-candidates")
    policy_capability: str = "typed-policy-selection"
    enforcement_capability: str = "synthetic-result-manager"
    production_facts: bool = False
    production_enforcement: bool = False
    enabled: bool = False

    def __post_init__(self) -> None:
        identifier(self.action)
        if (
            self.enabled is not False
            or self.production_facts is not False
            or self.production_enforcement is not False
        ):
            raise InvalidValue("production-action-activation-prohibited")
        if (
            self.resource_kind != "isolated-synthetic-resource"
            or self.scope_kind not in {"organization", "workspace", "platform"}
            or not isinstance(self.owner, str)
            or not 1 <= len(self.owner) <= 128
            or self.required_facts != ("verified-context", "exact-resource", "current-candidates")
            or self.policy_capability != "typed-policy-selection"
            or self.enforcement_capability != "synthetic-result-manager"
        ):
            raise InvalidValue("unsupported-action-declaration")
        if self.permission_id is not None:
            if not any(
                (p.action, p.scope_type, p.permission_id, p.owner)
                == (self.action, self.scope_kind, self.permission_id, self.owner)
                for p in (*PERMISSIONS, *ISOLATED_SECRET_PERMISSIONS)
            ):
                raise InvalidValue("unapproved-action-mapping")
        elif self.action not in KNOWN_ANALYTICS_ACTIONS:
            raise InvalidValue("unknown-canonical-action")

    @property
    def isolated_evaluable(self) -> bool:
        return self.permission_id is not None and self.scope_kind in {"organization", "workspace"}


@dataclass(frozen=True)
class ActionRegistry:
    declarations: tuple[ActionDeclaration, ...] = ()

    def __post_init__(self) -> None:
        if type(self.declarations) is not tuple or len(self.declarations) > 32:
            raise InvalidValue("invalid-action-registry")
        seen = set()
        for item in self.declarations:
            if type(item) is not ActionDeclaration:
                raise InvalidValue("invalid-action-declaration")
            item.__post_init__()
            if (item.action, item.scope_kind) in seen:
                raise InvalidValue("duplicate-action-declaration")
            seen.add((item.action, item.scope_kind))

    def declare(self, declaration: ActionDeclaration) -> "ActionRegistry":
        return ActionRegistry(self.declarations + (declaration,))

    def eligible(
        self,
        action: str,
        scope: Scope,
        resource_kind: str,
        facts_available: bool,
        enforcement_available: bool,
    ) -> bool:
        self.__post_init__()
        return (
            facts_available is True
            and enforcement_available is True
            and any(
                d.action == action
                and d.scope_kind == scope.kind
                and d.resource_kind == resource_kind
                and d.isolated_evaluable
                for d in self.declarations
            )
        )


def existing_actions() -> ActionRegistry:
    return ActionRegistry(
        tuple(
            ActionDeclaration(p.action, p.scope_type, p.owner, p.permission_id) for p in PERMISSIONS
        )
    )


def isolated_secret_actions() -> ActionRegistry:
    return ActionRegistry(
        tuple(
            ActionDeclaration(p.action, p.scope_type, p.owner, p.permission_id)
            for p in ISOLATED_SECRET_PERMISSIONS
        )
    )
