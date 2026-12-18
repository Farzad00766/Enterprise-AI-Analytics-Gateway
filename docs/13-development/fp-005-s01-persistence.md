# FP005-S01 — private PostgreSQL resource persistence increment

Status: **S01_SOURCE_CANDIDATE_PENDING_OWNER_LOCAL_VALIDATION**.
Overall FP-005: **EAAG-FP-005_IN_PROGRESS**. Not an engineering acceptance
candidate. FP-006 NOT_STARTED; Gate A BLOCKED; Production DISABLED.

## Reuse and bounded change

The canonical OrganizationRepository and WorkspaceRepository ports, typed
aggregates, record mappings, database error mapping, table constraints and
historical migrations are unchanged. Legacy PostgresUnitOfWork remains
persistence-test-only; its protected commit must not be enabled as a shortcut.
The FP005 identity runtime role deliberately has no direct tenant/Audit table
access. Do not grant it such access.

New `eaag_persistence.fp005_resources` implements both canonical repository
ports using fixed, bound private SQL calls. `BorrowedResourceTransaction` uses
one already-active connection and a shared local failure latch; the future
outer transaction owner must also irreversibly mark its own transaction
rollback-only on every participant failure. The participant never begins,
commits, rolls back or closes the connection. This is not a complete UoW.

Both repositories support get/add/save, existing settings mappings and
version increments. SQL updates use exact ownership, immutable creation
metadata, previous version and monotonic time predicates. Workspace writes
require an active owning organization; archived workspaces cannot be written
through these primitives. Status transitions preserve other business fields.
`get_selected` hydrates at most 100 distinct explicitly selected workspace IDs
within one organization. It is not an authorization or enumeration API.
Authoritative discovery (including counts/search/pagination) remains S04.

## Forward migration source only

`fp005_002` follows `fp005_001` on the isolated FP005 branch:

`s072_001 -> fp005_000 -> fp005_001 -> fp005_002`.

The guarded wrapper requires explicit migration authority, the dedicated
FP005 database/marker/version, predecessor revision and SQL source hash.
No execution is authorized or performed by this increment. Seven SQL
functions are SECURITY INVOKER, have fixed search_path, revoke PUBLIC
execution and belong to the existing NOLOGIN table owner. No new roles,
runtime grants, RLS changes, direct table grants or historical migration
changes are introduced. Existing triggers, including coordinated-writer
and managed-lifecycle guards, remain unchanged. The private invoker functions
are NOT callable runtime management capabilities; they cannot provide
privilege elevation or replace Policy or Audit. A future capability design
must explicitly resolve the existing managed-lifecycle and coordination
contract while retaining security guarantees. No guard bypass is approved.

Do not run `fp005_002`, Alembic `head`, the provisioning harness or any Docker/
PostgreSQL stage as part of S01. The existing harness intentionally remains
pinned to `fp005_001` and is not ready for FP005 completion. S02–S06 must
provide reviewed transaction ownership, SEC01, scoped authorization,
mandatory canonical Audit, capability entrypoints and updated verification/
migration harness. Do not connect the new private functions directly to
HTTP or turn them into runtime grants without those protections.

## Evidence from the exported snapshot

Archive integrity: 186/186 exported file SHA256 and size bindings match.
The source export is a subset of the local repository; full preservation
must be checked on the Owner system before applying this increment.

In a separate extracted Linux source copy, with Python 3.13.5 and SQLAlchemy
2.0.50 (not the pinned Owner toolchain):

- New S01 adapter/migration-source tests: 26 PASS.
- FP005 unittest discovery: 69 PASS, including the same 26 new tests and
  the 43 previous tests; exit 0. These include existing Memory/HTTP tests.
- Architecture: 116 modules, zero violations; exit 0.
- Parity test setup failed because `schemas/platform/foundation.schema.json`
  was not exported. No parity PASS claimed. The failed command log is retained
  in the delivered evidence bundle; repeat on the full Owner repository.
- Ruff unavailable in the extracted environment; not executed.
- No SQL engine, actual database privileges/RLS, migration, PostgreSQL
  runtime, SQL Audit capacity or durability validated.

The A01–A55 result matrix remains unchanged. Source/mocked-adapter checks
are development evidence only; none promote a blocked SQL/runtime criterion.
Owner must rerun targeted and affected regressions on the verified Python
3.12 toolchain. No staging, commit or push.
