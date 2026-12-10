# Slice 06.4 — Evidence-bound migration and PostgreSQL validation harness

Status: isolated tooling candidate; no migration or live tests executed by the author.
P1-011 Partial, AUD-INTEGRITY-002 and VAL-017 Open, Gate A Blocked, Production Runtime Disabled.

## Reviewed actual evidence

The five user-supplied Patch 3 files were decoded and hashed. The three stage records and
preflight contain identical 210-entry source maps; every entry matches the installed Patch 3
source copy. The actual off03 result is 593/593, disc03 lists 792 unique IDs, and found03 is clean
with mandatory JSON Schema/OpenAPI. The benchmark digest matches. The actual pre01 report
SHA-256 is `ab398c67686487bc44eab60d638eba6f2809d730d76d91a20ecf3e9f5420154c`.
It records read-only verification of the full historical 26-table, 34-function state at `s063_001`,
sequence `[6359, true]`, and security boundary digest
`369e82f485ce4382675b8e183572fc8d475922162c0ad90abd6ffffa9eb86b21`.
Expected seed count is zero; the SHA-256 of the empty projection is
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945`.

The [new binding](../slice-06-4-live-source-bindings.json) records the current 212-entry
source map and all 13 historical evidence hashes (12 recorded preflight dependencies plus
pre01 itself). The original Patch 1 byte-level files are not all available in this local
review checkout. Their actual hashes are pinned from the uploaded preflight and must match
on the user's system; they are not manufactured or replaced. Patch 2 and Patch 3 files
available locally were checked. The current review must run again on the user's actual
checkout. The old hardening source map and report are preserved and are not rewritten.

## Changes and execution boundary

The [staged harness](../../scripts/run_slice064_migration.py) implements a new review stage
followed by exact-target migrate, independent verify, ledger no-op repeat, independent verify,
focused Integrity, full Audit, full PostgreSQL, Combined plus Foundation, Capture-After,
final ledger no-op repeat and Verify. Every stage uses a fresh exclusive evidence tag;
subsequent stages recompute source/evidence eligibility and the complete reviewed predecessor
chain. The review stage executes fresh offline/discovery/Foundation checks with complete JSON
publication and reads no private database configuration. Its snapshots are reused from the
actual preflight, not newly captured. Before any authorized migration, the live read-only
state must match that exact snapshot. Ordinary product source, database SQL, migration Python
and PostgreSQL regression source have not changed. The new inspector and runner do not activate
production runtime or grant new product capability access.

The [catalog inspector](../../scripts/audit_integrity_inspection.py) permits only the exact
non-inheriting SET-only temporary migrator membership during precommit verification; it compares
the entire historical projection after removing only that entry. Normal inspection remains
strict about all memberships. It also checks effective MAINTAIN access (PostgreSQL 17),
exact new table grantor/grantee/privilege and absence of column ACLs. The candidate must preserve
all 26 old table snapshots and sequence, add only the intended integrity_blocks table, preserve
all old security metadata, change only transition/recover definitions, and add exactly four
reviewed function definitions. The new table must have the expected owner, FORCE RLS, exact
policy expressions, and limited INSERT/SELECT privilege. Expected seed is zero. New expected
inventory: 27 tables, 38 functions, 12 exposed audit capabilities. The RLS expression check
remains intentionally strict; actual PostgreSQL deparse and migration privileges have not yet
been exercised. A precommit mismatch aborts the DDL transaction.

A separate explicit migration authorization and acceptance of the isolated trusted Dispatch
boundary (INT-R03) are required. The helper uses only the existing disposable target and offline
administrator; it grants temporary SET-only membership, applies the exact `s064_001` target
inside a transaction, inspects before commit, revokes membership in a separate finally block,
and reads again after commit. It never uses generic head or changes old migrations. An
ambiguous commit or interrupted revocation is not interpreted as rollback. Abrupt process/host
failure can leave temporary membership; stop and inspect before any retry. The workflow is
serial, on a quiescent local disposable database and stable checkout. It is not a distributed
or crash-durable provisioning protocol. Do not manually set the migration guard.

## Local checks

The [new tests](../../tests/audit/test_audit_integrity_live_harness.py) add 11 offline tests,
including exact consent, actual preflight binding, source-delta rejection, seed and table
preservation, grant cleanup on simulated precommit failure, rejection of missing/skipped IDs,
and review paths that must not read configuration. The complete independent local offline
suite on Python 3.13.5 Linux passed 604/604, zero failures/errors/skips; discovery lists 803
unique IDs, including all 792 previous IDs and exactly the same 199 PostgreSQL IDs. No database
execution. Local independent execution does not constitute a user-stage review; actual Patch 1
byte checks and Windows Foundation must pass on the user's machine. Local Foundation retains
the archive limitation (.env.example absent), rather than bypassing the required check.

## Limitations

INT-R03: complete history validation is in the trusted adapter, not in every low-level SQL
capability. A caller with arbitrary SQL using the dispatch credential may bypass that adapter
or assert an unjustified latch. The isolated runtime uses synthetic transport; no production
activation, external fencing, power-loss guarantees, recovery of arbitrary cluster state,
full historical authenticity or privileged tamper resistance. The bounded history policy
(4096 events per organization) and conservative time/page limits remain unchanged. No new
product work, dependency installation, private configuration, Docker, live PostgreSQL or Git
operations were performed. The user must review [handoff](slice-06-4-live-handoff-v4.md)
and authorize each step separately. AUD-INTEGRITY-002 remains open.
