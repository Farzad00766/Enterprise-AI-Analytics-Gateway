# Owner-only ordered preflights. Never advances a migration.
param()
$ErrorActionPreference = 'Stop'
$orchestrator = Join-Path $PSScriptRoot 'fp005_h04_owner_validation.ps1'
foreach ($phase in @('CandidatePreflight', 'RetainedMigrationPreflight')) {
  & $orchestrator -Phase $phase
  $code = $LASTEXITCODE
  if ($code -ne 0) {
    Write-Output ('{"status":"PREFLIGHT_SEQUENCE_FAILED","phase":"' + $phase +
      '","nativeExitCode":' + $code + '}')
    exit $code
  }
}
Write-Output '{"status":"ALL_PREFLIGHT_PHASES_PASSED","nativeExitCode":0}'
exit 0
