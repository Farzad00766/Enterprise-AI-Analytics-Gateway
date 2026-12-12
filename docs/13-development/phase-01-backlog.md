# Phase 1 dependency-ordered backlog

Slice07.2 [report](phase-01-slice-07-2-report.md): SEC-OWNER-05..08 are implemented offline —
versioned dual-actor Audit, authoritative Workspace scope, integrity-aware protected admission and
fail-safe revocation. Candidate `s072_001` is authored, not executed; six PostgreSQL tests are
authored, not run. P1-011/P1-012 remain Partial; all VAL gates Open; production Disabled.

**Current Slice 07 status:** P1-012 is a partial isolated implementation candidate. A positive
Policy Engine route, workload authority and durable Audit participation require review.
See the [Slice 07 report](phase-01-slice-07-report.md).

**Slice 06.4 closeout — AUD-ACCEPT-01 (2026-12-10):** Isolated Audit Foundation
accepted for Slice 06 through 06.4 only. User-operated `s064_001` migration is committed;
604/604 offline, 199/199 PostgreSQL and 803/803 combined tests passed, with all 803 exact
identifiers retained. Final Capture/Repeat/Verify and 30/30 historical subset comparisons
passed; 45 integrity blocks are attributable to fresh synthetic fixture scopes.
AUD-INTEGRITY-002 is closed only in the tested isolated scope. INT-R03 remains an unresolved
production trust-boundary requirement despite limited isolated acceptance. P1-011 and P1-010
remain Partial; VAL-017 and other validation issues remain Open; Gate A Blocked; Production
Runtime Disabled. P1-012 is Not started; isolated synthetic development may begin after
controlled publication. No production authorization or publication authorization follows from
this acceptance. See the [accepted closeout](phase-01-slice-06-4-closeout-report.md) and
[evidence inventory](../slice-06-4-closeout-evidence.json).

**Earlier stage snapshots (historical, superseded for current status by AUD-ACCEPT-01):**

**Earlier Slice 06.4 Patch 3 status:** INT-D01–INT-D16 approved. Patch 2 user validation
passed 580 offline tests, 776-ID discovery and Foundation. Patch 3 hardens the unapplied
`s064_001` candidate: rejected quarantine has no latch side effect, and catalog inspection
checks complete RLS predicates. The [hardening report](phase-01-slice-06-4-hardening-report.md)
and [offline/read-only handoff](slice-06-4-hardening-handoff-v3.md) govern the next review.
Fresh Windows validation and read-only preflight remain required; migration execution and
live regression orchestration are not authorized. AUD-INTEGRITY-002 and VAL-017 remain Open;
P1-011 Partial; Gate A Blocked; production disabled.

Slice 06.3 is accepted in isolated validation scope (D01), with the user-verified `s063_001`
lease correction and recovery evidence preserved. Slice 06.4 has begun under D02: independent
record reconstruction and pending-only quarantine candidate source, no persisted delivery
until chain-policy review and no live regression yet. AUD-INTEGRITY-002 remains Open.
P1-011, P1-010 and prerequisites remain Partial; P1-012 is Not started; VAL-017 Open;
Gate A Blocked; Production Runtime Disabled. [Partial remediation](phase-01-slice-06-4-report.md)

Slice06 final closeout: [actual user validation/security review](phase-01-slice-06-final-validation-report.md)
confirms28/28 focused,161/161 PostgreSQL,624/624 combined and non-empty preservation.
AUD-LEASE-001 is a confirmed isolated lease-fencing defect; **REMEDIATION REQUIRED — SLICE
06.3**, not acceptance. P1-011/P1-010/prerequisites Partial; P1-012 Not started; gates unchanged.

Slice06.2: [source-level audit remediation](phase-01-slice-06-2-report.md) is eligible for
reviewed user migration/PostgreSQL validation, not production acceptance. P1-011 remains Partial,
P1-010/prerequisites Partial and P1-012 Not started. All VAL issues stay Open.

Slice06.1 current status: [partial remediation](phase-01-slice-06-1-report.md), not migration-ready.
P1-011 remains Partial; incomplete runtime capabilities, SQL payload validation, safe integration
fixtures and staged provisioning block candidate execution. Source guard prevents upgrade.
Offline443/443; PostgreSQL140 discovered only. P1-012 remains Not started; gates unchanged.

Slice06 current disposition: **P1-011 Partially complete**, isolated Audit Management durable
intent + candidate outbox/recovery. Offline428/428 passes; all509 historical IDs retained in568
discovered tests;140 PostgreSQL discovered (133 historical +7 audit, not executed). Candidate
s06_001 migration authored, not applied. See the [report](phase-01-slice-06-report.md). P1-012
Not started; production gates and protected runtime unchanged.

Slice05.2/05.2.1 closeout: actual user validation passed focused2/2, PostgreSQL133/133 and
combined509/509 with zero failures/errors/skips; all378 published and472 prior IDs retained.
Ready for architecture-owner isolated acceptance and pre-commit review, subject to two documented
non-blocking limitations (diagnostic marker and inferred persisted-membership state) in the
[final validation report](phase-01-slice-05-2-final-validation-report.md). P1-010 and
prerequisites remain Partial; production gates and protected runtime unchanged.

Slice05.2 current disposition: **P1-010 Partially complete**, isolated policy domain/typed
validator/reference PDP and synthetic PEP only. Actual341/341 offline tests pass; all378
historical IDs remain in472 discovered tests (131 PostgreSQL tests not rerun). See the
[implementation report](phase-01-slice-05-2-report.md) and
[Proposed semantic decisions](slice-05-2-policy-decisions.md). Production/protected runtime
disabled; all VAL gates remain Open. The Slice05.1 acceptance scope below is preserved.

Slice05.1 closeout: implemented and validated **within its isolated scope**, based on actual
user378/378 regression (247 offline +131 PostgreSQL), four workspace and three privilege
controls,25 context PostgreSQL tests and clean Foundation. All283/342/355 prior IDs remain.
See the [final review](phase-01-slice-05-1-final-validation-report.md). Recommended for
architecture-owner isolated acceptance/pre-commit review, not production acceptance.
P1-009 and prerequisites remain Partial; P1-010 is now Partial under Slice05.2; runtime disabled.

Slice 04.1 closeout: **Successfully validated within its authorized isolated scope**;
user evidence confirms283 passing tests (177 non-DB +106 PostgreSQL), zero failures/errors/
skips, corrected head s041_003. See [final assessment](phase-01-slice-04-1-final-validation-report.md).
P1-002/004/006/007/008 and the authorized P1-013 bootstrap subset remain **Partially complete**;
the report evaluates their original acceptance individually. Group/lifecycle coordination,
general platform/resource authorization, production delegation/operator/OIDC/recovery/audit
and approval work is not completed by these tests. P1-009 is **Partially complete** under
the separately authorized [Slice05.1 scope](slice-05-1-context-resolution.md): isolated
resolver and owning-scope continuity now have successful user PostgreSQL evidence at s051_001.
The original workspace fixture/continuity failures remain preserved as historical evidence;
the final review supersedes their pending-validation disposition only. P1-009 remains
Partial overall, not complete or production-approved.
P1-010 has now started only under the separately authorized isolated Slice05.2 scope.

Status: Current Slice05.1/04.1 dispositions above supersede the historical slice summaries below; no production task is automatically completed. Ordering separates pure domain work, isolated security spikes and protected enablement. No dates, budgets or capacity assumptions. Each task references the [normative contracts](../06-contracts/platform-foundation.md), [OpenAPI](../../packages/contracts/openapi/platform-foundation.yaml), [issue coverage](technical-validation-coverage.md) and [Definition of Done](definition-of-done.md).

## Slice 01 dispositions

Historical Slice01/02 dispositions follow; use the current closeout assessment above for
subsequently validated coordination evidence. Original acceptance/dependencies remain unchanged.

Slice 02 update: P1-003 is **Partially complete** (candidate mappings, adapters,
transaction/RLS/migration definitions and test harness). Actual PostgreSQL execution and
approval evidence remain pending. P1-001/002/004/005 remain **Partially complete**;
P1-006 through P1-018 remain **Not started**. See [Slice 02 report](phase-01-slice-02-report.md).

| Task | Status | Delivered subset / remaining acceptance |
|---|---|---|
| P1-001 | Partially complete | Pinned candidate tools, metadata/hashes, editable packaging and checks; clean-machine/platform reproducibility and VAL-001/002 approvals remain outstanding |
| P1-002 | Partially complete | Minimal ports, explicit non-networked composition and fail-closed fakes; real security adapters, authoritative facts and protected composition remain deferred |
| P1-004 | Partially complete | Organization aggregate/local invariants and synthetic creation/admin continuity; authoritative uniqueness, administrator coordination and persistence remain deferred |
| P1-005 | Partially complete | Workspace aggregate, timezone inheritance, scoped settings approval and synthetic creation; authoritative membership, policy combination and sharing enforcement remain deferred |

Actual evidence and dependent tasks: [Slice 01 report](phase-01-slice-01-report.md).
No P1-003 or P1-006 through P1-018 implementation is implied.

## P1-001 — Validated development tooling

**Owner:** Build. **Objective:** Approve essential dependency inputs and isolated test setup.

**Inputs:** VAL-001/002 review. **Dependencies:** None. **Deliverables:** Pinned reviewed dev/product inputs and boundary checks.

**Acceptance:** Clean reproducible install and no accidental engine/provider imports. **Required tests:** Dependency resolution, static/import and fixture tests.

**Related ADRs:** ADR-027, ADR-028, ADR-032. **Requirement:** SEC-TENANT-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-002 — Composition and application ports

**Owner:** Application owners. **Objective:** Compose modular management without business logic in hosts.

**Inputs:** Reviewed domain/interface inventory. **Dependencies:** P1-001. **Deliverables:** Scoped unit-of-work, identity/policy/secret/audit fake ports.

**Acceptance:** Host cannot directly access foreign context repositories. **Required tests:** Architecture dependency tests.

**Related ADRs:** ADR-026, ADR-029, ADR-030. **Requirement:** FR-FOUNDATION-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-003 — Persistence and isolation spikes

**Owner:** Organization/Database. **Objective:** Validate PostgreSQL transaction/RLS/pooling boundaries.

**Inputs:** POC-02..05 design. **Dependencies:** P1-002. **Deliverables:** Disposable schema/role/transaction evidence, no production DDL before review.

**Acceptance:** Alternating tenant pooled sessions and races never leak scope. **Required tests:** RLS/bypass/rollback/cancellation/serialization tests.

**Related ADRs:** ADR-039, ADR-030. **Requirement:** SEC-TENANT-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-004 — Organization domain

**Owner:** Organization Management. **Objective:** Implement pure organization invariants.

**Inputs:** Organization contract. **Dependencies:** P1-002. **Deliverables:** Aggregate/value objects and repository port.

**Acceptance:** Immutable owner scope and uniqueness; no silent dependency orphan. **Required tests:** Creation/last-admin/suspension unit cases.

**Related ADRs:** ADR-007, ADR-035. **Requirement:** FR-FOUNDATION-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-005 — Workspace domain

**Owner:** Organization Management. **Objective:** Implement scoped workspace settings and membership rules.

**Inputs:** Workspace contract. **Dependencies:** P1-004. **Deliverables:** Workspace aggregate/value objects and repository port.

**Acceptance:** Exactly one organization; preferences cannot relax policy. **Required tests:** Foreign organization/settings/dependency cases.

**Related ADRs:** ADR-007, ADR-039, ADR-040. **Requirement:** FR-FOUNDATION-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-006 — Identity abstraction

Slice 03 disposition: **Partially complete**. Principal/external binding/provider ports
and isolated mapping/eligibility/revocation tests implemented; production adapter and
service-credential security integration/review remain pending. See [report](phase-01-slice-03-report.md).

**Owner:** Identity Management. **Objective:** Map provider identity to local principal without granting rights.

**Inputs:** Principal/authentication contracts. **Dependencies:** P1-002. **Deliverables:** Principal/service account/external binding ports.

**Acceptance:** Issuer+subject unique; unknown type or disabled principal rejects. **Required tests:** Mapping/type/revocation unit tests.

**Related ADRs:** ADR-001, ADR-020. **Requirement:** SEC-AI-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-007 — Membership management

Slice 04: **Partially complete**. Organization/workspace membership persistence, revocation,
version/race/foreign-scope tests and enrolled local continuity implemented. Groups,
authoritative cross-context eligibility/disable coordination and reviewed production last-admin
security remain outstanding. See [report](phase-01-slice-04-report.md).

**Owner:** Organization Management. **Objective:** Enforce organization/workspace/group membership changes.

**Inputs:** Identity and organization/workspace ports. **Dependencies:** P1-004,P1-005,P1-006. **Deliverables:** Versioned membership commands/events.

**Acceptance:** No foreign references or stale edit; last-admin rule reviewed. **Required tests:** Membership/optimistic version/race tests.

**Related ADRs:** ADR-007, ADR-039. **Requirement:** AC-FOUNDATION-002.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-008 — Roles and permissions

Slice 04: **Partially complete**. Closed candidate registry, exact-scope roles/assignments,
restrictive synthetic delegation and current candidate permission resolution tested.
Production policy/resource/platform persistence and authoritative coordination remain blocked.
No P1-009 or later task is completed by this evidence.

**Owner:** Data Governance. **Objective:** Prevent self-escalation and overbroad assignments.

**Inputs:** Permission/Role/Assignment contracts. **Dependencies:** P1-007. **Deliverables:** Permission catalogue, assignment validation and ports.

**Acceptance:** Grant authority and role scope intersect organization restrictions. **Required tests:** Role/resource/foreign-scope tests.

**Related ADRs:** ADR-020, ADR-035. **Requirement:** FR-FOUNDATION-002.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-009 — Tenant context resolver

**Current disposition:** Partially complete. Slice05.1 implements local human organization/
workspace inputs and owning-scope continuity, now validated by actual user378-test evidence.
Platform/delegation/OIDC/resource paths deny. See the
[final validation report](phase-01-slice-05-1-final-validation-report.md). Isolated acceptance
is recommended for owner review; no production or full P1-009 completion is asserted.

**Owner:** Identity/Governance. **Objective:** Build verified context from selectors and authoritative facts.

**Inputs:** Context contract. **Dependencies:** P1-006,P1-007,P1-008. **Deliverables:** Resolver and fake delegation broker.

**Acceptance:** No client roles/tenant assertion trusted; expiry/revocation deny. **Required tests:** Forged headers, missing workspace and stale context tests.

**Related ADRs:** ADR-039, ADR-040. **Requirement:** FR-CONTEXT-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-010 — Policy abstraction and typed validator

**Current disposition:** Partially complete. Typed policy/revision/expression/decision/obligation
contracts, reference evaluation and resolver-backed isolated enforcement are implemented and
tested offline. No production governance mutation authority is replaced. Multi-level selection/
combining, obligation algebra, analytics action mappings, production resource/PIP/PEP/audit,
candidate external-engine conformance and revocation/effect guarantees remain incomplete.
See the [report](phase-01-slice-05-2-report.md). No full acceptance/Definition of Done closure.

**Owner:** Data Governance. **Objective:** Specify trusted PAP/PIP/PDP/PEP adapter contracts.

**Inputs:** Decision/expression/obligation schemas. **Dependencies:** P1-008,P1-009. **Deliverables:** Typed normalized decisions and obligation capability checks.

**Acceptance:** Unknown/indeterminate/unsupported mandatory obligation denies. **Required tests:** Type/operator/composition/candidate evaluator tests.

**Related ADRs:** ADR-020, ADR-021. **Requirement:** FR-PDP-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-011 — Audit durable intent foundation

**Current disposition:** Partially complete. AUD-ACCEPT-01 accepts isolated durable intent,
lease fencing and bounded integrity remediation through applied `s064_001`. Actual user
803/803 combined (604 offline, 199 PostgreSQL) passed. AUD-INTEGRITY-002 is closed in the
tested isolated scope only. INT-R03, production ordering, trust anchors, retention,
platform-scope audit and durable external delivery remain unresolved. VAL-017 stays Open.
[Accepted closeout](phase-01-slice-06-4-closeout-report.md)

**Owner:** Audit Management. **Objective:** Implement transaction-aware audit ports and crash recovery harness.

**Inputs:** Audit contract; VAL-017 review. **Dependencies:** P1-003,P1-009. **Deliverables:** Owned persistence/outbox adapter behind tests.

**Acceptance:** No protected mutation commits without durable intent. **Required tests:** Storage/transport/saturation/duplicate/tamper tests.

**Related ADRs:** ADR-020, ADR-048. **Requirement:** FR-AUDITINTENT-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-012 — Secret provider and broker

**Current disposition:** Partial isolated candidate. Typed reference/binding, process-local
handle lifecycle and synthetic provider are available for offline review. Positive runtime
authorization, durable audit integration, backend selection and recovery remain open.

**Owner:** Secret Management. **Objective:** Validate scoped reference/handle resolution with synthetic material.

**Inputs:** Secret contract; VAL-013 review. **Dependencies:** P1-009,P1-010,P1-011. **Deliverables:** Provider adapter/capability broker and recovery runbook.

**Acceptance:** No plaintext in portable/transport/log/event; outage fails closed. **Required tests:** Rotate/revoke/expired/audience/canary/recovery tests.

**Related ADRs:** ADR-020, ADR-024. **Requirement:** FR-SECRET-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-013 — Local authentication and optional OIDC adapter

Slice 03 disposition: **Partially complete**, explicitly limited to this prompt's isolated
login/session/throttling/bootstrap/recovery mechanics. The original P1-009/010/011/012
production prerequisites are NOT satisfied or bypassed. Real OIDC, administrator/operator
recovery and protected enablement remain blocked. Other future tasks are not started.

**Owner:** Identity Management. **Objective:** Secure bootstrap/login/session/recovery behind disabled effect gate.

**Inputs:** Bootstrap specification; VAL-016. **Dependencies:** P1-006,P1-009,P1-010,P1-011,P1-012. **Deliverables:** Reviewed adapter and one-time bootstrap state machine.

**Acceptance:** No default credential; replay/race/claim escalation denied. **Required tests:** Hash/session/OIDC/offline/recovery/brute-force tests.

**Related ADRs:** ADR-001, ADR-007, ADR-023. **Requirement:** FR-BOOTSTRAP-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-014 — Policy enforcement integration

**Owner:** Data Governance. **Objective:** Apply current policy/obligations at application ingress/effects.

**Inputs:** PAP/PIP/PDP/PEP ports; VAL-006. **Dependencies:** P1-010,P1-011,P1-012,P1-013. **Deliverables:** Mandatory enforcement and revocation/cache hooks.

**Acceptance:** No alternative application/API path bypasses decision/obligation. **Required tests:** Outage/revoke/concurrent policy/unsupported obligation tests.

**Related ADRs:** ADR-020, ADR-039. **Requirement:** AC-PDP-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-015 — Platform Foundation REST adapters

**Owner:** Control-plane host. **Objective:** Implement canonical OpenAPI routes after runtime gates pass.

**Inputs:** OpenAPI, DTO/schema parity and Gate A disposition. **Dependencies:** P1-014. **Deliverables:** Scoped request/response adapters and sanitized errors.

**Acceptance:** Internal context/decision/secret resolution never client authority. **Required tests:** OpenAPI parity, all denial/status/pagination/idempotency tests.

**Related ADRs:** ADR-032, ADR-033. **Requirement:** AC-PHASEONE-001.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-016 — Basic management UI

**Owner:** Web Console. **Objective:** Expose permitted organization/workspace/membership/policy metadata.

**Inputs:** REST contracts; UI boundary rules. **Dependencies:** P1-015. **Deliverables:** Scoped forms/navigation and safe conflict handling.

**Acceptance:** Tenant switch clears state; UI hidden controls are not enforcement. **Required tests:** Keyboard, conflict, foreign resource and no-secret tests.

**Related ADRs:** ADR-007, ADR-021. **Requirement:** AC-PHASEONE-006.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-017 — Security integration and gate evidence

**Owner:** Security/context owners. **Objective:** Prove protected runtime conditions with synthetic fixtures.

**Inputs:** VAL-006/013/016/017 criteria. **Dependencies:** P1-014,P1-015. **Deliverables:** Recorded end-to-end negative evidence and issue dispositions.

**Acceptance:** Missing evidence keeps corresponding effect disabled. **Required tests:** Two-tenant roles, bootstrap, secrets, audit outage integration.

**Related ADRs:** ADR-020, ADR-039, ADR-048. **Requirement:** AC-PHASEONE-003.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.

## P1-018 — Phase 1 acceptance and review

**Owner:** Architecture/release owners. **Objective:** Evaluate actual defined foundation behavior without analytical scope.

**Inputs:** Gate A and phase acceptance criteria. **Dependencies:** P1-016,P1-017. **Deliverables:** Evidence report, unresolved risk disposition and operator approval.

**Acceptance:** All allowed effects have validated controls; LLM/Oracle AI absent works. **Required tests:** AC-PHASEONE-001..006 and operator review.

**Related ADRs:** ADR-001, ADR-023, ADR-059. **Requirement:** AC-PHASEONE-005.

**Contracts:** [Phase 1 catalogue](../06-contracts/platform-foundation.md), [policy](../06-contracts/policy-dsl.md), [secret](../06-contracts/secret-management.md), [audit](../06-contracts/audit-event.md) as applicable.

**Security:** no effect enablement before applicable VAL-006/013/016/017 evidence; fake ports deny by default. **Definition of Done:** deliverables reviewed, named positive/negative tests actually run, scope/traceability updated, missing evidence recorded; no automatic commit/push.
