# Slice05.2.1 policy semantics decision and contract reconciliation

Status: D01–D08 architectural direction **approved by the architecture owner in this task**;
the implemented bounded mechanics below are compatible internal refinements, not approval of
new public contracts or production behavior. Data Governance owns P1-010, which remains Partial.
ADR-020/021/036/039 apply; ADR-060 and all ADR statuses remain unchanged. The earlier
[decision brief](slice-05-2-policy-decisions.md) records its historical pre-approval state.

## Pre-implementation reconciliation

| Decision | Requirements/contracts/ADRs | Existing behavior and difference | Classification and authorized scope | Security acceptance |
|---|---|---|---|---|
| D01 Multi-level combining |FR-POLICY-002/003, SEC-POLICY-001; policy-dsl composition; ADR-020/039 |Legacy single exact-scope revision; typed complete selection is missing |Compatible internal refinement: explicit organization constraint targeting one same-organization workspace operation, exact grants; platform/resource levels deferred |No inherited grants, foreign/sibling policy, omitted restriction or incomplete source can allow |
| D02 Grant/Constraint |FR-POLICY-001/002; policy.schema permit/deny; ADR-020/036 |No category on public policy spec |Compatible internal refinement: distinct grant binding and positive mandatory ConstraintRevision; no public enum added |Constraints only satisfy/restrict; false/unknown/missing positive requirements block; they never grant |
| D03 Restrictive composition |FR-PDP-001; decision.schema Obligation/max-rows; policy-dsl minimum limits; ADR-020 |One max-rows, composition rejected |Explicitly supported by contracts plus approved direction: same-target/scope/phase/unit max-rows minimum with immutable contribution provenance |Unknown families/units/targets/conflicts fail closed; actual synthetic row-count check remains required |
| D04 Extensible actions |Governance PERMISSIONS; decision.schema Request.action; ADR-020 |Admin catalogue only; analytics mapping gap |Compatible internal refinement: immutable metadata declaration/activation boundary, no new executable mapping |Known/declared is not production-enabled; no client registration or analytics alias |
| D05 Fact ownership |FR-CONTEXT-001, SEC-TENANT-001; TenantContext; ADR-039 |Resolver PIP and synthetic resources already implemented |Already implemented; preserve owning ports, freshness and exact candidates; no new production facts |Fabricated context/resource origins and arbitrary attributes cannot authorize |
| D06 Operation PEP |FR-PDP-001, FR-AUDITINTENT-001 partial; Response; ADR-020 |One-use handle and synthetic audit already implemented |Compatible internal refinement: bind complete manifest/provenance, re-evaluate before effect, concurrent local consumption test |Replay/substitution/lost restrictions/capabilities/audit failure prevent invocation |
| D07 Incremental integration |readiness gates, VAL-006/013/016/017; ADR-036/060 |Production disabled |Deferred production integration; author real-resolver tests and user-only regression handoff |No production policy source, operation, migration or grants |
| D08 Independence |ADR-020/029/030; dependency rules |Product domain/ports/reference evaluator |Already implemented; preserve standard-library semantics and future conformance corpus |No external engine, SDK, service or dependency installation |

The public Policy schema has no grant/constraint/applicability fields. Internal types avoid a
public contract extension. Platform policy metadata and authoritative PlatformContext/resource
facts are incomplete for this path: do not infer platform from missing organization. General
resource-scope policies, ancestor discovery, negative-only constraint satisfaction, analytics
permission mappings and other obligation families remain unsupported, not silently specified.
No additional approval is requested for D01–D08. Only a later incompatible contract extension
or a deferred semantic expansion needs a separate detailed decision.

## Selected bounded mechanics

The existing untyped tuple-source profile retains its conservative single-revision behavior
and all original assertions. A new explicit typed selection profile supplies an immutable
versioned manifest, exact operation target, complete expected revision set and typed policies.
The fixture source owns selection; request references must equal the complete manifest set.
Unavailable source is failure; a missing expected revision is indeterminate, never an empty set.
Order normalizes by canonical revision references. Same policy ID at different revisions in
one manifest is rejected. An intentionally empty complete manifest is genuinely no grant.

A grant binds the existing immutable PolicyRevision to its exact operation target; its owned
scope must equal that target scope. A constraint owns an explicit organization/workspace scope
but separately targets exactly one action/resource revision/scope. Organization→workspace
restriction is allowed only within the same organization and an explicit binding. Workspace
constraints cannot affect siblings or a broader organization operation. Neither is inheritance.
Only positive constraints are supported: nonempty required expressions all true means satisfied;
false means violated/deny, unknown means indeterminate. An unmatched rule is never substituted
for positive constraint satisfaction. Legacy grant deny rules still override permits.

Applicable denies win; mandatory unknown blocks; no matching grant is not-applicable; current
mapped exact-scope candidate remains necessary. Multiple matching permits contribute compatible
mandatory max-rows bounds. Constraints cannot create permits. All participating policy and
constraint revisions remain identifiable in canonical response references and internal provenance.

## Combining truth table

| Complete applicable set | Combined effect | Obligations / enforcement |
|---|---|---|
| Empty |not-applicable |No operation |
| Satisfied constraints only |not-applicable |No operation; satisfaction is not a grant |
| Eligible matching grant |allow |Only after current facts, capability, audit and binding checks |
| Grant + satisfied mandatory constraints |allow |Minimum compatible max-rows; preserve every contributing revision |
| Grant + explicit deny or violated constraint |deny |No operation |
| Grant + unknown mandatory constraint |indeterminate |No operation |
| Grant + incomplete selection |indeterminate |No operation; cannot drop absent policy |
| Multiple grants / multiple satisfied constraints |allow if otherwise eligible |Compatible restrictive composition only; never first-match |
| Incompatible obligation phases/targets/scope |non-allow |No merger or weak fallback |
| Unsupported/foreign/sibling scope or category |validation rejection/non-allow |Never disappears as irrelevant |

## Obligation capability and unsupported matrix

Only max-rows is represented, validated, composed, capability-checked and actually enforced in
the integer-tuple synthetic result-manager harness. Value is integer1..10000, unit rows, same
resource revision/action/scope and identical required enforcement-point set. No restriction is
distinct from a bound; zero is invalid, not unlimited. Identical compatible contributions may
deduplicate without losing distinct policy revision provenance; conflicting contributions from
one identity reject. Min is commutative/associative/idempotent and restrictively monotone for
these comparable bounds. All composed obligations retain mandatory/audit/failure-deny semantics.

Column sets, row predicates, masks, timeouts, max-bytes, boolean exposure restrictions, resource
limits/locality/destinations remain deferred. Their schema representation does not establish
field identity, SQL null/join semantics, compatible units or real enforcement. In particular
empty allowed columns must never become unrestricted; no set/wildcard/mask-ranking algorithm
is implemented. No raw SQL or source operation is generated.

## Fact, action and production boundaries

Identity owns sessions/principals, Organization Management owns scope/membership, Governance
owns candidates; the existing PIP/resolver remains unchanged. Resource facts are synthetic
only. Attribute owners/origins/types/limits remain the existing registry; no new client facts.
An immutable action declaration describes catalogue identity, owner, scope, synthetic resource
kind, required facts, permission mapping, policy capability and synthetic enforcement. Known,
isolated-evaluable, production-authoritative, enforceable and enabled are distinct; declaration
cannot activate production or supply a missing mapping. Canonical analytics actions are inventoried
without speculative aliases or executable registrations.

PEP keeps lock-protected local single consumption, original authentication/invocation identities
and expiry. It rechecks the exact selection/manifest, context and resource, then reevaluates to
reject lost obligations/provenance before trusted capability/audit and synthetic invocation.
This is process-local replay protection, not distributed tokens or real transaction atomicity.
Audit remains synthetic; full scoped durable/rejection/terminal evidence and TOCTOU elimination
are deferred. All readiness and VAL gates remain Open/disabled.
