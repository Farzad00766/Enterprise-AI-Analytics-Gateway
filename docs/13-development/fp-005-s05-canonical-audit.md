# FP005 S05 — canonical Audit and operational diagnostics source checkpoint

H01 follow-up: the incomplete checkpoint below is preserved as history.
[Reconciliation, final source review and correction traceability](fp-005-s05-h01-review.md);
new execution results are in `docs/fp005-s05-h01-validation-results.json`.
No Owner acceptance or runtime activation follows automatically.

Status: **IN_PROGRESS — offline validation incomplete**. Not
`FP005-S05_OFFLINE_VALIDATED`; no Owner acceptance. Gate A BLOCKED; Production
DISABLED; S06/FP006 NOT_STARTED. PostgreSQL/Docker/migrations never executed.

## Decisions and ownership

[S05-AD-001–020](fp-005-s05-audit-decisions.md) records both historical blockers,
their explicit Owner resolutions, sequential roots, crash window and diagnostic
limitations. Organization Management owns Organization/Workspace aggregates;
Audit owns canonical AuditEvent/AuditRecord/outbox. Requirement anchors:
FR-ORG-001/003, AC-ORG-002/003, FR-WORK-001/003, AC-WORK-002/003, FP005-SEC01;
`audit-event.md` §§Mandatory audited operations, Atomicity and outages.

No canonical Audit schema, public error contract, policy authorization semantics,
S04 management coordinator, historical migration or test-only diagnostics changed.
No new Audit outcomes or public diagnostic error codes.

## Source mapping

| Work package | Source / bounded responsibility | Status |
|---|---|---|
| WP-S05-D01 | `eaag_application.audit.operation_ports`: closed frozen payload, mandatory port, internal OperationResult/DiagnosticReport | source + offline tests |
| WP-S05-D02 | `eaag_persistence.operational_diagnostics.LoggingOperationalDiagnostics`: fixed logger/template, ERROR, structured code/correlation only | source + actual test handler |
| WP-S05-D03/04 | `coordination.audit_operation.AuditedOperation`: sequential owner orchestration, diagnostic reporting failure retained internally | source + deterministic outcome doubles |
| WP-S05-D05 | `fp005_audit.FP005AuditParticipant`, `fp005_audit_roots`, `fp005_initial_audit`: canonical borrowed persistence, S02 owner wrapper, Audit-only owner, SEC01 bridge | source + connection doubles; not live SQL |
| WP-S05-D06 | targeted/combined, canonical Audit, architecture, Foundation, preservation | INCOMPLETE: expanded regression failures below |

`FP005BusinessAuditRoot` is a private orchestration owner wrapper, not a
participant; existing S02 public `commit()` stays disabled. It commits only the
same root after all explicitly required IDs have been staged. SEC01 can stage
three mandatory canonical facts; `ensure()` verifies an identical pre-staged
fact rather than calling append twice. All participants share S02's failure
latch. `FP005SequentialAuditRoots` requires confirmed terminated rollback before
acquiring the Audit-only connection; it cannot replay business or reuse the
prior connection. Outer composition still releases handles, as in S02.

Platform append uses a guarded additive `fp005_005` candidate over canonical
`audit.events` and `audit.outbox`; it grants no runtime EXECUTE, expands no RLS,
preserves the 4096 budget and uses the existing platform advisory lock/history
and canonical digest. Organization append borrows `PostgresAuditStore.append_intent_on`.
No schema version, store, delivery worker or fallback is invented.

Management DB mutation and mandatory intent become durable at the same commit.
The staging callback is trusted application DB work, never external effects.
No dispatch, source, secret or exposure effect is introduced: those continue to
require durable admission *before* effect per canonical contract line 32.
Lock order remains Identity → Organization → Governance → Audit; Audit-only does
not reacquire business context locks. Isolation remains READ COMMITTED.

## Internal outcomes, public errors and security

`OperationResult` is internal and must not be serialized as a public DTO.
Denied/failed operations retain the original DomainError when Audit or
diagnostics fail. Unexpected staging errors map to existing sanitized
DependencyUnavailable. Uncertain business completion returns existing sanitized
transaction failure, forbids definitive terminal Audit or success. Owner root
adapters discard ambiguous connections; no retry or business replay.

Diagnostic codes are exactly `MANDATORY_AUDIT_FAILED`,
`BUSINESS_COMMIT_INDETERMINATE`, `BUSINESS_ROLLBACK_INDETERMINATE`,
`AUDIT_COMMIT_INDETERMINATE`, `AUDIT_ROLLBACK_INDETERMINATE`.
Correlation is the existing mandatory canonical `identifier`-validated string;
there is no duplicate CorrelationId class and no optional correlation on this
path. Payload is frozen/slotted without arbitrary metadata, resources or errors.

Reporting return means `RETURNED_DELIVERY_UNCONFIRMED`; reporting exception means
`FAILED_DELIVERY_UNCONFIRMED`. Neither is canonical Audit or confirmed delivery.
Secondary exceptions are not rethrown, reported recursively or attached to
DomainError. Cleanup is attempted before diagnostic reporting on rollback paths.
Logging has fixed identity `eaag.audit.operations` and fixed message
`Mandatory Audit operational diagnostic`; no handler/configuration, traceback,
credential or exception interpolation. Filters and handler error suppression
can silently lose diagnostics. They are not durable security evidence.

Actor, scope, correlation, action taxonomy, bounded resources and metadata are
checked by participant. Missing actor is restricted to platform authentication
denial/failure; it cannot falsely claim tenant authority. This is not a PDP:
trusted composition must first use canonical Identity/Context/Policy. S04
rollback-only, authorization revalidation and discovery isolation remain intact.

## Executed evidence and unresolved validation

See `docs/fp005-s05-validation-results.json` and
`docs/fp005-s05-foundation-results.json`.

Targeted S05: 53 PASS, no SKIP. Expanded combined: 786 PASS, 6 FAIL, 19 SKIP
(unique counts; the 53 targeted cases are INCLUDED, never added). These are
offline tests/connection doubles, not SQL atomicity/RLS/durability evidence.
Earlier restricted combined execution: 472 PASS / 19 SKIP, before adding
persistence tests. Initial target: 34 PASS / 1 FAIL (logging exc_info corrected);
initial persistence target: 36 PASS / 13 setup ERROR (mock engine corrected).
Ruff initially failed formatting/import checks, then passed after corrections.
Foundation initially rejected the extra global ADR; decisions were moved to
this package's existing S05-AD namespace, then Foundation passed. No historical
ADR numbering/schema was changed.

The expanded test failures are NOT waived:

1. `tests/audit/test_audit_lease_hardening.py::AuditLeaseOfflineContracts::test_incremental_graph_single_head_and_exact_predecessor`
   requires exactly `s072_001`. The preserved **pre-S05** source graph already
   has heads `fp004_002` and `fp005_004`; S05 extends the latter to `fp005_005`.
   Do not merge/delete historical lineages merely to satisfy the old assertion.
2. Five `tests/architecture` import-isolation tests start Python with `-I`,
   ignoring the approved PYTHONPATH. This existing venv has pinned dependencies
   but no installed workspace packages. Failures are ModuleNotFoundError, not
   passing import-side-effect verification. No package/dependency was installed.

**Required bounded Owner resolution:** authorization to reconcile the protected
historical graph assertion with the accepted FP004/FP005 branches while checking
all exact predecessors; and an approved isolated-import bootstrap/portable test
strategy (no dependency acquisition) for those five protected tests. Their source
and assertions were not edited, skipped or weakened. This is not renewed approval
of sequential roots or diagnostics, and is not an architectural Audit blocker.
Further exhaustive S05 integration review remains required; no completion claim.

## S06 backlog — NOT_STARTED

After separate Owner acceptance/authorization: mandatory dependency injection;
actual adapter/root wiring; reject missing/no-op/test-only diagnostics; verified
handler configuration, effective logger AND handler ERROR levels, unintended
filters, observable sanitized output; prove output is not counted as canonical
Audit; verify connection-handle release in all startup/uncertainty cases.
No production logging handler, capability or runtime composition is activated.

## S08 backlog — Owner live PostgreSQL only

Physical same-root intent/mutation atomicity, protected-effect ordering,
Audit-only root separation/no business SQL, all rollback/cleanup paths,
SQLSTATE vs connection loss/commit ambiguity, RLS/cross-tenant denial,
READ COMMITTED and actual Identity/Organization/Governance lock ordering,
deadlock/serialization conflict with no retry, canonical event/outbox failure,
history tampering/capacity at 4096, crash window before confirmed Audit-only commit
and interaction with diagnostic failure. No zero-loss, crash-safe or exactly-once
claim; no fallback/spool/journal/recovery service is authorized.

## Preservation / handoff

Starting candidate SHA256:
`11ef8d760d581917c37a5ead8d6fc874cf8b461275b2335b8225f55057bac70c`.
73 proposed (17 modified, 56 new), 71 direct, two self exceptions,
1898 protected, 18 exclusions. Prior candidate bytes are retained in the S05
starting snapshot. No historical evidence, resources/images, exclusions,
acceptance criteria or A01–A55 results are changed. Final generated inventory
contains exact status, new/changed path lists, hashes and preservation bindings.
Index stays empty; no staging/commit/push. S06 remains unavailable until S05
mandatory offline failures are resolved, review completes, Owner accepts S05
and separately authorizes S06.
