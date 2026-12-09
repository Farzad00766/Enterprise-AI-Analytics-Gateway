# User-only PostgreSQL validation. Never provisions, migrates or starts Docker.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Preflight', 'Integration', 'Regression')]
    [string]$Stage,
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z][a-z0-9-]{0,40}$')]
    [string]$EvidenceTag,
    [switch]$ConfirmDisposableFixtureCleanup,
    [switch]$PreviousEvidenceReviewed
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv-validation\Scripts\python.exe'
$prefix = "docs/slice-05-2-1-user-$EvidenceTag"
function Invoke-Checked([string[]]$Arguments) {
    & $python @Arguments
    if ($LASTEXITCODE -ne 0) { throw 'Stopped; preserve fresh safe evidence' }
}
try {
    Set-Location $root
    if (Test-Path "$prefix-*.json") { throw 'Choose fresh evidence tag' }
    if ($Stage -ne 'Preflight' -and (-not $ConfirmDisposableFixtureCleanup -or -not $PreviousEvidenceReviewed)) {
        throw 'Prior evidence review and explicit disposable cleanup confirmation required'
    }
    Invoke-Checked -Arguments @('scripts/diagnose_slice051.py', '--output', "$prefix-preflight.json")
    if ($Stage -eq 'Preflight') { exit 0 }
    if ($Stage -eq 'Integration') {
        Invoke-Checked -Arguments @('scripts/run_slice0521_tests.py', '--suite', 'integration', '--postgresql', '--output', "$prefix-integration-results.json")
        exit 0
    }
    Invoke-Checked -Arguments @('scripts/run_slice0521_tests.py', '--suite', 'postgresql', '--postgresql', '--output', "$prefix-postgresql-results.json")
    Invoke-Checked -Arguments @('scripts/run_slice0521_tests.py', '--suite', 'all', '--postgresql', '--output', "$prefix-all-results.json")
    Invoke-Checked -Arguments @('scripts/validate_foundation.py', '--require-jsonschema', '--require-openapi', '--output', "$prefix-foundation-results.json")
    exit 0
} catch {
    [Console]::Error.WriteLine('Stopped. Review preconditions and fresh sanitized reports locally; no later step ran.')
    exit 1
}
