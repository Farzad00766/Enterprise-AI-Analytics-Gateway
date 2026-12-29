# Owner-only H08 validation cycle (fresh 008 or real 007/006 successor upgrade).
# No automatic cleanup, no automatic retry, no Production enablement.
param(
    [Parameter(Mandatory=$true)][switch]$OwnerRun,
    # Fresh/upgrade path: a NEW empty private parent (must not exist yet).
    [string]$PrivateParent,
    # Pinned PostgreSQL image, only required for a fresh/upgrade cycle.
    [string]$Image,
    [switch]$Upgrade,
    [ValidateSet('acc01_006','acc01_007')][string]$UpgradeFrom = 'acc01_007',
    [switch]$SourceGatesOnly,
    [switch]$RuntimeStages,
    [string]$BrowserExecutable,
    [string]$ConsoleDirectory,
    # Safe continuation: reuse an already-prepared run directory.
    # Skips source gates and Prepare/Upgrade; re-runs read-only checks then pauses for approval.
    [string]$RunDirectory
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { throw 'OwnerRun required.' }
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if (-not $SourceGatesOnly -and [string]::IsNullOrWhiteSpace($PrivateParent) -and [string]::IsNullOrWhiteSpace($RunDirectory)) {
    throw 'PrivateParent or RunDirectory is required.'
}
if (-not [string]::IsNullOrWhiteSpace($RunDirectory) -and $Upgrade) {
    throw 'RunDirectory continuation and Upgrade are mutually exclusive.'
}
if (-not [string]::IsNullOrWhiteSpace($RunDirectory) -and
    -not [string]::IsNullOrWhiteSpace($PrivateParent)) {
    throw 'RunDirectory continuation and PrivateParent are mutually exclusive.'
}

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$runner = Join-Path $root 'scripts\acc01-iam-p01-owner-validation.ps1'
$isolated = Join-Path $root 'scripts\iam-p01-isolated-owner.ps1'
. (Join-Path $root 'scripts\iam-p01-output-contract.ps1')
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$before = Get-Location
$run = $null
$cycleStatus = 'failed'
$stageResults = [Collections.Generic.List[object]]::new()
$cycleDirectory = Join-Path $env:LOCALAPPDATA ('Temp\opencode\iam-p01-h08-cycle-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($cycleDirectory)

function Invoke-Native {
    param([string[]]$Command)
    $capture = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $isolated -Arguments $Command
    $code = $capture.Code
    $stageName = [string]$Command[[Array]::IndexOf($Command,'-Stage') + 1]
    $entry = Get-IsolatedStageEvidenceRecord -StageName $stageName `
        -Directory '' -ExitCode $code -EvidenceReported $false
    $entry.evidenceMissing = $false
    if ($code -eq 0) {
        $successDirectory = Get-StageSuccessEvidenceDirectoryFromStdout `
            -Text $capture.StandardOutput -ExpectedStage $stageName
        if (-not [string]::IsNullOrWhiteSpace($successDirectory)) {
            $record = Get-IsolatedStageEvidenceRecord -StageName $stageName `
                -Directory $successDirectory -ExitCode 0 -EvidenceReported $true
            foreach ($key in @($record.Keys)) { $entry[$key] = $record[$key] }
        }
    } else {
        $failure = Get-StageFailureEvidenceFromStderr `
            -Text $capture.StandardError -ExpectedStage $stageName
        if ($null -ne $failure) {
            $failureDirectory = [string]$failure.evidenceDirectory
            if (-not [string]::IsNullOrWhiteSpace($failureDirectory)) {
                $record = Get-IsolatedStageEvidenceRecord -StageName $stageName `
                    -Directory $failureDirectory -ExitCode $code -EvidenceReported $true
                foreach ($key in @($record.Keys)) { $entry[$key] = $record[$key] }
            } else {
                $entry.reportPresent = [bool]$failure.reportPresent
                $entry.reportSha256 = if ([string]::IsNullOrWhiteSpace([string]$failure.reportSha256)) {
                    $null
                } else {
                    [string]$failure.reportSha256
                }
                $entry.diagnosticsExpected = [bool]$failure.diagnosticsExpected
                $entry.diagnosticsPresent = [bool]$failure.diagnosticsPresent
                $entry.diagnosticsPath = if ([string]::IsNullOrWhiteSpace([string]$failure.diagnosticsPath)) {
                    $null
                } else {
                    [string]$failure.diagnosticsPath
                }
                $entry.diagnosticsSha256 = if ([string]::IsNullOrWhiteSpace([string]$failure.diagnosticsSha256)) {
                    $null
                } else {
                    [string]$failure.diagnosticsSha256
                }
                $entry.evidenceMissing = [bool]$failure.evidenceMissing
            }
        } else {
            $evidenceLine = @($capture.Output |
                Select-String -Pattern '^Evidence:\s+(.+)$' | Select-Object -Last 1)
            if ($evidenceLine.Count -eq 1) {
                $evidenceDirectory = ([string]$evidenceLine[0].Line -replace '^Evidence:\s+', '').Trim()
                $record = Get-IsolatedStageEvidenceRecord -StageName $stageName `
                    -Directory $evidenceDirectory -ExitCode $code -EvidenceReported $true
                foreach ($key in @($record.Keys)) { $entry[$key] = $record[$key] }
            }
            if ([string]::IsNullOrWhiteSpace([string]$entry.evidenceDirectory) -and
                -not [bool]$entry.reportPresent -and -not [bool]$entry.diagnosticsPresent) {
                $entry.evidenceMissing = $true
            }
        }
    }
    $stageResults.Add($entry)
    foreach ($line in @($capture.Output)) { Write-Host $line }
    if (-not [string]::IsNullOrEmpty($capture.StandardError)) {
        foreach ($line in @($capture.StandardError -split "\r?\n")) {
            if ($line -ne '') { Write-Host $line }
        }
    }
    return [pscustomobject]@{
        Code = $code
        Output = $capture.Output
        StandardOutput = $capture.StandardOutput
        StandardError = $capture.StandardError
    }
}

function Invoke-SourceGate {
    param([string]$Name)
    $output = @(& $pwsh -NoProfile -File $runner -OwnerRun -Stage $Name 2>&1)
    $code = $LASTEXITCODE
    $output | ForEach-Object { Write-Host $_ }
    $evidence = @($output | Select-String -Pattern '^Evidence:\s+(.+)$' | Select-Object -Last 1)
    $evidenceDirectory = if ($evidence.Count -eq 1) {
        ([string]$evidence[0].Line -replace '^Evidence:\s+', '').Trim()
    } else {
        $null
    }
    $entry = Get-IsolatedStageEvidenceRecord -StageName $Name `
        -Directory $evidenceDirectory -ExitCode $code -EvidenceReported ($evidence.Count -eq 1)
    $entry.evidenceMissing = [bool]($code -ne 0 -and -not [bool]$entry.reportPresent -and
        -not [bool]$entry.diagnosticsPresent)
    $stageResults.Add($entry)
    if ($code -ne 0 -or -not [bool]$entry.reportPresent) {
        throw ('H08 source gate failed or evidence missing: ' + $Name)
    }
}

function Assert-OwnerRunDirectory {
    param([string]$Path)
    $full = [IO.Path]::GetFullPath($Path)
    $protected = Get-Item -LiteralPath 'C:\OwnerProtected' -Force
    if (-not $protected.PSIsContainer -or
        ($protected.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'C:\OwnerProtected is not a regular protected directory.'
    }
    $prefix = $protected.FullName.TrimEnd('\') + '\'
    if (-not $full.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Run directory must be below C:\OwnerProtected.'
    }
    $node = Get-Item -LiteralPath $full -Force
    if (-not $node.PSIsContainer) { throw 'Run directory must be a regular directory.' }
    while ($null -ne $node) {
        if (($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Run directory path contains a reparse point.'
        }
        if ($node.FullName.TrimEnd('\') -ieq $protected.FullName.TrimEnd('\')) { break }
        $node = $node.Parent
    }
    return $full
}

try {
    Set-Location $root

    if ($SourceGatesOnly) {
        if (-not [string]::IsNullOrWhiteSpace($PrivateParent) -or
            -not [string]::IsNullOrWhiteSpace($Image) -or $Upgrade -or
            -not [string]::IsNullOrWhiteSpace($RunDirectory) -or $RuntimeStages) {
            throw 'SourceGatesOnly cannot be combined with deployment or continuation arguments.'
        }
        foreach ($stage in @('SourceIntegrity','Preservation','Application','Boundaries',
                             'Contracts','MemoryHTTP','Domain','Console')) {
            Invoke-SourceGate $stage
        }
        Invoke-SourceGate 'AuthorizationContracts'
        $cycleStatus = 'passed-source-only'
        Write-Output 'H08 SourceIntegrity and non-deployment compatibility gates passed; no deployment stage was requested.'
        return
    } elseif (-not [string]::IsNullOrWhiteSpace($RunDirectory)) {
        Invoke-SourceGate 'SourceIntegrity'
        $run = Assert-OwnerRunDirectory $RunDirectory
        $ownership = Join-Path $run 'ownership.json'
        if (-not (Test-Path -LiteralPath $ownership -PathType Leaf)) {
            throw 'Resumed run directory has no ownership.json.'
        }
        $owned = Get-Content -LiteralPath $ownership -Raw | ConvertFrom-Json
        if ([string]::IsNullOrWhiteSpace([string]$owned.runId) -or
            $owned.runId -cne (Split-Path -Leaf $run) -or
            [string]$owned.candidateSha256 -notmatch '^[a-f0-9]{64}$') {
            throw 'Resumed run ownership is incomplete.'
        }
        Write-Output ('H08 continuation using existing run: ' + $run)
    } else {
        if ([string]::IsNullOrWhiteSpace($Image)) { throw 'Image is required for a fresh/upgrade cycle.' }
        if ([string]::IsNullOrWhiteSpace($PrivateParent)) { throw 'PrivateParent is required for a fresh/upgrade cycle.' }

        foreach ($stage in @('SourceIntegrity','Preservation','Application','Boundaries',
                             'Contracts','MemoryHTTP','Domain','Console')) {
            Invoke-SourceGate $stage
        }
        Invoke-SourceGate 'AuthorizationContracts'

        $repoDigests = @(& docker image inspect $Image --format '{{json .RepoDigests}}' 2>$null)
        if ($LASTEXITCODE -ne 0) { throw 'Approved PostgreSQL image is not available locally; do not pull.' }
        $parsed = @(($repoDigests -join '') | ConvertFrom-Json)
        if ($parsed -notcontains $Image) { throw 'Local image does not expose the exact approved repo digest.' }

        $parent = [IO.Path]::GetFullPath($PrivateParent)
        $protectedRoot = Get-Item -LiteralPath 'C:\OwnerProtected' -Force
        if (-not $protectedRoot.PSIsContainer -or
            ($protectedRoot.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'C:\OwnerProtected is not a regular protected directory.'
        }
        $protectedPrefix = $protectedRoot.FullName.TrimEnd('\') + '\'
        if (-not $parent.StartsWith($protectedPrefix, [StringComparison]::OrdinalIgnoreCase) -or
            [IO.Path]::GetDirectoryName($parent).TrimEnd('\') -ine $protectedRoot.FullName.TrimEnd('\')) {
            throw 'Private parent must be a new direct child of C:\OwnerProtected.'
        }
        if (Test-Path -LiteralPath $parent) { throw 'The unique H08 parent already exists; do not reuse it.' }
        $null = [IO.Directory]::CreateDirectory($parent)
        $parentItem = Get-Item -LiteralPath $parent -Force
        if (-not $parentItem.PSIsContainer -or
            ($parentItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            @(Get-ChildItem -LiteralPath $parent -Force).Count -ne 0) {
            throw 'New H08 parent is not a regular empty directory.'
        }

        $preflight = Invoke-Native (New-IsolatedOwnerInvocationArguments -Stage 'Preflight' `
            -Directory $parent -Image $Image)
        if ($preflight.Code -ne 0) { throw 'H08 Preflight failed; no resources requested.' }

        $stageName = if ($Upgrade) { 'Upgrade' } else { 'Prepare' }
        $prepareArguments = New-IsolatedOwnerInvocationArguments -Stage $stageName `
            -Directory $parent -Image $Image -UpgradeFrom $(if ($Upgrade) { $UpgradeFrom } else { $null })
        $prep = Invoke-Native $prepareArguments
        if ($prep.Code -ne 0) {
            throw ('H08 ' + $stageName + ' failed; preserve parent and printed run/diagnostics; do not retry.')
        }
        $runLines = @($prep.Output | Select-String -Pattern '^Isolated (run|006 run|upgrade) (directory|complete):\s+(.+)$')
        # Last match is the definitive run directory line.
        $runLine = @($runLines | Where-Object { $_.Line -match 'directory:' } | Select-Object -Last 1)
        if ($runLine.Count -ne 1) { throw 'Unique new H08 run directory was not printed.' }
        $run = Assert-OwnerRunDirectory $runLine[0].Matches[0].Groups[3].Value.Trim()
        Write-Output ('Captured run directory: ' + $run)
    }

    $ownership = Join-Path $run 'ownership.json'
    if (-not (Test-Path -LiteralPath $ownership -PathType Leaf)) {
        throw 'Run ownership checkpoint missing.'
    }
    $owned = Get-Content -LiteralPath $ownership -Raw | ConvertFrom-Json
    if ([string]$owned.runId -cne (Split-Path -Leaf $run) -or
        [string]$owned.candidateSha256 -notmatch '^[a-f0-9]{64}$') {
        throw 'Run ownership/candidate binding is incomplete.'
    }
    $authorization = Invoke-Native (New-IsolatedOwnerInvocationArguments -Stage 'AuthorizationCatalog' -Directory $run)
    # H08/010: record the sanitized catalog diagnostics evidence (path and
    # integrity hash) before any termination decision, including failure.
    $catalogDiagnosticsPath = Join-Path $run 'authorization-catalog-diagnostics.json'
    if (Test-Path -LiteralPath $catalogDiagnosticsPath -PathType Leaf) {
        $catalogDiagnosticsItem = Get-Item -LiteralPath $catalogDiagnosticsPath -Force
        if ($catalogDiagnosticsItem.PSIsContainer -or
            ($catalogDiagnosticsItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Authorization catalog diagnostics path is not a regular file.'
        }
        $stageResults[$stageResults.Count-1]['diagnosticsPath'] = $catalogDiagnosticsPath
        $stageResults[$stageResults.Count-1]['diagnosticsSha256'] =
            (Get-FileHash -LiteralPath $catalogDiagnosticsPath -Algorithm SHA256).Hash.ToLowerInvariant()
        $stageResults[$stageResults.Count-1]['diagnosticsPresent'] = $true
        $stageResults[$stageResults.Count-1]['diagnosticsExpected'] = $true
        if ($authorization.Code -ne 0) {
            $stageResults[$stageResults.Count-1]['evidenceMissing'] = $false
        }
    }
    if ($authorization.Code -ne 0) { throw 'H08 authorization catalog failed; preserve target and diagnostics evidence.' }
    $authorizationDocument = ConvertFrom-SingleJsonDocument -Text $authorization.StandardOutput -StageName 'AuthorizationCatalog'
    Assert-AuthorizationCatalogSuccessDocument -Document $authorizationDocument -Owned $owned
    $authorizationEvidence = Join-Path $run 'authorization-contracts.json'
    if (Test-Path -LiteralPath $authorizationEvidence) {
        $existingAuthorization = Get-Content -LiteralPath $authorizationEvidence -Raw | ConvertFrom-Json
        if ($existingAuthorization.schemaVersion -cne $authorizationDocument.schemaVersion -or
            $existingAuthorization.passed -ne $true -or
            $existingAuthorization.runId -cne $authorizationDocument.runId -or
            $existingAuthorization.candidateSha256 -cne $authorizationDocument.candidateSha256 -or
            $existingAuthorization.revision -cne $authorizationDocument.revision -or
            $existingAuthorization.authorizationBodiesSha256 -cne $authorizationDocument.authorizationBodiesSha256) {
            throw 'Existing authorization evidence conflicts; preserve it and do not overwrite.'
        }
    } else {
        # Preserve the exact single-document JSON from the validator; PowerShell
        # ConvertTo-Json round-tripping at a depth limit truncated nested arrays.
        Write-VerbatimJsonEvidence -Path $authorizationEvidence -Text $authorization.StandardOutput
    }

    # Always re-run the read-only regression to bind candidate/run/revision,
    # even during continuation. Never trust a stale on-disk success document.
    $evidencePath = Join-Path $run 'permission-validation.json'
    $sql = Invoke-Native (New-IsolatedOwnerInvocationArguments -Stage 'SQLRegression' -Directory $run)
    if ($sql.Code -ne 0) { throw ('H08 SQLRegression failed; preserve ' + $run) }
    $document = ConvertFrom-SingleJsonDocument -Text $sql.StandardOutput -StageName 'SQLRegression'
    if ($document.schemaVersion -cne 'iam-p01-h08-sql-regression-v1' -or
        $document.passed -ne $true -or $document.readOnly -ne $true -or
        $document.productionAllowed -ne $false -or
        $document.runId -cne [string]$owned.runId -or
        $document.candidateSha256 -cne [string]$owned.candidateSha256 -or
        $document.revision -cne 'acc01_008' -or
        $document.h08.privateActivityAndAppendDenied -ne $true -or
        $document.h08.historicalPoliciesUnchanged -ne $true) {
        throw 'Structured permission regression evidence is incomplete or bound to another run.'
    }
    if (Test-Path -LiteralPath $evidencePath) {
        $existing = Get-Content -LiteralPath $evidencePath -Raw | ConvertFrom-Json
        if ($existing.schemaVersion -cne $document.schemaVersion -or
            $existing.passed -ne $true -or $existing.runId -cne $document.runId -or
            $existing.candidateSha256 -cne $document.candidateSha256 -or
            $existing.revision -cne $document.revision) {
            throw 'Existing permission evidence conflicts; preserve it and do not overwrite.'
        }
        Write-Output ('Existing permission evidence matches the read-only rerun: ' + $evidencePath)
    } else {
        Write-VerbatimJsonEvidence -Path $evidencePath -Text $sql.StandardOutput
    }

    $review = Invoke-Native (New-IsolatedOwnerInvocationArguments -Stage 'AuditReview' -Directory $run)
    if ($review.Code -ne 0) { throw ('H08 AuditReview failed; preserve ' + $run) }
    $auditReviewPath = Join-Path $run 'audit-review.json'
    $reviewData = Get-Content -LiteralPath $auditReviewPath -Raw | ConvertFrom-Json
    if ($reviewData.chainIntegrityVerified -ne $true -or
        [string]$reviewData.installedAuditFunctionBodySha256 -notmatch '^[a-f0-9]{64}$') {
        throw 'Audit review is incomplete or the installed body hash is malformed.'
    }
    [pscustomobject]@{
        RunId                  = $reviewData.runId
        InstalledBodySha256    = $reviewData.installedAuditFunctionBodySha256
        AuditOwner             = $reviewData.auditOwner
        SecurityDefiner        = $reviewData.securityDefiner
        SearchPath             = ($reviewData.searchPath -join ',')
        ChainIntegrityVerified = $reviewData.chainIntegrityVerified
        PendingOutboxEvents    = $reviewData.pendingOutboxEvents
        DatabaseBytes          = $reviewData.databaseBytes
        StorageHeadroomNote    = $reviewData.storageHeadroomNote
    } | Format-List
    $reviewData.authorizationFunctionBodies | Format-List
    Write-Output ('Authorization body-set SHA256: ' + $reviewData.authorizationBodiesSha256)
    if ($reviewData.authorizationBodiesSha256 -cne $authorizationDocument.authorizationBodiesSha256) {
        throw 'Authorization bodies changed after catalog validation.'
    }
    $approvedAuthorizationHash = Assert-OwnerHashApproval `
        -Value (Read-Host 'Type the exact independently Owner-reviewed authorization body-set SHA256; blank aborts') `
        -Expected ([string]$reviewData.authorizationBodiesSha256) `
        -Message 'Independent explicit Owner approval of 008 Audit capability bodies is required.'

    $approvedHash = Assert-OwnerHashApproval `
        -Value (Read-Host 'Type the exact Owner-approved installed Audit body SHA256; blank aborts') `
        -Expected ([string]$reviewData.installedAuditFunctionBodySha256) `
        -Message 'Explicit matching Owner Audit-body approval is required.'

    $approvedBytes = ConvertTo-ApprovedDatabaseBound `
        -Value (Read-Host 'Type the explicit Owner-approved max database bytes; blank aborts') `
        -CurrentDatabaseBytes ([long]$reviewData.databaseBytes)

    $postgres = Invoke-Native (New-IsolatedOwnerInvocationArguments -Stage 'PostgreSQL' -Directory $run `
        -ApprovedAuditBodySha256 $approvedHash `
        -ApprovedAuthorizationBodiesSha256 $approvedAuthorizationHash `
        -ApprovedMaxDatabaseBytes $approvedBytes)
    if ($postgres.Code -ne 0) {
        throw ('H08 functional/security/atomicity validation failed; preserve ' + $run)
    }
    if ($RuntimeStages) {
        if ([string]::IsNullOrWhiteSpace($BrowserExecutable)) {
            $BrowserExecutable = Read-Host 'Exact Owner-reviewed browser executable path for Browser validation'
        }
        $browserItem = Get-Item -LiteralPath $BrowserExecutable -Force
        if ($browserItem.PSIsContainer -or ($browserItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Regular Owner-reviewed browser executable required; no runtime started.'
        }
        $consoleCandidate = if ([string]::IsNullOrWhiteSpace($ConsoleDirectory)) {
            Join-Path $root 'apps\web-console\dist'
        } elseif ([IO.Path]::IsPathRooted($ConsoleDirectory)) {
            $ConsoleDirectory
        } else {
            Join-Path $root $ConsoleDirectory
        }
        $ConsoleDirectory = [IO.Path]::GetFullPath($consoleCandidate)
        $consoleItem = Get-Item -LiteralPath $ConsoleDirectory -Force -ErrorAction Stop
        if (-not $consoleItem.PSIsContainer -or
            ($consoleItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Built Frontend console serving directory required; no runtime started.'
        }
        $consoleIndex = Get-Item -LiteralPath (Join-Path $ConsoleDirectory 'index.html') -Force -ErrorAction Stop
        $consoleAssets = @(Get-ChildItem -LiteralPath (Join-Path $ConsoleDirectory 'assets') -File -ErrorAction Stop)
        if ($consoleIndex.PSIsContainer -or
            ($consoleIndex.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
            $consoleIndex.Length -lt 1 -or $consoleAssets.Count -lt 1) {
            throw 'Built Frontend console artifacts required for Browser validation; no runtime started.'
        }
        $startArgs = New-IsolatedOwnerInvocationArguments -Stage 'Start' -Directory $run `
            -ConsoleDirectory $ConsoleDirectory
        $started = Invoke-Native $startArgs
        if ($started.Code -ne 0) { throw 'Runtime start failed; preserve resources.' }
        $runtimeStatePath = Join-Path $run 'runtime-process.json'
        $runtimeStateItem = Get-Item -LiteralPath $runtimeStatePath -Force -ErrorAction Stop
        if ($runtimeStateItem.PSIsContainer -or
            ($runtimeStateItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Runtime state evidence missing after start; preserve resources.'
        }
        $runtimeState = Get-Content -LiteralPath $runtimeStatePath -Raw | ConvertFrom-Json
        if ($runtimeState.running -ne $true -or
            [string]::IsNullOrWhiteSpace([string]$runtimeState.consoleDirectory) -or
            [IO.Path]::GetFullPath([string]$runtimeState.consoleDirectory) -ine $ConsoleDirectory) {
            throw 'Runtime did not start with the required Frontend serving directory; preserve resources.'
        }
        foreach ($stage in @('DurableHTTP','Restart','RestartValidation','Browser')) {
            $runtimeArgs = New-IsolatedOwnerInvocationArguments -Stage $stage -Directory $run `
                -BrowserExecutable $(if ($stage -eq 'Browser') { $BrowserExecutable } else { $null })
            $result = Invoke-Native $runtimeArgs
            if ($result.Code -ne 0) { throw ('H08 runtime stage failed; preserve resources: ' + $stage) }
        }
        $journalPath = Join-Path $run 'h08-validation-stages.json'
        if (Test-Path -LiteralPath $journalPath) {
            throw 'Pre-seal journal already exists; preserve evidence rather than replaying this cycle.'
        }
        [ordered]@{
            schemaVersion='iam-p01-h08-pre-seal-stages-v1'
            runId=[string]$owned.runId; candidateSha256=[string]$owned.candidateSha256
            revision='acc01_008'; status='selected-pre-seal-stages-passed'
            stages=@($stageResults.ToArray()); finalCycleReport=(Join-Path $cycleDirectory 'report.json')
            continuationRequested=(-not [string]::IsNullOrWhiteSpace($RunDirectory))
            sealOutcomeRecordedInFinalCycleReport=$true
            engineeringAcceptanceGranted=$false; productionAllowed=$false
        } | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $journalPath -Encoding utf8NoBOM
        $sealed = Invoke-Native (New-IsolatedOwnerInvocationArguments -Stage 'Seal' -Directory $run)
        if ($sealed.Code -ne 0) { throw 'H08 sealing failed; preserve all resources and evidence.' }
    }
    $cycleStatus = if ($RuntimeStages) { 'passed-selected-integrated-stages' } else { 'passed-selected-sql-stages' }

    Write-Output ('H08 selected validation gates passed; preserve evidence and run directory: ' + $run)
    Write-Output 'Selected stage results do not grant Owner acceptance or Production authority; no automatic cleanup or Git write.'
} finally {
    [ordered]@{
        schemaVersion='iam-p01-h08-validation-cycle-v1'; status=$cycleStatus
        runDirectory=$run; stages=@($stageResults.ToArray())
        runtimeStagesRequested=[bool]$RuntimeStages; upgradeRequested=[bool]$Upgrade
        automaticCleanup=$false; engineeringAcceptanceGranted=$false; productionAllowed=$false
    } | ConvertTo-Json -Depth 8 |
        Set-Content -LiteralPath (Join-Path $cycleDirectory 'report.json') -Encoding utf8NoBOM
    Write-Output ('H08 cycle evidence: ' + $cycleDirectory)
    Set-Location $before
}
