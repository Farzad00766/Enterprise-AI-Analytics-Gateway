# Owner-operated targeted live PostgreSQL integration runner (H08/016).
# Uses a fresh isolated target, approved Python environment, pinned image,
# mandatory source gates and fresh interactive Owner approvals. No automatic
# retry, adoption, cleanup or full-validation target reuse.
param(
    [switch]$OwnerRun,
    [string]$PrivateParent,
    [string]$Image
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
. (Join-Path $PSScriptRoot 'iam-p01-output-contract.ps1')

$script:TargetedOwnerPinnedImage =
    'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$script:TargetedOwnerManifestSchema = 'iam-p01-h08-017-source-v1'
$script:TargetedOwnerManifestStatus =
    'IAM-P01-H08-017_OFFLINE_VALIDATED_PENDING_OWNER_BROWSER_AND_FULL_VALIDATION'
$script:TargetedOwnerManifestBaseline = '9ce8e8944783296704c2366d16ebf4ff8ef666a6'
$script:TargetedOwnerManifestTaskPaths = 222
$script:TargetedOwnerRevision = 'acc01_008'
$script:TargetedOwnerSourceGates = @(
    'SourceIntegrity', 'Preservation', 'Application', 'Boundaries',
    'Contracts', 'MemoryHTTP', 'Domain', 'Console', 'AuthorizationContracts'
)
$script:TargetedOwnerScenarioIds = @(
    'identityCreate', 'identityPreferencesUpdate', 'managedDisableGuardTrigger',
    'subjectIsManagedRootExecution', 'positiveAuthorization',
    'negativeAuthorization', 'crossTenantDenial', 'auditAndReceiptConsistency',
    'transactionAtomicity'
)
$script:TargetedOwnerDiagnosticsFile = 'postgresql-validation-diagnostics.json'
$script:TargetedOwnerTargetedReportFile = 'targeted-postgresql-integration.json'

function New-TargetedOwnerFailure {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [int]$ExitCode = 1,
        [string]$FailureStage = 'unknown'
    )
    $exception = [System.InvalidOperationException]::new($Message)
    $exception.Data['ExitCode'] = if ($ExitCode -ge 1) { $ExitCode } else { 1 }
    $exception.Data['FailureStage'] = $FailureStage
    return $exception
}

function Get-TargetedOwnerFailureInfo {
    param($ErrorRecord, [string]$FallbackStage)
    $exception = $ErrorRecord.Exception
    $data = $exception.Data
    if (($null -eq $data -or -not $data.Contains('ExitCode')) -and
        $null -ne $exception.InnerException -and
        $null -ne $exception.InnerException.Data) {
        $exception = $exception.InnerException
        $data = $exception.Data
    }
    $exitCode = 1
    if ($null -ne $data -and $data.Contains('ExitCode') -and
        $null -ne $data['ExitCode'] -and [int]$data['ExitCode'] -ge 1) {
        $exitCode = [int]$data['ExitCode']
    }
    $failureStage = $FallbackStage
    if ($null -ne $data -and $data.Contains('FailureStage') -and
        -not [string]::IsNullOrWhiteSpace([string]$data['FailureStage'])) {
        $failureStage = [string]$data['FailureStage']
    }
    return [pscustomobject]@{
        ExitCode = $exitCode
        FailureStage = $failureStage
        Category = $exception.GetType().Name
    }
}

function Get-TargetedOwnerDefaultConfiguration {
    $root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    return @{
        Root = $root
        ManifestPath = Join-Path $root 'docs\acc01-iam-p01-source-delta.json'
        StageRunnerPath = Join-Path $root 'scripts\acc01-iam-p01-owner-validation.ps1'
        IsolatedOwnerPath = Join-Path $root 'scripts\iam-p01-isolated-owner.ps1'
        HarnessPath = Join-Path $root 'scripts\iam_p01_h08_live_harness.py'
        Python = Join-Path $root '.venv-fp005\Scripts\python.exe'
        ProtectedRoot = 'C:\OwnerProtected'
        PowerShellPath = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
        DockerCommand = 'docker'
        DockerArgumentsPrefix = @()
    }
}

function Get-TargetedOwnerProtectedPath {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$ProtectedRoot,
        [switch]$RequireDirectChild
    )
    $protected = Get-Item -LiteralPath $ProtectedRoot -Force -ErrorAction Stop
    if (-not $protected.PSIsContainer -or
        ($protected.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Owner protected root is not a regular directory.'
    }
    $full = [IO.Path]::GetFullPath($Path)
    $prefix = $protected.FullName.TrimEnd('\') + '\'
    if (-not $full.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Path must be below the Owner protected root.'
    }
    if ($RequireDirectChild -and
        [IO.Path]::GetDirectoryName($full).TrimEnd('\') -ine
        $protected.FullName.TrimEnd('\')) {
        throw 'Private parent must be a new direct child of the Owner protected root.'
    }
    return $full
}

function Assert-TargetedOwnerProtectedDirectory {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$ProtectedRoot
    )
    $full = Get-TargetedOwnerProtectedPath -Path $Path -ProtectedRoot $ProtectedRoot
    $item = Get-Item -LiteralPath $full -Force -ErrorAction Stop
    if (-not $item.PSIsContainer) {
        throw 'Protected path must be a regular directory.'
    }
    $node = $item
    while ($null -ne $node) {
        if (($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Protected path contains a reparse point.'
        }
        if ($node.FullName.TrimEnd('\') -ieq
            ([IO.Path]::GetFullPath($ProtectedRoot)).TrimEnd('\')) {
            break
        }
        $node = $node.Parent
    }
    return $full
}

function Write-TargetedOwnerCapturedOutput {
    param($Capture)
    foreach ($line in @($Capture.Output)) {
        if ($line -ne '') { Write-Host $line }
    }
    if (-not [string]::IsNullOrEmpty($Capture.StandardError)) {
        foreach ($line in @($Capture.StandardError -split "\r?\n")) {
            if ($line -ne '') { Write-Host $line }
        }
    }
}

function Get-TargetedOwnerEvidenceDirectoryFromOutput {
    param($Capture)
    $matches = @($Capture.Output | Select-String -Pattern '^Evidence:\s+(.+)$' |
        Select-Object -Last 1)
    if ($matches.Count -ne 1) { return $null }
    return ([string]$matches[0].Line -replace '^Evidence:\s+', '').Trim()
}

function Get-TargetedOwnerProcessEnvironment {
    param([Parameter(Mandatory = $true)][string]$Root)
    return @{
        PYTHONPATH = (@(
            'packages/domain/src', 'packages/application/src',
            'packages/persistence/src', 'packages/identity-adapters/src',
            'packages/policy-engine/src', 'apps/control-plane/src', 'scripts'
        ) | ForEach-Object { Join-Path $Root $_ }) -join [IO.Path]::PathSeparator
        PYTHONDONTWRITEBYTECODE = '1'
        PYTHONNOUSERSITE = '1'
        PYTHONHOME = ''
    }
}

function Set-TargetedOwnerEnvironment {
    param([hashtable]$Environment)
    $before = [ordered]@{
        PYTHONPATH = $env:PYTHONPATH
        PYTHONDONTWRITEBYTECODE = $env:PYTHONDONTWRITEBYTECODE
        PYTHONNOUSERSITE = $env:PYTHONNOUSERSITE
        PYTHONHOME = $env:PYTHONHOME
    }
    $env:PYTHONPATH = $Environment.PYTHONPATH
    $env:PYTHONDONTWRITEBYTECODE = $Environment.PYTHONDONTWRITEBYTECODE
    $env:PYTHONNOUSERSITE = $Environment.PYTHONNOUSERSITE
    $env:PYTHONHOME = $null
    return $before
}

function Restore-TargetedOwnerEnvironment {
    param($Before)
    $env:PYTHONPATH = $Before.PYTHONPATH
    $env:PYTHONDONTWRITEBYTECODE = $Before.PYTHONDONTWRITEBYTECODE
    $env:PYTHONNOUSERSITE = $Before.PYTHONNOUSERSITE
    $env:PYTHONHOME = $Before.PYTHONHOME
}

function Assert-TargetedOwnerCandidateManifest {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$ManifestPath,
        [Parameter(Mandatory = $true)][string]$Python,
        [Parameter(Mandatory = $true)][string]$FailureStage
    )
    $manifestItem = Get-Item -LiteralPath $ManifestPath -Force -ErrorAction Stop
    if ($manifestItem.PSIsContainer -or
        ($manifestItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw (New-TargetedOwnerFailure -Message 'Candidate manifest is not a regular file.' `
            -ExitCode 1 -FailureStage $FailureStage)
    }
    $manifestHash = (Get-FileHash -LiteralPath $ManifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
    try {
        $manifest = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($ManifestPath)
        ) -StageName 'CandidateManifest'
    } catch {
        throw (New-TargetedOwnerFailure -Message 'Candidate manifest is not one strict JSON document.' `
            -ExitCode 1 -FailureStage $FailureStage)
    }
    if ($manifest.schemaVersion -cne $script:TargetedOwnerManifestSchema -or
        $manifest.status -cne $script:TargetedOwnerManifestStatus -or
        $manifest.baselineCommit -cne $script:TargetedOwnerManifestBaseline -or
        $manifest.targetRevision -cne $script:TargetedOwnerRevision -or
        $manifest.inventorySelfExcluded -ne $true -or
        $manifest.productionAllowed -ne $false -or
        $manifest.runtimeValidationExecuted -ne $false -or
        $manifest.runtimeAcceptanceGranted -ne $false -or
        $manifest.engineeringAcceptanceGranted -ne $false -or
        $manifest.testsExecuted -ne $true -or
        $manifest.offlineValidationExecuted -ne $true -or
        $manifest.totalTaskPaths -ne $script:TargetedOwnerManifestTaskPaths -or
        @($manifest.changedFiles).Count + @($manifest.preservedFiles).Count -ne
            $script:TargetedOwnerManifestTaskPaths) {
        throw (New-TargetedOwnerFailure -Message 'Candidate manifest contract mismatch.' `
            -ExitCode 1 -FailureStage $FailureStage)
    }
    $sourceScript = Join-Path $Root 'scripts\iam_p01_isolated_owner.py'
    $sourceScriptItem = Get-Item -LiteralPath $sourceScript -Force -ErrorAction Stop
    if ($sourceScriptItem.PSIsContainer -or
        ($sourceScriptItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw (New-TargetedOwnerFailure -Message 'Approved source-integrity helper missing.' `
            -ExitCode 1 -FailureStage $FailureStage)
    }
    $capture = Invoke-IsolatedProcessCapture -FilePath $Python -Arguments @(
        '-B', $sourceScript, '--owner-run', '--action', 'source-integrity'
    ) -WorkingDirectory $Root
    Write-TargetedOwnerCapturedOutput $capture
    if ($capture.Code -ne 0) {
        throw (New-TargetedOwnerFailure -Message 'Candidate manifest source-integrity check failed.' `
            -ExitCode $capture.Code -FailureStage $FailureStage)
    }
    try {
        $document = ConvertFrom-SingleJsonDocument -Text $capture.StandardOutput `
            -StageName 'CandidateManifestIntegrity'
    } catch {
        throw (New-TargetedOwnerFailure -Message 'Candidate manifest integrity output is not strict JSON.' `
            -ExitCode 1 -FailureStage $FailureStage)
    }
    if ($document.schemaVersion -cne 'iam-p01-source-integrity-v1' -or
        $document.status -cne $script:TargetedOwnerManifestStatus -or
        $document.baselineCommit -cne $script:TargetedOwnerManifestBaseline -or
        $document.targetRevision -cne $script:TargetedOwnerRevision -or
        $document.taskPathCount -ne $script:TargetedOwnerManifestTaskPaths -or
        $document.productionAllowed -ne $false -or
        $document.candidateSha256 -cne $manifestHash) {
        throw (New-TargetedOwnerFailure -Message 'Candidate manifest integrity predicate mismatch.' `
            -ExitCode 1 -FailureStage $FailureStage)
    }
    return $manifestHash
}

function Assert-TargetedOwnerSourceGateReport {
    param(
        [Parameter(Mandatory = $true)][string]$EvidenceDirectory,
        [Parameter(Mandatory = $true)][string]$StageName,
        [Parameter(Mandatory = $true)][string]$ManifestHash
    )
    $reportPath = Join-Path $EvidenceDirectory 'report.json'
    $reportItem = Get-Item -LiteralPath $reportPath -Force -ErrorAction Stop
    if ($reportItem.PSIsContainer -or
        ($reportItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Source gate report is not a regular file: $StageName"
    }
    $report = ConvertFrom-SingleJsonDocument -Text (
        [IO.File]::ReadAllText($reportPath)
    ) -StageName 'SourceGateReport'
    if ($report.schemaVersion -cne 'iam-p01-partial-validation-v2' -or
        $report.stage -cne $StageName -or $report.status -cne 'passed' -or
        $report.sourceInventorySha256 -cne $ManifestHash -or
        $report.productionAllowed -ne $false -or
        $report.runtimeAcceptanceGranted -ne $false -or
        $report.engineeringAcceptanceGranted -ne $false) {
        throw "Source gate report predicate mismatch: $StageName"
    }
}

function Assert-TargetedOwnerScenarioInventory {
    param([Parameter(Mandatory = $true)]$Report)
    if ($null -eq $Report.targetedScenarios -or
        $Report.targetedScenarios -isnot [pscustomobject]) {
        throw (New-TargetedOwnerFailure -Message 'Targeted scenario inventory is missing or not an object.' `
            -ExitCode 1 -FailureStage 'TargetedPostgreSQL')
    }
    $properties = @($Report.targetedScenarios.PSObject.Properties)
    $names = @($properties | ForEach-Object { [string]$_.Name } | Sort-Object)
    $expected = @($script:TargetedOwnerScenarioIds | Sort-Object)
    if ($names.Count -ne $script:TargetedOwnerScenarioIds.Count -or
        ($names -join ',') -cne ($expected -join ',')) {
        throw (New-TargetedOwnerFailure -Message 'Targeted scenario inventory identifiers mismatch.' `
            -ExitCode 1 -FailureStage 'TargetedPostgreSQL')
    }
    foreach ($property in $properties) {
        if ($property.Value -isnot [bool] -or $property.Value -ne $true) {
            throw (New-TargetedOwnerFailure -Message (
                'Targeted scenario did not pass: ' + [string]$property.Name
            ) -ExitCode 1 -FailureStage 'TargetedPostgreSQL')
        }
    }
}

function Assert-TargetedOwnerDiagnostics {
    param(
        [Parameter(Mandatory = $true)]$Diagnostics,
        [Parameter(Mandatory = $true)]$Ownership,
        [Parameter(Mandatory = $true)][string]$ManifestHash
    )
    if ($Diagnostics.schemaVersion -cne 'iam-p01-pg-validation-diagnostics-v1' -or
        $Diagnostics.status -cne 'passed' -or
        $Diagnostics.runId -cne [string]$Ownership.runId -or
        $Diagnostics.candidateSha256 -cne $ManifestHash -or
        $Diagnostics.installedRevision -cne $script:TargetedOwnerRevision -or
        $Diagnostics.productionAllowed -ne $false -or
        $null -ne $Diagnostics.failedCheckId -or
        $Diagnostics.redaction.rawExceptionExcluded -ne $true -or
        $Diagnostics.redaction.sqlAndParameterValuesExcluded -ne $true -or
        $Diagnostics.redaction.credentialsAndConnectionStringsExcluded -ne $true -or
        $Diagnostics.redaction.rowContentsExcluded -ne $true) {
        throw (New-TargetedOwnerFailure -Message 'Targeted diagnostics invariant failed.' `
            -ExitCode 1 -FailureStage 'TargetedPostgreSQL')
    }
}

function Assert-TargetedOwnerTargetedReport {
    param(
        [Parameter(Mandatory = $true)]$Report,
        [Parameter(Mandatory = $true)]$Ownership,
        [Parameter(Mandatory = $true)][string]$ManifestHash,
        [Parameter(Mandatory = $true)][string]$Image
    )
    if ($Report.schemaVersion -cne 'iam-p01-h08-targeted-postgresql-integration-v1' -or
        $Report.status -cne 'passed' -or $Report.mode -cne 'targeted' -or
        $Report.liveExecuted -ne $true -or
        $Report.runId -cne [string]$Ownership.runId -or
        $Report.clusterId -cne [string]$Ownership.clusterId -or
        $Report.database -cne [string]$Ownership.database -or
        $Report.candidateSha256 -cne $ManifestHash -or
        $Report.revision -cne $script:TargetedOwnerRevision -or
        $Report.pinnedPostgresqlImage -cne $Image -or
        $Report.diagnosticsFile -cne $script:TargetedOwnerDiagnosticsFile -or
        $Report.diagnosticsSchema -cne 'iam-p01-pg-validation-diagnostics-v1' -or
        $Report.httpOrBrowserRequired -ne $false -or
        $Report.fullRuntimeStarted -ne $false -or
        $Report.fullOwnerValidationSubstituted -ne $false -or
        $Report.productionAllowed -ne $false -or
        $Report.engineeringAcceptanceGranted -ne $false -or
        $Report.runtimeAcceptanceGranted -ne $false) {
        throw (New-TargetedOwnerFailure -Message 'Targeted integration report predicate failed.' `
            -ExitCode 1 -FailureStage 'TargetedPostgreSQL')
    }
    Assert-TargetedOwnerScenarioInventory -Report $Report
}

function Invoke-TargetedOwnerWorkflow {
    param(
        [Parameter(Mandatory = $true)][bool]$OwnerRun,
        [Parameter(Mandatory = $true)][string]$PrivateParent,
        [Parameter(Mandatory = $true)][string]$Image,
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$ManifestPath,
        [Parameter(Mandatory = $true)][string]$StageRunnerPath,
        [Parameter(Mandatory = $true)][string]$IsolatedOwnerPath,
        [Parameter(Mandatory = $true)][string]$HarnessPath,
        [Parameter(Mandatory = $true)][string]$Python,
        [Parameter(Mandatory = $true)][string]$ProtectedRoot,
        [Parameter(Mandatory = $true)][string]$PowerShellPath,
        [string]$DockerCommand = 'docker',
        [string[]]$DockerArgumentsPrefix = @(),
        [scriptblock]$ReadHostPrompt = { param([string]$Prompt) Read-Host $Prompt },
        [string]$EvidenceDirectory,
        [string[]]$SourceGates
    )
    $stageResults = [Collections.Generic.List[object]]::new()
    $manifestHash = $null
    $runDirectory = $null
    $approvedAudit = $null
    $approvedAuthorization = $null
    $approvedMaxBytes = [long]0
    $scenarioInventoryValidated = $false
    $diagnosticsValidated = $false
    $currentStage = 'Initialization'
    $exitCode = 1
    $failureMessage = $null
    $evidenceDirectoryPath = $null
    $beforeEnvironment = $null
    $environmentSet = $false

    try {
        if (-not $OwnerRun) {
            throw (New-TargetedOwnerFailure -Message 'OwnerRun required; no stage executed.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        if ([string]::IsNullOrWhiteSpace($PrivateParent)) {
            throw (New-TargetedOwnerFailure -Message 'Fresh private parent is required.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        if ([string]::IsNullOrWhiteSpace($Image)) {
            throw (New-TargetedOwnerFailure -Message 'Pinned PostgreSQL image is required.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        if ([string]::IsNullOrWhiteSpace($EvidenceDirectory)) {
            $requestedEvidenceDirectory = Join-Path $env:LOCALAPPDATA (
                'Temp\opencode\iam-p01-h08-016-targeted-' +
                [Guid]::NewGuid().ToString('N')
            )
        } else {
            $requestedEvidenceDirectory = [IO.Path]::GetFullPath($EvidenceDirectory)
        }
        if (Test-Path -LiteralPath $requestedEvidenceDirectory) {
            throw (New-TargetedOwnerFailure -Message 'Targeted evidence directory already exists; preserve it and use a fresh path.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        $null = [IO.Directory]::CreateDirectory($requestedEvidenceDirectory)
        $approvedEvidenceDirectory = Resolve-ApprovedEvidenceDirectory $requestedEvidenceDirectory
        if ($null -eq $approvedEvidenceDirectory) {
            throw (New-TargetedOwnerFailure -Message 'Targeted evidence directory is outside the approved temporary root.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        $evidenceDirectoryPath = $approvedEvidenceDirectory

        $pythonItem = Get-Item -LiteralPath $Python -Force -ErrorAction Stop
        if ($pythonItem.PSIsContainer -or
            ($pythonItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Approved Python interpreter is unavailable.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        foreach ($pathValue in @($ManifestPath, $StageRunnerPath, $IsolatedOwnerPath, $HarnessPath)) {
            $pathItem = Get-Item -LiteralPath $pathValue -Force -ErrorAction Stop
            if ($pathItem.PSIsContainer -or
                ($pathItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw (New-TargetedOwnerFailure -Message 'Required orchestration/evidence helper is missing.' `
                    -ExitCode 1 -FailureStage 'Initialization')
            }
        }
        if ($Image -cne $script:TargetedOwnerPinnedImage) {
            throw (New-TargetedOwnerFailure -Message 'Image must equal the exact existing pinned PostgreSQL image.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }

        $environment = Get-TargetedOwnerProcessEnvironment -Root $Root
        $beforeEnvironment = Set-TargetedOwnerEnvironment -Environment $environment
        $environmentSet = $true

        $currentStage = 'CandidateManifest'
        $manifestHash = Assert-TargetedOwnerCandidateManifest -Root $Root `
            -ManifestPath $ManifestPath -Python $Python -FailureStage $currentStage

        $selectedSourceGates = if ($null -eq $SourceGates -or $SourceGates.Count -eq 0) {
            @($script:TargetedOwnerSourceGates)
        } else {
            @($SourceGates)
        }
        foreach ($stageName in $selectedSourceGates) {
            $currentStage = $stageName
            $capture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
                -ScriptPath $StageRunnerPath -Arguments @(
                    '-OwnerRun', '-Stage', $stageName, '-Python', $Python
                )
            Write-TargetedOwnerCapturedOutput $capture
            $gateEvidence = Get-TargetedOwnerEvidenceDirectoryFromOutput -Capture $capture
            $entry = Get-IsolatedStageEvidenceRecord -StageName $stageName `
                -Directory $gateEvidence -ExitCode $capture.Code `
                -EvidenceReported (-not [string]::IsNullOrWhiteSpace($gateEvidence))
            if ($capture.Code -ne 0 -or -not [bool]$entry.reportPresent) {
                $entry.evidenceMissing = [bool](
                    -not [bool]$entry.reportPresent -and -not [bool]$entry.diagnosticsPresent
                )
                $stageResults.Add($entry)
                if ($capture.Code -ne 0) {
                    throw (New-TargetedOwnerFailure -Message "Source gate failed: $stageName" `
                        -ExitCode $capture.Code -FailureStage $stageName)
                }
                throw (New-TargetedOwnerFailure -Message "Source gate evidence missing: $stageName" `
                    -ExitCode 1 -FailureStage $stageName)
            }
            try {
                Assert-TargetedOwnerSourceGateReport -EvidenceDirectory $entry.evidenceDirectory `
                    -StageName $stageName -ManifestHash $manifestHash
            } catch {
                $entry.evidenceMissing = $true
                $stageResults.Add($entry)
                throw (New-TargetedOwnerFailure -Message "Source gate report rejected: $stageName" `
                    -ExitCode 1 -FailureStage $stageName)
            }
            $stageResults.Add($entry)
        }

        $currentStage = 'ImageAvailability'
        $dockerCapture = Invoke-IsolatedProcessCapture -FilePath $DockerCommand `
            -Arguments (@($DockerArgumentsPrefix) + @(
                'image', 'inspect', $Image, '--format', '{{json .RepoDigests}}'
            )) -WorkingDirectory $Root
        if ($dockerCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Pinned PostgreSQL image is not available locally; do not pull.' `
                -ExitCode $dockerCapture.Code -FailureStage $currentStage)
        }
        try {
            $repoDigests = @(($dockerCapture.StandardOutput -join '') | ConvertFrom-Json -ErrorAction Stop)
        } catch {
            throw (New-TargetedOwnerFailure -Message 'Local image digest inspection output was not valid JSON.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        if ($repoDigests -notcontains $Image) {
            throw (New-TargetedOwnerFailure -Message 'Local image does not expose the exact pinned repo digest.' `
                -ExitCode 1 -FailureStage $currentStage)
        }

        $currentStage = 'PrivateParent'
        $parentPath = Get-TargetedOwnerProtectedPath -Path $PrivateParent `
            -ProtectedRoot $ProtectedRoot -RequireDirectChild
        if (Test-Path -LiteralPath $parentPath) {
            throw (New-TargetedOwnerFailure -Message 'The unique targeted parent already exists; do not reuse it.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $null = [IO.Directory]::CreateDirectory($parentPath)
        $parentItem = Get-Item -LiteralPath $parentPath -Force
        if (-not $parentItem.PSIsContainer -or
            ($parentItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
            @(Get-ChildItem -LiteralPath $parentPath -Force).Count -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'New targeted parent is not a regular empty directory.' `
                -ExitCode 1 -FailureStage $currentStage)
        }

        $currentStage = 'Preflight'
        $preflightArguments = New-IsolatedOwnerInvocationArguments -Stage 'Preflight' `
            -Directory $parentPath -Image $Image
        $preflight = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments $preflightArguments
        Write-TargetedOwnerCapturedOutput $preflight
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'Preflight' -Directory '' `
            -ExitCode $preflight.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($preflight.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'H08 targeted Preflight failed.' `
                -ExitCode $preflight.Code -FailureStage $currentStage)
        }

        $currentStage = 'Prepare'
        $prepareArguments = New-IsolatedOwnerInvocationArguments -Stage 'Prepare' `
            -Directory $parentPath -Image $Image
        $prepare = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments $prepareArguments
        Write-TargetedOwnerCapturedOutput $prepare
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'Prepare' -Directory '' `
            -ExitCode $prepare.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($prepare.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'H08 targeted Prepare failed; preserve parent and do not retry.' `
                -ExitCode $prepare.Code -FailureStage $currentStage)
        }
        $runLine = @($prepare.Output | Where-Object {
            $_ -match '^Isolated run directory:\s+(.+)$'
        } | Select-Object -Last 1)
        if ($runLine.Count -ne 1) {
            throw (New-TargetedOwnerFailure -Message 'Unique prepared run directory was not reported.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $runCandidate = [Regex]::Match(
            [string]$runLine, '^Isolated run directory:\s+(.+)$'
        ).Groups[1].Value.Trim()
        $runDirectory = Assert-TargetedOwnerProtectedDirectory -Path $runCandidate `
            -ProtectedRoot $ProtectedRoot
        if ([IO.Path]::GetDirectoryName($runDirectory).TrimEnd('\') -ine
            $parentPath.TrimEnd('\')) {
            throw (New-TargetedOwnerFailure -Message 'Prepared run directory is outside the new targeted parent.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $entry['runDirectory'] = $runDirectory
        $ownershipPath = Join-Path $runDirectory 'ownership.json'
        $ownershipItem = Get-Item -LiteralPath $ownershipPath -Force -ErrorAction Stop
        if ($ownershipItem.PSIsContainer -or
            ($ownershipItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Prepared run ownership checkpoint missing or unsafe.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $owned = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($ownershipPath)
        ) -StageName 'Ownership'
        if ($owned.schemaVersion -cne 'isolated-integration-v1' -or
            $owned.authorization -cne 'ORG-R05-H02-OWNER-AUTH-001' -or
            $owned.runId -cne (Split-Path -Leaf $runDirectory) -or
            $owned.candidateSha256 -cne $manifestHash -or
            $owned.revision -cne $script:TargetedOwnerRevision -or
            $owned.image -cne $Image -or
            $owned.productionAllowed -ne $false -or
            $owned.database -cne ('nexus_val_' + ([string]$owned.runId -replace '^nexus-val-', '')) -or
            $owned.marker -cne ('nexus-validation:' + [string]$owned.runId)) {
            throw (New-TargetedOwnerFailure -Message 'Prepared ownership is not bound to the current candidate/run/image.' `
                -ExitCode 1 -FailureStage $currentStage)
        }

        $currentStage = 'AuthorizationCatalog'
        $catalogArguments = New-IsolatedOwnerInvocationArguments `
            -Stage 'AuthorizationCatalog' -Directory $runDirectory
        $catalogCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments $catalogArguments
        Write-TargetedOwnerCapturedOutput $catalogCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'AuthorizationCatalog' `
            -Directory '' -ExitCode $catalogCapture.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $catalogDiagnosticsPath = Join-Path $runDirectory 'authorization-catalog-diagnostics.json'
        if (Test-Path -LiteralPath $catalogDiagnosticsPath -PathType Leaf) {
            $diagnosticsItem = Get-Item -LiteralPath $catalogDiagnosticsPath -Force
            if ($diagnosticsItem.PSIsContainer -or
                ($diagnosticsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw (New-TargetedOwnerFailure -Message 'Authorization catalog diagnostics path is unsafe.' `
                    -ExitCode 1 -FailureStage $currentStage)
            }
            $entry['diagnosticsPath'] = $diagnosticsItem.FullName
            $entry['diagnosticsSha256'] = (
                Get-FileHash -LiteralPath $diagnosticsItem.FullName -Algorithm SHA256
            ).Hash.ToLowerInvariant()
            $entry['diagnosticsPresent'] = $true
            $entry['diagnosticsExpected'] = $true
        }
        $stageResults.Add($entry)
        if ($catalogCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'IAM 008 authorization catalog failed; preserve target and diagnostics.' `
                -ExitCode $catalogCapture.Code -FailureStage $currentStage)
        }
        $authorizationDocument = ConvertFrom-SingleJsonDocument `
            -Text $catalogCapture.StandardOutput -StageName 'AuthorizationCatalog'
        Assert-AuthorizationCatalogSuccessDocument -Document $authorizationDocument -Owned $owned
        $authorizationEvidence = Join-Path $runDirectory 'authorization-contracts.json'
        if (Test-Path -LiteralPath $authorizationEvidence) {
            $existingAuthorization = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText($authorizationEvidence)
            ) -StageName 'AuthorizationCatalogEvidence'
            if ($existingAuthorization.schemaVersion -cne $authorizationDocument.schemaVersion -or
                $existingAuthorization.passed -ne $true -or
                $existingAuthorization.runId -cne $authorizationDocument.runId -or
                $existingAuthorization.candidateSha256 -cne $authorizationDocument.candidateSha256 -or
                $existingAuthorization.revision -cne $authorizationDocument.revision -or
                $existingAuthorization.authorizationBodiesSha256 -cne
                    $authorizationDocument.authorizationBodiesSha256) {
                throw (New-TargetedOwnerFailure -Message 'Existing authorization evidence conflicts; preserve it.' `
                    -ExitCode 1 -FailureStage $currentStage)
            }
        } else {
            Write-VerbatimJsonEvidence -Path $authorizationEvidence `
                -Text $catalogCapture.StandardOutput
        }

        $currentStage = 'SQLRegression'
        $sqlArguments = New-IsolatedOwnerInvocationArguments `
            -Stage 'SQLRegression' -Directory $runDirectory
        $sqlCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments $sqlArguments
        Write-TargetedOwnerCapturedOutput $sqlCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'SQLRegression' `
            -Directory '' -ExitCode $sqlCapture.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($sqlCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'H08 SQLRegression failed; preserve target.' `
                -ExitCode $sqlCapture.Code -FailureStage $currentStage)
        }
        $sqlDocument = ConvertFrom-SingleJsonDocument `
            -Text $sqlCapture.StandardOutput -StageName 'SQLRegression'
        if ($sqlDocument.schemaVersion -cne 'iam-p01-h08-sql-regression-v1' -or
            $sqlDocument.passed -ne $true -or $sqlDocument.readOnly -ne $true -or
            $sqlDocument.productionAllowed -ne $false -or
            $sqlDocument.runId -cne [string]$owned.runId -or
            $sqlDocument.candidateSha256 -cne [string]$owned.candidateSha256 -or
            $sqlDocument.revision -cne $script:TargetedOwnerRevision -or
            $sqlDocument.h08.privateActivityAndAppendDenied -ne $true -or
            $sqlDocument.h08.historicalPoliciesUnchanged -ne $true) {
            throw (New-TargetedOwnerFailure -Message 'Structured SQLRegression evidence predicate failed.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $permissionEvidence = Join-Path $runDirectory 'permission-validation.json'
        if (Test-Path -LiteralPath $permissionEvidence) {
            $existingPermission = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText($permissionEvidence)
            ) -StageName 'SQLRegressionEvidence'
            if ($existingPermission.schemaVersion -cne $sqlDocument.schemaVersion -or
                $existingPermission.passed -ne $true -or
                $existingPermission.runId -cne $sqlDocument.runId -or
                $existingPermission.candidateSha256 -cne $sqlDocument.candidateSha256 -or
                $existingPermission.revision -cne $sqlDocument.revision) {
                throw (New-TargetedOwnerFailure -Message 'Existing permission evidence conflicts; preserve it.' `
                    -ExitCode 1 -FailureStage $currentStage)
            }
        } else {
            Write-VerbatimJsonEvidence -Path $permissionEvidence -Text $sqlCapture.StandardOutput
        }

        $currentStage = 'AuditReview'
        $auditArguments = New-IsolatedOwnerInvocationArguments `
            -Stage 'AuditReview' -Directory $runDirectory
        $auditCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments $auditArguments
        Write-TargetedOwnerCapturedOutput $auditCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'AuditReview' `
            -Directory '' -ExitCode $auditCapture.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($auditCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'H08 AuditReview failed; preserve target.' `
                -ExitCode $auditCapture.Code -FailureStage $currentStage)
        }
        $auditReviewPath = Join-Path $runDirectory 'audit-review.json'
        $auditReviewItem = Get-Item -LiteralPath $auditReviewPath -Force -ErrorAction Stop
        if ($auditReviewItem.PSIsContainer -or
            ($auditReviewItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Audit review evidence missing or unsafe.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $reviewData = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($auditReviewPath)
        ) -StageName 'AuditReview'
        if ($reviewData.schemaVersion -cne 'iam-p01-audit-review-v1' -or
            $reviewData.runId -cne [string]$owned.runId -or
            $reviewData.candidateSha256 -cne $manifestHash -or
            $reviewData.revision -cne $script:TargetedOwnerRevision -or
            $reviewData.chainIntegrityVerified -ne $true -or
            $reviewData.productionAllowed -ne $false -or
            $reviewData.autoApprovalGranted -ne $false -or
            [string]$reviewData.installedAuditFunctionBodySha256 -notmatch '^[a-f0-9]{64}$' -or
            [string]$reviewData.authorizationBodiesSha256 -notmatch '^[a-f0-9]{64}$' -or
            [long]$reviewData.databaseBytes -lt 1) {
            throw (New-TargetedOwnerFailure -Message 'Audit review evidence is incomplete or not run-bound.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        if ($reviewData.authorizationBodiesSha256 -cne
            $authorizationDocument.authorizationBodiesSha256) {
            throw (New-TargetedOwnerFailure -Message 'Authorization bodies changed after catalog validation.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        Write-Host ('Authorization body-set SHA256: ' + $reviewData.authorizationBodiesSha256)
        Write-Host ('Installed Audit body SHA256: ' + $reviewData.installedAuditFunctionBodySha256)
        Write-Host ('Current database bytes: ' + $reviewData.databaseBytes)

        $currentStage = 'OwnerApprovals'
        $approvedAuthorization = Assert-OwnerHashApproval `
            -Value (& $ReadHostPrompt 'Type the exact independently Owner-reviewed authorization body-set SHA256; blank aborts') `
            -Expected ([string]$reviewData.authorizationBodiesSha256) `
            -Message 'Independent explicit Owner approval of 008 Audit capability bodies is required.'
        $approvedAudit = Assert-OwnerHashApproval `
            -Value (& $ReadHostPrompt 'Type the exact Owner-approved installed Audit body SHA256; blank aborts') `
            -Expected ([string]$reviewData.installedAuditFunctionBodySha256) `
            -Message 'Explicit matching Owner Audit-body approval is required.'
        $approvedMaxBytes = ConvertTo-ApprovedDatabaseBound `
            -Value (& $ReadHostPrompt ('Type the explicit Owner-approved max database bytes (>= ' + $reviewData.databaseBytes + '); blank aborts')) `
            -CurrentDatabaseBytes ([long]$reviewData.databaseBytes)

        $currentStage = 'TargetedPostgreSQL'
        $targetedOutput = Join-Path $evidenceDirectoryPath $script:TargetedOwnerTargetedReportFile
        $targetedArguments = @(
            '-B', $HarnessPath, '--owner-run', '--scenario-set', 'targeted',
            '--directory', $runDirectory,
            '--secrets', (Join-Path $runDirectory 'credentials'),
            '--output', $targetedOutput,
            '--approved-audit-body-sha256', $approvedAudit,
            '--approved-authorization-bodies-sha256', $approvedAuthorization,
            '--approved-max-database-bytes', [string]$approvedMaxBytes
        )
        $targetedCapture = Invoke-IsolatedProcessCapture -FilePath $Python `
            -Arguments $targetedArguments -WorkingDirectory $Root
        Write-TargetedOwnerCapturedOutput $targetedCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'TargetedPostgreSQL' `
            -Directory $evidenceDirectoryPath -ExitCode $targetedCapture.Code `
            -EvidenceReported $true `
            -ReportFileName $script:TargetedOwnerTargetedReportFile `
            -DiagnosticsFileName $script:TargetedOwnerDiagnosticsFile
        if (-not [bool]$entry.reportPresent -and -not [bool]$entry.diagnosticsPresent) {
            $entry.evidenceMissing = $true
        } else {
            $entry.evidenceMissing = $false
        }
        $stageResults.Add($entry)
        if ($targetedCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message (
                'Targeted PostgreSQL integration failed closed; preserve target, run directory and evidence.'
            ) -ExitCode $targetedCapture.Code -FailureStage $currentStage)
        }
        if (-not [bool]$entry.reportPresent) {
            throw (New-TargetedOwnerFailure -Message 'Targeted PostgreSQL report evidence is missing.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        if (-not [bool]$entry.diagnosticsPresent) {
            throw (New-TargetedOwnerFailure -Message 'Targeted PostgreSQL diagnostics evidence is missing.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $targetedReport = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($targetedOutput)
        ) -StageName 'TargetedPostgreSQL'
        $diagnosticsPath = Join-Path $evidenceDirectoryPath $script:TargetedOwnerDiagnosticsFile
        $diagnosticsReport = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($diagnosticsPath)
        ) -StageName 'TargetedDiagnostics'
        Assert-TargetedOwnerTargetedReport -Report $targetedReport -Ownership $owned `
            -ManifestHash $manifestHash -Image $Image
        $scenarioInventoryValidated = $true
        Assert-TargetedOwnerDiagnostics -Diagnostics $diagnosticsReport -Ownership $owned `
            -ManifestHash $manifestHash
        $diagnosticsValidated = $true
        $currentStage = 'Completed'
        $exitCode = 0
    } catch {
        $failureInfo = Get-TargetedOwnerFailureInfo -ErrorRecord $_ -FallbackStage $currentStage
        $exitCode = $failureInfo.ExitCode
        $currentStage = $failureInfo.FailureStage
        $failureMessage = $_.Exception.Message
        if ([string]::IsNullOrWhiteSpace($failureMessage)) {
            $failureMessage = 'Targeted Owner validation failed closed.'
        }
        [Console]::Error.WriteLine($failureMessage)
    } finally {
        if ($environmentSet) {
            Restore-TargetedOwnerEnvironment -Before $beforeEnvironment
        }
        if (-not [string]::IsNullOrWhiteSpace($evidenceDirectoryPath) -and
            (Test-Path -LiteralPath $evidenceDirectoryPath -PathType Container)) {
            $registry = [ordered]@{
                targetedReport = Get-ApprovedEvidenceFileRecord -Directory $evidenceDirectoryPath `
                    -Name $script:TargetedOwnerTargetedReportFile
                diagnostics = Get-ApprovedEvidenceFileRecord -Directory $evidenceDirectoryPath `
                    -Name $script:TargetedOwnerDiagnosticsFile
                authorizationContracts = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'authorization-contracts.json'
                }
                permissionValidation = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'permission-validation.json'
                }
                auditReview = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'audit-review.json'
                }
                authorizationCatalogDiagnostics = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'authorization-catalog-diagnostics.json'
                }
                attemptMarker = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'targeted-integration-attempt.json'
                }
            }
            $report = [ordered]@{
                schemaVersion = 'iam-p01-h08-016-targeted-owner-v1'
                status = if ($exitCode -eq 0) { 'passed' } else { 'failed' }
                exitCode = $exitCode
                ownerRun = [bool]$OwnerRun
                candidateSha256 = $manifestHash
                image = $Image
                privateParent = $PrivateParent
                runDirectory = $runDirectory
                failedStage = if ($exitCode -eq 0) { $null } else { $currentStage }
                failureMessage = if ($exitCode -eq 0) { $null } else { $failureMessage }
                stages = @($stageResults.ToArray())
                evidence = $registry
                validation = [ordered]@{
                    scenarioIdentifiers = @($script:TargetedOwnerScenarioIds)
                    scenarioInventoryValidated = [bool]$scenarioInventoryValidated
                    diagnosticsValidated = [bool]$diagnosticsValidated
                    approvalsRequired = $true
                    approvalsValidated = [bool](
                        -not [string]::IsNullOrWhiteSpace($approvedAudit) -and
                        -not [string]::IsNullOrWhiteSpace($approvedAuthorization) -and
                        $approvedMaxBytes -ge 1
                    )
                }
                automaticRetry = $false
                automaticAdoption = $false
                automaticCleanup = $false
                targetedTargetReusableForFullValidation = $false
                productionAllowed = $false
                engineeringAcceptanceGranted = $false
                runtimeAcceptanceGranted = $false
            }
            try {
                Write-VerbatimJsonEvidence -Path (
                    Join-Path $evidenceDirectoryPath 'report.json'
                ) -Text (($report | ConvertTo-Json -Depth 12) + "`n")
            } catch {
                [Console]::Error.WriteLine('Failed to persist targeted owner cycle report.')
            }
            Write-Host ('Evidence: ' + $evidenceDirectoryPath)
        }
    }
    return [int]$exitCode
}

function Invoke-TargetedOwnerMain {
    param(
        [bool]$OwnerRun,
        [string]$PrivateParent,
        [string]$Image
    )
    if (-not $OwnerRun) {
        [Console]::Error.WriteLine('OwnerRun required; no stage executed.')
        return 1
    }
    $configuration = Get-TargetedOwnerDefaultConfiguration
    return Invoke-TargetedOwnerWorkflow -OwnerRun $OwnerRun `
        -PrivateParent $PrivateParent -Image $Image `
        -Root $configuration.Root `
        -ManifestPath $configuration.ManifestPath `
        -StageRunnerPath $configuration.StageRunnerPath `
        -IsolatedOwnerPath $configuration.IsolatedOwnerPath `
        -HarnessPath $configuration.HarnessPath `
        -Python $configuration.Python `
        -ProtectedRoot $configuration.ProtectedRoot `
        -PowerShellPath $configuration.PowerShellPath `
        -DockerCommand $configuration.DockerCommand `
        -DockerArgumentsPrefix $configuration.DockerArgumentsPrefix
}

if ($MyInvocation.InvocationName -ne '.') {
    $code = Invoke-TargetedOwnerMain -OwnerRun ([bool]$OwnerRun) `
        -PrivateParent $PrivateParent -Image $Image
    exit $code
}
