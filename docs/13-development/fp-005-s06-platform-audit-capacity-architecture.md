# FP005-S06 platform Audit capacity architecture decision report

Status: **H04_SOURCE_IMPLEMENTED_PENDING_OWNER_VALIDATION** (S06-AD-057,
S06-AD-060..065). Option D (incremental forward-compatible evolution aligned to
Option B separation) is implemented in source/fp005_008; archival/retention
(S06-AD-063) remains deferred. `fp005_007` SQL/wrapper remain byte-for-byte
unchanged. No operational migration/test execution occurred in this source
package.

## H04 implementation summary (Option D)

- Removed the active platform 4096 lifetime count checks from
  `audit.fp004_append_identity` and `audit.fp005_append_management` in
  `fp005_008_platform_audit_capacity.sql`; all input validation, digest format,
  outbox creation, action allowlists, isolation checks, advisory lock and RLS
  principals are preserved.
- Added a one-row authoritative coordination state
  `audit.platform_chain_state` (RLS + FORCE RLS, writer-only helper access).
  The row is initialized from the existing canonical platform head and updated
  atomically in the same transaction as each event insert through
  `audit.fp005_platform_chain_advance`. `SELECT ... FOR UPDATE` in
  `audit.fp005_platform_chain_lock` supplies stale-snapshot failure under
  SERIALIZABLE and wait-then-current-head behavior under READ COMMITTED without
  trusting a caller digest or replacing canonical event storage.
- Added bounded keyset functions `audit.fp005_platform_history_bound()` and
  `audit.fp005_platform_history_page(p_after,p_limit,p_upper)` (maximum page 64,
  deterministic sequence ordering, stable upper boundary, invalid cursor/size
  rejection, per-page mandatory outbox integrity validation). The legacy
  unbounded `audit.fp004_platform_history()` is retired/fail-closed only on the
  evolved FP005 branch; the original FP004 schema retains historical behavior.
- Added `platform_history.py` with bounded-memory incremental full-chain
  verification from genesis to the SQL authoritative boundary, preserving
  record/serialization/digest/link checks and failing closed on truncation,
  reordering, tampering and page metadata inconsistency.
- Updated Identity runtime (`fp004_identity.py`, additive explicit
  `fp005-bounded` target contract and `fp005_identity.py`), Management Audit
  participant (`fp005_audit.py`), target verifier (`fp005_target.py` revision
  `fp005_008` and independent profile ports), readiness predicate and
  SECURITY DEFINER execution helper.
- Justified one partial index `audit_platform_sequence` on platform event
  sequence for bounded pagination and head lookup. No audit row/digest is
  rewritten; no deletion/truncation/archival is introduced.
- Platform outbox lifecycle remains a per-event mandatory pending obligation
  validated by the bounded page reader. No new platform claim/ack/quarantine/
  recovery lifecycle or privilege is introduced; organization 1024 undelivered
  backlog semantics remain separate and unchanged (maximum 1024 accepted,
  next append rejected `53000`; H03's 1023-boundary test expectation was a test
  off-by-one, corrected in H04 source tests).

## 1. Verified root cause

The current platform limit is a permanent logical lifetime event-count bound,
not a physical storage limit or transient delivery backlog bound.

Evidence from authoritative source:

- `infrastructure/database/migrations/versions/fp004_001_platform_identity_audit.sql`
  lines 37-38 and 108-109: platform history count `>4096` / `>=4096` raises
  `SQLSTATE 53000`; `audit.fp004_append_identity` checks before inserting a new
  immutable platform event; `audit.fp004_platform_history` checks the same count.
- `infrastructure/database/migrations/versions/fp004_002_platform_outbox_integrity.sql`
  lines 12-13 preserves the same `>4096` history bound alongside mandatory
  outbox integrity validation.
- `infrastructure/database/migrations/versions/fp005_005_management_audit.sql`
  lines 83-84, `fp005_006_management_capability.sql` lines 238-239 repeat the
  `>=4096` check in `audit.fp005_append_management`; `fp005_007` does not remove
  it.
- `packages/persistence/src/eaag_persistence/platform_audit.py` reconstructs and
  validates full platform history; `packages/persistence/src/eaag_persistence/fp004_identity.py`
  reads full platform history before every Identity append and validation;
  `packages/persistence/src/eaag_persistence/fp005_audit.py` reads full platform
  history for Management append.
- `packages/persistence/src/eaag_persistence/audit_history.py`
  (`HISTORY_LIMIT = 4096`), `audit_integrity.py`, `audit/ports.py`,
  `scoped_delivery.py`, `identity-adapters/controlled.py`, and runtime mappings
  use related bounded history/delivery assumptions; removing only the SQL
  literal would leave reader, reconstruction, response, and memory bounds
  inconsistent.
- `infrastructure/database/migrations/versions/s06_001_audit.sql` establishes a
  separate organization-scoped backlog bound of 1024 undelivered rows
  (`delivery_state<>'acked'`), with `audit.recover` restoring only expired claims
  to pending and `ack` releasing backlog capacity. Platform events are immutable
  and have no existing authorized capacity-release/archival path.
- Historical decisions and tests (`docs/13-development/open-issues-and-validation.md`,
  `fp005-s05-canonical-audit.md`, `fp005-acceptance-criteria.md` A38) record the
  4096 budget as a known controlled limitation; they do not establish it as a
  desirable final enterprise lifetime ceiling.

Classification: the 4096 constant combines (a) a temporary engineering/security
bound on full-partition scans and response size with (b) a hard product behavior
failure at a fixed lifetime event count. It is not a justified permanent
enterprise capacity architecture.

## 2. Enterprise target separation

The sustainable architecture must separate four concepts:

1. Canonical immutable history: durable append-only event storage with
   cryptographic chain continuity and transaction-local latest-event locking.
2. Operational delivery backlog: bounded per-scope undelivered outbox capacity
   with explicit pressure, acknowledgement, quarantine and recovery rules; this
   already exists for organization scope and must not be conflated with platform
   lifetime history.
3. History query/verification bounds: bounded pages, pagination cursors,
   incremental verification/checkpoints and maximum response/work memory, not a
   bound on total immutable history.
4. Storage/retention/operations: explicit capacity monitoring and separately
   governed archival/retention/restore policy; no unlimited physical storage
   claim and no implicit deletion of legal/Audit history.

Any trusted chain-head checkpoint introduced later must define its consistency,
concurrency, tamper model, recovery and verification semantics; it must not
replace canonical latest-event locking or hide missing terminal suffixes.

## 3. Options comparison

| Option | Summary | Integrity/security | Scalability/recovery | Migration/complexity | S06 impact |
|---|---|---|---|---|---|
| A - larger configured hard limit | Raise 4096 constant | Keeps fail-closed full-history checks | Still permanent lifetime failure; only delays exhaustion | Low but repeated migrations/approvals | Not acceptable final architecture |
| B - scalable canonical history + bounded delivery backlog | Remove lifetime event bound; page/bound readers/verification; separate operational backlog pressure | Preserves immutable chain and same-root append; requires paginated/incremental verification design | Sustainable growth; capacity becomes storage/operations concern | Medium-high: writers, readers, verifiers, SQL functions, adapters | Best long-term target but larger than minimal S06 closure |
| C - verifiable segmented history/archival | Partition/archive immutable segments with checkpoints and cross-segment chain verification | Strongest long-term retention/archival model; checkpoint/restore complexity and governance | Excellent scalability and retention; needs operational archival/restore tooling | High; new trusted metadata/checkpoint contracts and retention governance | Defer to separately governed work package |
| D - incremental evolution (recommended minimal safe S06) | Forward-compatible bounded reader/verification contract and forward migration design that removes lifetime *creation* failure while preserving bounded paging/incremental checks; keep operational backlog bounded; defer full archival/retention | Preserves chain/immutability/locking/RLS/atomicity; requires explicit incremental verification/head semantics and complete authoring review | Removes permanent logical ceiling for S06; storage and long-term retention remain monitored/operational | Moderate; one reviewed forward migration plus reader/verifier updates | Fits S06 closure if Owner approves exact design; archival deferred |

## 4. Recommended architecture and minimal S06 scope

Recommend **Option D as the minimal S06 decision path**, aligned to Option B's
target separation (and compatible with later Option C archival):

- Do not raise a magic lifetime constant as the final fix.
- Define bounded page/read contracts for platform history (`after_sequence`,
  bounded page size, explicit truncation/cursor indication) and incremental
  chain verification from an authoritative verified starting point; full-history
  reconstruction remains available for bounded test/small labs or is streamed in
  pages without unbounded memory.
- Keep canonical latest-event locking (`pg_advisory_xact_lock(310016)`), chain
  linkage, digest verification, immutable events, same-transaction outbox
  obligation and fail-closed stale-head behavior unchanged.
- Remove platform *lifetime event-count* capacity as a creation gate in the
  reviewed forward migration `fp005_008` (implemented in source under H04),
  while retaining bounded operational backlog pressure and explicit monitoring.
- Keep organization 1024 undelivered backlog semantics and `ack`/`quarantine`/
  expired-claim recovery unchanged unless a separate decision changes it.
- Preserve existing Identity READ COMMITTED, Management SERIALIZABLE,
  least-privilege grants, coordinated writer guard and RLS.
- Explicitly preserve historical verification; no deletion, truncation, retention
  shortening or silent rehash.

### Implemented design inventory

Affected objects/types implemented by H04:
`audit.fp004_platform_history` (retired/fail-closed on evolved FP005),
`audit.fp004_append_identity`, `audit.fp005_append_management`,
`governance.fp005_append_execution_audit`, platform history count checks at
legacy lines above, Management/Identity append read-before-write paths,
`platform_audit.py`/new `platform_history.py` incremental pagination,
`fp004_identity.py`/`fp005_audit.py`/`fp005_identity.py`, runtime error mapping,
`fp005_target.py` readiness/verifier checks, and updated tests. The migration is
forward-only with exact predecessor, preserved historical SQL/wrappers, and
explicit forward-recovery/no-destroy strategy. `audit_history.py` organization
delivery verification bound remains separate and unchanged.

### Prepared acceptance criteria/test matrix (source authored, Owner execution pending)

- Below/at/above former boundary creation continues without lifetime failure;
  append chain/digest/locking/outbox atomicity unchanged.
- Bounded reader returns exact ordered pages/cursors; incremental verification
  detects tampering/link breaks/missing rows; full reconstruction remains exact
  in bounded pages without unbounded API.
- Concurrent Identity/Management writers preserve lock/head semantics, stale
  head rejection and serialization behavior.
- Organization backlog limit/ack/quarantine/recovery unchanged.
- RLS/grants/owners/readiness verifier and ARCHITECTURE boundaries unchanged.
- Clean install through `fp005_008` plus retained-lab upgrade path and
  historical data compatibility tests.
- Capacity monitoring/operational failure behavior documented; no unlimited
  storage claim and no audit deletion.

## 5. H04 implementation objects and affected contract inventory

Authoritative inventory under S06-AD-060..065:

- Migration objects in `fp005_008_platform_audit_capacity.sql`: partial index
  `audit.audit_platform_sequence`; table `audit.platform_chain_state` (owner
  `eaag_s02_owner`, RLS + FORCE RLS, writer policy); SECURITY DEFINER helpers
  `audit.fp005_platform_chain_lock`, `audit.fp005_platform_chain_advance`,
  `audit.fp005_platform_history_bound`,
  `audit.fp005_platform_history_page` (owner `eaag_s06_audit_writer`, safe
  `search_path=pg_catalog`, no PUBLIC, least-privilege grants); replaced
  `audit.fp004_append_identity`, `audit.fp005_append_management`,
  `governance.fp005_append_execution_audit`,
  `organization.fp005_management_allowed`; retired
  `audit.fp004_platform_history` on evolved FP005 only.
- Preserved semantic constants/limits: MAX page 64 (processing bound, not
  lifetime), organization backlog 1024 undelivered (authoritative SQL rejects
  when existing count >=1024), existing digest byte format and canonical action
  allowlists. `audit_history.py` organization integrity bound remains a
  separate organization delivery verification contract; it is not the platform
  writer lifetime ceiling and was not altered without a separate Owner decision.
- Writers/readers updated: `packages/persistence/src/eaag_persistence/platform_audit.py`,
  `platform_history.py`, `fp004_identity.py`, `fp005_audit.py`,
  `fp005_target.py`, `fp005_identity.py`, `fp004_final_target.py`,
  `fp004_final_configuration.py`, and final/capacity target harnesses.
- Error mapping: bounded failures surface as `DependencyUnavailable` /
  `PlatformHistoryError` (fail-closed); existing SQLSTATE 40001/23514/42501/53000
  mappings for invalid/stale/denied/organization-capacity paths remain.
- Physical storage exhaustion remains fail-closed (database/resource errors
  roll back the transaction); no unlimited storage claim is made.

## 6. Remaining Owner decisions and deferred scope

1. Option D/B direction is accepted for H04 source implementation; any future
   writer/reader semantic change still requires explicit Owner approval.
2. Advanced archival, retention, segmented history, external immutable archives,
   archive checkpoints and restoration are deferred (S06-AD-063).
3. Isolated destructive capacity characterization is prepared only on
   independent capacity/final targets and requires exact Owner tokens; retained
   lab is never used.
4. Operational validation evidence (retained migration, final clean install,
   FP004 19 tests, capacity phases, quality gates) remains pending Owner
   execution and formal S06 acceptance/Go-A decision. Gate A BLOCKED, Production
   DISABLED, S07/S08/FP006 NOT_STARTED.
