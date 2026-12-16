# Dedicated FP004 harness only. No historical workflow/configuration or destructive reset.
param(
  [ValidateSet('Preflight','Create','Migrate','Verify','Contracts','HttpDurability','Restart','Stop')]
  [string]$Stage = 'Preflight'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$oldPath = $env:PYTHONPATH
$oldOptIn = $env:EAAG_FP004_RUN_POSTGRESQL
try {
  $env:PYTHONPATH = (@(
    'apps/control-plane/src','packages/domain/src','packages/application/src',
    'packages/identity-adapters/src','packages/policy-engine/src','packages/persistence/src'
  ) | ForEach-Object {Join-Path $root $_}) -join [IO.Path]::PathSeparator
  Push-Location $root
  try {
    if ($Stage -eq 'Contracts') {
      $env:EAAG_FP004_RUN_POSTGRESQL = '1'
      & ./.venv-fp004/Scripts/python.exe -B -m unittest discover `
        -s tests/fp004 -p 'test_persistence_contract.py' -v
    } elseif ($Stage -eq 'HttpDurability') {
      & ./.venv-fp004/Scripts/python.exe -B scripts/validate_fp004_persistent.py
    } else {
      & ./.venv-validation/Scripts/python.exe -B scripts/fp004_postgresql.py $Stage.ToLowerInvariant()
    }
    $code = $LASTEXITCODE
    if ($code -ne 0) {throw "FP004 stage $Stage failed, native exit $code; stop without fallback"}
  } finally {Pop-Location}
} finally {
  $env:PYTHONPATH = $oldPath
  $env:EAAG_FP004_RUN_POSTGRESQL = $oldOptIn
}
