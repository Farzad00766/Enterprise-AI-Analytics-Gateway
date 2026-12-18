# FP005 S05 decision register — sequential Audit roots and bounded diagnostics

Status: Accepted direction by explicit Owner S05 authorization (2026-12-17).
Implementation/physical PostgreSQL verification are separate gates. This
additive package register preserves all Owner S05-AD identifiers.
It does not amend historical migrations, Audit schemas, public errors or gates.

## Context and resolved blockers

`FP005-S05_BLOCKED_AUDIT_OUTCOME_SEMANTICS` is resolved by S05-AD-001–011.
`FP005-S05_BLOCKED_DIAGNOSTIC_MECHANISM_UNAVAILABLE` is resolved by 012–020;
007 is amended only to permit the explicitly bounded diagnostic port/adapter.
The persistence `diagnostics.py` test helpers remain test-only and unchanged.

## Accepted decisions / traceability

| Owner ID | Accepted requirement |
|---|---|
| S05-AD-001 | Successful mutations and mandatory canonical Audit share one physical Business Root; neither may independently commit. Audit failure prevents success. |
| S05-AD-002 | Required denied/failed events use a sequential Audit-only Root only after confirmed Business Root rollback and lifecycle termination. |
| S05-AD-003 | Application orchestration controls both root lifecycles; borrowed participants never own connections/transactions/commit/rollback/savepoints. Context coordinator remains a participant. |
| S05-AD-004 | Audit-only Root receives immutable canonical metadata only; no business replay, authorization retry or business mutation. |
| S05-AD-005 | All mandatory Audit paths fail closed; denial/failure remains and failed persistence is represented internally, never counted as Audit success. |
| S05-AD-006 | Preserve sanitized public denial/failure; infrastructure availability and diagnostics stay internal. Preserve DomainError semantics. |
| S05-AD-007 | Observability is not Audit; use the bounded operational diagnostic mechanism explicitly authorized by 012–020. |
| S05-AD-008 | No automatic retry, fallback, spool, journal, replay, recovery worker or new reconciliation infrastructure. Canonical existing intent/outbox storage is preserved, not a new recovery path. |
| S05-AD-009 | Denied/failed events may be lost before confirmed Audit-only commit. No zero-loss/crash-safe guarantee. |
| S05-AD-010 | Actual PostgreSQL atomicity/RLS/isolation/locking/cleanup/durability/capacity require Owner S08 execution. |
| S05-AD-011 | Distinguish confirmed commit, confirmed rollback and indeterminate outcomes for each root; no definitive unsupported event, replay, retry or new public error/outcome. |
| S05-AD-012 | Mandatory Application diagnostic port limited to Audit failure and transaction uncertainty. Not an event bus/platform/participant. |
| S05-AD-013 | Explicit dependency injection; missing diagnostics rejects construction. No no-op/default/test-only operational adapter. |
| S05-AD-014 | Frozen payload: one of five approved diagnostic codes and canonical validated correlation identifier. No arbitrary metadata or exceptions. |
| S05-AD-015 | Standard Library Logging adapter, fixed logger/template, structured code/correlation, ERROR severity; no traceback or global configuration/handlers. |
| S05-AD-016 | Diagnostics have no database dependency, lock, transaction ownership, Audit persistence or business mutation; reporting cannot interrupt cleanup. |
| S05-AD-017 | Diagnostic failure is an internal bounded outcome; preserve original operation/Audit classifications; no recursion/retry/fallback or public contract change. |
| S05-AD-018 | Normal logging return means reporting returned, downstream delivery unconfirmed; filtering/suppressed handler errors are possible. No durability/exactly-once guarantee. |
| S05-AD-019 | S05 supplies source/offline tests only; S06 must wire port/adapter and verify handlers/levels/filtering/observable output. No activation here. |
| S05-AD-020 | Diagnostics never satisfy mandatory canonical Audit, authorize mutation or close Audit/durability criteria. |

## Ordering, errors and crash windows

Sensitive management DB mutation and required intent share the Business Root
and become visible atomically. No external dispatch/secret/exposure effect is
authorized here; `audit-event.md` requires *durable admission before those
effects*, which remains unchanged. Business work is staged, mandatory intent
is staged, then the owner confirms the shared commit before success.
No protected external effect may be put in an orchestration callback.

On failure the owner poisons and rolls back Business Root. Only a *confirmed,
terminated* rollback permits a new Audit-only Root. No original participant,
connection, token, lazy entity or mutable error payload crosses that boundary.
Indeterminate business commit/rollback prohibits definitive terminal Audit.
Audit uncertainty/failure never changes an original denial into availability
disclosure or success. Diagnostic reporting happens after required cleanup and
cannot trigger another Audit or diagnostic attempt.

| Business | Audit | Result |
|---|---|---|
| success attempt | same-root intent + commit confirmed | return success |
| success attempt | intent failure | business rollback, no success |
| denial/failure, rollback confirmed | Audit-only commit confirmed | original sanitized denial/failure |
| denial/failure, rollback confirmed | Audit append/commit/cleanup failed or uncertain | original denial/failure + bounded internal diagnostic outcome |
| business commit/rollback indeterminate | no definitive post-rollback event | sanitized transaction failure + internal uncertainty |

The canonical contract (`docs/06-contracts/audit-event.md` §§Atomicity/outages)
does not assert zero-loss for the newly approved pre-Audit-only-commit interval.
The interval includes before rollback completion, between roots, Audit append,
and ambiguous Audit commit. A future recovery/admission architecture requires
separate authorization; no such infrastructure is added.

## Change boundary

Prefer additive S05 application ports/coordinator, infrastructure participant/
logging adapter and tests. Existing S01–S04, historical ContextRead, domain Audit
model and test-only diagnostics are not reopened. Any root adapter remains
private and guarded by the existing unactivated target/capability verification.
There is no S06 factory/HTTP/runtime activation. Formal A01–A55 stays unchanged.

## H01 — explicit Owner authorization, not engineering acceptance

The Owner authorized S05-H01 source review, corrections and offline validation.
Previous unsuccessful executions remain historical evidence, not passing runs.

| Owner ID | Accepted requirement |
|---|---|
| S05-AD-021 | Reconcile only the identified historical Audit graph assertion after demonstrating approved topology. |
| S05-AD-022 | Preserve exact revisions, predecessors, dependencies, labels, roots, branch points and approved heads. |
| S05-AD-023 | No historical migration rewrite, merge, branch removal or execution to satisfy tests. |
| S05-AD-024 | Minimal deterministic validated source bootstrap is permitted in isolated test subprocesses; validate import origins, no PYTHONPATH/root insertion/install. |
| S05-AD-025 | Keep Python -I and original import-side-effect/forbidden-dependency objectives; installed-package independence cannot be replaced by source bootstrap. |
| S05-AD-026 | Only the five reproduced architecture test paths may be reconciled; new bounded helper allowed, unrelated protected helpers remain untouched. |
| S05-AD-027 | No assertion weakening, unjustified skips, xfail, omitted failures, disabled checks, isolation removal or dependency acquisition. |
| S05-AD-028 | Six specifically justified protected test paths may become direct bindings with before hash, authorization, rationale, final hash and test evidence preserved. |
| S05-AD-029 | Full source security review, defect correction, all mandatory offline checks and preservation are prerequisites to offline validation; runtime/live SQL remain prohibited. |
