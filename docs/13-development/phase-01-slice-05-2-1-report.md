# Phase 1 Slice05.2.1 — policy semantics hardening

## 1. Executive outcome

**READY FOR USER-OPERATED POSTGRESQL VALIDATION.** The isolated approved D01–D08 direction
has been reconciled and implemented only where contracts support it. Offline376/376 passes;
509 unique IDs discovered, not executed as a combined suite. Production authorization disabled.

## 2. Verified baseline

main HEAD/local origin/main9cfd72c969986763f3e7af2c8dc15513d13c3757; no fetch/remote state
claim. Existing uncommitted Slice05.2 work retained. Pre-change comparable inventory1021 files
at C:\Users\user\AppData\Local\Temp\opencode\slice0521-before.json. Fresh baseline341/341
and472 discovery verified against actual prior artifacts. No staged files at start.

## 3. Original Slice05.2 review

Reviewed actual report/design/decision brief, semantic/security matrices, policy domain,
PAP/source, PIP, evaluator, PEP, mappings, action catalogue and tests. The legacy single-revision
profile is retained with all meaningful assertions. No replacement authorization engine.

## 4. D01–D08 contract reconciliation

[Pre-implementation decision record](slice-05-2-1-policy-semantics.md) and
[machine reconciliation](../slice-05-2-1-contract-reconciliation.json) classify each direction
against FR-POLICY-001..003, FR-PDP-001, tenant/audit requirements, existing schemas and
ADR-020/021/036/039. No canonical schema/OpenAPI field or effect enum changed. Internal grant/
positive-constraint/selection types avoid unapproved public category/applicability fields.

## 5. Approved architectural direction

D01 multi-level restrictions, D02 grant/constraint separation, D03 restrictive composition,
D04 extensible action declarations, D05 authoritative owners, D06 operation PEP, D07 incremental
production integration and D08 independence are approved direction in the owner's task.
Detailed production mechanics and public extensions are not blanket-approved. ADR-060 unchanged.

## 6. Implemented versus deferred

Added typed complete selection, exact grant bindings, same-organization explicit organization
constraint→workspace target, positive mandatory requirements, multi-revision combining and
same-target max-rows minimum/provenance. Platform/resource policy levels, inherited grants,
analytics aliases, other obligation families and production selection/epoch/runtime remain deferred.

## 7. Policy applicability

PolicyTarget binds exact action, tenant Scope and immutable resource revision. Grant ownership
must equal target scope. Constraint ownership is distinct: organization restrictions can target
one explicit workspace operation only in the same organization. No sibling/foreign scope or
automatic ownership-derived applicability. Every selected policy must validate against the manifest.

## 8. Grant and Constraint separation

GrantPolicy wraps the existing validated immutable PolicyRevision. ConstraintRevision is a
separate internal positive requirement type, never a grant. All required expressions true means
satisfied; false means violated; unknown means indeterminate. Empty requirements and injected
categories reject. Negative-only constraints and rule-miss-as-satisfaction are unsupported.

## 9. Combining truth table

See [explicit truth table](slice-05-2-1-policy-semantics.md#combining-truth-table). Empty/no grant
or satisfied constraints alone is not-applicable; a current candidate plus matching grant and
satisfied restrictions may allow. Explicit deny/violated constraint denies; missing/unknown blocks.
Multiple grants from explicit revisions combine restrictions deterministically, never first-match.
Legacy multiple matching rules inside one revision still fail closed as before; no silent expansion.

## 10. Selection completeness

PolicySelection binds immutable manifest reference, target, required revision identities and
typed policies. Completeness is derived from required/loaded equality, not a caller boolean.
PlannedPolicies owns the closed selection; omitted expected revisions yield indeterminate,
unavailable source evaluation-failure, caller omission/substitution denial. Genuine empty complete
set remains distinguishable. Same policy ID at different revisions in one manifest rejects.
Fixture completeness is not proof of durable production ancestor discovery or epoch atomicity.

## 11. Obligation composition

LimitContribution records policy revision, exact target and validated max-rows obligation.
Composition requires the same resource revision/action/scope/property rows/units/phase set;
minimum1..10000 is enforced. ComposedLimit validates that no bound is lost and preserves distinct
contributing revisions. No obligation is distinct from a positive bound; zero is invalid, not unlimited.
Deterministic tests cover commutativity, associativity, idempotence and restrictive monotonicity.

## 12. Unsupported conflicts

Conflicting duplicate identity, target/action/scope or enforcement phase reject. Unknown types/
parameters and other families remain unsupported: column sets, filters, masks, timeouts, bytes,
exposure/locality/destinations/resource limits. No float coercion, empty-allowlist fallback, wildcard,
mask priority or SQL translation. Compatible duplicates normalize without losing distinct provenance.

## 13. Action registry boundaries

ActionDeclaration/ActionRegistry provide immutable declaration metadata derived from existing
Governance mappings only. Known canonical analytics identifiers can be declared without a mapping
but remain non-executable. Isolated evaluability, authoritative production facts, production
enforcement and enabled state remain distinct; production activation is rejected. No user registration
endpoint exists and a declaration grants nothing. Registry extensions do not replace the required
existing action_permission check in evaluator/target validation.

Canonical inventory remains resource.discover/read/create/edit/delete/publish, query.execute,
pipeline.execute, tool.discover/execute, data.sample/export/materialize, ai.expose, bi.expose,
extension.install. Source/semantic/metric/dataset/direct-SQL paths lack reviewed action-to-grant/
resource-fact mappings here; no speculative public names or aliases are added.

## 14. Authoritative fact ownership

Unchanged actual resolver-backed PIP: Identity session/principal, Organization membership/scope,
Governance candidates. Resource provider remains explicit synthetic fixture authority only. Unknown
origins and client attributes/context/permissions cannot authenticate. No parallel store, cache,
cross-context table query, new production provider or context TTL extension is introduced.

## 15. PEP hardening

Before synthetic effect, revalidate context, exact selection/manifest, resource, and re-evaluate
the bound policies against current facts. Any changed semantic result, obligation or provenance
rejects. Trusted capability and mandatory audit checks remain; actual synthetic max-rows checks
precede result release. An evaluator fault cannot turn missing restrictions into an accepted
previous decision. Exceptions at enforcement prevent operation and are not ordinary successful denial.

## 16. Decision binding and single use

Original authentication and invocation object identity, actor/subject/context versions, scope,
action/resource/revisions, selection identity, effective restrictions and expiry remain bound.
Lock-protected consume-before-check allows only one local attempt; bounded two-worker test verifies
exactly one synthetic operation and one precise consumed-handle denial. No distributed replay,
transferable credential, cryptographic provenance or real-effect transaction guarantee.

## 17. Existing Governance preservation

No authority port replacement or actual membership/role operation wired through the new PDP.
Existing exact-scope authority, owning-organization continuity, independent workspace membership,
audit/disablement coordination and migration sources remain unchanged. Historical assertions/IDs
retained; new policy integration tests use existing synthetic cleanup convention only.

## 18. Architecture decision disposition

Used a scoped decision brief, not a new numbered ADR, to distinguish approved direction from
unapproved public/production mechanics. D01–D08 are not requested for approval again. No unrelated
ADR/status changed. The earlier05.2 brief/design now explicitly link the current record while
retaining historical evidence and unsupported legacy profile claims.

## 19. Security invariants and test evidence

[Semantic acceptance](../slice-05-2-1-semantic-acceptance.json) and
[security matrix](../slice-05-2-1-security-acceptance.json) map35 new tests to direction/contracts,
preconditions/outcomes/composition/effect/limitations. Threats covered: constraint-as-grant,
incomplete favorable selection, scope inheritance, obligation weakening, stale manifest,
capability loss, replay/concurrent consume, injection and unsafe activation. Existing87 policy
tests continue to cover authoritative context, freshness and canonical mapping. No observed final
security/regression blocker; this is not exhaustive certification or production acceptance.

## 20. Actual offline validation

Fresh docs/slice-05-2-1-* reports: baseline341/341; full regression376/376; policy122/122;
combining18/18; obligations7/7; PEP26/26; architecture33/33; contract/parity167/167. All final
failure/error/skip arrays empty and exit0. Suites overlap; do not add their counts. First offline
attempt376/376 is retained. Initial static review found unused import/type annotation and a
Ruff coverage warning for the new integration directory; these were corrected without weakening
tests. A later import-order warning in the newly covered integration file was corrected;
its unsuccessful quality output remains preserved. Final quality is
docs/slice-05-2-1-final02-quality-results.json. No database test executed.

## 21. Identifier parity

[Parity](../slice-05-2-1-identifier-parity.json) explicitly retains all378 published and all472
prior discovered IDs, including341 old offline and131 old PostgreSQL. Final509 unique discovery
=376 offline +133 PostgreSQL; additions35 offline +2 authored PostgreSQL; no duplicates/missing.
Discovery is not a509-test successful runtime execution. Prior historical failures remain unchanged.

## 22. Authored versus executed database tests

Two new test_policy_postgresql.PolicyPostgresTests methods use the actual restricted PostgreSQL
resolver through current PIP/selection/PDP/PEP: positive composed synthetic result and real
organization-membership revocation invalidating an issued handle. They are justified by the
expanded policy integration and are **authored/discovered, not executed**. No real resource
effect or production fact provider. Historical131 DB passes are05.1 evidence, not fresh execution.
Use the [version1 user handoff](slice-05-2-1-postgresql-handoff-v1.md) for staged review.

## 23. Foundation validation

Required JSON Schema/OpenAPI command with existing environment writes fresh
docs/slice-05-2-1-foundation-results.json. Its actual counts/errors/warnings are authoritative;
structural validation proves neither authorization semantics nor production behavior.

Actual result: passed=true, errors=[], warnings=[];2781 Markdown links,409 Markdown files,
60 ADRs,295 requirement/acceptance definitions,203 required pages,25 schemas,108 mapped and89
positive examples,585 rejected negative mutations,59 contracts,1665 parsed JSON,2 YAML,
41 OpenAPI operations,353 OpenAPI examples,19 validation issues,11 assertions and18 backlog tasks.
Final post-recording check uses fresh docs/slice-05-2-1-final-foundation-results.json; its JSON
count may grow from retained evidence, not from rewritten historical reports.

## 24. Migration and dependency status

No Docker/DB/provisioning/migration/grant/role/RLS change. s051_001 is the last user-confirmed
revision, not newly inspected DB state. No dependency install/update/lock change; standard-library
domain/ports and existing dev environment only. The reused read-only preflight accepts a new
evidence filename prefix; verification SQL and target restrictions remain unchanged.

## 25. File integrity

Fresh pre-change1021-file inventory protects published/uncommitted05.2 evidence, failed reports,
locks/migrations/ADRs/images. Final docs/slice-05-2-1-integrity.json records intended edits/new
paths and protected unchanged hashes. No historical execution report or benchmark rewritten,
no removals/staging/publication. Ignored private config has no comparable baseline and is not
copied/attested. Prior user removal of untracked compose.override.yaml remains separate.

## 26. Backlog and VAL disposition

P1-010 and P1-009/prerequisites remain Partial. VAL-001/002/006/013/016/017 and all others Open.
No production readiness gate satisfied; protected runtime disabled. VAL-006 gains isolated
semantic/composition/enforcement evidence, not real runtime/revocation/audit/OPA conformance.

## 27. Remaining limitations

Only tenant organization/workspace explicit targets; no platform/resource-level policies,
inherited grants, real resource repositories, analytics mappings, general obligation algebra,
row/column/mask/SQL/export/AI/BI enforcement, distributed storage/cache/token, epoch consistency,
atomic production effects or durable audit/recovery. Revalidation cannot eliminate TOCTOU or
retract delivered effects. Trusted Python composition is not an untrusted code sandbox.

## 28. Remaining owner decisions

No unresolved conflict blocks the supported subset. Future extensions require reviewed
platform/resource facts and applicability, negative-only constraint semantics, production policy
selection/revision/epoch persistence, exact analytics grant mappings, other obligation algebra/
capability implementations and any public schema changes. D01–D08 approval is already recorded.

## 29. Exact next authorized action

Owner reviews the current semantics/matrices/diff/evidence and version1 handoff. User verifies
disposable safety, runs Preflight only, submits safe evidence, then separately approved Integration
and Regression stages with fresh tags. Stop on failure; no automatic provision/reset. Submit actual
reports for final review. User alone handles staging/commit/push after separate publication review.
