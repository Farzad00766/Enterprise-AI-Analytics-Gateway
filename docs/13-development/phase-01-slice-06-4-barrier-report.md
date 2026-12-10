# Slice 06.4 — Organization-scoped integrity barrier candidate

**Source candidate; offline Windows and live PostgreSQL validation remain required.**
The architecture owner approved INT-D11 through INT-D16 after Patch 1. This supersedes
only the unresolved continuation decision in the [Patch 1 report](phase-01-slice-06-4-report.md).
The user reported 535/535 offline passes, 721 unique discovered identifiers (186 PostgreSQL,
not executed), all 690 historical IDs retained and mandatory Foundation success (1,913 JSON
files, no errors/warnings). These are user-reported Patch 1 results, not a Patch 2 execution.
The installer and offline runner require the corresponding original local evidence with the
exact Patch 1 source map. The original source archive plus applied Patch 1 overlay provided
1,233 baseline files. All 190 historical evidence artifacts and 19 prior migration artifacts
matched their closeout SHA-256 values before Patch 2 packaging.

## Ownership and decisions

Audit Management owns FR-AUDITINTENT-001 and AC-AUDITINTENT-001. See the
[audit contract](../06-contracts/audit-event.md), [audit security](../08-security/audit-security.md),
[ADR-020](../adr/ADR-020-central-policy-engine.md),
[ADR-060](../adr/ADR-060-local-security-transaction-participants.md) and
[Slice 06.3 closeout](phase-01-slice-06-3-closeout-report.md). No public schema or dependency changes.
The approved policy is organization-local (D11), durable (D12), not cleared by quarantine (D13),
independent across organizations (D14), without automatic repair/unblock (D15), and checked
against current claim state (D16). The precise local mechanics below are candidate engineering
choices, not production approval.

## Candidate implementation

- [History assessment](../../packages/persistence/src/eaag_persistence/audit_history.py) scans
  every persisted state in the selected organization's history, starting at its null predecessor.
  It validates the exact stored projection, canonical event digest, ordered unique identities,
  predecessor links, and delivery-state metadata. Global sequence gaps are legitimate. Missing
  outbox rows and historical integrity quarantines are not silently filtered. A malformed or
  foreign identity that cannot safely be scoped is denied without fabricating a latch identity.
- The bounded assessment uses pages of up to 64 rows, at most 4,096 history records plus one
  sentinel, a 10-second cooperative scan budget and existing SQL timeout/lock limits. A limit
  denial is not classified as corruption. No checkpoint, cached trust assertion or partial-prefix
  delivery is authorized. The cooperative time budget is not a hard wall-clock deadline for SQL.
- [Adapter](../../packages/persistence/src/eaag_persistence/audit_integrity.py) holds the same
  organization advisory transaction lock used by appends while assessing history and claiming.
  It commits a detected integrity latch before attempting separate conditional pending quarantine.
  Failure to quarantine cannot undo the committed latch; false is not reported as isolation
  success. Claimed and ACKed records are not rewritten or assigned fabricated claim credentials.
  A crash between latch and quarantine may leave the record pending; explicit triage can still
  isolate it without clearing the latch. A terminal integrity quarantine never authorizes delivery.
- [Worker](../../packages/application/src/eaag_application/audit/scoped_delivery.py) uses a new
  explicit trusted port. The earliest non-ACKed obligation must be pending and eligible; any
  earlier claimed or non-integrity quarantined obligation prevents skipping. A second transaction
  verifies history again, then checks the exact current nonce and post-row-lock database time
  immediately before synthetic transport. A failed send or unconfirmed ACK stops the run. The
  older persisted DeliveryWorker composition remains blocked. No production worker is composed.
- No transaction is held across transport. A barrier committed after the final local authorization
  cannot recall an already-authorized in-flight effect. This candidate does not provide external
  fencing, transactional network delivery or exactly-once behavior. D16 is limited to the local
  decision boundary; external effect coordination is an unresolved production concern.

## Incremental database candidate

[s064_001 Python](../../infrastructure/database/migrations/versions/s064_001_audit_integrity.py) and
[SQL](../../infrastructure/database/migrations/versions/s064_001_audit_integrity.sql) follow
`s063_001`. The guard requires the exact reviewed isolated profile and predecessor; downgrade is
prohibited. Do not apply now. The existing user-operated migration orchestration must be extended
and independently reviewed before authorizing any live command.

Expected changes: one new table `audit.integrity_blocks` (27 captured tables total); one new PK
index; three new RLS policies including an offline migrator read-only policy under FORCE RLS;
four new static capabilities (38 function definitions total); changes to the existing `transition`
and `recover` bodies only, with their signatures, owners and ACLs preserved. The latch stores only
scoped event identity, sequence, bounded reason and observation time. First detection is sticky;
no ordinary update/delete or unblock. Seed one earliest existing integrity-quarantined event per
organization before enabling FORCE RLS; the seed timestamp is observation time, not historical
failure time. Old event, outbox, claim history and sequence data are not rewritten by the migration.
The shared lock serializes ordinary append, transition, recovery and gate operations. Claim and ACK
are denied for a blocked organization. Retry/recovery and conditional quarantine may retain or
change delivery state within existing fencing constraints without releasing blocked obligations.
All integrity-quarantine attempts on an existing scoped row latch the known failure even if the
conditional quarantine itself loses a race. Post-lock lease timestamp and nonce history remain.

The delivery capability owner is the existing NOLOGIN owner. New table access is restricted to
SELECT/INSERT for that owner; runtime logins receive only the four static functions for dispatch,
not table/column grants. Existing role membership, PUBLIC, RLS and search-path checks remain.
New history reads are bounded and organization-scoped but include terminal content: this is a
necessary additional trusted dispatch capability. The GUC is not a complete authorization
boundary against arbitrary SQL execution by a compromised runtime. The offline migrator remains
privileged. The migration requires temporary membership of the existing capability owner under
reviewed user orchestration; this must be revoked and verified afterward. No broad runtime grant.
[Candidate inspector](../../scripts/audit_integrity_inspection.py) checks historical security
projection, exact function bodies, new inventory and privileges. It has not been exercised on PG.

## Validation and limitations

[Local evidence](../slice-06-4-barrier-local-evidence.json) records focused actual offline tests
and protected artifact verification. Full Windows regression, discovery and Foundation must run
on the new source; the reported Patch 1 results are not reused as new execution. Six new adapter
mock tests require the local driver environment. Ten new PostgreSQL scenarios are authored, not
executed, in addition to the prior 186. Existing exact-revision fixture checks use an explicit
new candidate profile; the historical 06.3 evidence harness remains unchanged. The migration
head test now checks the new head and both predecessor edges rather than deleting the old assertion.
Fault injection uses fresh unique fixtures and explicit authorization; selected tests use the
existing offline migrator for exact predecessor/lease modifications. No live execution is authorized.
The unkeyed digest and stored links do not prove authenticity, absence of privileged deletion or
coordinated rewrite, or completeness relative to an external trusted anchor. No automatic repair,
retention, external transport, production performance or SLO guarantee. History above the guardrail
is intentionally withheld pending an approved checkpoint/retention design.

AUD-INTEGRITY-002 remains Open. P1-011 Partial, VAL-017 Open, Gate A Blocked, Production Runtime
Disabled and P1-012 Not started. See the [offline-only handoff](slice-06-4-barrier-handoff-v2.md).
