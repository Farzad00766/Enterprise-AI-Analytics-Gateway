$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$old = $env:PYTHONPATH
$logs = Join-Path $root '.tools/fp004-validation'
New-Item -ItemType Directory -Force $logs | Out-Null
$results = @()
function Check([string]$name, [scriptblock]$command) {
  $log = Join-Path $logs "$name.txt"
  & $command *> $log
  $code = $LASTEXITCODE
  $script:results += [PSCustomObject]@{
    check=$name;exitCode=$code;logSha256=(Get-FileHash $log -Algorithm SHA256).Hash.ToLowerInvariant()
  }
  Write-Output "$name exit=$code"
  if($code -ne 0){Get-Content $log;throw "Validation failed: $name"}
}
try {
  Set-Location $root
  $env:PYTHONPATH = (@(
    'apps/control-plane/src','packages/domain/src','packages/application/src',
    'packages/identity-adapters/src','packages/policy-engine/src','packages/persistence/src'
  ) | ForEach-Object { Join-Path $root $_ }) -join [IO.Path]::PathSeparator
  Check 'identity-backend' { & ./.venv-fp002/Scripts/python.exe -B -m unittest discover -s tests/fp004 -p 'test_*.py' -v }
  Check 'fp002-runtime-unit' { & ./.venv-fp002/Scripts/python.exe -B -m unittest discover -s tests/unit -p 'test_application_runtime.py' -v }
  Check 'fp002-runtime-http' { & ./.venv-fp002/Scripts/python.exe -B -m unittest discover -s tests/integration/runtime -p 'test_runtime_http.py' -v }
  Check 'python-quality' {
    & ./.venv-validation/Scripts/python.exe -B -m ruff check `
      apps/control-plane/src/eaag_control_plane/identity_runtime.py `
      packages/identity-adapters/src/eaag_identity_adapters/controlled.py `
      packages/policy-engine/src/eaag_policy_engine/identity_self.py `
      packages/policy-engine/src/eaag_policy_engine/reference.py tests/fp004 `
      packages/application/src/eaag_application/identity/ports.py `
      packages/application/src/eaag_application/identity/service.py `
      packages/persistence/src/eaag_persistence/fp004_target.py `
      scripts/run_fp004_browser_fixture.py
  }
  foreach($task in @('versions','ls','typecheck','test','build','build:studio')){
    $currentTask=$task
    Check "npm-$($task.Replace(':','-'))" { & pwsh -NoProfile -File scripts/fp003-node.ps1 -Task $currentTask }
  }
  Check 'python-dependency-consistency' { & ./.venv-validation/Scripts/python.exe -B -m pip --isolated --python .venv-fp002 --disable-pip-version-check check }
  Check 'architecture' { & ./.venv-validation/Scripts/python.exe -B scripts/check_import_boundaries.py }
  Check 'identity-openapi' {
    & ./.venv-validation/Scripts/python.exe -B -c "from openapi_spec_validator import validate_url;from pathlib import Path;validate_url(Path('packages/contracts/openapi/controlled-identity.yaml').resolve().as_uri());print('FP004 OpenAPI validation PASS')"
  }
  Check 'foundation' { & ./.venv-validation/Scripts/python.exe -B scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/fp004-foundation-results.json }
} finally {
  $env:PYTHONPATH = $old
  $results | ConvertTo-Json -Depth 10 | Set-Content docs/fp004-validation-results.json -Encoding utf8
}
