# Slice05.1 — user execution handoff

Candidate only; no database execution has occurred in this slice. Start at s041_003 in the
existing marked disposable synthetic database. New forward-only candidate s051_001 adds
read functions/grants/RLS owner-read policies, not tables or data mutations. Production stays
disabled. Do not delete volumes, reset data, downgrade, rotate credentials or rerun historical
provisioners. If baseline/config differs, stop and investigate.

## Preconditions and failure stops

Use the existing Windows validation environment and user-managed running disposable PostgreSQL
container on the existing configured port. No Docker start/reset command is supplied. Keep
.slice02-test/connections.json private; do not print/export its contents. Provisioning verifies
marker/role/revision and preserves existing connection entries. It may add a private context
connection entry and four roles. The marker establishes test identity, not production safety.

**Important:** integration fixtures reuse the existing regression convention: they TRUNCATE
named synthetic Identity, Governance, membership and test-evidence tables (see fixture reset
in tests/integration/coordination/test_coordinated_postgresql.py). Do not run against retained
data you need to preserve. Provisioning preservation checks do not make test fixtures
non-destructive. Confirm this exact fixture scope is acceptable before proceeding.

Run only the PowerShell code blocks. Every external command below stops on nonzero exit;
use fresh filenames on any retry, never overwrite successful or failed evidence.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$ErrorActionPreference = 'Stop'
if ((Read-Host 'Type DISPOSABLE-SYNTHETIC after verifying database and fixture cleanup scope') -cne 'DISPOSABLE-SYNTHETIC') { throw 'Not confirmed' }
if (-not (Test-Path '.\.venv-validation\Scripts\python.exe')) { throw 'Validation interpreter missing' }
if (-not (Test-Path '.\.slice02-test\connections.json')) { throw 'Private existing database configuration missing' }
if (-not (Test-Path '.\.slice02-test\run-counter')) { throw 'Existing regression run counter missing' }
& .\.venv-validation\Scripts\python.exe -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency diagnostic failed' }
# Refresh editable package discovery for new context subpackages; no dependencies acquired.
& .\.venv-validation\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
if ($LASTEXITCODE -ne 0) { throw 'Editable package refresh failed' }
& .\.venv-validation\Scripts\python.exe scripts/provision_slice051.py --confirm-disposable --output docs/slice-05-1-user-migration-results.json
if ($LASTEXITCODE -ne 0) { throw 'Provisioning failed; stop and investigate without reset' }
& .\.venv-validation\Scripts\python.exe scripts/provision_slice051.py --confirm-disposable --output docs/slice-05-1-user-repeat-migration-results.json
if ($LASTEXITCODE -ne 0) { throw 'Repeat provisioning failed' }
```

Required migration evidence: first from s041_003 to s051_001 (or already s051_001 on a verified
retry), repeat s051_001 to itself, existingDataPreserved=true in both. It hashes only the
owned tables from the prior helper; not arbitrary database contents. Never paste passwords,
bearers or connection URLs into issue reports. Failed runner reports withhold raw tracebacks
because driver parameters may contain credential bindings; diagnose locally before exporting.

## Explicit PostgreSQL opt-in

```powershell
& .\.venv-validation\Scripts\python.exe scripts/run_slice051_tests.py --suite postgresql --postgresql --test test_authoritative_positive_and_read_only_snapshot --test test_runtime_cannot_read_credentials_or_mutate_or_assume_owner --test test_capability_acl_schema_and_nested_dependencies --output docs/slice-05-1-user-targeted-results.json
if ($LASTEXITCODE -ne 0) { throw 'Targeted positive/privilege validation failed' }
& .\.venv-validation\Scripts\python.exe scripts/run_slice051_tests.py --suite postgresql --postgresql --output docs/slice-05-1-user-postgresql-results.json
if ($LASTEXITCODE -ne 0) { throw 'Context PostgreSQL suite failed' }
& .\.venv-validation\Scripts\python.exe scripts/run_slice051_tests.py --suite all --postgresql --output docs/slice-05-1-user-all-results.json
if ($LASTEXITCODE -ne 0) { throw 'Combined regression failed' }
& .\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-05-1-user-foundation-results.json
if ($LASTEXITCODE -ne 0) { throw 'Foundation failed' }
```

Counts are discovered, not security proof. Targeted set:3; new context PostgreSQL:19;
combined:342 (217 offline +106 historical PostgreSQL +19 new). Zero unexpected failures,
errors or skips are required, plus every original283 ID. If discovery differs, stop and review
rather than deleting tests. Do not add overlapping targeted/context/all totals. Retain all
outputs, including failed attempts. Foundation must show passed=true, errors=[], warnings=[].
Provide sanitized reports and final revision for review; PostgreSQL pass and isolated slice
acceptance are not currently claimed. No Git stage/commit/push commands are required here.
