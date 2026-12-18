# FP005-S06 migration target adapter equivalence matrix (H04)

Status: **SOURCE_PREPARED_PENDING_OWNER_VALIDATION** (S06-AD-058/059/062).
Historical migration wrappers and SQL remain byte-for-byte unchanged. The agent
did not execute Docker, PostgreSQL, migrations, tests, Ruff or validators.

## 1. Why an additive adapter exists

The retained FP005 wrappers (`fp005_000` through `fp005_007`) and FP004 wrappers
(`fp004_001`, `fp004_002`) hardcode the historical target endpoint/database/
marker/provisioner. Reusing them unchanged on the independent final FP005 target
(`55486`, `eaag_fp005_final_controlled`, `fp005_final_provisioner`) or final FP004
target (`55487`, `eaag_fp004_final_controlled`, `fp004_final_provisioner`) would
require rewriting historical bytes or impersonating the retained target. Both are
forbidden.

The additive adapters live in:

- `scripts/fp005_migration_adapter.py` (branch `s072_001 -> fp005_000 -> ... ->
  fp005_008`; also resume from an existing intermediate FP005 ledger for the
  capacity migration `fp005_007 -> fp005_008`).
- `scripts/fp004_migration_adapter.py` (branch `s072_001 -> fp004_001 ->
  fp004_002` on the separate FP004 final target only).

Neither adapter monkeypatches wrappers, performs runtime string replacement, or
temporarily edits historical files. Each pins wrapper and SQL SHA-256 values,
verifies the original SQL bytes before execution, executes those original bytes
via `exec_driver_sql` inside the caller's transaction, updates the exact
`s02_migrations.alembic_version` row transactionally, and verifies postconditions.

## 2. Wrapper-to-adapter equivalence matrix

| Migration | Historical wrapper control (unchanged) | Verified adapter equivalent | Original SQL bytes / hash | Ledger & transaction |
|---|---|---|---|---|
| `fp005_000` | attribute `fp005_platform_baseline=fp005-controlled-v1`; database/marker/PG version; predecessor `s072_001`; invokes `fp004_001` and `fp004_002` SQL bodies | verifies wrapper hash, included wrapper+SQL hashes, base schema/roles, explicit token/profile, Docker attestation, endpoint/database/marker/provisioner/PG version/cluster, ledger `s072_001` | `fp004_001` SQL `8d20920d...`; `fp004_002` SQL `dca33412...` executed unchanged in order | same active transaction; ledger updated after each step |
| `fp005_001` | attribute `fp005_workspace_lifecycle`; DB/marker/version; predecessor `fp005_000` | same pinned wrapper hash `a0306098...`, base roles/schema, endpoint target, predecessor | `fp005_001_workspace_lifecycle.sql` `c709f072...` | ledger `fp005_001` in same transaction |
| `fp005_002` | attribute `fp005_resource_primitives`; DB/marker/version; predecessor; SQL hash guard | wrapper hash `a64e566d...`, SQL hash check, base preconditions | `42b78296...` | ledger `fp005_002` |
| `fp005_003` | attribute `fp005_initial_administration`; endpoint/port/database/provisioner/marker/version; predecessor; SQL hash | wrapper hash `80a84114...`, SQL hash, endpoint/target checks | `a4818686...` | ledger `fp005_003` |
| `fp005_004` | attribute `fp005_management_context`; endpoint/port/database/provisioner/marker/version; predecessor; SQL hash | wrapper hash `b0be5607...`, SQL hash, endpoint/target checks | `18441c38...` (repair-record provenance preserved) | ledger `fp005_004` |
| `fp005_005` | attribute `fp005_management_audit`; endpoint/port/database/provisioner/marker/version; predecessor; SQL hash | wrapper hash `6b114ac4...`, SQL hash, endpoint/target checks | `9d54c7af...` (repair-record provenance preserved) | ledger `fp005_005` |
| `fp005_006` | attribute `fp005_management_capability`; endpoint/port/database/provisioner/marker/version; predecessor; SQL hash | wrapper hash `a836574f...`, SQL hash, target checks | `f335a350...` | ledger `fp005_006` |
| `fp005_007` | attribute `fp005_management_execution`; endpoint/port/database/provisioner/marker/version; predecessor; SQL hash | wrapper hash `7daa017e...`, SQL hash, target checks | `2f24940b...` exactly preserved | ledger `fp005_007` |
| `fp005_008` | new wrapper: attribute `fp005_platform_audit_capacity`; `retained-fp005-v1` or explicit `final-fp005-v1` target; endpoint/port/database/provisioner/marker/version; final rejects retained cluster; predecessor `fp005_007`; SQL hash | wrapper hash `914f8bd4...`; SQL hash; target preconditions include canonical platform functions; postconditions verify chain state/objects/ACL/chain-anchor equality | `a2a0d3bb...` | ledger `fp005_008`; postcondition runs before commit |
| `fp004_001` | attribute `fp004_platform_audit=fp004-controlled-v1`; historical DB/marker; predecessor `s072_001`; SQL body | FP004 adapter pins wrapper `61de9220...`, SQL `8d20920d...`, unique final DB/marker/provisioner/port/cluster, base roles/schema | original SQL unchanged | ledger `fp004_001` in same transaction |
| `fp004_002` | attribute `fp004_platform_audit`; historical DB/marker; predecessor `fp004_001`; SQL body | pins wrapper `9e306517...`, SQL `dca33412...`, target/predecessor checks, postcondition verifies historical 4096 APIs remain (FP004 schema not evolved to fp005_008) | original SQL unchanged | ledger `fp004_002` in same transaction |

## 3. Target/source/precondition checks

The FP005 adapter verifies before executing any SQL:

- explicit authorization token `APPLY-VERIFIED-FP005-MIGRATIONS-001`;
- pinned profile/config, production disabled, unique target identity;
- Docker attestation (container/volume owner labels, exact mount/port loopback,
  reviewed image digest and repo provenance digest) passed from the guarded lab
  harness; adapter independently validates it against the pinned profile;
- runtime cluster identity equals the saved task-owned cluster id and is never
  the retained `7720300443366457382` on final/capacity profiles;
- SQL endpoint fields (driver, numeric loopback, port, database, provisioner
  username, no query), DB identity row, server version, marker;
- base schema/role envelope, active transaction, exact current ledger, branch
  predecessor, and all pinned wrapper/SQL hashes (recomputed at runtime).

The FP004 adapter enforces the equivalent controls with its own pinned
`fp004-final-v1` profile and refuses the retained cluster, FP005 profiles,
non-empty/non-base databases, wrong tokens, or missing historical source hashes.

## 4. Failure and recovery strategy

- Precondition, hash, target, ledger, SQL creation or postcondition failure aborts
  the caller transaction; PostgreSQL DDL/DML and ledger update roll back
  together. No partial migration commit or ledger stamping is performed.
- Downgrades raise `AuthorizationDenied`/forward-recovery errors; no new canonical
  Audit event, digest history, or outbox row is deleted, truncated or rehashed.
- Re-running a completed target ledger is rejected (`ADAPTER_TARGET_ALREADY_APPLIED`
  / predecessor mismatch); forward repair requires a new reviewed migration and
  separate Owner decision; no `fp005_009` exists.
- Source hash mismatch fails before SQL execution. Unexpected schema/role drift
  fails precondition/postcondition checks.
- The retired unbounded `audit.fp004_platform_history()` remains historical on
  the original FP004 schema; on FP005 branch `fp005_008` it is fail-closed and
  not executable by Identity.

## 5. Authorization boundaries

Operational execution remains Owner-only and requires the explicit phase tokens
in `scripts/fp005_h04_owner_validation.ps1`. No automatic takeover, reset,
deletion, credential reuse or destructive action against the retained lab is
authorized. Final/capacity cleanup is a separate tokenized phase.
