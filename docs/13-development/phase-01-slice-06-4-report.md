# Slice 06.4 — Partial Audit integrity isolation implementation

**B. PARTIALLY IMPLEMENTED — ARCHITECTURE DECISION REQUIRED.** This is an isolated source
candidate, not acceptance of AUD-INTEGRITY-002. The architecture owner approved D01 (isolated
Slice 06.3 acceptance) and D02 (INT-D01 through INT-D10, subject to chain-policy review).
The input is the source archive of the user's post-closeout working tree, whose historical
191-source, 19-migration and 190-evidence inventories were checked before implementation.
The last observed live revision is `s063_001`; no database was accessed in this assignment.

## Ownership and scope

Audit Management owns this internal interface under FR-AUDITINTENT-001 and AC-AUDITINTENT-001.
See [audit contract](../06-contracts/audit-event.md), [audit security](../08-security/audit-security.md),
[Audit subsystem](../05-subsystems/audit-and-observability.md),
[ADR-020](../adr/ADR-020-central-policy-engine.md),
[ADR-060](../adr/ADR-060-local-security-transaction-participants.md) and
[prior isolated acceptance evidence](phase-01-slice-06-3-closeout-report.md).
No public schema, dependency, production composition, applied migration, permission or RLS
change is included. P1-011 remains Partial; VAL-017 Open; Gate A Blocked; P1-012 Not started.

## Root cause and reproduction

The original adapter reads the scoped batch from `audit.pending_events` and eagerly constructs
an `AuditOutboxEntry` for each row. Construction of `AuditRecord` recomputes the event digest
and raises `InvalidValue("audit-integrity-mismatch")` when it does not match. The legacy
worker iterates only after `pending()` returns. Thus one bad persisted record interrupts the
whole batch and neither record-local quarantine nor transport is reached. The historical strict
read remains available unchanged in meaning, and a focused pure test exercises the same
reconstruction failure. The earlier worker diagnostic test is retained. The new offline adapter
wiring tests require the user's driver environment; the prepared PostgreSQL test reproduces
strict batch failure and tests the new isolation behavior on a fresh retained fixture.
[Reconstruction](../../packages/persistence/src/eaag_persistence/audit_reconstruction.py) ·
[Adapter](../../packages/persistence/src/eaag_persistence/audit.py) ·
[Worker](../../packages/application/src/eaag_application/audit/service.py)

## Chain and ordering decision gate: Case C

The contract requires source-sequence recovery and integrity verification, and denies protected
effects when required integrity/ordering guarantees fail. It does not specify whether a
quarantined predecessor authorizes subsequent delivery, a trusted chain restart boundary, or
a degraded-chain delivery protocol. SQL serializes appends per organization and checks the
previous stored digest against the organization head. `sequence` is a global sequence, so gaps
within an organization are legitimate; an organization-local chain is not a global total order.
`pending_events` selects only pending rows in sequence order. It excludes claimed, ACKed and
quarantined entries; sorting this subset does not establish full chain integrity or ACK order.
`compute_digest` covers canonical event content but not sequence or predecessor digest; link
shape and a matching event digest do not establish history or authenticity. An unkeyed digest
cannot prove origin against privileged changes to content and digest together.

The continuation policy is therefore unresolved. The new service exposes no transport, claims,
recovery or ACK authority. It withholds all individually valid candidates, including a healthy
prefix, rather than inventing eligibility. The legacy synthetic DeliveryWorker rejects the
concrete persisted isolation interface before recovery, acquisition or send. Its original
synthetic-only behavior and historical strict readback remain available for regression. This
is a composition guard, not a sandbox against arbitrary trusted-code or SQL misuse.

Recommendation for separate architecture approval: fail closed for the affected organization
when an integrity failure is detected; retain quarantine, do not release capacity, and do not
resume that organization's delivery merely because subsequent records reconstruct. Allow
independent organizations only when their own integrity and ordering gates are established.
A durable barrier across runs/restarts and a race-safe eligibility/claim/dispatch boundary must
be designed before enabling delivery. Existing pending-only reads cannot prove absence of
historical corruption. Whether a new scoped capability or incremental migration is needed for
that later boundary is undecided. Alternative degraded-chain continuation would require an
explicit contract and disclosure/ordering semantics; it is not approved by D02 alone.

## Approved principles and implementation disposition

| Decision | Implemented candidate or remaining work |
|---|---|
| INT-D01 | Typed independent reconstruction with minimal scoped relational identity. |
| INT-D02 | New triage has no transport; legacy persisted delivery composition is blocked. |
| INT-D03 | Conditional pending quarantine calls the existing capability; database proof pending. |
| INT-D04 | No event/digest/predecessor/claim-history write by the new application path. |
| INT-D05 | Blocked: healthy records are individually reconstructed but withheld. |
| INT-D06 | Existing SQL retains quarantined obligations; actual readback tests prepared. |
| INT-D07 | Scope/identity checked; existing row-locked transition; actual races unexecuted. |
| INT-D08 | Closed typed classification; persisted reason is the existing integrity-verification-failed code. |
| INT-D09 | Unknown representation, invalid envelope or failed quarantine stops without reporting success. |
| INT-D10 | Focused pure tests executed; driver-based offline and PostgreSQL tests prepared, not accepted. |

## Reconstruction and quarantine boundary

The [owned ports](../../packages/application/src/eaag_application/audit/ports.py) distinguish a
validated record, a bounded invalid candidate and its relational identity. The decoder uses the
existing organization-bound static `pending_events` projection, validates its shape and scope,
checks flattened field types before canonical reconstruction, and recognizes known domain
validation errors and digest mismatch independently. It preserves canonical digest checking;
no defaults repair malformed fields. Unknown schema versions are compatibility failures for
triage, not automatically quarantined. Unexpected projections, foreign/missing identity,
invalid outbox envelope, ordering/duplicate violations and unexpected infrastructure/programming
errors stop the scope rather than becoming record corruption. The bound is 1–256 rows. A
bounded pending prefix is not a full integrity scan: corruption beyond the selected prefix,
already ACKed, quarantined or claimed may not be detected by this path.

[IntegrityIsolationService](../../packages/application/src/eaag_application/audit/isolation.py)
prevalidates the bounded identities before mutation, then conditionally quarantines known invalid
pending candidates. No transport interface is supplied. Every True result comes from the existing
adapter's committed transaction. False is unresolved (not presumed success or a particular race),
and raises a sanitized dependency failure. Earlier successfully committed quarantines remain
if a later candidate fails; the service does not claim atomic batch success. Unknown future
schema blocks the batch without mutations. No state recovery, claimed quarantine, or terminal
reactivation is introduced here. State races are fenced by the applied `s063_001` row-lock and
post-lock decision time. Pending quarantine carries no fabricated nonce; claimed quarantine
continues to require the existing valid claim. Scope uses the relational event/FK relationship
under the trusted acquisition and capability role, not a client-provided event assertion.
The caller-controlled GUC remains only a binding within the existing trusted adapter boundary.

## Migration and security disposition

**No migration is needed for this partial pending-only isolation path.** The current static
`audit.transition` already supports `integrity-verification-failed` for a currently pending row
with no claim; it preserves event rows, prior nonce history and the undelivered obligation.
No database capability, grants, direct table access, ownership, schema or RLS changes are
introduced. The existing immutable history and lease behavior are not redefined. A future
chain barrier may require additional review; do not infer that existing SQL provides it.
[Applied transition](../../infrastructure/database/migrations/versions/s063_001_audit_lease.sql) ·
[Original audit capabilities](../../infrastructure/database/migrations/versions/s06_001_audit.sql)

## Test and evidence disposition

The new pure decoder/isolation test module has 19 tests. Five additional mocked-adapter tests
and six user-only PostgreSQL tests are authored. A historical Recovery test fixture is pinned
to the previously reviewed Slice 06.3 source map, preserving its original assertions/IDs;
one additional test verifies the actual advanced source map is rejected by the old Recovery
gate. This is necessary because the positive historical recovery fixture previously used the
current checkout's source map. The actual historical recovery implementation and all historical
raw evidence are unchanged. Expected discovery is 535 offline + 186 PostgreSQL = 721 IDs if
all new tests import and the existing population is preserved; these are source inventory
expectations, not measured complete discovery. The 690 historical IDs are present in the pinned
closeout inventory. No claim is made that the full suite passed on the new source.

The Linux container has Python 3.13.5, not the project's Windows Python 3.12.10 validation
environment. Pure targeted tests including existing Audit behavior and architecture tests passed
71/71 (19 new pure tests and 52 existing). Import-boundary inspection passed 88 modules.
The exact local outcomes, file preservation and test IDs are recorded in the
[partial evidence inventory](../slice-06-4-partial-offline-evidence.json). Psycopg, Ruff, Mypy and
OpenAPI validator are absent; the provided archive excludes `.env.example` due to the export
filter. Strict Foundation cannot pass in this snapshot; do not weaken the validator or recreate
that file from guesses. The user must run complete offline/discovery/Foundation checks in the
existing Windows checkout. No dependencies were installed. No PostgreSQL test was executed.

The prepared PostgreSQL corruption fixture deliberately supplies a wrong but shape-valid digest
to the existing restricted append capability in a fresh `af64-` synthetic partition, because
SQL does not recompute the Python canonical digest. It does not mutate prior events or require
administrative writes, new privileges or temporary DDL. It retains all synthetic events and
claims. Separate user authorization and a source-bound live handoff are still required.
[Prepared fixture tests](../../tests/integration/audit/test_audit_integrity_postgresql.py)

## Remaining work and next step

Apply the source overlay only after hash checks, run the new offline-only validation workflow,
review the results, and resolve the chain/ordering decision before authorizing a live handoff.
The old Slice 06.3 live/recovery stages deliberately reject changed source maps and must not be
reused. Full PostgreSQL/Audit regression, actual fault readback, healthy eligible delivery,
durable chain barrier and live preservation evidence remain unexecuted/unaccepted.
[Current offline handoff](slice-06-4-postgresql-handoff-v1.md)

No Docker, PostgreSQL, migration, fixture creation/cleanup, dependency installation, Git
staging, commit, push, fetch or pull was performed. No production readiness, complete chain
verification, external authenticity, exactly-once delivery, transport reliability, power-loss
durability, full-cluster security or SLO guarantee is claimed.
