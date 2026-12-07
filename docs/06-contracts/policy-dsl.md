# Policy DSL

Status: draft engineering specification; no production implementation exists.

## Decision input and portable rules

The [policy schema](../../schemas/policies/policy.schema.json) defines permit/deny rules with subjects/actions/resources, a conjunction of [typed expressions](../../schemas/policies/expression.schema.json) and [mandatory structured obligations](../../schemas/policies/decision.schema.json#/$defs/Obligation). No wildcard or grant-by-ownership is implicit. This is product-owned, not OPA/Rego syntax.

## PAP, PIP, PDP and PEP

PAP validates, versions and publishes authorized policy definitions without letting an editor self-escalate. PIP resolves authoritative identity/membership/role, ownership, classification, source, environment and destination attributes. PDP evaluates a normalized trusted request and returns a decision plus obligations. PEP at every ingress, planning, runtime, storage and delivery boundary enforces the decision and mandatory obligations. A trusted PDP response is not a permanent capability; a PEP must verify context, audience, freshness and supported enforcement.

## Decision request and response

[Request](../../schemas/policies/decision.schema.json#/$defs/Request) contains verified subject/principal, organization/workspace membership, group IDs, role assignments and allowlisted trusted attributes; enumerated action; resource ownership/classification/attributes; origin, consumer, environment, approved destination, request time and validated TenantContext. Client selectors may request a resource/destination, but PIP resolves actual attributes. Caller-supplied branch/classification/roles or decision IDs are not authoritative. Internal evaluation is not an unrestricted public arbitrary-subject API; public preview uses authorized server-owned synthetic fixture IDs.

For explicit platform resources, the request uses PlatformResourceOwnership and PlatformContext; organizationMembership is inapplicable, not silently trusted as absent tenant authority. For tenant resources, the schema conditionally requires TenantContext and organizationMembership, and semantic validation also requires workspace membership for workspace actions. Ordinary policy conditions cannot refer to data rows; the branch-manager example uses organization equality for applicability and a typed data predicate only in its row-filter obligation.

Decision actions describe concrete operations, while permission IDs describe independently assigned catalogue grants. Legacy tool requirements such as `analytics.execute` are additional restrictions and must map through the reviewed permission catalogue; they are not aliases that automatically authorize `query.execute`, `pipeline.execute` or `tool.execute`. Evaluate concrete action plus all transitive resource/source/exposure requirements; an unknown action or permission mapping denies.

[Response](../../schemas/policies/decision.schema.json#/$defs/Response) includes decisionId, effect, reason codes, pinned applicable policy references, evaluation/expiry, obligations, required PEPs and correlation. `allow` is eligible only while current and when all mandatory obligations are enforceable. `deny` always prohibits. `not-applicable` means no policy grants the action. `indeterminate` means missing/type-invalid attributes or uncertain evaluation. `evaluation-failure` means engine/dependency failure. All four non-allow outcomes fail closed externally; sanitized reasons avoid resource enumeration.

## Typed expression grammar

Operands are an attribute reference (namespace subject/resource/context/data, validated path, declared valueType) or typed literal. Strings, integers, exact decimal strings, booleans and string-lists are supported. Data namespace is allowed only for a row-filter obligation compiled into a validated logical predicate; ordinary authorization attributes cannot execute source reads.

`eq/ne` require compatible types; `in/not_in` compare a scalar against a compatible list; `gt/gte/lt/lte` require ordered compatible numeric/date-like types as explicitly supported; `exists` tests presence without fetching data. `and/or/not` compose expressions. Phase 1 uses equality, membership, existence and boolean composition; range operators are reserved until type/candidate-evaluator tests pass. No Python/JS/SQL/shell strings, regex execution, dynamic function names or `eval/exec` exist.

Missing required attribute yields indeterminate; `exists` returns false for absent and true for present non-null; explicit null is not equal to an absent value and comparisons involving null are indeterminate. String/number/decimal/list types do not implicitly coerce. Application validation verifies declared types against PIP catalogue, operator arity, namespace permission and expression limits. Proposed safety ceilings are depth 16, 256 total nodes, 32 boolean children, 256 list entries; these are evaluation guardrails, not performance benchmarks. Exceeding a bound or invalid expression denies before evaluation. Decimal precision and ordering require exact arithmetic, not float conversion.

## Composition, revision and revocation

Proposed restrictive combining algorithm: evaluate all applicable mandatory platform/organization constraints, then scoped grants; explicit deny wins, missing required constraint evaluation denies, and at least one valid scoped permit is needed. Union restrictive row predicates with AND, column allowlists with intersection, denylists with union, numeric limits with minimum and destinations/locality with intersection. Conflicting masks or empty allowed sets deny unless a formally reviewed stronger combination exists. Workspace/user permits cannot relax organization restrictions. Resolve/pin policy revisions for provenance while rechecking current authoritative revocation epochs at dispatch and delivery.

## Obligation enforcement matrix

Every obligation has a closed typed parameters object, explicit scope, required enforcementPoints, mandatory=true, failureBehavior=deny and auditRequired=true. The response schema rejects unknown obligation categories; a runtime with an older supported set must additionally deny structurally valid but unsupported mandatory categories.

| Obligation | Parameters | Required owner/enforcement |
|---|---|---|
| row-filter | typed data predicate | Planner/native SQL/runtime before reads and intermediates; deny unsafe rewrite |
| column-allowlist / column-denylist | column IDs | Planner/runtime/result; include filter/sort/join/derived use, not display alone |
| column-mask | column, approved strategy | Result/output and any permitted derived artifact; inference policies remain separate |
| max-rows / max-bytes | positive value | Admission/runtime/result/page/export; truncation must be labelled |
| query-timeout | seconds | Dispatcher and driver/runtime cancellation |
| resource-limits | CPU milliseconds, memory MiB, temporary bytes, concurrency | Admission and isolated worker, shared across DAG branches |
| data-locality | allowed environment IDs | Router/runtime/cache/storage and control/result transfer |
| classification | allowed labels | Planner/output/artifact/AI/BI/event destination checks |
| export-restriction / ai-exposure / bi-exposure | allowed boolean | REST/MCP/result/assistant/BI; read permission cannot substitute |
| approved-destinations | destination IDs | Connector/LLM/BI/event egress broker; not arbitrary URLs |

REST and MCP resolve action/context and never expose hidden resources/tools. Query planner/runtime/native SQL and pipeline enforce transitive source/row/column constraints. Result Management enforces masks, sizes, quality and provenance disclosure. Assistant/provider and BI enforce independent exposure/destination rights. Cache and managed analytical storage key by scope, dependency revisions and effective policy fingerprint, reauthorize reads, and never broaden a cached permit. Extension Runtime brokers only scoped operations. No alternate execution path bypasses these PEPs.

Aggregation does not automatically declassify. Predicates, sorts, joins, derived columns and small groups can infer denied data; deny restricted-column derivations unless an approved aggregate/inference policy and enforceable plan exists. Minimum-group/disclosure mechanisms remain a later review, not an implemented anonymization guarantee.

## Synthetic examples and validation boundary

Ten examples cover branch-manager row filters, national-ID mask, external LLM deny, BI export deny, workspace scope, size limits, organization override, service tool execution, MCP discovery and cross-tenant deny under [policy fixtures](../../examples/policies/README.md). [Request](../../examples/policies/decision-request.json), [response](../../examples/policies/decision-response.json), malformed expression and unsupported obligation fixtures are mapped to schemas. Structural acceptance is not evidence that these policies are actually evaluated or enforced. Organization/workspace mapping and conflicting policy sets need future integration tests.

- **FR-PDP-001:** All protected PEPs require a current allow and fully supported mandatory obligations; every other decision outcome denies.
- **AC-PDP-001:** Revoke permissions during execution, change policies concurrently, reuse a cache under another context, and inject unknown obligations; no alternative REST/MCP/query/pipeline/AI/BI path releases protected data.

VAL-006 remains security/runtime validation pending: compare a product basic evaluator against candidate OPA for type, combining, obligation, concurrency and outage behavior; schema tests do not resolve it.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
