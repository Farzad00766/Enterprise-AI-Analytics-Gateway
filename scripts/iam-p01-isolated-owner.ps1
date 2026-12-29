# Owner-operated VAL-AD-001 IAM P01 integrated isolated lifecycle workflow.
# No credentials are printed or passed as command arguments; stop on any failure.
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Preflight','Prepare','Upgrade','InspectEnrollment','AuthorizationCatalog','SQLRegression','AuditReview','PostgreSQL','Start','DurableHTTP','Restart','RestartValidation','Browser','Seal','Cleanup','RecoverCleanupBinding')]
    [string]$Stage,
    [Parameter(Mandatory=$true)][switch]$OwnerRun,
    [string]$Directory,
    [string]$Image,
    [ValidateSet('acc01_006','acc01_007')][string]$UpgradeFrom = 'acc01_007',
    [string]$ApprovedAuditBodySha256,
    [string]$ApprovedAuthorizationBodiesSha256,
    [long]$ApprovedMaxDatabaseBytes = 0,
    [string]$BrowserExecutable,
    [string]$ConsoleDirectory,
    [string]$OrganizationId,
    [string]$AdmittedSubject,
    [string]$Python = (Join-Path $PSScriptRoot '..\.venv-fp005\Scripts\python.exe')
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if (-not $OwnerRun) { throw 'OwnerRun required; no stage executed.' }
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $root 'scripts\iam-p01-output-contract.ps1')
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$owner = Join-Path $root 'scripts\iam_p01_isolated_owner.py'
$runtime = Join-Path $root 'scripts\iam_p01_isolated_runtime.py'
$runner = Join-Path $root 'scripts\acc01-iam-p01-owner-validation.ps1'
$oldPath = $env:PYTHONPATH

function Assert-SafeEvidenceDirectory {
    param([string]$Path)
    $full = [IO.Path]::GetFullPath($Path)
    $allowed = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Temp\opencode')) + [IO.Path]::DirectorySeparatorChar
    if (-not $full.StartsWith($allowed, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'External evidence directory is outside the approved temporary root.'
    }
    $item = Get-Item -LiteralPath $full -Force
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'External evidence directory ownership/path invalid.'
    }
    $node = $item
    while ($null -ne $node) {
        if (($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'External evidence path contains a reparse point.'
        }
        if ($node.FullName.TrimEnd('\','/') -ieq $allowed.TrimEnd('\','/')) { break }
        $node = $node.Parent
    }
    return $full
}

function Invoke-RunnerStage {
    param([string]$StageName,[string[]]$Arguments,[string[]]$EvidenceFiles)
    try {
        $capture = Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $runner `
            -StageName $StageName -Arguments $Arguments
    } catch {
        $data = $_.Exception.Data
        if (($null -eq $data -or -not $data.Contains('stage')) -and
            $null -ne $_.Exception.InnerException -and $null -ne $_.Exception.InnerException.Data) {
            $data = $_.Exception.InnerException.Data
        }
        $evidenceDirectory = $null
        if ($null -ne $data -and $data.Contains('evidenceDirectory')) {
            $evidenceDirectory = [string]$data['evidenceDirectory']
        }
        $reportSha256 = $null
        if ($null -ne $data -and $data.Contains('reportSha256')) {
            $reportSha256 = [string]$data['reportSha256']
        }
        $reportPresent = ($null -ne $data -and $data.Contains('reportPresent') -and
            [bool]$data['reportPresent'])
        $diagnosticsPath = $null
        if ($null -ne $data -and $data.Contains('diagnosticsPath')) {
            $diagnosticsPath = [string]$data['diagnosticsPath']
        }
        $diagnosticsSha256 = $null
        if ($null -ne $data -and $data.Contains('diagnosticsSha256')) {
            $diagnosticsSha256 = [string]$data['diagnosticsSha256']
        }
        $diagnosticsPresent = ($null -ne $data -and $data.Contains('diagnosticsPresent') -and
            [bool]$data['diagnosticsPresent'])
        $diagnosticsExpected = ($StageName -in @('PostgreSQL', 'Browser'))
        $exitCode = 1
        if ($null -ne $data -and $data.Contains('exitCode') -and $null -ne $data['exitCode']) {
            try { $exitCode = [int]$data['exitCode'] } catch { $exitCode = 1 }
        }
        $evidenceMissing = $true
        if ($null -ne $data -and $data.Contains('evidenceMissing')) {
            $evidenceMissing = [bool]$data['evidenceMissing']
        }
        $record = [ordered]@{
            schemaVersion = 'iam-p01-h08-failed-stage-evidence-v1'
            stage = $StageName
            exitCode = $exitCode
            evidenceDirectory = if ([string]::IsNullOrWhiteSpace($evidenceDirectory)) {
                $null
            } else {
                Resolve-ApprovedEvidenceDirectory $evidenceDirectory
            }
            reportPresent = [bool]$reportPresent
            reportSha256 = if ([string]::IsNullOrWhiteSpace($reportSha256)) { $null } else { $reportSha256 }
            diagnosticsExpected = [bool]$diagnosticsExpected
            diagnosticsPresent = [bool]$diagnosticsPresent
            diagnosticsPath = if ([string]::IsNullOrWhiteSpace($diagnosticsPath)) { $null } else { $diagnosticsPath }
            diagnosticsSha256 = if ([string]::IsNullOrWhiteSpace($diagnosticsSha256)) { $null } else { $diagnosticsSha256 }
            evidenceMissing = [bool]$evidenceMissing
        }
        try {
            $ownershipPath = Join-Path $runDirectory 'ownership.json'
            $runId = $null
            if (Test-Path -LiteralPath $ownershipPath -PathType Leaf) {
                $ownershipItem = Get-Item -LiteralPath $ownershipPath -Force
                if (-not $ownershipItem.PSIsContainer -and
                    ($ownershipItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) {
                    $runId = [string](Get-Content -LiteralPath $ownershipPath -Raw | ConvertFrom-Json).runId
                }
            }
            $journalPath = Join-Path $runDirectory 'stage-failure-evidence.json'
            $failures = [Collections.Generic.List[object]]::new()
            if (Test-Path -LiteralPath $journalPath -PathType Leaf) {
                $journalItem = Get-Item -LiteralPath $journalPath -Force
                if (-not $journalItem.PSIsContainer -and
                    ($journalItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) {
                    $existing = Get-Content -LiteralPath $journalPath -Raw | ConvertFrom-Json
                    if ($existing.schemaVersion -ceq 'iam-p01-h08-failed-stage-evidence-journal-v1') {
                        foreach ($entry in @($existing.failures)) { $failures.Add($entry) }
                    }
                }
            }
            $failures.Add($record)
            [ordered]@{
                schemaVersion = 'iam-p01-h08-failed-stage-evidence-journal-v1'
                runId = $runId
                failures = @($failures.ToArray())
            } | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $journalPath -Encoding utf8NoBOM
        } catch {
            [Console]::Error.WriteLine('Failed to persist stage failure evidence journal.')
        }
        # Human-readable diagnostics remain on stderr; stdout stays reserved for
        # the single strict JSON evidence document on successful stages.
        [Console]::Error.WriteLine('Stage failure evidence: ' +
            ($record | ConvertTo-Json -Compress -Depth 6))
        throw
    }
    $evidenceDir = Assert-SafeEvidenceDirectory $capture.EvidenceDirectory
    $files = [Collections.Generic.List[object]]::new()
    foreach ($name in @('report.json') + $EvidenceFiles) {
        $path = Join-Path $evidenceDir $name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            if ($name -eq 'report.json') { throw ('Owner validation report missing for ' + $StageName) }
            continue
        }
        $file = Get-Item -LiteralPath $path -Force
        if ($file.PSIsContainer -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw ('Unsafe evidence file for ' + $StageName)
        }
        $files.Add([ordered]@{ name=$name; bytes=$file.Length
            sha256=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() })
    }
    $registryPath = Join-Path $runDirectory 'external-evidence.json'
    $entries = [Collections.Generic.List[object]]::new()
    if (Test-Path -LiteralPath $registryPath -PathType Leaf) {
        foreach ($entry in @(Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json)) { $entries.Add($entry) }
    }
    $replacement = [ordered]@{
        stage=$StageName; directory=$evidenceDir; files=@($files.ToArray())
    }
    $updated = @($entries.ToArray() | Where-Object { $_.stage -ne $StageName }) + @($replacement)
    $updated | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $registryPath -Encoding utf8NoBOM
    Write-Output ('Stage passed: ' + $StageName + '; external evidence: ' + $evidenceDir)
}

try {
    $env:PYTHONPATH = @('packages/domain/src','packages/application/src','packages/persistence/src',
        'packages/identity-adapters/src','packages/policy-engine/src','apps/control-plane/src','scripts'
    ) | ForEach-Object { Join-Path $root $_ } | Join-String -Separator ([IO.Path]::PathSeparator)
    if ($Stage -eq 'Preflight') {
        if ([string]::IsNullOrWhiteSpace($Directory) -or [string]::IsNullOrWhiteSpace($Image)) {
            throw 'Preflight requires private parent Directory and pinned Postgres image.'
        }
        & $Python $owner --owner-run --action preflight --directory $Directory --image $Image
        if ($LASTEXITCODE -ne 0) { throw 'Isolated preflight rejected a static prerequisite.' }
        return
    }
    if ($Stage -eq 'Prepare') {
        if ([string]::IsNullOrWhiteSpace($Directory) -or [string]::IsNullOrWhiteSpace($Image)) {
            throw 'Fresh private parent Directory and reviewed Postgres image required.'
        }
        $parent = [IO.Path]::GetFullPath($Directory)
        if (-not (Test-Path -LiteralPath $parent -PathType Container) -or @(Get-ChildItem -LiteralPath $parent -Force).Count -ne 0) {
            throw 'Prepare requires an empty existing private parent directory.'
        }
        $runDirectory = & $Python $owner --owner-run --action plan --directory $parent --image $Image
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($runDirectory)) { throw 'Isolated plan failed.' }
        $runDirectory = $runDirectory.Trim()
        Write-Output ('Isolated run directory: ' + $runDirectory)
        & $Python $owner --owner-run --action prepare --directory $runDirectory --image $Image
        if ($LASTEXITCODE -ne 0) {
            throw ('Isolated prepare failed; preserve run directory; inspect preparation-diagnostics.json before any recovery: ' + $runDirectory)
        }
        Write-Output ('Isolated prepare complete: ' + $runDirectory)
        return
    }
    if ($Stage -eq 'Upgrade') {
        if ([string]::IsNullOrWhiteSpace($Directory) -or [string]::IsNullOrWhiteSpace($Image)) {
            throw 'Fresh private parent Directory and reviewed Postgres image required.'
        }
        $parent = [IO.Path]::GetFullPath($Directory)
        if (-not (Test-Path -LiteralPath $parent -PathType Container) -or @(Get-ChildItem -LiteralPath $parent -Force).Count -ne 0) {
            throw 'Upgrade requires an empty existing private parent directory.'
        }
        $runDirectory = & $Python $owner --owner-run --action plan --directory $parent --image $Image
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($runDirectory)) { throw 'Isolated 006 plan failed.' }
        $runDirectory = $runDirectory.Trim()
        Write-Output ('Isolated run directory: ' + $runDirectory)
        $baselineAction = if ($UpgradeFrom -eq 'acc01_006') { 'prepare-006' } else { 'prepare-007' }
        & $Python $owner --owner-run --action $baselineAction --directory $runDirectory --image $Image
        if ($LASTEXITCODE -ne 0) { throw ('Isolated predecessor prepare failed; preserve run directory: ' + $runDirectory) }
        & $Python $owner --owner-run --action upgrade --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw ('Isolated successor-chain upgrade failed; preserve run directory: ' + $runDirectory) }
        Write-Output ('Isolated upgrade complete: ' + $runDirectory)
        return
    }
    if ([string]::IsNullOrWhiteSpace($Directory)) { throw 'Run Directory required.' }
    $runDirectory = [IO.Path]::GetFullPath($Directory)
    $attestationPath = Join-Path $runDirectory 'attestation.json'
    $credentials = Join-Path $runDirectory 'credentials'
    $fixturesPath = Join-Path $runDirectory 'fixtures.json'
    $runtimeStatePath = Join-Path $runDirectory 'runtime-process.json'
    $fixture = $null
    $passwordFile = $null
    if ($Stage -in @('Start','DurableHTTP','Browser')) {
        if (-not (Test-Path -LiteralPath $fixturesPath -PathType Leaf)) { throw 'Prepared fixture metadata missing.' }
        $fixture = Get-Content -LiteralPath $fixturesPath -Raw | ConvertFrom-Json
        $passwordFile = Join-Path $runDirectory $fixture.actorPasswordFile
    }
    function Assert-RuntimeReady {
        if (-not (Test-Path -LiteralPath $attestationPath -PathType Leaf) -or
            -not (Test-Path -LiteralPath $runtimeStatePath -PathType Leaf)) {
            throw 'Isolated attestation/runtime state missing.'
        }
        $att = Get-Content -LiteralPath $attestationPath -Raw | ConvertFrom-Json
        $state = Get-Content -LiteralPath $runtimeStatePath -Raw | ConvertFrom-Json
        if ($state.running -ne $true -or -not $state.port -or
            $state.taskId -cne $att.taskId -or $state.database -cne $att.database -or
            $state.marker -cne $att.marker -or $state.revision -cne $att.revision) {
            throw 'Runtime process binding does not match the isolated attestation.'
        }
        & $Python $runtime --owner-run --action ready --directory $runDirectory | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Isolated runtime readiness verification failed.' }
        return [int]$state.port
    }
    if ($Stage -eq 'InspectEnrollment') {
        & $Python -B (Join-Path $root 'scripts\iam_p01_h07_enrollment_inspect.py') --owner-run --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw 'Read-only enrollment inspection failed; preserve H06 target.' }
    } elseif ($Stage -eq 'RecoverCleanupBinding') {
        & $Python $owner --owner-run --action recover-cleanup-binding --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw 'Cleanup-only resource binding refused; preserve resources.' }
    } elseif ($Stage -eq 'AuthorizationCatalog') {
        # H08/010: capture the sanitized per-check diagnostic evidence path and
        # integrity hash BEFORE terminating, so a failed cycle preserves it.
        $catalogDiagnostics = Join-Path $runDirectory 'authorization-catalog-diagnostics.json'
        & $Python (Join-Path $root 'scripts\iam_p01_authorization_contracts.py') --owner-run --directory $runDirectory
        $catalogCode = $LASTEXITCODE
        if (Test-Path -LiteralPath $catalogDiagnostics -PathType Leaf) {
            $diagnosticsItem = Get-Item -LiteralPath $catalogDiagnostics -Force
            if ($diagnosticsItem.PSIsContainer -or
                ($diagnosticsItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Authorization catalog diagnostics path is not a regular file.'
            }
            # stderr is separate from the machine-readable stdout JSON contract.
            [Console]::Error.WriteLine('AuthorizationCatalog diagnostics: ' + $catalogDiagnostics +
                ' sha256=' + (Get-FileHash -LiteralPath $catalogDiagnostics -Algorithm SHA256).Hash.ToLowerInvariant())
        }
        if ($catalogCode -ne 0) {
            throw 'IAM 008 authorization catalog contract failed; preserve target and diagnostics evidence.'
        }
    } elseif ($Stage -eq 'SQLRegression') {
        & $Python (Join-Path $root 'scripts\iam_p01_h06_sql_validation.py') --owner-run --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw 'H06 SQL parser/capability regression failed; preserve target.' }
    } elseif ($Stage -eq 'AuditReview') {
        & $Python $owner --owner-run --action audit-review --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw 'Audit review failed.' }
        Write-Output 'Review audit-review.json; supply Owner-approved hash/database bound explicitly to PostgreSQL stage.'
    } elseif ($Stage -eq 'PostgreSQL') {
        if ([string]::IsNullOrWhiteSpace($ApprovedAuditBodySha256) -or
            [string]::IsNullOrWhiteSpace($ApprovedAuthorizationBodiesSha256) -or $ApprovedMaxDatabaseBytes -lt 1) {
            throw 'Explicit Owner-approved Audit body hash and database bound required.'
        }
        $pgArgs = @('-OwnerRun','-Stage','PostgreSQL','-Attestation',$attestationPath,'-Secrets',$credentials,
            '-Python',$Python,'-ApprovedAuditBodySha256',$ApprovedAuditBodySha256,
            '-ApprovedAuthorizationBodiesSha256',$ApprovedAuthorizationBodiesSha256,
            '-ApprovedMaxDatabaseBytes',[string]$ApprovedMaxDatabaseBytes)
        Invoke-RunnerStage -StageName 'PostgreSQL' -Arguments $pgArgs -EvidenceFiles @('postgresql-validation.json')
    } elseif ($Stage -eq 'Start') {
        $startArgs = @('--owner-run','--action','start','--directory',$runDirectory,
            '--operator',$fixture.operatorId,'--initial-administrator',$fixture.initialAdministratorId)
        if (-not [string]::IsNullOrWhiteSpace($ConsoleDirectory)) { $startArgs += @('--console-directory',$ConsoleDirectory) }
        & $Python $runtime @startArgs
        if ($LASTEXITCODE -ne 0) { throw 'Isolated runtime start failed; preserve evidence and use Cleanup.' }
    } elseif ($Stage -eq 'Restart') {
        # Pre-restart readiness only. The single actual restart is performed by
        # RestartValidation between its pre-restart mutations and post checks.
        Assert-RuntimeReady | Out-Null
        Write-Output 'Pre-restart readiness verified; run RestartValidation for the single evidence-bound restart.'
    } elseif ($Stage -eq 'RestartValidation') {
        & $Python (Join-Path $root 'scripts\iam_p01_restart_validation.py') --owner-run --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw 'Post-restart persistence validation failed.' }
    } elseif ($Stage -in @('DurableHTTP','Browser')) {
        $runtimePort = Assert-RuntimeReady
        $runtimeUrl = 'http://127.0.0.1:' + $runtimePort
        if ($Stage -eq 'DurableHTTP') {
            $probeArgs = @('-OwnerRun','-Stage','DurableHTTP','-Python',$Python,
                '-BaseUrl',$runtimeUrl,'-Account',$fixture.actorId,'-PasswordFile',$passwordFile)
            if (-not [string]::IsNullOrWhiteSpace($OrganizationId)) { $probeArgs += @('-OrganizationId',$OrganizationId) }
            if (-not [string]::IsNullOrWhiteSpace($AdmittedSubject)) { $probeArgs += @('-AdmittedSubject',$AdmittedSubject) }
            Invoke-RunnerStage -StageName 'DurableHTTP' -Arguments $probeArgs -EvidenceFiles @('durable-http.json')
        } else {
            if ([string]::IsNullOrWhiteSpace($BrowserExecutable)) { throw 'Explicit reviewed browser executable required.' }
            $browserRuntimeState = Get-Content -LiteralPath $runtimeStatePath -Raw | ConvertFrom-Json
            if ([string]::IsNullOrWhiteSpace([string]$browserRuntimeState.consoleDirectory) -or
                -not (Test-Path -LiteralPath (Join-Path ([string]$browserRuntimeState.consoleDirectory) 'index.html') -PathType Leaf)) {
                throw 'Browser validation requires runtime started with a built Frontend serving directory.'
            }
            $ownershipPath = Join-Path $runDirectory 'ownership.json'
            if (-not (Test-Path -LiteralPath $ownershipPath -PathType Leaf)) {
                throw 'Run ownership checkpoint missing for Browser validation.'
            }
            $browserOwned = Get-Content -LiteralPath $ownershipPath -Raw | ConvertFrom-Json
            if ([string]$browserOwned.runId -cne (Split-Path -Leaf $runDirectory) -or
                [string]$browserOwned.runId -cnotmatch '^nexus-val-[a-f0-9]{32}$' -or
                [string]$browserOwned.candidateSha256 -cnotmatch '^[a-f0-9]{64}$') {
                throw 'Run ownership/candidate binding is incomplete for Browser validation.'
            }
            $browserArgs = @('-OwnerRun','-Stage','Browser','-Python',$Python,'-BaseUrl',$runtimeUrl,
                '-Account',$fixture.actorId,'-PasswordFile',$passwordFile,'-BrowserExecutable',$BrowserExecutable,
                '-RunId',$browserOwned.runId,'-CandidateSha256',$browserOwned.candidateSha256)
            Invoke-RunnerStage -StageName 'Browser' -Arguments $browserArgs -EvidenceFiles @('browser-journeys.json')
        }
    } elseif ($Stage -eq 'Seal') {
        Assert-RuntimeReady | Out-Null
        $owned = Get-Content -LiteralPath (Join-Path $runDirectory 'ownership.json') -Raw | ConvertFrom-Json
        foreach ($name in @('authorization-contracts.json','permission-validation.json',
                            'audit-review.json','restart-validation.json','h08-validation-stages.json')) {
            $requiredPath = Join-Path $runDirectory $name
            $requiredFile = Get-Item -LiteralPath $requiredPath -Force
            if ($requiredFile.PSIsContainer -or ($requiredFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw ('Regular required evidence missing: ' + $name)
            }
        }
        $contracts = Get-Content -LiteralPath (Join-Path $runDirectory 'authorization-contracts.json') -Raw | ConvertFrom-Json
        $permission = Get-Content -LiteralPath (Join-Path $runDirectory 'permission-validation.json') -Raw | ConvertFrom-Json
        foreach ($document in @($contracts,$permission)) {
            if ($document.passed -ne $true -or $document.runId -cne $owned.runId -or
                $document.candidateSha256 -cne $owned.candidateSha256 -or $document.revision -cne 'acc01_008') {
                throw 'Required catalog/SQL evidence is not current-run bound.'
            }
        }
        $restart = Get-Content -LiteralPath (Join-Path $runDirectory 'restart-validation.json') -Raw | ConvertFrom-Json
        $journal = Get-Content -LiteralPath (Join-Path $runDirectory 'h08-validation-stages.json') -Raw | ConvertFrom-Json
        if ($restart.status -cne 'passed' -or $restart.taskId -cne $owned.runId -or
            $restart.clusterId -cne $owned.clusterId -or
            $journal.schemaVersion -cne 'iam-p01-h08-pre-seal-stages-v1' -or
            $journal.status -cne 'selected-pre-seal-stages-passed' -or
            $journal.runId -cne $owned.runId -or $journal.candidateSha256 -cne $owned.candidateSha256 -or
            @($journal.stages | Where-Object { $_.exitCode -ne 0 }).Count -ne 0) {
            throw 'Restart or pre-seal stage evidence is incomplete or bound to another run.'
        }
        $topLevelAllowed = @('ownership.json','attestation.json','fixtures.json','audit-review.json',
            'runtime-process.json','runtime-process.log','restart-validation.json','external-evidence.json',
            'preparation-diagnostics.json','upgrade-diagnostics.json','permission-validation.json',
            'authorization-contracts.json','authorization-catalog-diagnostics.json',
            'h08-validation-stages.json')
        $manifest = [Collections.Generic.List[object]]::new()
        foreach ($name in $topLevelAllowed) {
            $path = Join-Path $runDirectory $name
            if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }
            $item = Get-Item -LiteralPath $path -Force
            if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw ('Unsafe top-level evidence file: ' + $name)
            }
            # runtime-process.log is held open by the running isolated process.
            # Read it with share flags so sealing does not mutate or stop the
            # attested runtime and Windows does not deny the read.
            $sealStream = [IO.File]::Open($item.FullName, [IO.FileMode]::Open,
                [IO.FileAccess]::Read,
                ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try {
                $sealHasher = [Security.Cryptography.SHA256]::Create()
                try {
                    $sealDigest = -join ($sealHasher.ComputeHash($sealStream) |
                        ForEach-Object { $_.ToString('x2') })
                } finally { $sealHasher.Dispose() }
                $sealBytes = [long]$sealStream.Length
            } finally { $sealStream.Dispose() }
            $manifest.Add([ordered]@{ source='run-directory'; name=$name; bytes=$sealBytes
                sha256=$sealDigest })
        }
        $registryPath = Join-Path $runDirectory 'external-evidence.json'
        if (-not (Test-Path -LiteralPath $registryPath -PathType Leaf)) {
            throw 'External PostgreSQL/HTTP/Browser evidence registry missing.'
        }
        $registry = @(Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json)
        $expectedStageFiles = @{
            PostgreSQL='postgresql-validation.json'
            DurableHTTP='durable-http.json'
            Browser='browser-journeys.json'
        }
        if ($registry.Count -ne 3 -or
            @($registry | Select-Object -ExpandProperty stage -Unique).Count -ne 3) {
            throw 'Exactly one PostgreSQL, DurableHTTP and Browser evidence set is required.'
        }
        foreach ($entry in $registry) {
            if (-not $expectedStageFiles.ContainsKey([string]$entry.stage)) {
                throw 'Unexpected external evidence stage.'
            }
            $allowedNames = @('report.json',$expectedStageFiles[[string]$entry.stage])
            if (@($entry.files).Count -ne 2 -or
                @($entry.files | Select-Object -ExpandProperty name -Unique).Count -ne 2) {
                throw 'Complete report and behavioral artifact required for each external stage.'
            }
            $dir = Assert-SafeEvidenceDirectory ([string]$entry.directory)
            foreach ($file in @($entry.files)) {
                if ([string]$file.name -cnotin $allowedNames) {
                    throw 'Unexpected external evidence filename; credentials and path traversal excluded.'
                }
                $path = Join-Path $dir ([string]$file.name)
                $item = Get-Item -LiteralPath $path -Force
                if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                    $item.Length -ne $file.bytes -or
                    (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne [string]$file.sha256) {
                    throw ('External evidence hash/path mismatch: ' + $entry.stage + '/' + $file.name)
                }
                $document = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
                if ($document.status -cne 'passed') { throw 'Failed external evidence cannot be sealed.' }
                if ($file.name -ceq 'report.json' -and
                    ($document.stage -cne $entry.stage -or
                     $document.sourceInventorySha256 -cne $owned.candidateSha256)) {
                    throw 'External stage report is not current-candidate bound.'
                }
                if ($file.name -ceq 'postgresql-validation.json' -and
                    ($document.taskId -cne $owned.runId -or $document.clusterId -cne $owned.clusterId -or
                     $document.revision -cne 'acc01_008')) {
                    throw 'PostgreSQL behavioral evidence is not current-run bound.'
                }
                $manifest.Add([ordered]@{ source='external'; stage=[string]$entry.stage;
                    directory=$dir; name=[string]$file.name; bytes=$item.Length; sha256=[string]$file.sha256 })
            }
        }
        $sealed = [ordered]@{
            schemaVersion='iam-p01-isolated-sealed-evidence-v2'
            runDirectory=$runDirectory
            files=@($manifest.ToArray())
            secretExclusion=[ordered]@{ credentialsDirectoryExcluded=$true
                credentialFilesExcluded=$true; cookiesTokensPasswordsIncluded=$false }
        }
        $sealed | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $runDirectory 'sealed-evidence.json') -Encoding utf8NoBOM
        Write-Output 'Evidence sealed (including external PostgreSQL/HTTP/Browser evidence hashes); preserve directories before Cleanup.'
    } elseif ($Stage -eq 'Cleanup') {
        if (Test-Path -LiteralPath $runtimeStatePath -PathType Leaf) {
            $state = Get-Content -LiteralPath $runtimeStatePath -Raw | ConvertFrom-Json
            if ($state.running -eq $true) {
                & $Python $runtime --owner-run --action stop --directory $runDirectory
                if ($LASTEXITCODE -ne 0) { throw 'Isolated runtime stop failed; preserving resources.' }
            }
        }
        & $Python $owner --owner-run --action cleanup --directory $runDirectory
        if ($LASTEXITCODE -ne 0) { throw 'Cleanup failed; preserve evidence and verify resources.' }
    }
} finally {
    $env:PYTHONPATH = $oldPath
}
