# Phase 1 Slice05.2 — isolated Central Policy Engine foundation

## 1. Executive outcome

**ARCHITECTURE DECISION REQUIRED — POLICY SEMANTICS.** Independently authorized, unaffected
P1-010 subset is implemented and validated offline: typed policy domain, fixture PAP, trusted
resolver-backed PIP, deterministic bounded reference PDP, canonical decisions, one supported
synthetic obligation and origin-bound single-use synthetic PEP. No production authorization.

Actual final regression341/341 offline, policy87/87, architecture33/33 and parity132/132 pass;
targeted sets overlap, not additional unique tests. All378 historical IDs remain in472
discovered tests. The131 PostgreSQL tests were discovered only, not rerun. Broader combining,
analytics action mappings and obligation algebra require explicit owner review of the
[Proposed decision brief](slice-05-2-policy-decisions.md). P1-010 remains Partial.

## 2. Verified baseline

Started main with clean working tree and no staged files. HEAD and local origin/main are
9cfd72c969986763f3e7af2c8dc15513d13c3757, message
feat(platform): add tenant context resolution and scoped continuity validation.
No fetch/pull/remote server-state verification. Existing validation Python3.12.10 on win32
was reused; no package installation or editable refresh. Comparable pre-edit inventory979
files is external at C:\Users\user\AppData\Local\Temp\opencode\slice052-before.json.
Private .slice02-test, venv/cache/.git files are excluded, not copied into evidence.

Fresh [baseline offline](../slice-05-2-baseline-offline-results.json):247/247, no failures/
errors/skips. [Baseline discovery](../slice-05-2-baseline-discovery.json):378 IDs, no fixtures
or database execution. Historical user evidence remains the only131-DB pass evidence.

## 3. Contract and requirement inventory

Reviewed root/nested instructions, package READMEs, architecture/dependency rules, backlog,
requirements/security contracts, readiness/VAL issues, ADR-020/021/036/039/060 directions,
Slice04/04.1/05.1 reports, closeout evidence, resolver/candidates/authority/audit/coordinator
ports and runners. Actual P1-010 title is **Policy abstraction and typed validator**, owner
Data Governance, dependencies P1-008/P1-009, deliverables normalized decisions and obligation
capability checks; acceptance unknown/indeterminate/unsupported mandatory obligation denies.
Required type/operator/composition/candidate-evaluator tests are bounded by approved semantics.

Traceability: FR-PDP-001, FR-POLICY-001..003, partial AC-POLICY-001..003, SEC-TENANT-001,
SEC-POLICY-001 and the applicable context/audit invariants. [Contract inventory](../slice-05-2-contract-inventory.json)
records authoritative paths/hashes, directly mapped contracts, internal types and unsupported
parts. Public schemas, examples and OpenAPI remain unchanged. Internal administrative actions
are not falsely mapped into the analytics-only canonical Decision Request enum.

## 4. Implemented P1-010 subset

Typed validated immutable policy definitions/rules/revisions, closed attribute registry,
bounded expressions, explicit pinned fixture policy selection, exact scope/action candidates,
five normalized outcomes, supported mandatory obligation/capability boundary and synthetic
enforcement are implemented. No PAP endpoint/UI, production policy repository, hierarchy/
constraint discovery, new principal/resource store or production governance authority.

## 5. Selected package structure

Data Governance remains the owning bounded context. Pure eaag_domain.policy values and
eaag_application.policy ports/orchestration separate semantics from adapters. The existing
packages/policy-engine directory now holds eaag_policy_engine reference/PAP/PIP/synthetic/
mapping adapters. eaag_control_plane.policy_test is the only explicit adapter composition host.
The existing single development distribution registers these packages; no new distribution,
service or third-party dependency. [Design](slice-05-2-policy-foundation.md) explains boundaries.

## 6. Domain model

PolicyDefinition owns explicit policy_id, tenant Scope, accountable PrincipalReference and
immutable Rule tuple. Rule identity/effect/targets/conditions/obligations validate before a
PolicyRevision pins it to a canonical ResourceReference. Expression/Operand, Attribute/Facts,
Invocation/ResourceFacts, Evaluation/Effect/Truth, Obligation and Decision are product-owned
values. Closed typed inputs reject unknown capabilities; no new public lifecycle state.

## 7. PAP/PIP/PDP/PEP responsibilities

PAP validates typed fixture candidates and produces immutable revisions without activation
authority. PIP invokes the existing authoritative resolver and explicit synthetic resource
port. PDP only evaluates the validated supported subset. PEP consumes an issued local handle,
checks invocation binding/current facts/revisions/capabilities/audit and calls the composed
synthetic integer-result operation. These are logical modules, not independent network services.

## 8. Definition and revision handling

Changing a definition creates a new immutable candidate; evaluation consumes a validated
immutable revision. Duplicate references are rejected, not mutable overwrite. InMemoryPolicies
fixes the complete fixture selection at composition; caller omission/substitution denies.
Revocation of a pinned fixture reference prevents later enforcement. Durable publication,
approval, full resource lifecycle and production revision epochs are not implemented.

## 9. Typed expression semantics

eq/ne, string in/not_in, exists, and/or/not use strict string/integer/boolean/string-list
types. Integers are signed64-bit; no coercion. Missing/null comparisons are indeterminate;
exists tests explicit non-null presence; required-fact validation prevents missing authority
from granting through negation. Any unknown child conservatively propagates in boolean
composition. No decimal/order/date/regex/function/traversal/data-row/source-read execution.

Bounds: depth16, total256 policy expression nodes, boolean width32, list256, literal512,
rules32, target IDs256, source selections32 (only1 evaluable), synthetic resources32,
max-rows1..10000, outstanding local handles128. These candidate guardrails are not production
sizing/performance guarantees. Invalid trees are bounded iteratively before recursive evaluation.

## 10. Trusted attribute model

Registry entries define identifier, type, owner, trusted origin, optionality, scopes,
sensitivity and allowed operators. PIP facts derive principal/authentication/organization/
workspace/candidates from the actual resolver, resource metadata only from synthetic source,
consumer/environment only from fixed isolated composition. Unknown/dynamic attribute names,
client role/member/admin booleans and trusted-origin dictionaries are not accepted. No private
session digest/token is an attribute or policy literal. Group/source/branch/destination/workload
attributes remain unsupported rather than fabricated.

## 11. Tenant Context Resolver integration

ResolverInformation.resolve calls the actual Slice05.1 ContextResolver with opaque SessionInput
and explicit selector. A serialized identity, manually constructed ResolvedTenantContext or
unissued SessionInput cannot authenticate. At enforcement it uses the accepted resolver's
revalidate method against the internally issued previous context. Membership/session/principal/
role changes and expiry block. No alternate identity/membership store or direct repository read.

## 12. RBAC and ABAC behavior

The same exact-scope candidate collection is used, not a second assignment algorithm. Existing
Governance action→permission mappings are required alongside one explicit scoped permit and
supported attribute conditions. A role candidate alone, or a permit without the required grant,
cannot Allow. Explicit candidate conditions validate permission literals against that catalogue.
Workspace membership is independent; organization candidates do not inherit. Only existing
tenant administrative actions target synthetic resources; no real management mutation is wired.
Analytics/resource/source/exposure mappings remain absent and deny.

## 13. Policy combining semantics

One closed fixture selection, one revision, exact scope only. Within it, explicit deny wins;
applicable indeterminate prevents Allow; exactly one matching permit still needs its mapped
candidate. No match is not-applicable. Multiple matching permits or revisions fail closed as
unsupported composition. No fallback search, hierarchy inheritance, organization-constraint
omission or speculative obligation merger is enabled. The detailed restrictive multi-level
algorithm is Proposed in the canonical DSL and needs the linked owner decision.

## 14. Decision normalization

Canonical Response mapping supports allow/deny/not-applicable/indeterminate/evaluation-failure,
decisionId, stable reason codes, pinned references actually loaded, evaluation/expiry,
mandatory obligations, enforcement requirements and correlation. Actor/subject/action/resource/
scope/invocation/session binding stays internal, not invented public fields or serialized proofs.
Unknown facts/policies yield distinct indeterminate; dependency/evaluator error yields failure;
unexpected PIP adapter exceptions are not swallowed into ordinary successful negative results.

## 15. Obligation model

The supported representation is one scoped max-rows obligation with positive integer limit,
mandatory=true, failureBehavior=deny and auditRequired=true. Unknown types, malformed values,
foreign scopes, deny-rule obligations, duplicates or composition reject. Full row/column masks,
export/AI/BI/locality/destination/query restrictions remain unsupported even if schema vocabulary
exists. Representation alone is never reported as actual analytics enforcement.

## 16. Enforcement capability handling

Composition selects the synthetic result-manager capability, not the invocation caller.
Missing/lost capability or another required enforcement point prevents execution. Required
obligations remain in non-allow normalized decisions rather than being silently dropped.
Synthetic max-rows denies an oversized finite integer tuple before result release/invocation;
it does not truncate, filter source rows or provide a production query-limit adapter.

## 17. Isolated enforcement boundary

IssuedDecision is an opaque local object weakly bound to its issuing service. The ledger
retains original authentication/invocation object identities, context/freshness, pinned policy/
resource values and decision. Forged DTOs/handles, another service, equal-cloned or changed
request, different authentication/actor/action/scope/resource/revision and replay reject.
Consumption precedes checks; any retry needs fresh evaluation. Revalidation never extends
the original decision expiry; a final expiry check follows synthetic audit intent.

This is not a transferable token, cryptographic provenance, request cache, plugin sandbox,
distributed replay defense or atomic real-effect authorization. No caller callback is executed.
Synthetic audit defaults unavailable; evaluation/pre-operation evidence must be explicitly
available. Its bounded event projection is not a full canonical/durable audit implementation;
complete rejection/terminal attribution and production recovery remain future work.

## 18. Security and threat assessment

[Threat analysis](slice-05-2-policy-foundation.md#threat-analysis-and-remaining-gates) covers
forged inputs, cross-scope policy/resource selection, missing-fact inversion, expression code/
resource abuse, dropped obligations, decision replay/substitution, stale facts and outages.
[Security acceptance](../slice-05-2-security-acceptance.json) links actual test IDs and limits.
The isolated supported subset has no unresolved observed security regression. This is bounded
source/test evidence, not exhaustive secret/security certification or production acceptance.

## 19. Administrator continuity preservation

Existing Governance Authority/Audit mutation ports, candidate registry, owning-scope continuity,
physical coordinator, locks, principal disablement and applied capabilities are unchanged.
Mutation scope, independent authority and organization continuity are not collapsed into policy
inheritance. All247 historical offline tests run; all131 historical DB IDs remain discoverable
with unchanged assertions/source. No PostgreSQL concurrency behavior is newly validated here.

## 20. Architecture decision status

ADR-060 and all ADR bodies/statuses remain unchanged. No proposal is marked Accepted.
The [decision brief](slice-05-2-policy-decisions.md) records four material gaps, alternatives,
security impact and recommendations: multi-level selection/combining; obligation algebra;
analytics action/grant mapping; production resource/PIP/epoch/atomic PEP boundaries. The code
implements only the unaffected conservative subset and fails closed elsewhere.

## 21. Actual offline validation

| Actual new evidence | Observed outcome |
|---|---|
| [baseline-offline](../slice-05-2-baseline-offline-results.json) |247/247, exit0 |
| [offline regression](../slice-05-2-offline-results.json) |341/341, exit0 |
| [policy corpus](../slice-05-2-policy-results.json) |87/87, exit0 |
| [architecture](../slice-05-2-architecture-results.json) |33/33, exit0 |
| [contract/parity](../slice-05-2-parity-results.json) |132/132, exit0 |
| [quality](../slice-05-2-quality-results.json) |Ruff check/format141 files; Mypy106 source files; graph78 modules/no violations; pip check, all exit0 |

All final test failure/error/skip arrays are empty. Exact commands/environment are in JSON.
The runner never enables DB execution, refuses existing evidence/benchmark output and reuses
allowlisted diagnostics without raw traceback/subtest parameter exports. Explicit repo-local
adapter/test roots avoid package installation. Existing isolated import subprocess now includes
the policy source root while retaining its socket/framework prohibitions and complete module set.

Development failures remain preserved: policy-attempt01 ran71/pass70 plus a class-setup KeyError
(schema inventory metadata lacking $id) and one new helper assertion failure after its positive
control had already invoked once. Fixed by skipping non-schema inventory records and asserting
no additional invocation, not removing security assertions. policy-attempt02 passed77/77 before
further coverage additions. offline-attempt01 ran341/pass340 because the architecture subprocess
could not locate the new uninstalled adapter package; only its source-root setup was extended.
No historical test ID/assertion was deleted or negative result reclassified as a pass.

## 22. Authored versus executed database tests

No new PostgreSQL tests are authored or executed: no database port, SQL, schema, grant or existing
resolver mechanics changed. Offline tests exercise its actual application integration through
owning synthetic facts; accepted Slice05.1 provides historical131 DB evidence. This suffices
only for these limited claims, not new real-DB end-to-end policy validation. Future transaction-
bound decisions, policy persistence/epochs, resource/source facts or real PEPs need separate
reviewed DB scenarios and user-operated versioned handoff before any execution.

## 23. Historical identifier parity

[Explicit parity](../slice-05-2-identifier-parity.json): fresh baseline discovery equals all378
unique published IDs; final472 discovery retains every one. Old247 offline IDs retained;
new87 policy +7 architecture IDs explain the94 additions. Final341 offline IDs plus exactly131
unchanged historical PostgreSQL IDs equal472 discovery, duplicate count0. No claim that472
tests executed/passed now. Earlier283/342/355 retention remains established by preserved05.1
closeout and the retained378 superset. No DB fixture executes at import or discovery.

## 24. Foundation validation

Fresh required command, existing interpreter:

```powershell
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-05-2-foundation-results.json
```

The resulting docs/slice-05-2-foundation-results.json is the authoritative actual status,
errors/warnings and current contract/document/requirement counts. It is generated after current
documentation and acceptance matrices, not over historical reports. Structural validation is
not policy semantics, dependency compatibility, licensing, runtime/security or production evidence.

Actual first post-documentation result: **passed=true, errors=[], warnings=[]**;2765 relative
links,406 Markdown files,60 ADRs,295 requirement/acceptance definitions,203 required pages,
25 schemas,108 mapped/89 positive examples,585 negative structural mutations rejected,
59 contracts,1638 parsed JSON,2 YAML,41 OpenAPI operations,353 OpenAPI examples,19 validation
issues,11 priority assertions and18 backlog tasks. A second fresh final structural check after
recording these actual values is docs/slice-05-2-final-foundation-results.json; its JSON count
may grow from the newly retained evidence. Historical counts/reports are never rewritten.

## 25. File integrity

Fresh979-file comparable pre-edit inventory protects committed source/evidence, original failures,
applied migrations, locks, benchmarks, ADRs and resources/images. Final
docs/slice-05-2-integrity.json records actual changed/new hashes, protected unchanged hashes,
no staging and baseline comparison. Current docs/tooling/package-registration/architecture
edits are intentional; existing product resolver/Governance/continuity source is unchanged.
Private ignored config has no comparable baseline; no integrity is claimed for it. Intentional
prior compose.override.yaml removal remains absent/untracked, not an agent deletion/restoration.

## 26. Migration and dependency disposition

No migration/provisioning/PostgreSQL/Docker command, grant/role/RLS/trigger change or dependency
installation. Previously applied migration sources, including s051_001, and dependency locks
remain unchanged. s051_001 is the last user-confirmed revision, not a newly inspected DB state.
Only package discovery and quality/test/import-boundary paths are extended in the existing
distribution. No mandatory external policy engine, library or license approval is inferred.

## 27. Backlog and VAL disposition

P1-010 — Policy abstraction and typed validator: **Partially complete**. P1-008/P1-009 and
production-dependent prerequisites remain Partial; P1-011/012 and later tasks are not started
by this work. FR-PDP-001 and policy acceptance receive isolated evidence, not completed
all-ingress/runtime/output/row-column/AI/BI acceptance. VAL-001/002/006/013/016/017 and every
other issue remain Open. Readiness gates remain blocked for protected/production effects.

## 28. Remaining limitations

No production policy source/publication authority, principal/resource/source/exposure model,
analytics mappings, general inheritance/delegation/service identity, multi-level combining,
general obligation composition, real row/mask/export enforcement, OPA/Cedar conformance,
cache/epoch/distributed token system, transaction-bound effects, end-to-end revocation SLO,
durable/tamper-resistant audit, recovery/deployment/air-gap/licensing or production readiness.
Current revalidation cannot eliminate TOCTOU or retract effects already delivered. Trusted
in-process adapters/fixtures are not malicious-code isolation.

## 29. Required architecture-owner decisions

Review the isolated supported subset independently; explicitly approve/reject or refine the
four proposed decisions before broadening semantics. In particular do not grant analytics
rights through administrative candidates, or implement an unreviewed organization/workspace
combiner or obligation algebra. Public Request enum changes require reviewed compatibility
work, not silent acceptance of an internally valid administrative Invocation as a wire request.

## 30. Exact next authorized action

Architecture owner reviews this report, design, decision brief, semantic/security matrices,
actual tests/quality/Foundation artifacts and full unstaged diff/inventory. Decide isolated
acceptance and resolve material semantics before requesting the next implementation. No DB
execution is currently required or authorized by this report. User alone handles staging/
commit/push after separate review. No protected runtime enablement or subsequent task follows.
