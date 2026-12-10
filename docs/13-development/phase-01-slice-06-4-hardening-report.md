# Slice 06.4 — Migration security hardening and read-only preflight

Disposition: **Partially remediated — offline Windows validation and read-only preflight
candidate; migration authorization and live regression workflow remain pending.**

## Evidence and scope

The architecture owner approved INT-D01–INT-D16. This follows the installed [barrier
candidate](phase-01-slice-06-4-barrier-report.md). The four original Patch 2 user artifacts
from the supplied evidence archive were read directly, and all 207 execution source
fingerprints in the three stage reports matched the exact Patch 2 source. The offline
password benchmark digest matched. Actual Patch 2 results: 580/580 offline, 776 unique IDs,
196 PostgreSQL IDs discovered only, Foundation exit 0 with 1,918 JSON files and no errors or
warnings. Their bytes and original source maps remain unchanged. The four Patch 1 hashes
are taken from the bound original Patch 2 records; original Patch 1 bytes are not present in
the newly supplied archive and must be checked on the user's actual checkout by the installer.
The [source and ID bindings](../slice-06-4-hardening-source-bindings.json) pin the new source
and the new exact discovery populations. All 190 earlier evidence hashes and 19 applied
migration hashes were rechecked locally, with no mismatch.

## INT-R01 — rejected quarantine must not latch

The unapplied [candidate SQL](../../infrastructure/database/migrations/versions/s064_001_audit_integrity.sql)
previously inserted a durable organization block before checking the locked delivery row's
current state, nonce and expiration. A false quarantine result could therefore commit a block.
The insertion now occurs only after the conditional pending/claimed quarantine guard succeeds
and before its outbox update, in the same transaction. The post-row-lock clock and existing
lease fence remain in place. A failed operation does not create a new block. A separately
established history fault still invokes the trusted `integrity_block` capability and commits
its latch before attempting independent quarantine. That deliberate two-transaction behavior
remains unchanged. The original immutable event, claim history and undelivered capacity are
preserved. Three new PostgreSQL scenarios test wrong pending nonce, wrong/expired current
claim, and terminal ACK rejection. These are authored, discovered, not executed. The existing
adapter mock test verifies persistence of a separately committed latch when quarantine loses.

## INT-R02 — exact RLS predicate review

[Catalog inspector](../../scripts/audit_integrity_inspection.py) now compares the complete
three expected policy expressions, roles, operation and permissiveness, not merely the names
and operation. Read requires the scoped organization setting. INSERT requires that setting
and the matching authoritative event ID, organization and sequence. The migrator has the
explicit SELECT-only inspection policy. The expected PostgreSQL 17 deparse strings are
candidate representations derived from the recorded existing catalog format, not a result of
executing the new migration. Only whitespace is normalized. Any mismatch fails closed and
must be investigated rather than bypassed. Tests reject weakened true predicates, wrong scope,
changed relationship or sequence, extra/missing policy and unexpected role. Exact expression
and privilege checks after application and restricted-role behavioral tests remain mandatory.
No runtime grant, new role or previously applied migration is changed by this patch.

## INT-R03 — local trusted adapter boundary

The trusted [adapter](../../packages/persistence/src/eaag_persistence/audit_integrity.py) holds
the organization transaction lock while assessing the complete bounded history and claiming.
It reassesses immediately before local authorization. The [worker](../../packages/application/src/eaag_application/audit/scoped_delivery.py)
requires that result before invoking synthetic transport. Existing legacy persisted worker
composition is denied. Repository source inspection found new worker and store composition
only in tests, not in application hosts. The raw dispatch role retains the historical low-level
transition interface for isolated state-machine tests, and `dispatch_ready` verifies latch,
ordering, current state, nonce and lease, not the digest of every record. An arbitrary SQL
caller using that trusted dispatch credential could bypass application history assessment or
report an unjustified latch. Neither GUC scope nor the SQL function alone establishes full
chain eligibility or proves the asserted corruption. This is an explicit isolated trust-boundary
limitation, not a new untrusted caller interface. INT-R03 remains open for review and runtime
validation. No production composition, transport, external fencing or compromised-role
protection is claimed. No new architecture decision to broaden trust is made by this patch.

## INT-R04 — evidence-bound read-only preflight

The [new preflight entry point](../../scripts/run_slice064_preflight.py) accepts only a read-only
stage. It requires actual fresh successful offline, discovery and Foundation artifacts with exact
current source fingerprints, exact expected test ID sets, historical Patch 1/2 digests, and the
fresh benchmark digest. It rejects the historical tags as new validation. It verifies the loopback
disposable database identity, marker, migrator and port 55432 before taking two independent
read-only repeatable-read snapshots. The full state must equal historical `ver03` (26 tables,
34 functions, sequence, security projection and privileges), since no further database work
was authorized. It also calculates the expected historical-quarantine seed count and digest,
without exporting event contents. An unexplained difference stops the stage. Source and
evidence checks repeat after the reads. Evidence reservation and complete JSON publication reuse
the accepted Slice 06.3 utility; no migration/fixture/Git operation is available in this entry
point. No private connection configuration is copied or changed. The actual live preflight has
not been executed. A separately reviewed exact-target migration, cleanup, post-migration
preservation and regression orchestration still needs to be completed. Do not manually set
the migration guard, apply DDL, or run PostgreSQL regression with this patch.

## Local verification and limitations

[Local evidence](../slice-06-4-hardening-local-evidence.json) records an independent full offline
execution on Python 3.13.5 Linux: 593/593 passes, zero failures/errors/skips; discovery 792
unique IDs, 199 PostgreSQL IDs discovered only; all 776 Patch 2 IDs retained. This is not a
staged user Windows run: actual historical Patch 1 companion bytes are checked on the user's
machine. The first local test run had an import-boundary failure because the isolated interpreter
path referenced the previous checkout; an independent local interpreter path correction fixed
it, without changing historical assertions. Architecture import graph: 91 modules, zero
violations. No dependencies installed. Local [Foundation evidence](../slice-06-4-hardening-local-foundation-results.json) returned exit 1,
with the sole error `Missing required artifact: .env.example`, zero warnings, and both Schema
and OpenAPI validation performed. The file was excluded from the supplied source archive;
the user's prior clean results do not prove validation of the new source. RLS deparse expectations and SQL behavior are not
PostgreSQL-executed evidence. The [handoff](slice-06-4-hardening-handoff-v3.md) specifies the
next user-controlled steps. AUD-INTEGRITY-002 and VAL-017 remain Open, P1-011 Partial,
Gate A Blocked, Production Runtime Disabled, P1-012 not started.
