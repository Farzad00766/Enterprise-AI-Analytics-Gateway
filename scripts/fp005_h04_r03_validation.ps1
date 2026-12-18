# Owner-only validation at the already-applied fp005_008 ledger; never migrates.
param()
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv-fp005\Scripts\python.exe'
$orchestrator = Join-Path $PSScriptRoot 'fp005_h04_owner_validation.ps1'
& $orchestrator -Phase CandidatePreflight
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -B (Join-Path $PSScriptRoot 'fp005_reconcile_audit_evidence.py') `
  --confirm READ-ONLY-R03-AUDIT-RECONCILE
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
# Snapshot interpretation changed: do not reuse historical SECURITY evidence.
& $orchestrator -Phase RetainedValidation
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output '{"status":"R03_RETAINED_VALIDATION_PASSED_NOT_ACCEPTANCE","nativeExitCode":0}'
exit 0
