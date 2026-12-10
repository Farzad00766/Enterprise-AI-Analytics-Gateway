param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Preflight','Reproduce','Capture-Before','Migrate','Verify','Repeat','Lease','Audit','Postgresql','Combined','Recover-Combined','Capture-After')]
    [string]$Stage,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-z][a-z0-9-]{0,47}$')][string]$Tag,
    [ValidatePattern('^[a-z][a-z0-9-]{0,47}$')][string]$Reviewed,
    [switch]$AuthorizeMigration,
    [switch]$AuthorizeFixtures,
    [switch]$AuthorizeEvidenceRecovery
)
$ErrorActionPreference = 'Stop'
$Python = '.\.venv-validation\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw 'Use the repository root and existing validation environment.' }
$Arguments = @('-B','scripts/audit_lease_validation.py','--stage',$Stage.ToLowerInvariant(),'--tag',$Tag)
if ($Stage -ne 'Preflight') {
    if (-not $Reviewed) { throw 'Reviewed predecessor evidence required.' }
    $Arguments += @('--reviewed',$Reviewed)
}
if ($AuthorizeMigration) { $Arguments += '--authorize-migration' }
if ($AuthorizeFixtures) { $Arguments += '--authorize-fixtures' }
if ($AuthorizeEvidenceRecovery) { $Arguments += '--authorize-evidence-recovery' }
& $Python @Arguments
if ($LASTEXITCODE -ne 0) { throw 'Stage failed. Stop; preserve evidence and private recovery state.' }
