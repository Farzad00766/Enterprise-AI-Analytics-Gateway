# ACC-01-ORG-UX-R02-R05-H02 — isolated integration validation

Current correction:
[H02-R01 Docker connectivity and legacy cleanup](acc01-org-ux-r02-r05-h02-r01.md).
Its non-internal dedicated bridge supersedes the internal-network mechanics
below; its separate legacy actions are required for the Owner's failed H02 run.
This H02 text retains the original architecture/workflow history.

Status: **ACC-01-ORG-UX-R02-R05-H02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Authorization: `ORG-R05-H02-OWNER-AUTH-001`.
Accepted direction: [VAL-AD-001](../adr/VAL-AD-001-isolated-integration-validation.md).
Gate A BLOCKED; Production DISABLED. No engineering acceptance is claimed.
ACC-01-IAM and ACC-02 product implementation are outside this package.

No tests, validators, typecheck/build, SQL/database connection, Docker, credential
generation, runtime/deployment, dependency installation, cleanup or Git operation
was executed by the assistant. Source-file byte hashing/archive preparation is
not executable validation. The Owner's historical 79/79 domain/backend, 392/392
regression, 67/67 Memory HTTP, 365 foundation examples and Console passes remain
historical results, not results for this candidate.

## Architecture and reuse

H01's rollback-only fixture requirement is superseded, not retried. Infrastructure
orchestration is under `scripts/`, not domain/application/product runtime. No new
dependency, test plugin framework, product API or second schema definition exists.

| Responsibility | Implementation |
|---|---|
| Ownership, identities, state transitions, evidence guards | `scripts/isolated_validation.py` |
| Exact Docker resource observation and disposal journal | `scripts/isolated_validation_docker.py` |
| Environment and credential lifecycle, suite coordination | `scripts/isolated_r02_validation.py` |
| Committed R02 fixtures and real SQL probes | `scripts/isolated_r02_suite.py` |
| Read-only function/RLS/trigger envelope checks | `scripts/isolated_r02_security.py` |
| Retained structural-only migration | `scripts/acc01_r02_structural_migration.py` |
| Owner entrypoint and Windows credential-directory ACL | `scripts/acc01-isolated-owner-validation.ps1` |
| Canonical original migration sequence | private `_install_schema` in `scripts/acc01_migrate.py` |

The retained installer still calls its original attestation/endpoint checks.
Only the shared schema composition was extracted; the isolated caller verifies
its own physical cluster, Docker resources, session identity and empty target.
Original Alembic wrappers/base SQL, FP005 inventory and ACC-01 SQL are reused
without temporary rewriting, monkey-patching, alternate hashes or altered ledger
semantics. The existing upgrade module supplies source checks and preservation
snapshots; its old combined CLI is **not invoked**.

## Isolation and ownership

Every plan uses a UUID4 run `nexus-val-<32 hex>`. Project, container, named volume,
internal bridge network and database are derived from that exact identifier:
`<run>-postgres-1`, `<run>_postgres_data`, `<run>_isolated`,
`nexus_val_<32 hex>`. No application container is deployed for R02.
The host port is dynamically allocated on `127.0.0.1`; retained/historical
controlled ports and 8765 are rejected. PostgreSQL's internal port is 5432.

Compose labels bind scope, run, project and candidate. Exact resource IDs are
bound into `ownership.json`; foreign labels/names/IDs, existing collisions,
extra network attachments, shared data mounts, host networking, wrong image or
non-loopback publishing fail closed. Image reference must be digest-pinned and
the inspected image's RepoDigests must contain it. SQL independently observes
database, session/current identity, PostgreSQL 170007, marker and cluster.
Retained cluster `7720967072081985574` and historical cluster
`7720300443366457382` are explicitly rejected.

The Owner wrapper creates a fresh external parent with inheritance disabled
and access only for the current Windows user and SYSTEM. Credentials/evidence
inherit this private ACL; files are not repository files. A separate empty
`compose.env` and removal of inherited `COMPOSE_*` settings prevent retained
Compose configuration reuse. The retained protected config is not loaded by
isolated tooling.

## Provisioning privileges and credentials

Only the disposable PostgreSQL cluster receives these credentials:

| Authenticated login | Exact purpose/authority |
|---|---|
| `nexus_validation_owner` | PostgreSQL bootstrap superuser, schema/role provisioning, read-only preservation/security observations and migrations. Never used for runtime authorization assertions. |
| `eaag_s041_coordination` | Validation-only LOGIN on the existing coordinated-writer identity. NOINHERIT, NOSUPERUSER, NOBYPASSRLS, no role memberships. SERIALIZABLE fixture transactions. |
| Identity/Management/Operator | Canonical product runtime profiles, independently generated passwords; no new memberships or business privileges. Only Identity is used for R02 behavioral probes. |

The coordination login gets database CONNECT; schema USAGE on Identity,
Organization, Governance and attestation; SELECT/INSERT on Identity principals,
credentials and sessions; UPDATE(revoked) on sessions; SELECT/INSERT on
Organizations, memberships, roles, role permissions and assignments;
UPDATE(status,version) on memberships/assignments. Existing
`identity.disable_coordinated` performs the disabled-principal transition.
Attestation EXECUTE is added only for this validation login.

Validation-only policies scope this writer's Organization/Governance rows to
`iv-<run hex>-`. Existing policies and FORCE RLS are not disabled or replaced;
runtime profiles do not receive this policy, login authority or fixture grants.
Identity tables retain their canonical model; the fixture identity's table
grants are confined by disposable cluster isolation and the closed, source-owned
fixture routine, not exposed to product callers.

This is not a new identity added to the trigger allowlist. It is an actually
authenticated, existing coordinated writer, provisioned LOGIN only inside the
validation cluster. No SET SESSION AUTHORIZATION or runtime SET ROLE is used.
The provisioning capability and LOGIN are absent from retained deployments.

Owner-executed Plan uses the standard `secrets` module to write independent
validation-only random passwords. They are never emitted. Cleanup deletes only
the five known credential files after container/volume/network disposal and
preserves evidence. Failed runs keep private credentials only to permit guarded
diagnosis/recovery; never copy them to config exports or product deployments.

## Fixture lifecycle and coverage

Four independently provisioned scenarios use collision-resistant identifiers.
Each creates seven principals, memberships, two Organizations, a synthetic
non-login verifier, a synthetic session, a scoped role, permission and assignment.
Principals/memberships are inserted active; revoked membership uses an UPDATE;
disabled principal uses the existing coordinated disable function after valid
membership creation. Each transaction is committed only after Docker, SQL
attestation and authenticated writer envelope checks.

The primary scenario runs all 24 original PostgreSQL/Memory projection cases:
six searches by four page windows. Exact object equality preserves minimal
shape, deterministic ordering, Unicode/Persian, literal wildcards and filtering.
The original rollback-only suite remains unchanged as historical source, not a
substitute or a route into the retained environment.

Runtime probes use genuinely authenticated `eaag_s03_identity` connections,
checking `session_user`, `current_user`, target attestation, no superuser,
BYPASSRLS, inheritance, role memberships, role/database creation, replication or
direct tenant-table authority. A fixture writer cannot stand in for Identity.
Five original negative assertions cover foreign Organization, invalid session,
invalid pagination, direct membership SELECT and direct summary EXECUTE.
Three separate scenarios prove pre-revocation authorization, then commit
assignment/membership/session revocation respectively and require `42501` from
a fresh runtime transaction. No revocation is undone to reuse a fixture.

The complete timezone allowlist must exist in PostgreSQL, and offsets must
match Memory at both original reference instants. Structural envelope assertions
verify exact function owners, SECURITY DEFINER/search_path, intended grants,
PUBLIC denial, FORCE RLS and enabled coordinated-writer triggers.

## Migration and retained boundary

Isolated: canonical empty install reaches `acc01_004`; committed representative
predecessor fixtures are captured in preservation snapshots; only frozen
`acc01_005` is applied in a transaction. Ledger, security and existing-data
preservation are checked before commit, then the committed revision is observed
on another connection. Full behavioral parity runs on that migrated target.
No predecessor replay is allowed on a dirty/interrupted environment.

Retained: the consolidated Owner wrapper's R02Upgrade/R02Parity stages now call
the **new structural-only script**, not the broken combined CLI. They require
sealed isolated evidence plus its SHA-256 for the exact current candidate and
frozen migration. The Python entrypoint independently inspects retained Docker
container/image/volume ownership, then verifies exact task, cluster, database,
endpoint, marker and revision. It captures preservation, applies only frozen
005 from 004, checks envelope/ledger/preservation before commit and independently
verifies committed results. From 005 the verification route performs no DDL.
It never calls fixture/parity provisioning.
The sibling `ownership.json` must additionally show completed cleanup and
credential disposal for the same run/resources/cluster. Keeping an environment
for diagnosis does not yet satisfy the retained migration gate.

Structural success is reported as
`ACC-01-ORG-UX-R02_RETAINED_STRUCTURAL_MIGRATION_VERIFIED`, distinct from isolated
behavioral success, runtime acceptance and engineering acceptance. A failure
after commit reports `transaction=committed`; an uncertain commit is
`indeterminate`. Neither permits migration replay. SQLSTATE and source-owned
steps are the only error details exposed; raw exceptions/parameters are not.

## State, evidence and recovery

Normal durable states are PLANNED → CREATED → TARGET_ATTESTED →
PREDECESSOR_READY → FIXTURES_PROVISIONED → MIGRATION_VERIFIED →
BEHAVIORAL_PARITY_PASSED → EVIDENCE_SEALED → CLEANUP_COMPLETED, each prefixed
`VALIDATION_` (the first two use `VALIDATION_ENVIRONMENT_`).
Failures record VALIDATION_FAILED then VALIDATION_CLEANUP_PENDING.
Missing successful prerequisites cannot seal evidence or gate retained writes.

`ownership.json` records exact resources and current state. `sealed-evidence.json`
is the retained-migration input: candidate/run/image/cluster, migration hash,
ordered successful phases, fixture counts/lifecycle, 24 parity cases, two
timezone instants, eight denials, runtime/security/preservation/inventory results.
No passwords, fixture session digests, verifiers, raw connection strings,
protected config, raw SQL parameters or raw database exceptions are serialized.
Preservation hashes are compared only in memory; evidence records the result.

`cleanup-preflight.json` preserves positive independent SQL/resource proof before
destruction. `cleanup-journal.json` persists exact per-resource intents/results.
Disposal reinspects each exact ID/label; volumes must have no attached container,
networks no attached endpoint. No compose down, prune, wildcard or retained
deletion exists. Interrupted disposal resumes only against that journal;
observed absence is accepted only for an already journaled removal intent.
Failed environments may be kept using `-KeepEnvironment`.

Interrupted install/fixture/migration runs are **not resumed as successful
validation**: recover ownership, dispose safely, then make a new run. Recover is
read-only and binds only the complete independently verified labeled resource
set; it does not install, reset, replay or alter business data. Missing partial
resources, unhealthy/unreachable SQL, missing manifests or mismatched ownership
remain cleanup pending. Do not repair such ambiguity with broad deletion.

## Owner execution — stop at first failure

Run from the existing repository. The image below is the already source-pinned
PostgreSQL reference; Owner must have Docker/the approved image and dependencies.
No installation is performed by these source instructions.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'
$config = 'C:\OwnerProtected\acc01-demo.env'

# 1. Source validation (includes candidate integrity and authored H02 unit tests).
foreach ($stage in @('SourceContracts','MemoryHTTP','Console')) {
    & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python
    if ($LASTEXITCODE -ne 0) { throw "STOP: $stage failed." }
}

# 2. Disposable integration deployment. Plan prints only the fresh run directory.
$image = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$runOutput = @(& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Plan -Python $python -Image $image)
if ($LASTEXITCODE -ne 0 -or $runOutput.Count -ne 1) { throw 'STOP: Plan failed.' }
$run = [string]$runOutput[0]
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Run -Python $python -Directory $run
if ($LASTEXITCODE -ne 0) { throw 'STOP: isolated validation failed; preserve evidence.' }
$evidence = Join-Path $run 'sealed-evidence.json'
$evidenceHash = (Get-FileHash -LiteralPath $evidence -Algorithm SHA256).Hash.ToLowerInvariant()

# 3. Retained structural operation only, after sealed integration success.
# Use R02Upgrade only from the independently observed 004 predecessor.
# If already 005, set this to R02Parity: its legacy name now means structural
# verification-only; PostgreSQL behavioral parity belongs exclusively to stage 2.
$structuralStage = 'R02Upgrade'
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage $structuralStage -Python $python -ConfigFile $config -TaskId $task `
    -IsolatedEvidence $evidence -IsolatedEvidenceSha256 $evidenceHash
if ($LASTEXITCODE -ne 0) { throw 'STOP: retained structural operation failed; do not replay DDL.' }

# 4. Separate retained runtime acceptance, not engineering acceptance.
foreach ($stage in @('Runtime','DurableHTTP','Restart','Browser')) {
    & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python -ConfigFile $config -TaskId $task
    if ($LASTEXITCODE -ne 0) { throw "STOP: $stage failed." }
}
```

Diagnosis/recovery commands (use the exact `$run` returned above):

```powershell
# Optional initial Run invocation instead of the default auto-cleanup invocation:
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Run -Python $python -Directory $run -KeepEnvironment
if ($LASTEXITCODE -ne 0) { throw 'STOP: preserve failed run for diagnostics.' }

# If interrupted before complete ownership was persisted: read-only recovery.
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Recover -Python $python -Directory $run
if ($LASTEXITCODE -ne 0) { throw 'STOP: ownership unresolved; cleanup remains pending.' }

# Explicit disposal, or resume a journaled interrupted disposal:
& pwsh -NoProfile -File .\scripts\acc01-isolated-owner-validation.ps1 `
    -OwnerRun -Stage Cleanup -Python $python -Directory $run
if ($LASTEXITCODE -ne 0) { throw 'STOP: cleanup pending; never prune/reset retained resources.' }
```

Do not invoke Run twice on the same plan, nor use Recover after completed
disposal. New validation requires a new Plan. Never run Fresh, All, retained
reset, volume deletion or historical migration replay.

## Regression source and limitations

`tests/fp005/test_isolated_validation.py` authors pure state/ownership tests,
runtime envelope denials, fixture lifecycle orchestration with mock connections,
candidate/evidence gating, cleanup evidence/order and frozen integrity checks.
These mocks do not replace the real isolated SQL suite. Existing product and
rollback-only assertions remain present; SourceContracts includes the new tests.

No executable validation result is available. Docker/Windows ACL behavior,
dynamic loopback connectivity with the internal network, migration execution,
PostgreSQL/Memory behavior and failure/recovery paths require Owner validation.
No claim of production isolation certification or future suite implementation.
Future suites reuse ownership/lifecycle/evidence code and provide separate closed
fixture/probe functions; they do not get automatic fixture or product authority.

The exact H02 changed-file inventory and byte identities are in
`docs/acc01-org-source-delta.json`; its self-hash is provided in the handoff reply.
The blocked H01 manifest is archived byte-for-byte at
`docs/acc01-org-ux-r02-r05-h01-source-delta.json`.
