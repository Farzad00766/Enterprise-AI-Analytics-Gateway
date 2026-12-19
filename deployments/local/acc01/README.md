# ACC-01 development/demo packaging — Owner-operated only

**DURABLE SOURCE CANDIDATE. NOT production-approved.**
The demo now uses actual PostgreSQL-backed Identity, Policy, management and
mandatory Audit in the existing single application host. Memory remains a
separate explicit compatibility profile only; it is not used by this Compose
topology and is never an automatic fallback.

ACC01-DB-001 and ACC01-DEPLOY-001 are resolved at source level by the bounded
read/issuance capabilities, concrete `PostgreSQLManagementStore`, additive
demo target attestation and Docker profile below. **Owner execution, runtime
validation and acceptance have not been performed by the authoring agent.**
Gate A remains BLOCKED; Production remains DISABLED.

## Topology and boundaries

**Persistent PostgreSQL storage** is task-owned and isolated from retained labs.

- `postgres`: reviewed digest-pinned PostgreSQL image, Linux host networking,
  `listen_addresses=127.0.0.1`, port `55489`, database `eaag_acc01_demo`, task-owned
  persistent volume `<task>_postgres_data`. No automatic migration.
- `migrate` (`migrate` profile): guarded one-shot fresh install. Verifies Docker
  container/volume/image attestation, a fresh empty task-owned database and
  unchanged historical migration hashes, runs the original migration SQL and
  the additive `acc01_001` read lock/projection capabilities in one transaction,
  and writes external `install.json`. It never adopts, resets or destroys data.
- `bootstrap` (`bootstrap` profile): interactive one-shot creation of the configured
  administrator and distinct non-interactive issuer human principal. Passwords
  are prompted, never accepted in argv/env and never printed. Database secrets
  are mounted from Owner-protected files; the application never receives the
  provisioner secret.
- `app`: same-origin product console and protected management API on
  `http://127.0.0.1:8765`. Nonroot, read-only root filesystem, no capabilities,
  no public bind, no Studio assets/paths and no proxy authority.
- PostgreSQL role separation is preserved: Identity `eaag_s03_identity`,
  read capabilities, approval issuer `eaag_fp005_operator` (no execute on
  mutation functions), executor `eaag_fp005_management` and NOLOGIN owners.
  Runtime roles have no direct tenant/Audit table privileges, no role membership
  and no `BYPASSRLS`.
- Linux dependency locks are separate from the accepted Windows locks:

  - `tooling/requirements-acc01-linux.lock`
  - `tooling/requirements-acc01-migrations-linux.lock`

  They pin CPython 3.12 glibc Linux x86_64 wheels with hashes; builds use
  `--require-hashes --only-binary=:all: --no-deps`. No Windows hash is reused
  for a native Unix wheel.

## Owner prerequisites and secret preparation

Owner must review and supply exact digest-pinned Linux image references for
Node, Python 3.12 and PostgreSQL 17.7 in an external configuration file copied
from `demo.env.example`. Use a **fresh** task identifier and external paths;
never point at retained, final or capacity FP005 targets or their data.

Generate fresh synthetic credentials outside the repository with a cryptographic
RNG. Do not paste them into logs, shell history, Git or this template.

```powershell
$secretDir = 'C:\OwnerProtected\acc01-secrets'
$configDir = 'C:\OwnerProtected\acc01-config'
$evidenceDir = 'C:\OwnerProtected\acc01-evidence'
New-Item -ItemType Directory -Force -Path $secretDir,$configDir,$evidenceDir | Out-Null
$task = 'acc01-' + ([guid]::NewGuid().ToString('N'))
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
foreach ($name in 'provisioner_password','identity_password','management_password','operator_password') {
  $bytes = [byte[]]::new(48); $rng.GetBytes($bytes)
  [IO.File]::WriteAllText((Join-Path $secretDir $name), [Convert]::ToHexString($bytes).ToLowerInvariant())
}
$rng.Dispose()
# Write the external env file with reviewed images, $task, cluster/principal IDs,
# `NEXUS_ACC01_SECRETS_DIR`, attestation file in $configDir and evidence directory.
# The cluster ID is supplied by the attestation step after PostgreSQL starts.
```

Create `C:\OwnerProtected\acc01-demo.env` from `demo.env.example`. Explicit
synthetic principal IDs must be lowercase identifiers and distinct (`admin`
and `operator` are examples only). The image values must be approved
`image@sha256:<64 hex>` references. The attestation path must not exist yet;
the evidence directory must be empty for a fresh run. `NEXUS_ACC01_CONFIG_DIR`
must already exist and must not already contain `attestation.json`.
On a Linux host ensure the external evidence directory is readable/writable by
the container UID `10001` (for example, Owner-set ownership `10001:10001` or
equivalent controlled ACLs) because migration evidence is written by the
nonroot migrator, and ensure `attestation.json` is readable by that UID; never
broaden secrets or repository permissions.

Docker Compose v2.40.3-desktop.1 in the Owner environment does not reliably
interpolate the Compose `name` from `--env-file` alone. The Owner validation
script therefore validates and parses the external config and explicitly
overlays **only the 12 allowlisted non-secret configuration variables** into
its child process environment for every Docker Compose subprocess; stale
process-environment values are overwritten, the derived attestation cluster ID
replaces the fresh-run placeholder after attestation, and the prior process
environment is restored on success or failure. Secret file contents are never
read into environment variables. The `Fresh` stage also records
`docker compose ... config --quiet` before building. For manual commands below,
either use the script's `Fresh` stage or explicitly import the same 12 validated
non-secret keys into the current PowerShell process before invoking Compose;
never source arbitrary keys or secret files.

## Owner manual installation commands

These are exact Owner-only commands, not executed results. Linux host
networking is required; Docker Desktop host-network support is not assumed.
Check that ports `8765` and `55489` are free before starting.

```powershell
$config = 'C:\OwnerProtected\acc01-demo.env'
$compose = 'E:\Enterprise AI Gateway\deployments\local\acc01\compose.yaml'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
docker compose --env-file $config -f $compose config
docker compose --env-file $config -f $compose --profile migrate --profile bootstrap build app migrate
docker compose --env-file $config -f $compose up -d postgres
# Wait until postgres health is healthy, then write the fresh attestation:
$task = (Get-Content $config) -match '^NEXUS_DEMO_TASK_ID=' | Select-Object -First 1
$task = $task.Substring($task.IndexOf('=') + 1).Trim()
$configDir = (Get-Content $config) -match '^NEXUS_ACC01_CONFIG_DIR=' | Select-Object -First 1
$configDir = $configDir.Substring($configDir.IndexOf('=') + 1).Trim()
$attPath = Join-Path $configDir 'attestation.json'
& $python scripts/acc01_attest_target.py --task-id $task --output $attPath
# Read the actual cluster ID from the new attestation and update the EXTERNAL
# config file before bootstrap/serve; never use the temporary 0 placeholder.
$cluster = (Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json).clusterId
$updated = (Get-Content -LiteralPath $config) -replace '^NEXUS_DEMO_CLUSTER_ID=.*$', "NEXUS_DEMO_CLUSTER_ID=$cluster"
[IO.File]::WriteAllLines($config, $updated)
docker compose --env-file $config -f $compose --profile migrate run --rm migrate
docker compose --env-file $config -f $compose --profile bootstrap run --rm bootstrap
docker compose --env-file $config -f $compose up -d app
Invoke-WebRequest -NoProxy -Uri 'http://127.0.0.1:8765/api/v1/health/ready'
```

Open `http://127.0.0.1:8765/login` in a browser on the loopback host, sign in
with the interactive administrator password, then use `/organizations` to
create an organization/default workspace, discover authorized resources and
manage permitted resources. Do not use `down -v`, prune, reset, reinitialize,
re-bootstrap or dispose a retained volume. The task-owned volume survives
application/container restart; recovery is fail-closed while PostgreSQL is
unavailable and never switches to Memory.

## Single consolidated Owner validation command

For the existing attested acc01_001 target, use the additive correction workflow,
not Fresh/All:

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Continue -UpgradeMembership -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
```

This runs SourceContracts/Foundation before the guarded acc01_002 membership
EXECUTE grant/ledger transaction, verifies the resulting ACL/revision, writes
fresh upgrade evidence without replacing install.json, verifies/rebuilds only
the application runtime when needed, and resumes the existing fixtures followed
by Restart/outage checks. Bootstrap is forbidden in this continuation. Fresh
installations now end at acc01_002; do not rerun them on the existing volume.

After the external configuration, secrets and fresh task ID are prepared:

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage All -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
```

The workflow executes SourceContracts (new static/composition/console/deployment
guards, impacted security sources and Foundation JSON Schema + OpenAPI checks),
MemoryHTTP compatibility, Console typecheck/tests/build, Fresh installation
(Compose build, PostgreSQL start, attestation, guarded migration, interactive
bootstrap, app startup), DurableHTTP journey/isolation/revocation/stale/audit
evidence, and Restart durability plus PostgreSQL outage/no-fallback recovery.
SourceContracts writes `source-validation.json` only after parsing the actual
pytest JUnit counts and Foundation report, verifies the candidate delta hash and
stops immediately on a SourceContracts or Foundation failure. Probe runs must
also pass their sanitized evidence JSON schema/status/mode checks. The
application image build receives a deterministic `NEXUS_RUNTIME_FINGERPRINT`
derived only from actual runtime/console build inputs (not probes, tests, docs
or candidate manifests) and records it as the
`eaag.acc01.runtime.fingerprint` image label; Owner evidence records expected and
actual fingerprints, image ID, container ID and whether the app was rebuilt,
recreated or already verified. Individual recovery stages are:

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage SourceContracts
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage MemoryHTTP
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Console
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Fresh -ConfigFile 'C:\OwnerProtected\acc01-demo.env'
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage DurableHTTP -ConfigFile 'C:\OwnerProtected\acc01-demo.env'
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Restart -ConfigFile 'C:\OwnerProtected\acc01-demo.env'
```

## Safe continuation of an existing task after bootstrap failure

When Fresh installation already created the task PostgreSQL container, persistent
volume, fresh attestation and guarded `install.json`, do **not** rerun `Fresh`
or `All` and do not reset or destroy the deployment. Use the bounded `Continue`
stage with the exact existing task identity:

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Continue -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
```

`Continue` first runs SourceContracts and verifies the actual
`source-validation.json` status, JUnit/Foundation results and candidate delta
identity; it stops before any runtime operation if that source gate fails. It
then verifies the configured task ID equals `-TaskId`, the task-owned PostgreSQL
container is running/healthy with matching container ID, the task volume
`<task>_postgres_data` and its labels, the existing `attestation.json`
(task/cluster/container/volume/image), and `install.json` (profile/task/
`acc01_001`/`fp005_008` source revision), and records `docker compose config
--quiet`. It recomputes the deterministic application runtime fingerprint and
inspects the configured application image label and image ID as well as the
running task app container label, image identity, project/service and loopback
readiness. Only when the runtime fingerprint differs (including an older image
without the label), the image is rebuilt with `docker compose --profile bootstrap
build app`; no PostgreSQL, migrator or migration image is rebuilt. If the
verified running app already matches the expected fingerprint and image identity,
rebuild and recreate are skipped; otherwise only the task app is recreated with
`docker compose up --no-build --force-recreate --no-deps -d app` from the
verified image. Bootstrap is not rerun by default; the explicit `-RunBootstrap`
switch performs the interactive recovery bootstrap against the existing database
(no migration/reset/credential overwrite) only when needed. The continuation
then runs the bounded resumable DurableHTTP journey followed by Restart/outage
validation, rechecking runtime identity after restart and outage recovery.
The DurableHTTP `resume` mode:
- validates the exact task environment and reuses only validation-owned
  deterministic task-bound organization/workspace fixtures in recognized partial
  states; it rejects conflicting/duplicate/unauthorized fixtures without deleting
  unrelated resources or overwriting credentials;
- skips already completed mutations and continues missing discovery/update/
  lifecycle/isolation/revocation checks; a valid existing final checkpoint is
  verified and never overwritten;
- never runs migrations, resets data, deletes resources or reinitializes the
  database.

Both bootstrap and probe emit only bounded sanitized diagnostics. Backend
persistence/coordination failures log only request correlation ID, stable
operation/stage IDs, an allowlisted category, safe SQLSTATE, transaction outcome
and cleanup-failure classification; raw exceptions, secrets, SQL parameters,
tokens, cookies, connection strings and sensitive data are never emitted. Public
HTTP failures remain canonical and fail closed. Probe output reports stable
`code`, category (`transport_failure`, `authentication_failure`,
`authorization_denial`, `contract_mismatch`, `unexpected_response`,
`persistence_failure`, `validation_assertion`, `input_failure`,
`checkpoint_invalid`, `resume_conflict`), step, operation, method, static route
template, expected/actual status, safe request correlation ID and completed/failed
step summaries. Structured sanitized probe evidence JSON is written to the fresh
per-run evidence folder (`--evidence`) and never includes passwords, tokens,
cookies, authorization headers, raw response bodies, sensitive resource values,
connection strings or raw exceptions. Interactive password input strips terminal
CR/LF (same compatibility correction as bootstrap). The bootstrap implementation
also prints a sanitized state line (`identity_initialized`, `administrator`,
`operator` present/absent) before any prompt or write, safely resumes an
initialized identity with a missing synthetic operator, rejects inconsistent
state and creates the issuer principal as a typed active `Principal`. Failures
preserve the original operation stage/category before cleanup and report primary
and secondary cleanup failures independently; cleanup failures never report
successful bootstrap. A pre-existing `durable-journey.json` checkpoint is never
overwritten. During Restart/outage validation the verified task-owned PostgreSQL
container is restored even if the bounded outage assertion fails. Never run
destructive cleanup or reuse retained labs.

Fresh evidence is retained under the configured external evidence directory
and the validation script's fresh `%LOCALAPPDATA%\Temp\opencode` run folder.
No historical report is overwritten. Owner must review the evidence and
A01–A55 criteria; source/static or mocked-network checks never replace runtime
acceptance. The script refuses to reuse an existing project/volume/attestation
and never removes resources.

See [implementation handoff](../../../docs/13-development/acc01-implementation-handoff.md).
