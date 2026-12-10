param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Preflight','Provision','Verify','Repeat','Capture','Integration','Postgresql','Combined')]
    [string]$Stage,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-z][a-z0-9-]{0,47}$')][string]$Tag,
    [ValidatePattern('^[a-z][a-z0-9-]{0,47}$')][string]$Reviewed,
    [ValidatePattern('^[a-z][a-z0-9-]{0,47}$')][string]$DatabaseEvidence,
    [switch]$AuthorizeMigration,
    [switch]$AuthorizeFixtures
)
$ErrorActionPreference = 'Stop'
$Python = '.\.venv-validation\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw 'Run from the repository root with the existing validation environment.' }
function Invoke-Checked([string[]]$Arguments) {
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) { throw 'Validation stage failed. Stop; preserve evidence and review locally.' }
}
if ($Stage -in @('Preflight','Provision','Verify','Repeat','Capture')) {
    $Arguments = @('scripts/audit_validation.py','--stage',$Stage.ToLowerInvariant(),'--tag',$Tag)
    if ($Stage -ne 'Preflight') {
        if (-not $Reviewed) { throw 'Explicit reviewed preceding evidence tag required.' }
        $Arguments += @('--reviewed',$Reviewed)
    }
    if ($Stage -in @('Provision','Repeat')) {
        if (-not ($AuthorizeMigration -and $AuthorizeFixtures)) {
            throw 'Explicit candidate migration and synthetic fixture setup authorization required.'
        }
        $Arguments += @('--authorize-migration','--authorize-fixtures')
    }
    Invoke-Checked $Arguments
    return
}
if (-not ($AuthorizeFixtures -and $DatabaseEvidence)) {
    throw 'Explicit fixture mutation consent and reviewed database verification tag required.'
}
if ($Stage -ne 'Integration') {
    if (-not $Reviewed) { throw 'Reviewed preceding execution evidence tag required.' }
    $Previous = Get-Content -Raw -LiteralPath "docs/slice-06-2-user-$Reviewed.json" | ConvertFrom-Json
    $ExpectedSuite = if ($Stage -eq 'Postgresql') { '--suite integration' } else { '--suite postgresql' }
    if ($Previous.exitCode -ne 0 -or $Previous.testsRun -le 0 -or
        $Previous.errors.Count -ne 0 -or $Previous.failures.Count -ne 0 -or
        $Previous.skipped.Count -ne 0 -or -not $Previous.command.Contains($ExpectedSuite)) {
        throw 'Preceding execution evidence does not authorize this stage.'
    }
}
$Suite = switch ($Stage) { 'Integration' {'integration'} 'Postgresql' {'postgresql'} 'Combined' {'all'} }
Invoke-Checked -Arguments @('scripts/run_slice06_tests.py','--suite',$Suite,'--postgresql',
    '--authorize-fixtures','--reviewed',$DatabaseEvidence,'--output',"docs/slice-06-2-user-$Tag.json")
if ($Stage -eq 'Combined') {
    $Foundation = "docs/slice-06-2-user-$Tag-foundation.json"
    if (Test-Path $Foundation) { throw 'Foundation evidence already exists; choose a fresh tag.' }
    Invoke-Checked -Arguments @('scripts/validate_foundation.py','--require-jsonschema','--require-openapi',
        '--output',$Foundation)
}
