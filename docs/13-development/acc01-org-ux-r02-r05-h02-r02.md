# H02-R02 — isolated installer diagnostics and compatibility correction

Status: **ACC-01-ORG-UX-R02-R05-H02-R02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Scope: Owner's comprehensive H02-R02 correction under VAL-AD-001.
Gate A BLOCKED; Production DISABLED. No engineering/runtime acceptance.
ACC-01-IAM and ACC-02 are not started.

## Baseline and evidence

Authoritative prior candidate:
`fe773a45f1981a292a0a3206bb72850d76c39c5475863be875b500f5a8aa1019`.
Exact archive: `docs/acc01-org-ux-r02-r05-h02-r01-h01-source-delta.json`.
Owner reports 153/153 domain/backend, 392/392 regression, 67/67 Memory HTTP
(612 backend executions), contracts, orchestration, integrity and Console passed.
Owner also completed legacy recovery/cleanup/credential disposal; this package
does not repeat it or change the legacy adapter. The Owner-authored
`'clientAddress',host(inet_client_addr()),` is preserved.

New isolated run `nexus-val-076335e503c74f4f8e84f4c97a42ce4d`,
cluster `7721659286673702950`, database
`nexus_val_076335e503c74f4f8e84f4c97a42ce4d`, endpoint `127.0.0.1:32768`
reached CREATED/TARGET_ATTESTED, then failed at predecessor-install with unknown
SQLSTATE/generic reason. This proves neither the precise failing operation nor
whether installation committed before observation failed.

The assistant performed source inspection, source-byte hashing/archive
preparation and authoring only. No tests, validators, Docker, SQL/connections,
credential generation, migrations, runtime, cleanup, installs or Git operations
were executed. Historical Owner results are not validation of this candidate.

## Confirmed defects and corrections

1. **Impossible installer postcondition:** the final SELECT returns eleven
   boolean columns (the first combines revision and membership EXECUTE) but was
   compared with twelve `True` values. It now requires exactly eleven true
   columns. No predicate, privilege denial or ledger check was removed.
2. **Missing validation fixture CHECK dependencies:** public EXECUTE on
   Organization helpers is revoked by canonical SQL. The validation writer's
   direct principal/Organization/membership inserts require
   `organization.valid_identifier(text)` and `organization.valid_timezone(text)`.
   The validation-only provisioner now grants only these required helper
   executions to `eaag_s041_coordination`. Product runtime grants, role
   memberships, RLS, triggers and historical SQL are unchanged.
3. **Diagnostic conflation:** predecessor installation previously hid resource,
   source, Python, SQL, credential, privilege, commit and observation operations
   behind one step. Optional source-owned callbacks now identify composition,
   fresh database/roles, marker, role creation, runtime credentials, privilege
   configuration, each base migration revision, each FP005 inventory revision,
   acc01_001–004, attestation installation and postconditions.
4. **Failure masking:** transaction rollback, connection close and engine
   disposal could replace an earlier failure. The isolated runner now captures
   the first failure and records fixed secondary-failure codes, with explicit
   transaction outcomes. Error evidence persistence cannot replace the primary
   diagnostic. CLI entry failures do not expose unrestricted tracebacks.
5. **Cleanup observation gaps:** cleanup consulted schemaInstalled and only a
   subset of schemas. It now independently observes all six canonical namespaces,
   the complete required role set, marker, ledger and attestation, regardless of
   that optional field. It accepts a positively owned empty target or a completely
   initialized acc01_004/005; partial/inconsistent installation fails closed.

**Unconfirmed:** the exact operation responsible for the Owner's reported
failure. The impossible postcondition is a definite source defect, not proof
that execution reached it. Alembic/driver/SQL execution and post-commit behavior
remain Owner validation obligations. No protected historical guard was changed.

## Complete call-graph compatibility review

The canonical composition remains: role/bootstrap privileges → unchanged
wrappers through s03_001 → s04_003 → s041_003 → s051_001 → s072_001 →
existing hash-pinned FP005 inventory fp005_000–008 → original ACC-01 001–004 →
target attestation and postconditions. Audit validation Config attributes remain
the four original reviewed values. Per-revision diagnostics wrap Alembic step
enumeration; they do not replace migration functions or alter their guards.
FP005 raw-SQL composition remains the pre-existing inventory mechanism rather
than invoking hard-coded historical endpoint wrappers on a different target.

The isolated caller verifies its generated database/run/marker, authenticated
bootstrap identity, independent cluster, PostgreSQL version and Docker-owned
dynamic loopback endpoint. It does not import retained fixed-port/listen-address
preconditions into the isolated schema helper. The retained public installer
entrypoint, attestation contract and endpoint checks are unchanged. Existing
SQLAlchemy NullPool, parameter hiding, psycopg credential escaping and literal
percent handling remain intact. Historical inventories are not regenerated.

The remaining suite was reviewed for validation-writer identity, SERIALIZABLE,
membership-before-disable lifecycle, credential/session schema, scoped role and
revocation writes; frozen 005/predecessor/ledger and preservation checks; exact
function ownership/grants, RLS/triggers; 24 projection comparisons, both timezone
instants, five initial denials and three independent revocation denials; sealing,
resource ownership, cleanup journal and closed credential file disposal.
All behavioral assertions remain. No mock substitutes for PostgreSQL acceptance.

The runner now labels source verification, write-connection attestation,
coordination capability/grants, explicit transaction commit, independent committed
observation, preservation-before/after, 005 application/ledger, security envelope,
runtime identity and revocation phases separately. Fixture/projection diagnostics
already identify their internal operations. The generic security verifier and
retained structural tooling were reviewed but require no source change here.

## Diagnostic contract

`failure` records source-owned step/category, sanitized SQLSTATE and transaction
outcome; no exception message, traceback, SQL text/parameters, password, verifier,
session digest or connection string. Categories:
PYTHON_CONTRACT_FAILURE, AUTHORIZATION_FAILURE, SOURCE_INTEGRITY_FAILURE,
POSTGRESQL_FAILURE, CONNECTIVITY_FAILURE, TRANSACTION_FAILURE,
POST_COMMIT_OBSERVATION_FAILURE, VALIDATION_OPERATION_FAILURE.
The R01 reason codes remain for topology/connectivity compatibility.

Transaction outcomes: not_started, active, rolled_back, committed, indeterminate.
A commit exception is indeterminate even if later rollback returns.
A successful commit followed by independent observation failure remains committed,
not rolled_back. Fixed secondary codes cover rollback/close/disposal/evidence
persistence failure. No failure may seal successful validation evidence.

## Independent failed-target observation and cleanup

`Diagnose` is restricted to the exact failed run/candidate/cluster above.
It verifies Docker resource labels/IDs/image/network/mount/publication before
opening an independently authenticated bootstrap connection. SQL uses a
read-only transaction and SELECTs only. It prints sanitized JSON and does not
rewrite ownership or diagnostic files, run migrations, install roles or reset.

Outcomes:

- `EMPTY_INSTALLATION_NOT_COMMITTED`: null marker, no canonical/custom namespace,
  no required roles, no ledger. This proves no installation is presently
  committed; it cannot retrospectively distinguish never-started from rolled-back
  work based solely on catalog state.
- `INITIALIZED_ACC01_004_COMMITTED`: exact marker, all namespaces and required
  roles, exactly 004 ledger and matching installation run/cluster. Independent
  visibility establishes committed predecessor even with schemaInstalled absent.
- Complete 005 is also recognizable, but no migration/parity acceptance follows
  from this observation. Unexpected/partial schemas, roles, revisions or marker
  are rejected without adoption.

Normal Cleanup re-observes these conditions read-only immediately before its
existing candidate-bound preflight/journal and exact-ID disposal. Both the empty
and complete predecessor conditions use the **same guarded command**. No
schemaInstalled mutation is needed. Journaled interrupted disposal resumes from
the preserved proof after container removal. Ambiguous ownership stays pending;
do not reset, rebind labels or replay migration to make it look complete.

## Consolidated Owner commands

Run this correction's commands from this repository, in order, stopping at the
first failure. No legacy recovery and no retained database operation is requested.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$failed = 'C:\Users\user\AppData\Local\Temp\opencode\nexus-validation-owner-ac00b18bdc4a48c386786e11468e7284\nexus-val-076335e503c74f4f8e84f4c97a42ce4d'

# 1. Read-only inspection of the existing failed environment.
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Diagnose -Python $python -Directory $failed
if ($LASTEXITCODE -ne 0) { throw 'STOP: target/installation ownership unresolved; leave cleanup pending.' }

# 2. Focused unit/static regression. These mocks are not PostgreSQL evidence.
$oldPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = @(
        "$PWD\packages\domain\src", "$PWD\packages\application\src",
        "$PWD\packages\persistence\src", "$PWD\apps\control-plane\src",
        "$PWD\scripts"
    ) -join [IO.Path]::PathSeparator
    & $python -B -m pytest -q -p no:cacheprovider tests/fp005/test_isolated_validation.py
    if ($LASTEXITCODE -ne 0) { throw 'STOP: focused R02 regressions failed.' }
} finally { $env:PYTHONPATH = $oldPythonPath }

# 3. Complete candidate integrity, regression, contracts, Memory and Console.
foreach ($stage in @('SourceContracts','MemoryHTTP','Console')) {
    & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python
    if ($LASTEXITCODE -ne 0) { throw "STOP: $stage failed." }
}

# 4. Guarded disposal of the independently observed failed target.
# Supported for EMPTY_INSTALLATION_NOT_COMMITTED or complete committed 004/005.
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Cleanup -Python $python -Directory $failed
if ($LASTEXITCODE -ne 0) { throw 'STOP: cleanup pending; preserve proof/journal.' }

# 5. New Plan only; never rerun the failed Plan.
$image = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$planned = @(& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Plan -Python $python -Image $image)
if ($LASTEXITCODE -ne 0 -or $planned.Count -ne 1) { throw 'STOP: fresh Plan failed.' }
$run = [string]$planned[0]
if ($run -ceq $failed) { throw 'STOP: never reuse failed Plan.' }
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Run -Python $python -Directory $run
if ($LASTEXITCODE -ne 0) { throw 'STOP: inspect sanitized failure; retain evidence.' }
```

For interrupted cleanup of `$failed`, rerun the same Cleanup command only; after
container removal Diagnose cannot succeed and is not required for journal resume.
For a failed fresh run, preserve its own `$run` and sanitized ownership evidence,
then use the normal guarded Cleanup action with that exact directory; never
replay its Plan or historical migrations. Add `-KeepEnvironment` on the initial
Run only if successful resources must remain for diagnosis. Partial/ambiguous
ownership has no automated bypass. No prune, Fresh, All, retained reset or
retained mutation. The non-internal bridge still permits outbound NAT; it is not
an egress-denial sandbox.

## Changed files, tests and acceptance conditions

Exact byte inventory: `docs/acc01-org-source-delta.json`, R02ChangedFiles.
Implementation: canonical installer (optional milestone callback and eleven-check
correction), isolated runner, validation-only fixture helper grants, Owner
wrapper, new diagnostic and independent observation modules.
Tests: existing isolated regression module extended; no prior test removed.
Documentation: this handoff, current R02 entry link/register; exact baseline
archive and refreshed candidate manifest.

Authored regressions cover installer milestones/eleven predicates, sanitized
Python classification, SQLSTATE retention, rollback/close/dispose primary
preservation, rollback versus post-commit outcome, independent empty/initialized
observations, ambiguous installation rejection, preserved inet normalization and
required validation-only helper grants. They remain unexecuted.

Frozen 003/004/005 bytes and historical inventories remain unchanged. No product
domain/application/frontend source, topology, legacy adapter, trigger/RLS,
historical migration or retained-target guard was changed.
Owner must validate focused/full source checks, independently diagnose/clean the
failed target, then run fresh real PostgreSQL integration through sealing and
guarded cleanup. Missing runtime evidence is not acceptance; the precise original
runtime cause remains unconfirmed until granular evidence is available.
