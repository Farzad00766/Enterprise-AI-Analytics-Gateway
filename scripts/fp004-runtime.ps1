param(
  [switch]$Bootstrap,
  [ValidateSet('memory','postgresql')][string]$PersistenceProfile = 'memory',
  [int]$PostgreSQLPort,
  [string]$PostgreSQLCredentials,
  [switch]$UseVerifiedTarget,
  [int]$Port = 8765
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$oldPath = $env:PYTHONPATH
try {
  $env:PYTHONPATH = (@(
    'apps/control-plane/src', 'packages/domain/src', 'packages/application/src',
    'packages/identity-adapters/src', 'packages/policy-engine/src', 'packages/persistence/src'
  ) | ForEach-Object { Join-Path $root $_ }) -join [IO.Path]::PathSeparator
  $argsList = @('-B', '-m', 'eaag_control_plane.identity_runtime', '--mode', 'controlled-development',
    '--persistence-profile', $PersistenceProfile, '--port', "$Port")
  $interpreter = Join-Path $root '.venv-fp002/Scripts/python.exe'
  if ($UseVerifiedTarget) {
    if ($PersistenceProfile -ne 'postgresql') { throw 'Verified SQL target requires explicit SQL profile' }
    & (Join-Path $root '.venv-validation/Scripts/python.exe') -B `
      (Join-Path $root 'scripts/fp004_postgresql.py') verify
    if ($LASTEXITCODE -ne 0) { throw 'Dedicated FP004 target verification failed' }
    $target = Get-Content (Join-Path $root '.tools/fp004-target.json') -Raw | ConvertFrom-Json
    $PostgreSQLPort = $target.port
    $PostgreSQLCredentials = Join-Path $target.privateDirectory 'runtime.json'
  }
  if ($PersistenceProfile -eq 'postgresql') {
    $interpreter = Join-Path $root '.venv-fp004/Scripts/python.exe'
    if ($PostgreSQLPort -eq 0 -or -not $PostgreSQLCredentials) {
      throw 'Explicit dedicated PostgreSQL configuration required; no fallback'
    }
    $argsList += @('--postgresql-credentials', $PostgreSQLCredentials)
  }
  if ($PostgreSQLPort -ne 0) {
    $argsList += @('--postgresql-port', "$PostgreSQLPort")
  }
  if ($Bootstrap) { $argsList += '--bootstrap' }
  & $interpreter @argsList
  $code = $LASTEXITCODE
} finally {
  $env:PYTHONPATH = $oldPath
}
exit $code
