param(
  [Parameter(Mandatory=$true)]
  [ValidateSet('versions','ci','dev','studio','typecheck','build','build:studio','test','audit','ls')]
  [string]$Task,
  [string]$TestJsonReport
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$homeDir = Join-Path $root '.tools/node-v26.15.0-verified'
$node = Join-Path $homeDir 'node.exe'
$npm = Join-Path $homeDir 'node_modules/npm/bin/npm-cli.js'
if (-not (Test-Path $node) -or -not (Test-Path $npm)) {
  throw 'Reviewed local toolchain missing. Run scripts/setup-fp003-node.ps1; no system fallback is allowed.'
}
if ((Get-FileHash $node -Algorithm SHA256).Hash.ToLowerInvariant() -ne '833569f1bb586ea2e7547383f02b5f1fc3fb70fd9204399c40625603c3794588') { throw 'Node integrity mismatch' }
if ((Get-FileHash $npm -Algorithm SHA256).Hash.ToLowerInvariant() -ne '3ce7cba6f5128dd5f54c98b6a5036b0f850496878cc2e21044b675fe3c594e3e') { throw 'npm CLI integrity mismatch' }
$oldPath = $env:PATH
$oldLocation = Get-Location
try {
  # Process-local only. npm-run children resolve the same reviewed node.exe.
  $env:PATH = "$homeDir;$oldPath"
  Set-Location $root
  if ($Task -eq 'versions') {
    & $node -p 'JSON.stringify({execPath:process.execPath,version:process.version,arch:process.arch,lts:process.release.lts})'
    & $node $npm --version
    & $node $npm run toolchain:info
  } elseif ($Task -eq 'ci') {
    & $node $npm ci --ignore-scripts
  } elseif ($Task -eq 'audit') {
    & $node $npm audit --json
  } elseif ($Task -eq 'ls') {
    & $node $npm ls --all
  } elseif ($Task -eq 'test' -and -not [string]::IsNullOrWhiteSpace($TestJsonReport)) {
    & $node $npm run test -- --reporter=default --reporter=json "--outputFile.json=$TestJsonReport"
  } else {
    & $node $npm run $Task
  }
  $result = $LASTEXITCODE
} finally {
  $env:PATH = $oldPath
  Set-Location $oldLocation
}
exit $result
