# Slice05.2 policy semantic decision brief

Historical pre-approval decision brief. D01–D08 architectural direction was subsequently
approved in the Slice05.2.1 task, conditional on contract reconciliation. See the
[current scoped decision record](slice-05-2-1-policy-semantics.md); this does not retroactively
accept every detailed proposal or any public contract/production extension below.

Status: **Proposed — architecture-owner decision required**. No ADR status is changed.
Owner: Data Governance/Security architecture; linked validation issue VAL-006 remains Open.
Related direction: ADR-020/021/036/039 and [canonical policy DSL](../06-contracts/policy-dsl.md).
ADR-060 is not modified. See [implemented bounded subset](slice-05-2-policy-foundation.md).

## Gap 1 — combining, mandatory applicability and revision selection

Default deny, explicit deny precedence and non-relaxation of organization constraints are
established by FR-POLICY-002/SEC-POLICY-001. The DSL calls the detailed multi-level combining
algorithm **Proposed**. It does not finalize discovery/mandatory selection completeness,
indeterminate relevance, multiple permits/revisions or policy epoch consistency.

Security impact: a caller-selected subset could omit a mandatory organization constraint;
an unrelated permit could mask a failed constraint or stale revision.

Alternatives:

1. Retain the single closed fixture selection: safe and implementable now, no multi-level claims.
2. Approve an authoritative selection plan listing all mandatory platform/organization
   constraints plus exact-scope grants; evaluate all constraints, deny wins, missing/failed
   mandatory evaluation denies, at least one valid scoped permit required. Review explicit
   epoch/version and transaction/dispatch/delivery checks.
3. Permit-overrides/fallback scope search: reject; conflicts with established requirements.

Recommendation: option1 for this slice, option2 only after owner approves its formal semantics
and conformance corpus. Current implementation rejects multiple revisions/matching permits;
it implements no speculative ancestor selection, inherited access or generalized combining.

## Gap 2 — obligation composition and enforcement identity

AND row predicates, intersect column allowlists, union denylists, minimum numeric limits,
destination/locality intersections and conflicting-mask denial remain proposed mechanics.
Canonical obligations are mandatory, scoped, audited and capability-checked; unsupported ones
must deny. A manifest/caller assertion is not evidence that a runtime enforces them.

Alternatives: reject multiple obligations; approve type-specific restrictive algebra with
formal conflicts/empty-set behavior and actual adapter conformance; or last-wins merging.
Recommendation: retain rejection now; formally review restrictive algebra later. Last-wins/
least-restrictive behavior is unacceptable. Current max-rows support is only a single synthetic
result-manager check. No real query/row/column/mask/locality/exposure enforcement is accepted.

## Gap 3 — analytics actions versus current grant catalogue

schemas/policies/decision.schema.json#/$defs/Request lists analytics/resource actions. The
current Governance PERMISSIONS catalogue maps only organization.create, membership.edit,
role.edit, workspace.create and workspace.edit. Existing concrete management OpenAPI actions
justify the internal administrative subset, not aliases to query.execute/resource.read/tool.execute.

Alternatives: retain unsupported analytics actions; approve exact per-action/resource/source/
exposure grant mappings and extend the owned catalogue with security tests; or alias an
administrative/legacy analytics.execute permission to multiple operations.
Recommendation: retain unsupported actions now, obtain explicit catalogue/contract approval
before the second option. Reject aliases. No public request schema is changed; internal
administrative invocation is explicitly not mapped to that analytics request enum. Canonical
Policy/Expression/Obligation/Response mapping remains compatible. Production Request transport
coverage and analytics resource authority remain incomplete.

## Gap 4 — production attributes, policy revocation and operation atomicity

The accepted resolver provides local human sessions and exact tenant candidates. It has no
source ownership/classification registry, complete resource grants, policy epoch, service identity,
PDP-token authority, production audit or atomic effect port. A fresh decision can become stale
before a later effect; a weakly retained local handle is neither a distributed capability nor a cache.

Recommendation: use only explicitly synthetic resource facts and fixed request metadata now.
Design authoritative resource/PIP/epoch and transaction-bound PEP ports separately, preserving
ADR-060's existing limits. Production composition remains disabled. No additional database
migration or new PostgreSQL test is justified merely by these unchanged context calls; the
current offline suite claims port integration, not new real-DB validation.

## Approval request and compatibility

Owner should review/accept or reject the isolated single-revision subset independently, then
explicitly decide the proposed combining/obligation/action extensions before implementation.
No proposal is Accepted here, no automatic approval workflow is invented, and P1-010 remains
Partial. Public schema/OpenAPI expansion requires a separate reviewed contract change; external
OPA/Cedar adapters require actual product-semantic conformance, not assumed equivalence.
