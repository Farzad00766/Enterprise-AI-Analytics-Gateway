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
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$before = Get-Location
$run = $null
$cycleStatus = 'failed'
$stageResults = [Collections.Generic.List[object]]::new()
$cycleDirectory = Join-Path $env:LOCALAPPDATA ('Temp\opencode\iam-p01-h08-cycle-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($cycleDirectory)

function Invoke-Native {
    param([string[]]$Command)
    $output = @(& $pwsh -NoProfile -File $isolated @Command 2>&1)
    $code = $LASTEXITCODE
    $stageResults.Add([ordered]@{
        stage=$Command[[Array]::IndexOf($Command,'-Stage') + 1]; exitCode=$code
    })
    $output | ForEach-Object { Write-Host $_ }
    return [pscustomobject]@{ Code = $code; Output = $output }
}

function Invoke-SourceGate {
    param([string]$Name)
    $output = @(& $pwsh -NoProfile -File $runner -OwnerRun -Stage $Name 2>&1)
    $code = $LASTEXITCODE
    $output | ForEach-Object { Write-Host $_ }
    $evidence = @($output | Select-String -Pattern '^Evidence:\s+(.+)$' | Select-Object -Last 1)
    $entry = [ordered]@{stage=$Name;exitCode=$code;evidenceDirectory=$null;reportSha256=$null}
    if ($evidence.Count -eq 1) {
        $directory = $evidence[0].Matches[0].Groups[1].Value.Trim()
        $reportPath = Join-Path $directory 'report.json'
        if (Test-Path -LiteralPath $reportPath -PathType Leaf) {
            $entry.evidenceDirectory = $directory
            $entry.reportSha256 = (Get-FileHash -LiteralPath $reportPath -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    $stageResults.Add($entry)
    if ($code -ne 0 -or $null -eq $entry.reportSha256) {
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

        $preflight = Invoke-Native @('-OwnerRun','-Stage','Preflight','-Directory',$parent,'-Image',$Image)
        if ($preflight.Code -ne 0) { throw 'H08 Preflight failed; no resources requested.' }

        $stageName = if ($Upgrade) { 'Upgrade' } else { 'Prepare' }
        $prepareArguments = @('-OwnerRun','-Stage',$stageName,'-Directory',$parent,'-Image',$Image)
        if ($Upgrade) { $prepareArguments += @('-UpgradeFrom',$UpgradeFrom) }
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
    $authorization = Invoke-Native @('-OwnerRun','-Stage','AuthorizationCatalog','-Directory',$run)
    # H08/010: record the sanitized catalog diagnostics evidence (path and
    # integrity hash) before any termination decision, including failure.
    $catalogDiagnosticsPath = Join-Path $run 'authorization-catalog-diagnostics.json'
    if (Test-Path -LiteralPath $catalogDiagnosticsPath -PathType Leaf) {
        $catalogDiagnosticsItem = Get-Item -LiteralPath $catalogDiagnosticsPath -Force
        if ($catalogDiagnosticsItem.PSIsContainer -or
            ($catalogDiagnosticsItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Authorization catalog diagnostics path is not a regular file.'
        }
        $stageResults[$stageResults.Count-1] | Add-Member -NotePropertyName diagnosticsPath `
            -NotePropertyValue $catalogDiagnosticsPath -Force
        $stageResults[$stageResults.Count-1] | Add-Member -NotePropertyName diagnosticsSha256 `
            -NotePropertyValue (Get-FileHash -LiteralPath $catalogDiagnosticsPath -Algorithm SHA256).Hash.ToLowerInvariant() -Force
    }
    if ($authorization.Code -ne 0) { throw 'H08 authorization catalog failed; preserve target and diagnostics evidence.' }
    $authorizationDocument = ($authorization.Output -join "`n") | ConvertFrom-Json
    if ($authorizationDocument.schemaVersion -cne 'iam-p01-authorization-contracts-v1' -or
        $authorizationDocument.passed -ne $true -or
        $authorizationDocument.readOnly -ne $true -or
        $authorizationDocument.productionAllowed -ne $false -or
        $authorizationDocument.revision -cne 'acc01_008' -or
        $authorizationDocument.catalogEnvelopeVerified -ne $true -or
        $authorizationDocument.installedBodiesMatchPinnedSource -ne $true -or
        $authorizationDocument.diagnosticsFile -cne 'authorization-catalog-diagnostics.json' -or
        [string]$authorizationDocument.authorizationBodiesSha256 -notmatch '^[a-f0-9]{64}$' -or
        $authorizationDocument.runId -cne [string]$owned.runId -or
        $authorizationDocument.candidateSha256 -cne [string]$owned.candidateSha256) {
        throw 'Authorization catalog evidence has incorrect binding.'
    }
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
        $authorizationDocument | ConvertTo-Json -Depth 12 |
            Set-Content -LiteralPath $authorizationEvidence -Encoding utf8NoBOM
    }

    # Always re-run the read-only regression to bind candidate/run/revision,
    # even during continuation. Never trust a stale on-disk success document.
    $evidencePath = Join-Path $run 'permission-validation.json'
    $sql = Invoke-Native @('-OwnerRun','-Stage','SQLRegression','-Directory',$run)
    if ($sql.Code -ne 0) { throw ('H08 SQLRegression failed; preserve ' + $run) }
    $document = ($sql.Output -join "`n") | ConvertFrom-Json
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
        $document | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $evidencePath -Encoding utf8NoBOM
    }

    $review = Invoke-Native @('-OwnerRun','-Stage','AuditReview','-Directory',$run)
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
    $approvedAuthorizationHash = Read-Host 'Type the exact independently Owner-reviewed authorization body-set SHA256; blank aborts'
    if ([string]::IsNullOrWhiteSpace($approvedAuthorizationHash) -or
        $approvedAuthorizationHash.Trim() -cne $reviewData.authorizationBodiesSha256) {
        throw 'Independent explicit Owner approval of 008 Audit capability bodies is required.'
    }

    $inputHash = Read-Host 'Type the exact Owner-approved installed Audit body SHA256; blank aborts'
    if ([string]::IsNullOrWhiteSpace($inputHash) -or
        $inputHash.Trim() -cne [string]$reviewData.installedAuditFunctionBodySha256) {
        throw 'Explicit matching Owner Audit-body approval is required.'
    }
    $approvedHash = $inputHash.Trim()

    $inputBytes = Read-Host 'Type the explicit Owner-approved max database bytes; blank aborts'
    if ([string]::IsNullOrWhiteSpace($inputBytes)) {
        throw 'Explicit Owner database-size bound is required.'
    }
    $approvedBytes = [long]0
    if (-not [long]::TryParse($inputBytes.Trim(), [ref]$approvedBytes) -or
        $approvedBytes -lt 1 -or $approvedBytes -lt [long]$reviewData.databaseBytes) {
        throw 'Owner database-size bound must be a positive integer at least the current database size.'
    }

    $postgres = Invoke-Native @('-OwnerRun','-Stage','PostgreSQL','-Directory',$run,
        '-ApprovedAuditBodySha256',$approvedHash,
        '-ApprovedAuthorizationBodiesSha256',$approvedAuthorizationHash.Trim(),
        '-ApprovedMaxDatabaseBytes',[string]$approvedBytes)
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
        $startArgs = @('-OwnerRun','-Stage','Start','-Directory',$run)
        if (-not [string]::IsNullOrWhiteSpace($ConsoleDirectory)) {
            $startArgs += @('-ConsoleDirectory',$ConsoleDirectory)
        }
        $started = Invoke-Native $startArgs
        if ($started.Code -ne 0) { throw 'Runtime start failed; preserve resources.' }
        foreach ($stage in @('DurableHTTP','Restart','RestartValidation','Browser')) {
            $runtimeArgs = @('-OwnerRun','-Stage',$stage,'-Directory',$run)
            if ($stage -eq 'Browser') { $runtimeArgs += @('-BrowserExecutable',$BrowserExecutable) }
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
        $sealed = Invoke-Native @('-OwnerRun','-Stage','Seal','-Directory',$run)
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
