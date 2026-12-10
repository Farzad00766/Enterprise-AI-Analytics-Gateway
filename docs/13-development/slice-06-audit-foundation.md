# Slice06 isolated Audit Management foundation

Status: implemented isolated subset; P1-011 Partial; protected runtime disabled. Owner: Audit
Management. Normative direction: [audit contract](../06-contracts/audit-event.md),
[platform foundation](../06-contracts/platform-foundation.md), FR-AUDITINTENT-001, ADR-020/048/060.
See the [report](phase-01-slice-06-report.md) and the [VAL-017 matrix](../slice-06-val017-matrix.json).

## Ownership and bounded-context boundary

Audit Management owns audit-domain value objects, intent semantics, persistence interfaces,
outbox delivery state, delivery coordination, and integrity/recovery interfaces. Identity,
Organization, Governance and Policy remain owners of their business aggregates and supply
validated audit data only through the product-owned `eaag_application.audit.ports`. No other
context reads audit tables directly; no network service is introduced.

## Event versus intent versus delivery

- An intended audit event is an immutable, bounded, canonical `AuditEvent`.
- Durable intent is an accepted `AuditRecord` (sequence, previous digest, integrity digest)
  appended within the business mutation's local transaction.
- Delivered events and delivery metadata (`AuditOutboxEntry`: pending/claimed/acked/quarantined,
  attempts, claim timestamps, error reason) are mutable state kept separate from immutable content.
- Operational logs are not durable audit intent; a transport acknowledgment is not a business commit.

## Typed domain and canonical mapping

`eaag_domain.audit` defines `EventType` (all 23 canonical categories), `Outcome`,
`ActorResolution`, `AuditResource`, `RedactedMetadata`, `AuditEvent`, `AuditRecord`,
`DeliveryState` and `AuditOutboxEntry`. `eaag_application.audit.mapping.audit_event_contract`
maps the immutable event to the canonical `AuditEvent` wire schema; delivery metadata never
enters the payload. Required identifiers, UTC timestamps, scope forms (workspace keeps its owning
organization), actor-resolution consistency and sensitive-material exclusion are validated at
construction. Integrity uses a standard-library SHA-256 digest and source-local chaining.

## Transaction-aware intent (AUD-D02, AUD-D08)

`AuditService.append_intent` validates the event, checks bounded capacity, then delegates to the
writer. The candidate `PostgresAuditStore.append_intent_on` is a transaction participant on the
caller's open connection: it reads the partition's last sequence/digest, computes the chained
record and inserts via the narrow `audit.append_event` SECURITY DEFINER capability. Mutation and
intent share one commit/rollback boundary. `require_capacity` fails closed (DependencyUnavailable)
before the write; there is no silent drop and no independent audit-then-business commit.

## Candidate persistence and roles

`s06_001_audit.sql` (candidate, not applied) creates an `audit` schema with `audit.events`
(immutable content, unique `audit_event_id`, source-local sequence, `previous_digest`,
`integrity_digest`) and `audit.outbox` (delivery state, FK to events ON DELETE RESTRICT). Roles:
`eaag_s06_audit_writer`/`_reader`/`_delivery` (NOLOGIN) and `eaag_s06_audit` (isolated runtime
login). `audit.append_event` is owned by the writer role, revoked from PUBLIC, granted EXECUTE to
the runtime only; it binds tenant scope to `eaag.organization_id` and defers platform writes
(ERRCODE 42501). Runtime roles get no direct UPDATE/DELETE on events. Scoped reads use RLS.

## Outbox delivery and recovery

`DeliveryWorker` is explicitly invoked, never an auto-started process. It recovers stale claims,
then per pending entry verifies integrity, enforces the retry limit, claims (a short committed
transaction), sends through the synthetic transport (outside any DB transaction), and either
acknowledges or leaves the claim to expire. At-least-once delivery with stable event identity and
idempotent ingestion is the bounded model; exactly-once and distributed deduplication are not
claimed. Bounds: MAX_PENDING 1024, MAX_RETRY_ATTEMPTS 5, claim TTL 30s, batch 32 — candidate
guardrails, not production sizing.

## Integrity and tamper model

`AuditRecord` is immutable and rejects digest mismatch at construction. `IntegrityVerifier.verify`
detects ordinary-runtime content mutation where the digest was not recomputed. Database append-only
grants prevent ordinary UPDATE/DELETE. A plain hash stored beside mutable content is not
tamper-proof against a privileged operator who can rewrite both; cryptographic trust anchors, key
custody and external anchoring remain deferred (VAL-017).

## Threat model and limits

The bounded threat model covers omission, untrusted actor/scope, sensitive-data leakage, event
substitution/mutation, duplicate identity/delivery, storage/transport failure, capacity exhaustion,
unauthorized read/delete, worker concurrency and crash recovery — each with prevention, detection
and tested evidence in [security acceptance](../slice-06-security-acceptance.json). Production
event ordering, retention administration, platform-scope audit, external transport, crash
durability and distributed delivery remain deferred; protected runtime and all VAL gates stay
disabled/Open.
