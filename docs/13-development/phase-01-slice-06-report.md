# Phase 1 Slice06 — durable audit intent and isolated recovery foundation

## 1. Executive outcome

**READY FOR USER-OPERATED MIGRATION AND POSTGRESQL VALIDATION.** An isolated Audit Management
foundation is implemented and validated offline: typed immutable audit events, transaction-aware
mandatory intent, a candidate owned PostgreSQL persistence/outbox, a bounded synthetic delivery
worker, integrity digest/chaining, capacity and duplicate/tamper handling. Actual offline428/428
pass; historical509 identifiers retained in568 discovered tests (140 PostgreSQL discovered, not
executed). P1-011 remains Partial; production audit activation is not performed.

## 2. Verified baseline

main HEAD and local origin/main are a2340195c4a8b20f52a059a18c9f2f0fbac6c510 (message
feat(platform): add isolated central policy engine and typed decision validation); clean tree.
Historical validated population509 (376 offline +133 PostgreSQL) and last user-confirmed revision
s051_001. Pre-edit comparable inventory captured before changes.

## 3. Backlog and readiness interpretation

P1-011 — Audit durable intent foundation (owner Audit Management, dependencies P1-003/P1-009,
deliverables owned persistence/outbox adapter, acceptance no protected mutation commits without
durable intent, required storage/transport/saturation/duplicate/tamper tests) is implemented as an
isolated subset. P1-003/009/010 and prerequisites remain Partial; P1-012 remains Not started.
Gate A remains blocked for full protected enablement.

## 4. Existing audit implementation inventory

Existing synthetic evidence tables (`s03_test.authentication_evidence`,
`s03_test.initial_grant_evidence`, `s04_test.audit_intents`, `s041_test.audit_intents`) and the
in-memory `AuditIntent`/`AuditIntentPort`, Governance `Audit.stage`, Coordination
`CoordinationAudit`, Identity `AuthenticationAudit` and Policy `SyntheticAudit` are transaction-local
synthetic evidence, not authoritative Audit Management persistence. They are preserved unchanged;
this slice adds a distinct owned `audit` boundary rather than renaming or reusing them.

## 5. Canonical contract review

[Audit contract](../06-contracts/audit-event.md) defines the canonical `AuditEvent` wire shape
(schemaVersion, unique auditEventId, enumerated eventType, UTC timestamp, principal, scope, action,
resource, outcome, reasonCode, request/correlation/execution/decision IDs, classification,
allowlisted redactedMetadata, actorResolution), FR-AUDITINTENT-001, mandatory operation list and
atomicity/outage/retention rules. The domain maps these exactly; no public schema/OpenAPI/example
changed.

## 6. AUD-D01–AUD-D10 reconciliation

Machine [reconciliation](../slice-06-contract-reconciliation.json): AUD-D01/D02/D03/D05/D06/D07/D10
are compatible internal refinements; AUD-D04/D08 explicitly supported; AUD-D09 already the
established port pattern. Platform-scope audit write/read, production ordering, cryptographic trust
anchors and retention administration require additional approval and remain fail closed/deferred.

## 7. Implemented audit-domain subset

`eaag_domain.audit`: EventType/Outcome/ActorResolution/DeliveryState enums, AuditResource,
RedactedMetadata, immutable AuditEvent, chained AuditRecord, AuditOutboxEntry, `compute_digest` and
`chain_record`. All 23 canonical event categories are typed; the isolated mandatory-intent subset
covers the mutation path, and unresolved/unsupported categories fail closed where applicable.

## 8. Trusted fact and scope model

Actor/principal and scope originate from approved authoritative inputs (existing Identity/Governance
Scope and PrincipalReference values), never client assertions. Scope forms are explicit: platform
requires no tenant identifiers; workspace retains its owning organization; a foreign workspace
reference is rejected. An audit event describing an Allow grants nothing.

## 9. Sensitive-data protection

A closed typed metadata model (changed field names, attempt/destination identifiers) plus canonical
identifier grammar rejects secret shapes; a deterministic canary (`SENSITIVE_CANARY`) rejects
synthetic secret markers across free-text fields. No password/verifier/bearer/session-digest/raw
traceback/driver parameter enters an event. This is a structured allowlist plus canary, not
universal secret detection.

## 10. Transaction-aware audit ports

`eaag_application.audit.ports` defines `AuditReferences`, `AuditClock`, `AuditIntentWriter`,
`AuditPartitionReader`, `AuditOutboxStore`, `AuditTransport` and `AuditIntegrityVerifier`.
`AuditService.append_intent` validates, checks capacity, then appends via the writer. No ORM,
driver, broker or vendor type enters the ports.

## 11. Durable intent architecture

The candidate `PostgresAuditStore.append_intent_on` reads the partition's last sequence/digest,
computes the chained record and inserts via `audit.append_event` on the caller's open transaction,
so mutation and intent commit/rollback together (AUD-D02, ADR-060 participant model). Capacity is
checked first and fails closed (AUD-D08).

## 12. Candidate persistence and migration

`s06_001_audit.py`/`.sql` (down_revision s051_001) creates the `audit` schema, `audit.events` and
`audit.outbox` tables, a source-local sequence, and the append capability. It is a candidate
migration: authored, not applied. Prior migration files are unchanged; existing data is preserved
by an additive schema.

## 13. Database role and privilege model

NOLOGIN owner roles `eaag_s06_audit_writer/reader/delivery` plus an isolated runtime login
`eaag_s06_audit`. The append capability is a SECURITY DEFINER function owned by the writer role,
revoked from PUBLIC, granted EXECUTE to the runtime only, with tenant-scope binding and a deferred
platform guard. No runtime role owns audit tables, bypasses RLS, or holds UPDATE/DELETE on events.
See [privilege matrix](../slice-06-audit-guarantee-matrix.json).

## 14. Outbox semantics

`audit.outbox` holds mutable delivery state keyed by the immutable event id (FK ON DELETE RESTRICT).
`DeliveryWorker` recovers stale claims, verifies integrity, enforces the retry limit, claims (short
committed transaction), sends (outside any DB transaction) and acknowledges or leaves the claim to
expire. Claims use an injected clock; no long-lived DB transaction spans the transport call.

## 15. Delivery guarantees

Bounded at-least-once with stable identity and idempotent ingestion; no exactly-once, distributed
deduplication or durable destination proof. A transport acknowledgment is not destination durability.

## 16. Duplicate handling

Same event identity with identical content is idempotent; same identity with conflicting content
raises `InvariantViolation` (offline) / unique violation 23505 (candidate DB). Retry after a lost
acknowledgment redelivers the same stable event id.

## 17. Recovery behavior

`recover_stale` requeues expired claims; worker failure between claim/send/ack leaves a bounded
claim that expires and retries. A terminal retry-limit or integrity failure quarantines without
deleting the mandatory event. Simulated in-memory recovery is tested; real crash durability is
deferred.

## 18. Capacity and saturation

`require_capacity` fails closed when pending durable intent reaches MAX_PENDING (1024); a capacity
race cannot bypass the guarantee in the in-memory model (lock-guarded). Candidate production sizing
and SLOs are not claimed.

## 19. Integrity and tamper model

Plain SHA-256 digest plus source-local chain (candidate); `IntegrityVerifier` detects ordinary-runtime
content mutation. Append-only grants prevent ordinary UPDATE/DELETE. Not tamper-proof against a
privileged operator; cryptographic trust anchors/key custody remain deferred.

## 20. Existing security boundary preservation

No Governance authority, administrator continuity, identity disablement, policy evaluator, tenant
resolver, coordination transaction or synthetic evidence adapter was replaced. ADR-060 unchanged.
Production composition rejects non-test mode and non-synthetic transports.

## 21. Isolated composition

`eaag_control_plane.audit_test.compose_audit_test(mode="isolated-audit-test", ...)` requires an
explicit synthetic transport; production/implicit modes reject before activating components. No
worker thread, endpoint or service starts on import.

## 22. Offline validation

Fresh `docs/slice-06-*` reports: baseline383/383, full offline428/428, audit45/45, architecture40/40,
parity212/212. Final quality (Ruff check/format, Mypy116 source files, import boundaries86 modules/no
violations, pip check) all exit0 in `slice-06-final-quality-results.json`. Retained unsuccessful
attempts (audit-attempt01/02, offline-attempt01/02, architecture-attempt01) record their fixes.

## 23. Historical identifier parity

[Parity](../slice-06-identifier-parity.json): all509 published identifiers retained in568 discovered
(428 offline +140 PostgreSQL); 376 historical offline ⊂ 428, 133 historical PostgreSQL ⊂ 140.
7 authored audit PostgreSQL tests are discovered, not executed.

## 24. Authored versus executed database tests

`tests/integration/audit/test_audit_postgresql.py` authors seven tests (commit/read-back, rollback
atomicity, duplicate identity, cross-tenant scope, immutable-content denial, delivery transitions,
stale recovery) using the real disposable database. They are **authored/discovered, not executed**.
Offline in-memory tests are the executed evidence.

## 25. Foundation validation

Run with required JSON Schema/OpenAPI to a fresh `docs/slice-06-foundation-results.json`; its actual
counts/errors/warnings are authoritative. Structural validation is not audit correctness or
production evidence.

## 26. File integrity

A fresh pre-change comparable inventory is compared in `docs/slice-06-integrity.json`: intended
additions/edits, protected unchanged hashes, no staging. Historical reports/benchmarks/migrations/
locks/ADRs/resources and unrelated user work are preserved; private ignored configuration is excluded.

## 27. VAL-017 acceptance matrix

[Matrix](../slice-06-val017-matrix.json) records storage/transport/saturation/duplicate/tamper items
with implementation, threat model, required test and actual executed vs authored status. VAL-017
stays **Open**; offline/synthetic evidence does not close durable delivery, trust anchors, retention
or crash durability.

## 28. Remaining limitations and architecture decisions

No platform-scope audit, production ordering/total order, cryptographic trust anchors, retention/
legal-hold administration, external transport/SIEM, distributed delivery, production crash
durability or exactly-once. These require additional approval; the isolated subset fails closed and
remains production-disabled.

## 29. Backlog/readiness disposition

P1-011 **Partial**; P1-012 Not started; P1-009/010 and prerequisites Partial. VAL-001/002/006/013/
016/017 and all other issues Open; Gate A blocked for protected enablement; protected runtime disabled.

## 30. Exact next authorized action

Architecture owner reviews this report, design, matrices and diff. User provisions the audit roles,
applies s06_001, and runs the staged Preflight/Integration/Regression per the
[versioned handoff](slice-06-postgresql-handoff-v1.md). No migration, database, Docker or dependency
operation is performed here; Git publication remains the user's separate decision.
