# Phase-based architecture readiness gates

## ACC-01 bounded acceptance overlay — 2026-12-19

[ACC-01 acceptance](acc01-owner-engineering-acceptance.md) validates only its
controlled durable integration and membership upgrade. It closes no production,
full FP005, enterprise-hardening or existing VAL gate. Gate A remains BLOCKED;
production remains DISABLED. ACC-01-UI_NOT_STARTED. Earlier readiness criteria
below remain in force; publication of ACC-01 is not execution enablement.

## IAM-P01 bounded acceptance overlay - 2026-12-29

[IAM-P01 acceptance](acc01-iam-p01-owner-acceptance.md) records formal Owner
acceptance for validated candidate
`7a5b43b55f37967f25ccb4d26909b0720340bfbb263758d867bbcc850c07da5e`.
Recorded status: **IAM-P01_OWNER_ACCEPTED_PUBLICATION_PENDING** because
repository instructions reserve Git publication to the Owner. Acceptance is
bounded to the controlled IAM-P01 identity and membership increment and its
recorded isolated Fresh/Upgrade/targeted Browser evidence. It closes no
VAL-006/013/016/017 or other global validation gate, does not accept FP005 as a
whole or First Release, and does not authorize P02/P03. Gate A remains
**BLOCKED**; Production remains **DISABLED**; `productionAllowed = false`.
Earlier readiness criteria below remain in force; this record is not execution
or deployment enablement.

## Current readiness assessment

The current baseline is the [accepted Slice 07.2.7 Candidate02 engineering closeout](slice-07-2-final-engineering-acceptance.md), including accepted canonical revision `s072_001` and 1,049 historically validated combined tests. This is bounded engineering acceptance. P1-011 and P1-012 remain partial, VAL-013 and VAL-017 remain open, and INT-R03 remains unresolved for production. This assessment closes no validation issue or readiness gate.

| Scope | Current status |
|---|---|
| Gate A | BLOCKED |
| Gates B, C, E and F | NOT EVALUATED |
| Gate D | BLOCKED FOR EXECUTION |
| Production runtime | DISABLED |

## Historical assessments and gate criteria

Pending migration and validation statements below describe earlier checkpoints. Use the current assessment above for the accepted engineering baseline and current readiness. Historical records and applicable gate criteria remain in force within their recorded scope.

Slice07.2 [report](phase-01-slice-07-2-report.md): offline implementation of dual-actor Audit,
Workspace scope, protected admission and fail-safe revocation is complete; the `s072_001`
candidate migration and six new PostgreSQL tests await separate owner authorization and execution.
No VAL issue closes and no gate advances. P1-011/P1-012 Partial; Gate A Blocked; production Disabled.

**Current Slice 07 status:** Isolated Secret Management is a partial implementation candidate.
VAL-013 and VAL-017 remain Open. Gate A remains Blocked and Production Runtime remains Disabled.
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

Slice 06.3 is accepted in isolated validation scope by the architecture owner (D01).
The user-verified database revision remains `s063_001`. Slice 06.4 has begun under D02;
AUD-INTEGRITY-002 remains Open, with isolated pending-record triage in source and
chain-dependent delivery policy and live validation pending. Gate A remains Blocked,
VAL-017 Open, P1-011 and P1-010 Partial, and Production Runtime Disabled.
P1-012 has not started. [Partial remediation](phase-01-slice-06-4-report.md)

Slice06 final closeout: [user evidence and security review](phase-01-slice-06-final-validation-report.md)
records624/624 actual user passes and preserved non-empty data, but isolated acceptance is
blocked by AUD-LEASE-001 (lease expiry during row-lock wait). **REMEDIATION REQUIRED — SLICE
06.3** using a new incremental migration after applied s06_001. P1-011 Partial; Gate A
Blocked; all VAL issues Open; production authorization/audit/protected runtime disabled.

Slice06.2: [candidate validation report](phase-01-slice-06-2-report.md) supersedes Slice06.1
source blockers for the isolated organization-only validation profile. The migration remains
blocked by default; only the explicit reviewed user validation workflow permits the candidate.
Actual database acceptance is pending. P1-011 Partial; Gate A blocked; production disabled.

Slice06.1: [partial hardening report](phase-01-slice-06-1-report.md) supersedes Slice06 migration
readiness. Candidate audit upgrade is guarded; incomplete capabilities, validation and fixtures
block provisioning/migration/integration. Offline443/443 does not waive these blockers. P1-011
Partial; P1-012 Not started; Gate A blocked and production/protected runtime disabled.

Current Slice06: [isolated audit evidence](phase-01-slice-06-report.md) implements P1-011 durable
intent/candidate outbox and recovery offline (428/428). P1-011 Partial, not Complete; P1-009/010
and prerequisites Partial; P1-012 Not started. Candidate s06_001 migration and7 authored audit
PostgreSQL tests await user execution. All VAL issues Open; protected runtime disabled; Gate A
remains blocked for full protected enablement.

Current Slice05.2/05.2.1 [final validation closeout](phase-01-slice-05-2-final-validation-report.md):
isolated Central Policy Engine subset is ready for architecture-owner isolated acceptance and
pre-commit review after actual user validation (2/2 integration,133/133 PostgreSQL,509/509 combined).
P1-010 and prerequisites remain Partial; all VAL issues Open; protected runtime disabled. The two
new real-resolver integration tests passed; one non-blocking diagnostic-marker limitation is
documented, not a security gap.

Current Slice05.2: [isolated policy evidence](phase-01-slice-05-2-report.md) adds341 passing
offline tests and retains378 historical identifiers in472 discovery. P1-010 Partial, not
Complete; P1-009/prerequisites Partial. [Material policy decisions](slice-05-2-policy-decisions.md)
remain Proposed; multi-level combining, analytics mappings, production obligations/resource
facts/audit/effect boundaries remain blocked. No VAL issue is closed or protected runtime enabled.

Slice05.1 [final evidence review](phase-01-slice-05-1-final-validation-report.md) confirms
user378/378 tests (247 offline +131 PostgreSQL), successful workspace/privilege controls and
clean Foundation at applied s051_001. Ready for architecture-owner **isolated acceptance
and pre-commit review**, not gate closure or production approval.
VAL-001/002/006/013/016/017 remain open; P1-010's current Partial state is scoped above.

Status reflects actual evidence, not document counts. No production runtime exists.

| Gate | Required evidence | Current assessment | Blockers / non-blockers |
|---|---|---|---|
| A — Platform Foundation | Reviewed organization/workspace/identity/membership/context/ownership/PDP/secret/audit contracts; Phase 1 OpenAPI; persistence design; approved essential dependencies; task acceptance | **Blocked** for full protected implementation/enablement | Structural contracts do not satisfy VAL-001/002/006/013/016/017. Pure domain/fake-port work can be authorized separately |
| B — Data Connectivity | Connector/dataset/discovery contracts plus validated secret resolution, metadata permission enforcement and per-dialect read-only tests | **Not evaluated** | VAL-004/013 and connector integration evidence missing; does not block isolated Phase 1 domain work |
| C — Semantic Intelligence | Logical types, entity grain/cardinality/composition, typed metric AST/dependencies and tested plan semantics | **Not evaluated** | Designs refined; Gate C semantic/engine negative tests unexecuted |
| D — Query Execution | Governed SQL/semantic requests, enforceable obligations, context/job/result contracts, secure plane dispatch and engine tests | **Blocked** for execution | VAL-004/005/006/009; no source access or policy-rewrite evidence |
| E — MCP | Selected protocol/official SDK compatibility, endpoint/tool discovery/invocation contracts and caller-bound authorization evidence | **Not evaluated** | VAL-003; multiple logical endpoints preserved, no compatibility claim |
| F — Pipeline and AI | Typed DAG/node contracts plus validated execution isolation, provider/context/exposure/conversation/evidence behavior | **Not evaluated** | Runtime/prompt/egress tests missing; advanced extensions gated independently |

## Separate readiness assessments

Slice05.1 validates the named local human organization/workspace context and continuity
scenarios only. Original283/342/355 IDs are retained. The final review supersedes earlier
unexecuted/pending Slice05.1 assessments, not the original gate criteria. Context facts are
not final Allow; no production PDP/PEP, resource authorization, independent workspace coverage
or revocation SLO is established. P1-009/prerequisites remain Partial; P1-010 is Partial now.

Historical Slice04.1 closeout assessment follows; its ADR-060 Proposed wording records that
earlier point in time. ADR-060 is now Accepted only within its explicit limited direction.

Slice 04.1: **Successfully validated within the authorized isolated scope**, based on
actual corrected user execution:283/283 tests (177 non-DB +106 PostgreSQL), zero failures/
errors/skips,5 targeted and20 coordination DB tests passed, Foundation clean. Confirmed
missing CHECK-helper EXECUTE was repaired by s041_003 with preserved fixture data and
retained restricted-role denials. See [final report](phase-01-slice-04-1-final-validation-report.md).
This supersedes earlier pending-user-run coordination/bootstrap assessments below, not the
original production gates. P1-002/004/006/007/008/013 remain partial; VAL-001/002/006/013/016/017
remain Open; ADR-060 remains Proposed. Protected runtime/production bootstrap remain disabled.
Independently justified isolated P1-009 then P1-010 work is conditionally ready for review
and separate explicit authorization only; neither task is started by this closeout.

Historical Slice 04 assessment: isolated Membership/RBAC and scoped PostgreSQL regression evidence in
[report](phase-01-slice-04-report.md). Local continuity does not establish cross-context
admin safety; initial real platform-grant integration remains blocked. Candidate permission
resolution is never final policy Allow. Production/runtime/VAL gates remain unchanged.

Slice 03 provides isolated Identity technical evidence only; see
[report](phase-01-slice-03-report.md) and [VAL-016 matrix](../slice-03-val016-matrix.json).
Production dependencies, OIDC interoperability, authenticated operator/admin recovery,
Central Policy Engine/Secret Management/durable audit and protected runtime remain gated.
Successful synthetic login/bootstrap does not resolve VAL-016 or authorize deployment.

Latest Slice 02 evidence: the user executed all **31 PostgreSQL integration tests**
successfully on PostgreSQL 17.7; see [report](phase-01-slice-02-report.md) and
[retry evidence](../slice-02-postgresql-retry-results.json). The isolated persistence/RLS
scenarios are validated for that configuration; this supersedes the earlier pending-user-run
assessment below. Production approval, protected runtime and deployment remain blocked.

Slice 02: isolated core compatibility is retained and candidate dependency installation
is tested on Windows. PostgreSQL persistence and database tenant isolation are **Not
evaluated / blocked pending user-run integration evidence**, not ready from schema or
unit tests. Production dependencies (VAL-001/002), protected runtime and deployment
remain blocked. See [Slice 02 report](phase-01-slice-02-report.md).

Slice 01 evidence: [implementation report](phase-01-slice-01-report.md).
Isolated domain, candidate development tooling and isolated composition are ready for
review within this authorized scope only. Persistence spike is not executed and needs
separate authorization/review; production dependency approval, protected runtime and
production deployment remain blocked. No VAL gate is closed by the 110 synthetic/structural tests.

1. **Engineering Foundation — Ready with non-blocking open issues:** existing structural baseline passes; historical results preserved. This means reviewable engineering artifacts only.
2. **Architecture Hardening — Ready with non-blocking open issues after the recorded structural suite:** directions reconciled, contracts/specifications/readiness artifacts present; open technology/security decisions remain explicitly unverified.
3. **Phase 1 isolated domain implementation — Ready with non-blocking open issues, conditional on explicit human review/authorization:** pure value objects, aggregates, reference validation, fake ports and tests can proceed without source access, real credentials or protected service enablement. This is not authorization to begin automatically.
4. **Phase 1 security infrastructure implementation — Ready with conditions for isolated adapters/spikes; Blocked for production-approved selections:** VAL-001/002 essential dependency review and VAL-006/013/016/017 design/validation must be resolved at their effect gates. Implementing test harnesses does not require the impossible condition that the future runtime already exists.
5. **Protected runtime enablement — Blocked:** VAL-006 current policy/obligation/revocation proof; VAL-013 broker/provider protection before real credentials; VAL-016 bootstrap/login/recovery; VAL-017 durable audit/fail-closed behavior are mandatory.
6. **Future analytical phases — Not evaluated:** Gate B–F require their own PoC/integration evidence. Future capabilities do not delay unrelated pure Phase 1 work.
7. **Production deployment — Blocked:** additionally VAL-010/011/012 where air-gap claimed/014 plus release security, operational recovery, support and dependency legal evidence.

## Gate evaluation rules

Ready means required reviewed artifacts and actual required tests/approvals exist. Ready with non-blocking open issues means remaining issues cannot affect the allowed slice's security/correctness. Blocked identifies missing evidence for the requested effect. Not evaluated is not pass. All status changes cite commands, artifacts, approver disposition and unresolved risks; documentation/schema/PoC planning alone cannot close a validation issue. See [issue coverage](technical-validation-coverage.md) and [hardening report](architecture-hardening-report.md).
