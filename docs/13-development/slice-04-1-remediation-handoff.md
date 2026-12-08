# Slice 04.1 targeted remediation — user execution

Run from the repository root in PowerShell, only against the existing verified disposable
synthetic environment. **Do not reset the database/volumes or delete retained credentials.**
Do not rerun the previous handoff: its result filenames are historical failed evidence.
All commands below use fresh paths and refuse to overwrite existing evidence. For a repeat
investigation use fresh numbered filenames, not deletion. No Docker/migration/database tests
have been executed by the coding agent for this remediation.

## 1. Read-only catalog diagnostic before any migration

```powershell
$py = '.\.venv-validation\Scripts\python.exe'
& $py scripts/diagnose_slice041.py --confirm-disposable --output docs/slice-04-1-remediation-diagnostic-before.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: diagnostic failed; do not change grants' }
$catalog = Get-Content docs/slice-04-1-remediation-diagnostic-before.json -Raw | ConvertFrom-Json
if ($catalog.migrationHead -ne 's041_002' -or -not $catalog.sourceDefectPresent) {
    throw 'STOP: actual database does not match the identified unpatched source defect; send diagnostic evidence for review'
}
```

The diagnostic reads only fixed catalog facts (function owner/definer/search-path flags,
schema/column/EXECUTE privileges, role flags, CHECK dependency and Identity RLS flags).
It uses the verified migration login but never assumes another role, runs UPDATE, exports
table data, or modifies a grant. Review that column/schema privileges are true, the disable
owner is `eaag_s041_identity_cap`, coordinator EXECUTE is true, and ordinary runtime EXECUTE
is false. Unexpected owner, unsafe role flags or other missing dependencies => STOP/review.

## 2. Capture the precise safe failure category (expected failing single test)

This test uses the same named-table synthetic fixture cleanup as the original integration
suite. No volume/database reset occurs; do not run while another test process is active.

```powershell
& $py scripts/run_slice041_tests.py --suite postgresql --postgresql --test test_disable_and_last_administrator_protection --diagnostics --output docs/slice-04-1-remediation-diagnostic-reproduction.json
$reproductionExit = $LASTEXITCODE
if ($reproductionExit -ne 1) { throw 'STOP: expected the known pre-correction failure; review evidence before migrating' }
$reproduction = Get-Content docs/slice-04-1-remediation-diagnostic-reproduction.json -Raw | ConvertFrom-Json
$matching = @($reproduction.safeDatabaseDiagnostics | Where-Object {
    $_.sqlstate -eq '42501' -and
    $_.capability -eq 'identity.disable_coordinated' -and
    $_.stage -eq 'identifier-check-function-execute'
})
if ($matching.Count -eq 0) { throw 'STOP: exact failure attribution not established; send both diagnostic files, do not guess grants' }
```

The diagnostic collector preserves sanitized public exceptions. It exports only allowlisted
SQLSTATE/category/stage/capability values, never driver messages, SQL parameters, error
contexts, verifiers, raw tokens, passwords or connection strings. This sequential test is
used for attribution; thread-local captures in race tests are independently validated.

## 3. Apply only the forward corrective candidate and repeat provisioning

Only after steps 1–2 establish the expected defect:

```powershell
& $py scripts/provision_slice041.py --confirm-disposable --output docs/slice-04-1-remediation-migration-results.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: corrective provisioning failed' }
& $py scripts/provision_slice041.py --confirm-disposable --output docs/slice-04-1-remediation-repeat-migration-results.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: repeat provisioning failed' }
& $py scripts/diagnose_slice041.py --confirm-disposable --output docs/slice-04-1-remediation-diagnostic-after.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: post-correction diagnostic failed' }
$after = Get-Content docs/slice-04-1-remediation-diagnostic-after.json -Raw | ConvertFrom-Json
if ($after.migrationHead -ne 's041_003' -or $after.sourceDefectPresent -or
    -not $after.executePrivileges.'eaag_s041_identity_cap -> organization.valid_identifier(text)') {
    throw 'STOP: corrective capability dependency was not established'
}
```

Confirm `existingDataPreserved: true` in both migration files. New migration s041_003 grants
only EXECUTE of the existing identifier predicate to the NOLOGIN Identity capability owner.
It does not replace capabilities/triggers or broaden runtime/table/credential privileges.
s041_001 and s041_002 remain byte-for-byte unchanged. No downgrade/reset is recommended.

## 4. Targeted positive, audit, privilege and negative regression tests

```powershell
& $py scripts/run_slice041_tests.py --suite postgresql --postgresql --test test_identifier_check_dependency_is_granted_only_to_capability_owner --test test_disable_and_last_administrator_protection --test test_audit_failure_rolls_back_identity --test test_ordinary_roles_cannot_invoke_coordinated_disablement --test test_missing_authority_and_stale_version_leave_identity_unchanged --diagnostics --output docs/slice-04-1-remediation-targeted-results.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: targeted regressions failed' }
```

Audit test must observe the disabled principal at audit staging, then verify both principal
and real session revocation rollback using independent reads. Its successful retry verifies
actual session revocation. An early permission denial is not accepted as audit evidence.

## 5. Entire PostgreSQL suite, combined regressions and Foundation

```powershell
& $py scripts/run_slice041_tests.py --suite postgresql --postgresql --output docs/slice-04-1-remediation-postgresql-results.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: PostgreSQL suite failed' }
& $py scripts/run_slice041_tests.py --suite all --postgresql --output docs/slice-04-1-remediation-all-results.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: combined regressions failed' }
& $py scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-04-1-remediation-user-foundation.json
if ($LASTEXITCODE -ne 0) { throw 'STOP: Foundation validation failed' }
```

Review counts, failure/error/skip arrays and exit codes, not only console summaries. All
original 17 coordination/274 combined tests remain; 3 new PostgreSQL and 6 new offline
regressions are added (expected 20/283 when all are discovered, **not an executed result**).
Send all new diagnostic/migration/targeted/full results for review. Keep original failed
reports unchanged. Unexpected skips or privilege/infrastructure failures => stop and investigate.

VAL-006/013/016/017 stay open, ADR-060 stays Proposed, production stays disabled. No commit,
push, Slice05, P1-009 or P1-010 action is authorized by a successful remediation test run.
