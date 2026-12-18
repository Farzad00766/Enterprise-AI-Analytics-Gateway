# ENG-LAB-001 — disposable PostgreSQL development integration

## Current source handoff — Owner execution only

The latest Owner instruction authorizes the unpublished fp005_004 alias repair
and its wrapper hash update. All results below remain historical. The agent has
not rerun Docker, DB, migration, tests or validators after that repair.
Use `scripts/fp005_owner_validation.py --stage A` followed by `--stage C`, as
documented in [repair handoff](fp-005-candidate-migration-repair-handoff.md).
The prior eng_lab_001_validation.py driver records the pre-repair expected
failure and must NOT be used as the current repair-validation command.
H02/S06 Stage B remains unimplemented; no prepared command claims its success.

Owner-authorized lab, not production/S07/S08 acceptance. Version-controlled
configuration: `infrastructure/database/development/fp005-lab.json`.
Tool: `scripts/fp005_development_lab.py`.

## Isolation / private state

New container `eaag-englab-fp005-s06-20261217`, new volume of same prefix with
`-data`, label eaag.owner=eaag.englab.fp005.s06.20261217, purpose label
disposable-synthetic-development-only; PostgreSQL 17.7-bookworm.
Only 127.0.0.1:55485→5432. Separate synthetic database eaag_fp005_controlled;
its exact marker/version/provisioner and migration ledger are checked along
with Docker labels/ports/mount/image before DB use. Existing retained targets
are neither read nor changed. No external/customer/production connection.
Supported image already existed locally; no image/dependency acquisition needed.

Development credentials are generated into the approved external Temp/opencode
directory, restricted by a Windows user-only ACL, never printed, exported in
evidence or committed. Container env file is removed after creation. Logs and
driver SQL parameters are suppressed; errors use closed type/SQLSTATE only.
Provisioner is intentionally development administrative authority, NOT a runtime
profile. Runtime Identity remains non-super/non-bypass/noinherit/no-memberships.

## Windows workflow

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
$env:EAAG_FP004_RUN_POSTGRESQL='0'
$paths = @('.', 'scripts', 'apps/control-plane/src', 'tests/context', 'tests/policy', 'tests/unit') +
  (Get-ChildItem packages -Directory | ForEach-Object { Join-Path $_.FullName 'src' })
$env:PYTHONPATH=$paths -join ';'
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py start
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py initialize
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py advance
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py inspect
$env:EAAG_ENG_LAB_RUN='owned-fp005-s06'
& ./.venv-fp005/Scripts/python.exe -B -m pytest -p no:cacheprovider tests/eng_lab -q
```

`initialize` is empty-only and currently commits the successfully executed
historical FP005 branch through fp005_003. `advance` now REQUIRES an explicit
`--expected-ledger` (fp005_003 or fp005_004), calls the actual revision wrappers
fp005_004/005 transactionally, and on failure records before/after ledger/cluster,
rollback verification and a sanitized MigrationExecutionFailure (see
`scripts/fp005_migration_diagnostics.py`). It is not described as an initialized
latest baseline. No second migration system or history stamp is introduced.

Explicit teardown/reconstruction commands (NOT executed in this session):

```powershell
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py destroy --confirm DESTROY-OWNED-ENG-LAB-001
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py start
& ./.venv-fp005/Scripts/python.exe -B scripts/fp005_development_lab.py initialize
```

Destroy rechecks labels/mount/port/marker/role/known ledger before deleting ONLY
the exact owned container and labelled volume. No docker prune, recursive
directory deletion or unidentified resource removal. State/container/volume are
retained for diagnosis. Teardown/reconstruction source exists but its destructive
execution is NOT validated; latest-baseline reconstruction remains BLOCKED by
the migration defect below. No automatic reset on failed initialization.

## Actual migration debt discovered

Raw driver SQL bodies contain PL/pgSQL percent constructs. With SQLAlchemy/
psycopg default empty parameters, raw exec_driver_sql interpreted `%ROWTYPE`
as a placeholder. Lab-only driver event escapes percent only for uncompiled
parameter-free SQL, preserving bytes and server meaning; compiled text already
handles this. An attempted global no_parameters option broke compiled SQL and
was removed. Neither historical SQL nor migration wrapper was rewritten.

Actual failures found and repaired as unpublished candidates (see
`docs/13-development/fp-005-candidate-migration-repair-handoff.md`):

- SQLSTATE 42703 in fp005_004_management_context.sql,
  organization.fp005_context_candidates (lines 73–90): the UNION's first arm
  used `NULL::varchar` without `AS workspace_id`, so UNION ORDER BY workspace_id
  could not resolve the name from RETURNS TABLE. Fixed with the exact alias.
- SQLSTATE 42601 `syntax error at end of input` in fp005_005_management_audit.sql,
  audit.fp005_append_management: two PL/pgSQL IF conditions embedded an
  unparenthesized CASE expression. Fixed with parenthesization only.

No check_function_bodies=off, runtime patching, event SQL-body rewrite, manual
stamp, historical released-source edit or skipped revision was used. Each repair
preserves original bytes/hashes and exact diff under docs/migration-repairs/.
Actual re-creation of the repaired 004/005 has NOT been executed by the agent;
Owner Stage A must confirm it. A further creation failure is not authorization
for additional SQL edits.

## Evidence classification and remaining implementation

Actual lab results are in `docs/eng-lab-001-validation-results.json`.
Offline full regression remains separate. Live negative tests prove only the
specific executed SQL/profile checks, not full RLS/capability correctness.
No management login/issuer, protected approval record, fp005_006, full S06 runtime
composition or CAP-01–20 is claimed implemented yet. Those earlier decisions
are authorized and not re-requested; they cannot be live-validated on a latest
baseline until the historical migration creation conflict is safely resolved.

Priority debt:

1. Owner confirmation that repaired fp005_004 AND fp005_005 actually CREATE on the
   owned lab: pending Owner Stage A execution (highest next prerequisite).
2. Latest baseline reconstruction / exact heads: requires successful Stage A;
   FP004 branch remains statically verified and is not run on the marker-incompatible target.
3. Dedicated bounded login + protected durable approval issuer/consume + capability
   envelope + verifier/runtime integration: authorized SOURCE WORK REMAINING.
4. Real SEC01, management isolation/lifecycle/approval replay/concurrency, mixed
   Audit, commit ambiguity/pool cleanup/capacity: requires implementation and lab.
5. Formal S07/S08 and production/operational readiness: separate authority.

## H02-R02 checkpoint — fp005_006 applied, forward fp005_007 prepared

Owner-reported run (`432eb32d...`): migration fp005_006 PASS, ledger fp005_006,
cluster 7720300443366457382; 22 live PASS / 7 FAIL (profile verifier, issuer
privilege, five fixture-isolation failures); Stage C not executed. Next source
candidate adds forward `fp005_007_management_execution`, NOLOGIN execution owner,
durable-intent/approval binding, atomic execution entrypoints, verifier step/SQLSTATE
diagnostics, and isolated repeatable CAP tests. See
[management execution handoff](fp-005-s06-management-execution-handoff.md).
No agent execution occurred after the Owner evidence; preserve immutable historical
results.