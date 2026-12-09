# Slice05.2 isolated policy foundation

Historical Slice05.2 profile below is preserved. The current compatible typed-selection
extension and D01–D08 approval are recorded in [Slice05.2.1 semantics](slice-05-2-1-policy-semantics.md).
Legacy profile assertions remain supported; the new profile does not activate production.

Status: implemented isolated subset; P1-010 Partial; protected runtime disabled.
Owner: Data Governance. Normative direction: [policy DSL](../06-contracts/policy-dsl.md),
[policy specification](../05-subsystems/policy-engine.md), FR-PDP-001, FR-POLICY-001..003,
SEC-POLICY-001 and SEC-TENANT-001. See the [actual report](phase-01-slice-05-2-report.md)
and [pending semantic decisions](slice-05-2-policy-decisions.md).

## Logical packages and trust boundaries

- eaag_domain.policy: pure immutable definitions/revisions, rules, attribute registry,
  expression validation/evaluation, typed results and obligations. Reuses public Governance
  Scope/PERMISSIONS and canonical identifiers; it is not a second RBAC context/catalogue.
- eaag_application.policy: product-owned PIP/PDP/source/enforcement/audit ports and invocation
  orchestration. No adapter/database/framework imports or arbitrary trusted-attribute dictionary.
- packages/policy-engine/src/eaag_policy_engine: reference evaluator, fixture PAP/source,
  resolver-backed PIP, canonical mappings and explicitly synthetic resource/PEP/audit adapters.
  Uses the existing development distribution, not a new service/distribution or third-party engine.
- eaag_control_plane.policy_test: explicit isolated-policy-reference-test composition only.
  Production and implicit modes reject before inspecting dependencies; no startup hook or endpoint.

PAP validates typed candidate definitions and produces immutable PolicyRevision references.
PIP calls the accepted Slice05.1 ContextResolver rather than trusting supplied context objects.
PDP uses one deterministic validated revision and current exact-scope candidates. PEP consumes
an origin-bound local handle, revalidates context/revision/resource and requires audit/capability
checks before the one composed synthetic operation. Existing Governance mutation Authority
ports are not rewired to this evaluator. ADR-060 and its transaction machinery are unchanged.

## Contracts and directly supported subset

| Existing contract | Mapping / implementation |
|---|---|
| schemas/policies/policy.schema.json |Single-spec-rule policy mapping with tenant metadata; internal multi-rule definitions are not fabricated public DTOs |
| schemas/policies/expression.schema.json |eq/ne/in/not_in/exists/and/or/not; exact typed immutable operands |
| schemas/policies/decision.schema.json#/$defs/Response |All five outcomes, pinned references, bounded reasons, timestamps/expiry, mandatory obligations and required enforcement points |
| decision.schema.json#/$defs/Obligation |max-rows, mandatory=true, failureBehavior=deny, auditRequired=true; synthetic result-manager capability only |
| decision.schema.json#/$defs/Request |Not exposed/implemented as an arbitrary-subject endpoint; administrative action gap remains explicit |
| foundation.schema.json |Existing Scope/ResourceReference/PrincipalReference values and accepted TenantContext acquisition; no wire changes |
| platform-foundation.yaml |Policy list/create/update/get/preview/publication remain unimplemented; no API/schema changes |

The established Governance catalogue maps membership.manage→membership.edit,
role.manage→role.edit, workspace.create→workspace.create and workspace.manage→workspace.edit
within their exact tenant scopes. These internal administrative actions can target only fixture
resources and a synthetic operation here, never actual management mutations. Platform
organization.create remains unsupported because the accepted resolver has no PlatformContext.
The analytics action enum has no approved grant mappings in the existing registry; query,
resource, tool, export, AI and BI actions deny rather than aliasing existing permissions.

## Definition, revision, applicability and combining

Definitions and revisions are different immutable values, with canonical stable identity and
explicit ResourceReference revision. Candidate changes produce a new value; no mutable policy
is evaluated. The fixture PAP grants no publication authority. InMemoryPolicies fixes the
complete fixture revision selection at composition; callers cannot omit constraints, supply
another grant set or search wider scopes. Revoking a fixture reference blocks its reuse.
Duplicate revision identities are rejected, not last-write-wins replacement.

Only exact organization/workspace equality applies. Resource facts are synthetic, versioned
and exact-scope; there is no production resource owner repository, sharing, scope hierarchy,
implicit inheritance or mandatory ancestor-policy discovery. A multi-revision selection fails
closed. Within the one revision, all target-matching rules are evaluated in stable rule-ID
order: explicit deny wins; any applicable indeterminate blocks Allow; one matching permit
requires the existing action-mapped permission. No grant gives not-applicable. Multiple matching
permits fail closed as unsupported composition; no restrictive merger is silently accepted.

## Expressions and attribute registry

Only exact string, signed64-bit integer, boolean and immutable string-list values are supported.
No coercion, decimal/range/date/string-pattern/function/property traversal/source-read operators.
Decimal and ordering are schema vocabulary, not implemented semantic support. Literal code
strings are data, never executed. No eval/exec/dynamic imports in policy evaluation.

eq/ne require the same declared type; in/not_in require string against string-list. exists is
explicit non-null presence. Missing or null comparisons are indeterminate; not preserves unknown.
The isolated boolean subset conservatively propagates any unknown child through and/or rather
than using partial evaluation to grant. Required registered facts are separately checked before
PDP evaluation, so not-exists cannot turn missing required information into Allow. Absence of an
optional workspace attribute in an organization request is intentionally observable via exists.

Registry entries define owner, origin, type, optionality, scopes, sensitivity and operations:
subject principalId/organizationId/workspaceId/authenticationStrength/permissionIds; synthetic
resource organizationId/workspaceId/classification; composition-owned context consumerType and
environmentId. All are internal authorization metadata. Group/branch/destination/source/workload
facts are not invented. Permission conditions reuse the exact candidate collection; literal
permission IDs are checked against the existing scope catalogue. Unknown attributes, types,
permissions or operators fail validation. No caller-extensible attribute dictionaries exist.

Candidate safety bounds: depth16, total256 expression nodes per policy, boolean width32,
list entries256, literal strings512 characters, rules32, target IDs256, policy selections32
(only one currently evaluable), synthetic resources32, max-rows1..10000, at most128 outstanding
local handles. Iterative validation bounds trees before recursive evaluation; work across rules
is bounded. These are isolated engineering guardrails, not deployment sizing/latency guarantees
or a network-body parser quota. No public deserialization endpoint exists.

## Obligations, normalization, enforcement and audit

Only max-rows is represented, with one mandatory obligation at most. Foreign scope, unknown
category, invalid parameters, deny-rule obligations, duplicates/composition or unrecognized
enforcement points are rejected. A known canonical but unsupported enforcement point cannot
execute. PEP capability is selected by the trusted composition, not by an invocation flag.
Missing/lost support denies and does not silently remove obligations from a decision.

The synthetic result adapter checks its finite integer tuple against max-rows **before** its
invocation counter/result release; oversized results deny, never silently truncate. This is
not a query limit, row filter, mask, export restriction or real result-management adapter.
Other analytics obligations remain unsupported; future representation is not enforcement.

Public normalized decisions omit private context/proofs/facts/attribute dictionaries; internal
binding retains authentication object identity, exact invocation object, principal/session/context
versions, scope/action/resource/revisions, freshness and evaluator origin. A plain Allow DTO,
unissued handle, other service's handle, modified/equal-cloned invocation or different authentication
cannot execute. Consumption happens before checks; retries after any attempt need a new evaluation.
Handles are weakly retained, bounded, in-process and nontransferable—not signed tokens, caches,
distributed capabilities or cryptographic provenance. Caller-supplied callbacks are not accepted.

At enforcement, the accepted resolver revalidates current identity/membership/candidate facts;
the fixed pinned selection/resource facts are reread, capabilities/audit checked, original expiry
retained and checked again after synthetic audit. No successful evaluation extends original context
validity. Clocks/references are injected, not read from expressions. Same trusted Python process
can replace adapters or mutate internals; it is not an untrusted plugin security sandbox.

The policy AuditIntent port projects decisions/invocations/verified principals to a synthetic
adapter. Existing Governance Audit.stage requires a transaction and is deliberately not reused
with an invented transaction. Evaluation evidence and pre-operation intent must be available;
unavailability prevents issuance/effect. Synthetic events retain decision/request/correlation/
effect/phase only, not credentials or fact dumps. Full scoped canonical audit records, all PEP
rejection attribution, durable intent/outbox, terminal outcomes/recovery are not implemented;
this boundary contributes no VAL-017 closure.

## Threat analysis and remaining gates

| Threat | Isolated control / limit |
|---|---|
| Forged identity/context/candidates |No context argument or trusted-attribute injection API; actual resolver invocation/revalidation |
| Tenant/sibling escape or inheritance |Exact context/resource/policy scope; closed fixture selection, no fallback search |
| Missing/null facts inverted into grant |Strict types, explicit unknown, required-fact check and unknown-preserving negation |
| Policy code/complexity attack |Closed nodes/registry, no execution, iterative depth/node/work/list limits |
| Unknown obligations or weak composition |Closed supported subset, capability checks at evaluation and enforcement; unsupported composition denies |
| Forged/replayed decision |Origin-bound opaque issuance, authentication/invocation identity, one-use consume and expiry checks |
| Revocation after evaluation |Current resolver/revision/resource checks before synthetic effect; not atomic with later real effects |
| Outage or engine bug |Distinct evaluation-failure/indeterminate, safe bounded reasons, no fallback Allow |
| Information disclosure |Canonical mapping excludes private proofs/facts; runner withholds unrestricted traceback/driver values |

Future source/semantic/metric/dataset/SQL/query/pipeline/MCP/AI/export/BI adapters require owned
versioned facts, reviewed action mappings, source/exposure rights and actual PEP capabilities.
No SQL generation, network lookups, analytical runtime, external policy engine or durable store
is added. OPA/Cedar conformance, mandatory constraint discovery/combining, revocation epochs,
transaction-bound decisions, job/delivery enforcement, real audit/secret/identity integrations
remain separate reviews. All VAL gates and protected runtime remain Open/disabled.
