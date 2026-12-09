# Phase-based architecture readiness gates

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
