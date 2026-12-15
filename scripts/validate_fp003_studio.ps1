$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$logs = Join-Path $root '.tools/validation'
New-Item -ItemType Directory -Force $logs | Out-Null
$results = @()
foreach ($task in @('versions','ci','ls','audit','typecheck','build','build:studio','test')) {
  $log = Join-Path $logs "$($task.Replace(':','-')).txt"
  & pwsh -NoProfile -File "$PSScriptRoot/fp003-node.ps1" -Task $task *> $log
  $code = $LASTEXITCODE
  $results += [PSCustomObject]@{task=$task;exitCode=$code;log=$log;logSha256=(Get-FileHash $log -Algorithm SHA256).Hash.ToLowerInvariant()}
  Write-Output "$task exit=$code"
  if ($code -ne 0) { break }
}
$results | ConvertTo-Json -Depth 10 | Set-Content 'docs/fp003-studio-npm-validation.json' -Encoding utf8
if (@($results | Where-Object exitCode -NE 0).Count) { exit 1 }
& ./.venv-validation/Scripts/python.exe -B scripts/check_import_boundaries.py *> "$logs/architecture.txt"
$architecture = $LASTEXITCODE
& ./.venv-validation/Scripts/python.exe -B scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/fp003-studio-foundation-results.json *> "$logs/foundation.txt"
$foundation = $LASTEXITCODE
Write-Output "architecture exit=$architecture; foundation exit=$foundation"
if ($architecture -ne 0 -or $foundation -ne 0) { exit 1 }
