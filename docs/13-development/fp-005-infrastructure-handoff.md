# FP-005 Owner-managed infrastructure handoff — provisional

Status **EAAG-FP-005_IN_PROGRESS**. Owner authorization selects OWNER_MANAGED
provisioning. This record describes code prepared for Owner execution; **no
Docker, PostgreSQL, migration, restart or credential operation was executed by
the coding agent** for FP-005. Do not treat this as complete stage coverage or
as an acceptance candidate.

## Hard boundaries

- Exact target only: container `eaag-fp005-postgres`, volume
  `eaag-fp005-postgres-data`, `127.0.0.1:55485`, database
  `eaag_fp005_controlled`, marker `eaag-fp005-controlled-synthetic-only-v1`.
- Never access `eaag-slice02-postgres-1`, `eaag-s0726-policy-postgres-1`,
  `eaag-fp004-postgres` or their credentials, data or volumes.
- Never run Docker prune, `compose down -v`, `docker rm`, `docker volume rm` or
  destructive SQL. Stage 12 stops the dedicated container and retains volume.
- Passwords stay only in the ACL-restricted external `fp005-<owner>` directory.
  No password, DSN or raw driver error is written to evidence.
- Each command requires its exact `--confirm` token and fails closed on wrong
  repository baseline, target state, metadata, endpoint or unavailable stage.
- The harness imports domain/persistence code. Set once in your PowerShell
  session (the virtualenv and toolchain are the previously reviewed local ones):

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$env:PYTHONPATH = (@(
  'scripts', 'packages/domain/src', 'packages/application/src',
  'packages/persistence/src', 'packages/identity-adapters/src',
  'packages/policy-engine/src'
) | ForEach-Object { (Resolve-Path $_).Path }) -join ';'
```

## Implemented stages (Owner may execute these exact commands)

Script: `scripts/fp005_postgresql.py`. Output is non-secret JSON with
`exitCode`; evidence is appended to `.tools/fp005-evidence/`.

### Stage 01 — Preflight (read-only metadata + baseline)

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py preflight --confirm FP005-OWNER-PREFLIGHT
```

Expected: exit 0, `preflight: true`, `image` matches accepted local Postgres
17.7 artifact/provenance digest, names unused, port 55485 free, empty staged
index. If state exists, verifies existing metadata and returns it. Stop if
target names exist without state (no reset/reuse).

### Stage 02 — Provision dedicated target

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py provision --confirm FP005-OWNER-PROVISION
```

Expected: exit 0, `provisioned: true`, state `.tools/fp005-target.json`, cluster
identity captured, marker set on new empty database. Creates only dedicated
volume/container with `eaag.fp005.owner` labels and external secret directory.
No migration or business data is created. On failure, inspect recorded state;
**never delete/overwrite the volume automatically**.

### Stage 03 — Positive target verification

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py verify-target --confirm FP005-OWNER-VERIFY-TARGET
```

Expected: exit 0, `targetVerified: true`, exact database/role/version 170007/
marker and stable cluster ID; owner is dedicated provisioner only. Stop on any
mismatch. No fallback target or Memory is attempted.

### Stage 04 — Forward-only migration

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py migrate --confirm FP005-OWNER-MIGRATE
```

Expected: exit 0, `migrated: true`, `revision: fp005_001`, empty staged index.
Requires empty migration ledger; refuses replay/reset. Applies:

`s072_001 → fp005_000 → fp005_001`

`fp005_000` creates the FP-005-specific guarded baseline by invoking the
**unchanged** canonical `fp004_001` and `fp004_002` SQL bodies under an exact
FP-005 database/marker/version/predecessor check. This is necessary because
the accepted historical Python wrappers correctly refuse any marker other than
FP-004; those files are not edited. `fp005_001` adds `suspended` to the
existing workspace status constraint only. It adds no capability grant, data
rewrite, downgrade or deletion path. Roles/privileges are provisioned by the
harness stage, separately from migration files.

### Stage 05 — Restricted runtime verification

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py verify-runtime --confirm FP005-OWNER-VERIFY-RUNTIME
```

Expected: exit 0, `runtimeVerified: true`. Uses runtime role
`eaag_s03_identity` from external `runtime.json`, checks exact endpoint,
revision `fp005_001`, non-superuser/no-inherit/no role memberships/non-owner,
existing bootstrap/Audit capabilities, Audit definer/public restrictions and
no direct tenant/Audit table privileges. No runtime password is printed.

## Implemented but currently conditional stages

### Stage 10 — PostgreSQL restart (same cluster/volume/container)

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py restart-postgres --confirm FP005-OWNER-RESTART-POSTGRES
```

Only after actual persisted data exists should this be used as a durability
stage. It snapshots canonical persisted organization/workspace/membership/
role/assignment/Audit facts, stops only the verified FP-005 container, starts
the same container/volume, waits for readiness, re-verifies exact metadata and
cluster, and requires byte-equivalent JSON snapshots. Writes non-secret
evidence `.tools/fp005-evidence/postgresql-restart-durability-*.json`.
It does not recreate, bootstrap or reseed the installation.

### Stage 11 — Durability evidence verification

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py verify-durability --confirm FP005-OWNER-VERIFY-DURABILITY
```

Currently **fails closed** when application restart evidence (Stage 09) or
PostgreSQL restart evidence is absent. When both exist, compares every stored
snapshot with current canonical database state. Do not treat a missing
evidence error as success.

### Stage 12 — Controlled shutdown (preserve target/volume)

```powershell
& .\.venv-fp004\Scripts\python.exe -B .\scripts\fp005_postgresql.py shutdown --confirm FP005-OWNER-SHUTDOWN
```

Expected: exit 0, `shutdown: true`, `containerStopped: true`,
`volumePreserved: true`. Stops only the verified FP-005 container with timeout
15s; does not remove or prune. Use Positive verification first; never run on
another target.

## Not yet executable — do not claim complete handoff

Stages 06–09 have confirmation tokens registered but their functions explicitly
raise fail-closed `RuntimeError` because the FP-005 SQL runtime composition,
management capability migration/grant, validation fixture and application
restart procedure are **not implemented**. They must not be replaced by
admin-role success, existing tenant-table reads, Memory fallback or mocked
PostgreSQL evidence.

- Stage 06 (`validate-postgres`): restricted runtime management/lifecycle/
  isolation/audit/rollback validation — not implemented.
- Stage 07 (`validate-http`): actual HTTP over PostgreSQL profile — not implemented.
- Stage 08 (`validate-capacity`): SQL platform Audit consumption/exhaustion
  boundary — not implemented; no capacity measurement performed.
- Stage 09 (`restart-application`): application process restart with same
  persisted target — not implemented.

No expected successful outputs for those stages exist yet. This is a truthful
incomplete state, **not** `IMPLEMENTED_PENDING_PROTECTED_VALIDATION`: source
work remains beyond protected execution permission.
