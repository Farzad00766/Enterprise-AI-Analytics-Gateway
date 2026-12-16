# Open Issues And Validation

## FP004 accepted controlled limitations

Formal [Owner acceptance](fp-004-owner-engineering-acceptance.md) retains the
following limitations; this consolidates earlier FP004 notes, not duplicate global
issue creation. Existing VAL013/VAL017 and security gates remain open.

| Retained limitation | Remediation owner / required boundary |
|---|---|
| Local HTTP non-Secure cookie exception | Runtime/security owner: reviewed TLS deployment before non-loopback use |
| 4096-event platform Audit capacity | Audit owner + each persistent platform package: inspect consumption, projected events and remaining capacity; remediate before exhaustion even before FP048; mandatory Audit never disabled/discarded |
| No external Audit delivery | Audit/delivery package owner: separately approved sink/retention/backpressure validation |
| No production secrets backend | Secret Management owner / VAL013: protected lifecycle/backend validation before production |
| Plain SHA256 cannot resist malicious privileged DBA | Audit/security owner / VAL017: production integrity trust decision and validation |
| Psycopg binary libpq 16.4, CVE-2025-1094 caveat | Dependency/security owner: reviewed binary refresh/advisory assessment before broader deployment; current UTF8/bound-query path does not quote into psql |
| Principal-self authorization only | Policy + future context owners: reviewed action/capability extensions, no implied tenant/platform administration |
| No operational SLO/capacity/recovery validation | Runtime/operations owner: bounded operational validation before release readiness |
| ORACLE NEXUS trademark clearance unverified | Product/legal owner: external clearance before commercial claims |
| Synthetic blocklist/controlled bootstrap | Identity/security owner: production corpus/operator/recovery review; no default credential or bootstrap replay |

Future persistent features must share application contracts/approved ports,
retain explicit Memory/SQL composition and applicable parity checks, and never
depend on ControlledStore internals or silently fall back. Stateless features
need no unnecessary persistence. Platform actions require reviewed capabilities.

## FP004-D01 implementation blockers (not global VAL closure)

Final disposition: B01–B05 resolved within the executed controlled profile;
[evidence and remaining controlled limitations](fp-004-engineering-closure.md).
The following blocker paragraphs are historical discovery checkpoints.
No global VAL issue, Gate A or Production status changes.

Integrated completion update: B04 is implemented via a shared Identity transaction
and Policy port; B05 Memory fixed-window/initial-subject protection is corrected.
B03 has dedicated base-verifier source/probe tests, not actual target proof.
B01/B02 and persistent composition remain open. Docker metadata preflight failed
because the Linux Engine pipe is unavailable; no protected operation followed.
[Actual execution](fp-004-integrated-engineering-progress.md).

Dual-profile direction is OWNER_APPROVED. PostgreSQL composition remains blocked:
canonical Audit accepts organization scope only but bootstrap/Identity emit platform
events; dedicated target conflicts with historical fixed verifier; cross-process
authoritative current-read transaction is missing; Memory/SQL throttle windows and
initial-platform-subject disablement differ. These require reviewed additive
security mechanics, not DB execution alone.
[Exact sources, reuse and remediation](fp-004-dual-profile-assessment.md).
No historical target access or migration/grant/RLS change was performed.

## FP-004 controlled integration disposition

Owner explicitly approved the bounded dependency and security composition decisions
FP004-DEP-01 and FP004-SEC-01 during this package. The process-local identity/session/
Governance/Audit profile has no restart durability or PostgreSQL claim. Principal-self
Policy does not authorize tenant or platform-management actions. Numeric-loopback
HTTP uses an explicit controlled-only non-Secure cookie exception with HttpOnly,
SameSite Strict, exact Origin/custom-header CSRF and Host enforcement. The existing
Argon2 graph is hash-pinned; direct OSV query was unavailable (HTTP 403), while
versioned PyPI vulnerability metadata had no entries. These are scoped facts and
limitations, not global VAL-001/002/006/013/016/017 closure. Gate A BLOCKED;
Production DISABLED. [Package specification](fp-004-identity-session.md).

Slice07.2 [report](phase-01-slice-07-2-report.md): versioned v1alpha2 dual-actor Audit, authoritative
Workspace scope, integrity-aware protected admission and fail-safe emergency revocation are
implemented offline. The candidate `s072_001` migration is authored, not executed; six new owner-only
PostgreSQL tests are authored, not run. VAL-013/017 and all other open issues remain Open;
INT-R03 unresolved for production; Gate A Blocked; production Disabled.

**Current Slice 07 status:** VAL-013 remains Open. The isolated candidate exposes policy vocabulary,
workload authentication and durable Audit gaps. See the [decision register](slice-07-secret-decisions.md).
VAL-017 and INT-R03 keep their existing dispositions.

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

Slice 06.3 is **accepted in isolated validation scope** by the architecture owner (D01).
AUD-LEASE-001 and AUD-VALIDATION-003 are remediated within that scope; `all01` remains failed
and `rec01` remains the accepted historical recovery. [Closeout](phase-01-slice-06-3-closeout-report.md)

**AUD-INTEGRITY-002 remains Open.** Slice 06.4 has begun with the approved INT-D01–INT-D10
principles (D02). The bounded, record-local reconstruction and quarantine-only candidate
is implemented in source; chain-dependent delivery eligibility remains an explicit decision
blocker and live PostgreSQL evidence is pending. VAL-017 remains Open, P1-011 Partial,
Gate A Blocked and Production Runtime Disabled. P1-012 has not started.
[Partial remediation and decision gate](phase-01-slice-06-4-report.md)

Slice06 final closeout: [evidence/security review](phase-01-slice-06-final-validation-report.md)
confirms actual user28/28 focused,161/161 PostgreSQL and624/624 combined passes plus26-table
non-empty preservation, but finds **AUD-LEASE-001: SOURCE-CONFIRMED DEFECT**. Applied
`audit.transition` uses pre-row-lock time for lease validation/creation. **REMEDIATION REQUIRED —
SLICE 06.3**, via a new incremental migration; never rewrite applied s06_001. See
[lease review](../slice-06-closeout-lease-fencing-review.json). VAL-017/all other open issues
remain Open; production audit/authorization/protected runtime stay disabled.

Slice06.2: [source-level completion report](phase-01-slice-06-2-report.md) supplies restricted
audit capabilities, SQL payload validation, retained unique fixtures, real mutation/event/outbox
acceptance tests and executable reviewed stages. Candidate eligibility is for user-operated
validation only; no PostgreSQL evidence was executed by the agent. VAL-017 and all other open
issues remain Open; production audit/authorization/protected runtime stay disabled.

Slice06.1 correction: [partial remediation](phase-01-slice-06-1-report.md) supersedes the earlier
Slice06 READY recommendation. Runtime audit capabilities, database payload validation, safe
fixtures, mutation atomicity evidence and executable staged provisioning remain blockers.
The unapplied audit migration is explicitly guarded against execution. VAL-017 remains Open;
443 offline passes are not database/security acceptance. Do not provision/migrate yet.

Slice06: [report](phase-01-slice-06-report.md), [VAL-017 matrix](../slice-06-val017-matrix.json)
and [audit guarantee matrix](../slice-06-audit-guarantee-matrix.json) add isolated storage/transport/
saturation/duplicate/tamper evidence to VAL-017, not closure. P1-011 Partial. Production event
ordering, cryptographic trust anchors, retention administration, platform-scope audit and durable
delivery remain open; VAL-001/002/006/013/016/017 and all other issues stay Open.

Slice05.2/05.2.1 final closeout: [final validation report](phase-01-slice-05-2-final-validation-report.md)
and [closeout evidence](../slice-05-2-closeout-evidence-review.json) record successful actual user
validation (2/2 focused,133/133 PostgreSQL,509/509 combined) and preserved historical parity.
Recommended architecture-owner isolated acceptance with two documented non-blocking limitations
(diagnostic marker instrumentation and inferred persisted-membership state). P1-010 remains
Partial; VAL-001/002/006/013/016/017 and every other register item stay Open; production
selection/epoch/runtime/audit and external-engine conformance remain deferred.

Current Slice05.2 contributes [offline reference-policy evidence](phase-01-slice-05-2-report.md)
to VAL-006, not closure. P1-010 Partial. The [Proposed decision brief](slice-05-2-policy-decisions.md)
records unresolved mandatory selection/combining, obligation composition, analytics grant/action
mapping and production fact/epoch/enforcement semantics. Unsupported paths deny. No migration,
privilege expansion, production authorization or durable audit is enabled. VAL-001/002/006/013/
016/017 and every other register item remain Open; historical assessments below retain their
original scope and execution state, superseded only for current P1-010 progress.

Current Slice05.1 closeout: [final user evidence](phase-01-slice-05-1-final-validation-report.md)
confirms378/378 tests,131 PostgreSQL, exact workspace revocation/revalidation, retained privilege
controls and Foundation passed. The two original defects are remediated within the tested
isolated scope; historical failures below and their reports remain preserved. Recommend
architecture-owner isolated acceptance/pre-commit review only. P1-009/prerequisites Partial;
P1-010 Not started. VAL-001/002/006/013/016/017 and every other register item remain Open;
protected runtime is disabled. General workspace coverage, production authority, recovery,
audit durability, licensing and exhaustive revocation/concurrency guarantees remain unapproved.

## Historical Slice05.1 implementation/remediation assessments (superseded by closeout)

Latest Slice05.1 evidence confirms application continuity scope mismatch, not a demonstrated
grant failure. The [narrow correction](phase-01-slice-05-1-continuity-remediation-report.md)
retains organization-only enrollment and explicit mutation authority; independent workspace
coverage and general product administration authority remain unsupported/unapproved. No
migration is needed. PostgreSQL correction/race validation is pending the
[versioned handoff](slice-05-1-continuity-remediation-handoff-v1.md). All VAL issues stay Open.

Current Slice05.1 remediation: user applied/repeated s051_001, passed3 targeted tests,
then recorded3/19 and4/342 execution errors. A global workspace fixture-ID collision is
source-confirmed and narrowly corrected; workspace revocation coverage preconditions remain
under investigation without bypassing continuity. See the
[remediation report](phase-01-slice-05-1-remediation-report.md) and
[safe diagnostic handoff](slice-05-1-remediation-handoff.md). No SQL/privilege change is
justified by current evidence. P1-009 Partial; P1-010 Not started; all VAL gates remain Open.

Slice05.1 unresolved validation: [context design](slice-05-1-context-resolution.md) and
[report](phase-01-slice-05-1-report.md) contribute isolated offline evidence only. New read
capabilities and named concurrency schedules remain pending real PostgreSQL execution.
Platform/non-human/OIDC/delegation/resource paths deny. No production TTL, global revocation,
grants, operator/recovery or audit approval is claimed. VAL-001/002/006/013/016/017 stay Open.

Status: draft engineering specification; no production implementation exists.

## Central technical validation register

All items remain **Open** against their full resolution criteria; isolated technical evidence below is not issue closure. Owners are accountable roles, not invented assigned people. Evidence and resolution must be recorded before the corresponding gate; no dates/estimates/results are fabricated.

| ID | Question | Owner role | Required evidence/decision | Gate |
|---|---|---|---|---|
| VAL-001 | Technology licensing review | Authorized legal/engineering reviewer | Exact artifacts, upstream license texts, transitive notices and commercial redistribution assessment | Before adding/releasing dependencies |
| VAL-002 | Dependency version compatibility | Build/architecture owner | Pinned Python/Node/driver/UI/analytics matrix and clean reproducible build | Before production dependency selection |
| VAL-003 | MCP protocol compatibility | Integration owner | Selected spec/official SDK versions, auth/session/negotiation/tool-result tests | Before MCP implementation claims |
| VAL-004 | SQL dialect support | Query/connector owner | Per-dialect AST, rewrite, safe-function, read-only and cancellation tests | Before enabling each SQL adapter |
| VAL-005 | Cross-source query limitations | Query/semantic owner | Supported operator/type/join matrix, transfer permission/locality and deny behavior | Before federation capability enabled |
| VAL-006 | Policy enforcement design | Security/Governance owner | Combining/obligation contract, revocation races, row/column enforcement and candidate evaluator review | Before protected execution |
| VAL-007 | Plugin sandbox implementation | Runtime/security owner | Threat-driven process/container/WASM evaluation with breakout/resource tests | Before executable untrusted extensions |
| VAL-008 | BI protocol compatibility | BI owner | Named consumer/version/mode/protocol test including identity and downstream caching | Before P1 BI support claims |
| VAL-009 | Data plane communication security | Security/deployment owner | Workload identity, mTLS/capability replay/audience, expiry and locality design tests | Before control/data-plane dispatch |
| VAL-010 | Performance and capacity targets | Runtime/operator owner | Representative workload, reference hardware and measured admission/latency/resource behavior | Before sizing guidance/release |
| VAL-011 | Production SLOs | Product/operator owner | Approved availability/latency/durability targets, error budgets and alert ownership | Before production release |
| VAL-012 | Air-gapped dependency distribution | Build/deployment owner | Signed offline artifact bundle, notices, installation/upgrade with blocked egress | Before claiming air-gap readiness |
| VAL-013 | Secret storage implementation | Security/operator owner | Selected backend, bootstrap/rotation/revocation/recovery and brokered capability PoCs | Before real credentials |
| VAL-014 | Backup and recovery objectives | Database/operator owner | Approved RPO/RTO, key/material recovery and isolated restore rehearsal | Before production release |
| VAL-015 | Resource publication/revision/package refinements | Domain architecture owner | Review ADR-036/037/038/041/045, snapshot triggers and import transaction compensation | Before persistence mechanics |
| VAL-016 | Local identity and administrator bootstrap | Identity/security owner | Session/password/token design, recovery, rate/replay protection and offline login tests | Before platform foundation enabled |
| VAL-017 | Audit outage and retention | Security/operator owner | Mandatory audit-intent behavior, bounded spool decision, integrity/retention/access tests | Before protected effects |
| VAL-018 | Commercial licensing domain | Product/legal owner | Decide whether entitlement checks exist and preserve offline independence | Before any enforcement added |
| VAL-019 | Resource kinds without detailed schemas | Owning context authors | Dataset/BIPublication/Monitor/Dashboard kind schemas and valid/invalid fixtures | Before kind-specific import/API enabled |

## Scope conflicts resolved by this foundation

P0 schema/revision foundation does not pull P1 configuration import/export into P0. P0 charts do not imply P1 dashboard building. P0 isolated execution does not imply a P1 runnable scheduler or P2 distributed planes. P0 security denies BI/export where adapters are absent; positive adapter/extraction tests remain P1. Mandatory uniform lifecycle/human approval are rejected. No pre-existing architecture conflict was found during inspection.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).

## Phase 0.1 individual reconciliation

The original nineteen rows above are preserved verbatim as the baseline owner/evidence/gate commitments. Their current detailed dispositions, severity, phase, related ADRs/specifications, evidence gaps, resolution criteria and actions are in the [complete coverage report](technical-validation-coverage.md) and [machine-readable coverage](validation-coverage.json). These are a detailed view of this register, not a competing issue numbering system. No original issue was removed, merged, renumbered or resolved by this phase.

Critical VAL-006/013/016/017 remain blockers at policy effects, real credentials, authentication/bootstrap and required audit effects respectively. Pure domain/fake-port work can be reviewed independently. VAL-019 now has boundary schemas and shape tests, but kind-specific semantics/runtime enablement remain pending. VAL-015 recognizes Accepted ADR-036 separation while preserving proposed lifecycle/publication/revision/package mechanics and P1 import/export.

Issue closure requires actual original evidence and explicit approval. Valid statuses are Open, Design specified, Contract validated, Technical validation pending, Implementation pending, Runtime validation pending and Resolved. A contract test pass can describe a contract's structural state, never close a runtime security issue.
# Slice 01 supplemental evidence

Slice 04.1 final user evidence confirms the CHECK-helper EXECUTE defect (42501) and
successful narrow s041_003 correction/repeat provisioning. All5 targeted,20 coordination
PostgreSQL and283 combined tests pass with zero failures/errors/skips; Foundation is clean.
Original13/17 and270/274 failed executions and pre-correction diagnostics remain unchanged.
See [final review](phase-01-slice-04-1-final-validation-report.md). The isolated coordination
scope is validated; VAL-001/002/006/013/016/017 remain Open against their original gates,
ADR-060 remains Proposed, and production remains disabled. Lifecycle/retention, group/
general platform/resource administration, real operator/OIDC/recovery, durable audit and
production delegation/dependency approval remain outstanding.

Historical Slice 04.1 implementation-stage assessment (superseded by final evidence above):
proposed local transaction participants and authoritative projection adapters:
[report](phase-01-slice-04-1-report.md), [ADR-060](../adr/ADR-060-local-security-transaction-participants.md).
New database grants/migrations/SSI concurrency are **unverified pending user execution**.
Managed organization suspension/reactivation remains blocked pending coverage-retention rules.
VAL-006/016/017 remain Open; VAL-001/002/013 production gates are unchanged.

Slice 04 evidence: [report](phase-01-slice-04-report.md) and
[VAL matrices](../slice-04-validation-matrix.json). VAL-006/016 remain Open: RBAC is a
candidate input only; cross-context Identity disable/organization lifecycle and actual
bootstrap RoleAssignment atomic coordination are unavailable. Production use of separate
Slice03 fixture tools with managed administrators is prohibited pending coordination.
Candidate grant IDs/action mappings and administrative coverage mechanics are Proposed,
not approved customer policy. VAL-001/002/013/017 gates remain unchanged.

Slice 03 supplements, never closes, VAL-001/002/006/013/016/017. See the
[report](phase-01-slice-03-report.md), [VAL-016 evidence matrix](../slice-03-val016-matrix.json)
and [proposed candidate mechanics](slice-03-security-mechanics.md). New hashing dependency
metadata/hashes and actual isolated tests do not imply licensing/security approval. Local
password verifiers are not general Secret Management; synthetic audit/grant records are
not production audit or entitlements. Real administrator recovery/operator verification,
OIDC interoperability, key custody/rotation and full denied-event audit handling remain open.
Slice 03 narrowly applies the absolute-ending identifier correction to Principal.principalId
and AuthenticationContext.sessionId; existing valid identifier space is preserved.

Slice 02 update: [report](phase-01-slice-02-report.md) adds hash-verified candidate
dependency/clean Windows install evidence (VAL-001/002), RLS/role/pooling definitions
and opt-in PostgreSQL tests (VAL-006, not executed). No issue is Resolved. VAL-013/016/017
remain unchanged blockers. VAL-015 publication/revision/package mechanics are not
implemented; aggregate edit versions and stored policy reference strings do not approve them.
The terminal-newline discrepancy is confirmed and narrowly corrected for Slice 01
Organization/Workspace/principal/resource/settings fields and inline Phase 1 OpenAPI IDs.
Other pre-existing schema identifier patterns remain a separately reviewed follow-up;
no wholesale schema rewrite was performed.

See [Slice 01 report](phase-01-slice-01-report.md) for development dependency provenance,
isolated domain/fake-port tests and partial requirement traceability. VAL-001/002/006/013/016/017
remain open with their original required evidence and approvals unchanged.
Contract review follow-up: canonical identifier regex uses `$`, which may accept a final
newline in JSON Schema validation; domain uses strict full-string matching and rejects it.
Schemas were not changed. Decide whether to tighten the canonical grammar in a separately
reviewed contract change. No new architecture decision or approval is inferred.
