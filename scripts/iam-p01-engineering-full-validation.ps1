# Engineering-only full isolated IAM P01 validation workflow.
#
# Clearly separated from the official Owner acceptance workflow. It runs the
# existing production stage helpers against a new task-owned isolated target
# below an engineering protected root, derives fresh synthetic approvals from
# that target's own audit review, never touches C:\OwnerProtected or preserved
# targets, never cleans/retries/reuses a failed target, and never grants Owner
# acceptance or Production authority.
param(
    [Parameter(Mandatory = $true)][switch]$OwnerRun,
    [ValidateSet('Fresh', 'Upgrade006', 'Upgrade007')]
    [string]$Mode = 'Fresh',
    [string]$PrivateParent,
    [string]$EngineRoot = (Join-Path $env:LOCALAPPDATA 'Temp\opencode\iam-p01-engineering-protected'),
    [string]$Image = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd',
    [string]$BrowserExecutable = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    [string]$EvidenceDirectory,
    [switch]$SkipSourceGates
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if (-not $OwnerRun) {
    [Console]::Error.WriteLine('Engineering validation OwnerRun switch required; no live operation executed.')
    exit 1
}

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $root 'scripts\iam-p01-output-contract.ps1')
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$python = Join-Path $root '.venv-fp005\Scripts\python.exe'
$isolated = Join-Path $root 'scripts\iam-p01-isolated-owner.ps1'
$runner = Join-Path $root 'scripts\acc01-iam-p01-owner-validation.ps1'
$manifestPath = Join-Path $root 'docs\acc01-iam-p01-source-delta.json'
$ownerPy = Join-Path $root 'scripts\iam_p01_isolated_owner.py'
$sealVerifier = Join-Path $root 'scripts\iam_p01_engineering_seal_verify.py'
$consoleDir = [IO.Path]::GetFullPath((Join-Path $root 'apps\web-console\dist'))
$approvedRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Temp\opencode'))
$pythonPath = @(
    'packages/domain/src', 'packages/application/src', 'packages/persistence/src',
    'packages/identity-adapters/src', 'packages/policy-engine/src',
    'apps/control-plane/src', 'scripts'
) | ForEach-Object { Join-Path $root $_ } | Join-String -Separator ([IO.Path]::PathSeparator)
$stageRecords = [Collections.Generic.List[object]]::new()
$sourceGateRecords = [Collections.Generic.List[object]]::new()
$currentStage = 'Initialization'
$privateParentPath = $null
$runDirectory = $null
$evidenceDirectoryPath = $null
$reportPath = $null
$status = 'failed'
$failureMessage = $null
$manifestHash = $null
$candidateVerified = $false
$sealVerificationPath = $null
$sealVerificationSha256 = $null
$owned = $null
$auditReviewData = $null
$approvedAuthorizationHash = $null
$approvedAuditHash = $null
$approvedMaxBytes = $null
$stageLogDirectory = $null

function Assert-EngineeringRoot {
    param([string]$Path)
    $full = [IO.Path]::GetFullPath($Path)
    if ($full -ieq 'C:\OwnerProtected' -or
        $full.StartsWith('C:\OwnerProtected\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Engineering validation must not use the preserved Owner protected root.'
    }
    return $full
}

function Write-StageLog {
    param([string]$Label, [string]$Suffix, [AllowEmptyString()][string]$Text)
    if ($null -eq $stageLogDirectory) { return }
    $safe = ($Label -replace '[^A-Za-z0-9._-]', '_')
    [IO.File]::WriteAllText(
        (Join-Path $stageLogDirectory ($safe + '.' + $Suffix + '.txt')),
        $Text, [Text.UTF8Encoding]::new($false)
    )
}

function Invoke-EngineeringCapture {
    param(
        [Parameter(Mandatory = $true)][string]$Label,
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [hashtable]$Environment
    )
    $capture = Invoke-IsolatedProcessCapture -FilePath $FilePath -Arguments $Arguments `
        -WorkingDirectory $root -Environment $Environment
    Write-StageLog -Label $Label -Suffix 'stdout' -Text ([string]$capture.StandardOutput)
    Write-StageLog -Label $Label -Suffix 'stderr' -Text ([string]$capture.StandardError)
    return $capture
}

function Write-FailureOutput {
    param($Capture, [string]$Stage)
    if ($null -eq $Capture) { return }
    [Console]::Error.WriteLine('Engineering stage failed: ' + $Stage + '; exit=' + $Capture.Code)
    foreach ($line in @($Capture.StandardError -split "\r?\n")) {
        if (-not [string]::IsNullOrWhiteSpace($line)) {
            [Console]::Error.WriteLine($line)
        }
    }
}

function Invoke-IsolatedStage {
    param(
        [Parameter(Mandatory = $true)][string]$Stage,
        [string[]]$ExtraArguments = @()
    )
    $arguments = @('-NoProfile', '-File', $isolated, '-OwnerRun', '-Stage', $Stage) + $ExtraArguments
    $capture = Invoke-EngineeringCapture -Label $Stage -FilePath $pwsh -Arguments $arguments
    if ($capture.Code -ne 0) {
        Write-FailureOutput -Capture $capture -Stage $Stage
        throw ('Engineering isolated stage failed: ' + $Stage + ' (exit ' + $capture.Code + ')')
    }
    $record = Get-IsolatedStageEvidenceRecord -StageName $Stage -Directory '' `
        -ExitCode 0 -EvidenceReported $false
    $record.evidenceMissing = $false
    if ($Stage -in @('PostgreSQL', 'DurableHTTP', 'Browser')) {
        $record.diagnosticsExpected = ($Stage -in @('PostgreSQL', 'Browser'))
        if ($Stage -in @('PostgreSQL', 'Browser')) {
            $diagnosticsSource = if ($Stage -eq 'PostgreSQL') {
                'postgresql-validation-diagnostics.json'
            } else { 'browser-validation-diagnostics.json' }
            # Diagnostics are recorded later from the external evidence directory.
        }
    }
    $stageRecords.Add($record)
    Write-Host ('ENGINEERING STAGE PASSED: ' + $Stage)
    return $capture
}

function Get-ExternalEvidenceEntry {
    param([string]$RunDir, [string]$StageName)
    $registryPath = Join-Path $RunDir 'external-evidence.json'
    if (-not (Test-Path -LiteralPath $registryPath -PathType Leaf)) {
        throw ('External evidence registry missing after ' + $StageName)
    }
    $entries = @(Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json)
    $matches = @($entries | Where-Object { $_.stage -ceq $StageName })
    if ($matches.Count -ne 1) {
        throw ('External evidence registry entry count invalid for ' + $StageName)
    }
    return $matches[0]
}

function Assert-ExternalEvidenceFile {
    param([string]$RunDir, [string]$StageName, [string]$FileName, [string]$ExpectedSchema)
    $entry = Get-ExternalEvidenceEntry -RunDir $RunDir -StageName $StageName
    $dir = Resolve-ApprovedEvidenceDirectory -Path ([string]$entry.directory)
    if ($null -eq $dir) { throw ('External evidence directory is not approved: ' + $StageName) }
    $path = Join-Path $dir $FileName
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw ('External evidence artifact missing: ' + $StageName + '/' + $FileName)
    }
    $doc = ConvertFrom-SingleJsonDocument -Text ([IO.File]::ReadAllText($path)) -StageName $StageName
    if ($doc.status -cne 'passed') { throw ('External evidence not passed: ' + $StageName) }
    if (-not [string]::IsNullOrWhiteSpace($ExpectedSchema) -and $doc.schemaVersion -cne $ExpectedSchema) {
        throw ('External evidence schema mismatch: ' + $StageName)
    }
    return [pscustomobject]@{ Document = $doc; Path = $path; Directory = $dir; Entry = $entry }
}

function Get-ExternalReportRecord {
    param([string]$RunDir, [string]$StageName)
    $entry = Get-ExternalEvidenceEntry -RunDir $RunDir -StageName $StageName
    $dir = Resolve-ApprovedEvidenceDirectory -Path ([string]$entry.directory)
    if ($null -eq $dir) { throw ('External evidence directory is not approved: ' + $StageName) }
    $record = Get-IsolatedStageEvidenceRecord -StageName $StageName -Directory $dir `
        -ExitCode 0 -EvidenceReported $true
    $report = ConvertFrom-SingleJsonDocument -Text ([IO.File]::ReadAllText((Join-Path $dir 'report.json'))) `
        -StageName ($StageName + 'Report')
    if ($report.stage -cne $StageName -or $report.status -cne 'passed' -or
        $report.sourceInventorySha256 -cne $manifestHash -or
        $report.productionAllowed -ne $false -or
        $report.runtimeAcceptanceGranted -ne $false -or
        $report.engineeringAcceptanceGranted -ne $false) {
        throw ('External report binding failed: ' + $StageName)
    }
    return $record
}

function Set-StageRecordEvidence {
    param([string]$StageName, $Record)
    for ($i = 0; $i -lt $stageRecords.Count; $i++) {
        if ([string]$stageRecords[$i].stage -ceq $StageName) {
            $stageRecords[$i] = $Record
            return
        }
    }
}

try {
    $rootFull = Assert-EngineeringRoot -Path $EngineRoot
    if (-not (Test-Path -LiteralPath $rootFull -PathType Container)) {
        $null = [IO.Directory]::CreateDirectory($rootFull)
    }
    $rootItem = Get-Item -LiteralPath $rootFull -Force
    if (-not $rootItem.PSIsContainer -or
        ($rootItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Engineering protected root must be a regular non-reparse directory.'
    }
    if ([string]::IsNullOrWhiteSpace($PrivateParent)) {
        $privateParentPath = Join-Path $rootFull ('IAM-P01-ENG-' + $Mode + '-' + [Guid]::NewGuid().ToString('N'))
    } else {
        $privateParentPath = [IO.Path]::GetFullPath($PrivateParent)
        if ([IO.Path]::GetDirectoryName($privateParentPath).TrimEnd('\') -ine $rootFull.TrimEnd('\') -or
            -not $privateParentPath.StartsWith($rootFull.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Private parent must be a direct child of the engineering protected root.'
        }
        if (Test-Path -LiteralPath $privateParentPath) {
            throw 'Engineering private parent already exists; do not reuse preserved targets.'
        }
    }
    if ([string]::IsNullOrWhiteSpace($EvidenceDirectory)) {
        $evidenceDirectoryPath = Join-Path $approvedRoot ('iam-p01-eng-full-' + $Mode + '-' + [Guid]::NewGuid().ToString('N'))
    } else {
        $evidenceDirectoryPath = [IO.Path]::GetFullPath($EvidenceDirectory)
        if (-not $evidenceDirectoryPath.StartsWith($approvedRoot.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -or
            $evidenceDirectoryPath -ieq $approvedRoot) {
            throw 'Engineering evidence directory must be below the approved temporary root.'
        }
    }
    if (Test-Path -LiteralPath $evidenceDirectoryPath) {
        throw 'Engineering evidence directory already exists; preserve it and use a fresh path.'
    }
    $null = [IO.Directory]::CreateDirectory($evidenceDirectoryPath)
    $stageLogDirectory = Join-Path $evidenceDirectoryPath 'stage-logs'
    $null = [IO.Directory]::CreateDirectory($stageLogDirectory)
    $reportPath = Join-Path $evidenceDirectoryPath 'full-report.json'
    foreach ($path in @($python, $isolated, $runner, $manifestPath, $ownerPy, $sealVerifier, $BrowserExecutable)) {
        $item = Get-Item -LiteralPath $path -Force
        if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw ('Required engineering file missing or unsafe: ' + $path)
        }
    }
    $browserItem = Get-Item -LiteralPath $BrowserExecutable -Force
    $browserSha256 = (Get-FileHash -LiteralPath $browserItem.FullName -Algorithm SHA256).Hash.ToLowerInvariant()

    $currentStage = 'CandidateSourceIntegrity'
    $manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $integrity = Invoke-EngineeringCapture -Label 'CandidateSourceIntegrity' -FilePath $python `
        -Arguments @('-B', $ownerPy, '--owner-run', '--action', 'source-integrity') `
        -Environment @{ PYTHONPATH = $pythonPath; PYTHONDONTWRITEBYTECODE = '1'; PYTHONNOUSERSITE = '1' }
    if ($integrity.Code -ne 0) {
        Write-FailureOutput -Capture $integrity -Stage $currentStage
        throw 'Candidate source-integrity verification failed.'
    }
    $integrityDoc = ConvertFrom-SingleJsonDocument -Text $integrity.StandardOutput -StageName 'SourceIntegrity'
    if ($integrityDoc.schemaVersion -cne 'iam-p01-source-integrity-v1' -or
        $integrityDoc.candidateSha256 -cne $manifestHash -or
        $integrityDoc.taskPathCount -ne 245 -or
        $integrityDoc.productionAllowed -ne $false) {
        throw 'Candidate source-integrity document mismatch.'
    }
    $candidateVerified = $true

    if (-not $SkipSourceGates) {
        $sourceGates = @(
            'SourceIntegrity', 'Preservation', 'Application', 'Boundaries', 'Contracts',
            'MemoryHTTP', 'Domain', 'Console', 'AuthorizationContracts'
        )
        foreach ($stageName in $sourceGates) {
            $currentStage = $stageName
            $capture = Invoke-EngineeringCapture -Label ('gate-' + $stageName) -FilePath $pwsh `
                -Arguments @('-NoProfile', '-File', $runner, '-OwnerRun', '-Stage', $stageName, '-Python', $python)
            if ($capture.Code -ne 0) {
                Write-FailureOutput -Capture $capture -Stage $stageName
                throw ('Engineering source gate failed: ' + $stageName + ' (exit ' + $capture.Code + ')')
            }
            $evidenceLine = @($capture.Output | Select-String -Pattern '^Evidence:\s+(.+)$' | Select-Object -Last 1)
            if ($evidenceLine.Count -ne 1) { throw ('Source gate evidence line missing: ' + $stageName) }
            $gateEvidence = ([string]$evidenceLine[0].Line -replace '^Evidence:\s+', '').Trim()
            $gateRecord = Get-IsolatedStageEvidenceRecord -StageName $stageName -Directory $gateEvidence `
                -ExitCode 0 -EvidenceReported $true
            if (-not [bool]$gateRecord.reportPresent) { throw ('Source gate report missing: ' + $stageName) }
            $gateReport = ConvertFrom-SingleJsonDocument `
                -Text ([IO.File]::ReadAllText((Join-Path $gateEvidence 'report.json'))) `
                -StageName ($stageName + 'Report')
            if ($gateReport.stage -cne $stageName -or $gateReport.status -cne 'passed' -or
                $gateReport.sourceInventorySha256 -cne $manifestHash -or
                $gateReport.productionAllowed -ne $false) {
                throw ('Source gate report binding failed: ' + $stageName)
            }
            $sourceGateRecords.Add($gateRecord)
            $stageRecords.Add($gateRecord)
            Write-Output ('ENGINEERING SOURCE GATE PASSED: ' + $stageName)
        }
    }

    $currentStage = 'ImageAvailability'
    $inspect = Invoke-EngineeringCapture -Label 'ImageAvailability' -FilePath 'docker' `
        -Arguments @('image', 'inspect', $Image, '--format', '{{json .RepoDigests}}')
    if ($inspect.Code -ne 0) { throw 'Pinned PostgreSQL image is not available locally; do not pull.' }
    $repoDigests = @(($inspect.StandardOutput.Trim()) | ConvertFrom-Json)
    if ($repoDigests -notcontains $Image) { throw 'Local image does not expose the exact pinned repo digest.' }

    $currentStage = 'PrivateParent'
    $null = [IO.Directory]::CreateDirectory($privateParentPath)
    $parentItem = Get-Item -LiteralPath $privateParentPath -Force
    if (-not $parentItem.PSIsContainer -or
        ($parentItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
        @(Get-ChildItem -LiteralPath $privateParentPath -Force).Count -ne 0) {
        throw 'New engineering private parent is not a regular empty directory.'
    }

    $currentStage = 'Preflight'
    [void](Invoke-IsolatedStage -Stage 'Preflight' -ExtraArguments @('-Directory', $privateParentPath, '-Image', $Image))

    $currentStage = if ($Mode -eq 'Fresh') { 'Prepare' } else { 'Upgrade' }
    $prepareArguments = @('-Directory', $privateParentPath, '-Image', $Image)
    if ($Mode -eq 'Upgrade006') { $prepareArguments += @('-UpgradeFrom', 'acc01_006') }
    elseif ($Mode -eq 'Upgrade007') { $prepareArguments += @('-UpgradeFrom', 'acc01_007') }
    $prepared = Invoke-IsolatedStage -Stage $currentStage -ExtraArguments $prepareArguments
    $runLineMatches = [Regex]::Matches([string]$prepared.StandardOutput, '(?m)^Isolated run directory:\s+(.+?)\s*$')
    if ($runLineMatches.Count -lt 1) { throw 'Prepared engineering run directory was not reported.' }
    $runDirectory = [IO.Path]::GetFullPath($runLineMatches[$runLineMatches.Count - 1].Groups[1].Value.Trim())
    if ([IO.Path]::GetDirectoryName($runDirectory).TrimEnd('\') -ine $privateParentPath.TrimEnd('\')) {
        throw 'Prepared run directory is outside the new engineering private parent.'
    }
    $ownershipPath = Join-Path $runDirectory 'ownership.json'
    $owned = ConvertFrom-SingleJsonDocument -Text ([IO.File]::ReadAllText($ownershipPath)) -StageName 'Ownership'
    if ($owned.runId -cne (Split-Path -Leaf $runDirectory) -or
        $owned.candidateSha256 -cne $manifestHash -or $owned.revision -cne 'acc01_008' -or
        $owned.productionAllowed -ne $false) {
        throw 'Prepared ownership is not bound to the engineering candidate/run.'
    }

    $currentStage = 'AuthorizationCatalog'
    $catalogCapture = Invoke-IsolatedStage -Stage 'AuthorizationCatalog' -ExtraArguments @('-Directory', $runDirectory)
    $catalogDoc = ConvertFrom-SingleJsonDocument -Text $catalogCapture.StandardOutput -StageName 'AuthorizationCatalog'
    Assert-AuthorizationCatalogSuccessDocument -Document $catalogDoc -Owned $owned
    Write-VerbatimJsonEvidence -Path (Join-Path $runDirectory 'authorization-contracts.json') -Text $catalogCapture.StandardOutput
    $catalogDiagnosticsPath = Join-Path $runDirectory 'authorization-catalog-diagnostics.json'
    if (-not (Test-Path -LiteralPath $catalogDiagnosticsPath -PathType Leaf)) {
        throw 'Authorization catalog diagnostics evidence missing.'
    }
    $lastRecord = $stageRecords[$stageRecords.Count - 1]
    $lastRecord.diagnosticsPath = $catalogDiagnosticsPath
    $lastRecord.diagnosticsSha256 = (Get-FileHash -LiteralPath $catalogDiagnosticsPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $lastRecord.diagnosticsPresent = $true
    $lastRecord.diagnosticsExpected = $true
    $stageRecords[$stageRecords.Count - 1] = $lastRecord

    $currentStage = 'SQLRegression'
    $sqlCapture = Invoke-IsolatedStage -Stage 'SQLRegression' -ExtraArguments @('-Directory', $runDirectory)
    $sqlDoc = ConvertFrom-SingleJsonDocument -Text $sqlCapture.StandardOutput -StageName 'SQLRegression'
    if ($sqlDoc.schemaVersion -cne 'iam-p01-h08-sql-regression-v1' -or $sqlDoc.passed -ne $true -or
        $sqlDoc.readOnly -ne $true -or $sqlDoc.runId -cne [string]$owned.runId -or
        $sqlDoc.candidateSha256 -cne [string]$owned.candidateSha256 -or
        $sqlDoc.revision -cne 'acc01_008' -or
        $sqlDoc.h08.privateActivityAndAppendDenied -ne $true -or
        $sqlDoc.h08.historicalPoliciesUnchanged -ne $true) {
        throw 'Structured permission regression evidence is incomplete or bound to another run.'
    }
    Write-VerbatimJsonEvidence -Path (Join-Path $runDirectory 'permission-validation.json') -Text $sqlCapture.StandardOutput

    $currentStage = 'AuditReview'
    [void](Invoke-IsolatedStage -Stage 'AuditReview' -ExtraArguments @('-Directory', $runDirectory))
    $auditReviewPath = Join-Path $runDirectory 'audit-review.json'
    $auditReviewData = ConvertFrom-SingleJsonDocument -Text ([IO.File]::ReadAllText($auditReviewPath)) -StageName 'AuditReview'
    if ($auditReviewData.chainIntegrityVerified -ne $true -or
        [string]$auditReviewData.authorizationBodiesSha256 -notmatch '^[a-f0-9]{64}$' -or
        [string]$auditReviewData.installedAuditFunctionBodySha256 -notmatch '^[a-f0-9]{64}$' -or
        $auditReviewData.autoApprovalGranted -ne $false -or
        $auditReviewData.ownerApprovalRequired -ne $true -or
        $auditReviewData.productionAllowed -ne $false -or
        [long]$auditReviewData.databaseBytes -lt 1) {
        throw 'Audit review is incomplete or violates the engineering evidence boundary.'
    }
    if ([string]$auditReviewData.authorizationBodiesSha256 -cne [string]$catalogDoc.authorizationBodiesSha256) {
        throw 'Authorization bodies changed after catalog validation.'
    }
    # Synthetic engineering approval derived from the fresh target's own review.
    $approvedAuthorizationHash = [string]$auditReviewData.authorizationBodiesSha256
    $approvedAuditHash = [string]$auditReviewData.installedAuditFunctionBodySha256
    $approvedMaxBytes = [long][Math]::Max([long]$auditReviewData.databaseBytes * 2, 268435456)
    Write-Output ('ENGINEERING SYNTHETIC APPROVALS: authorizationBodiesSha256=' + $approvedAuthorizationHash +
        ' installedAuditFunctionBodySha256=' + $approvedAuditHash +
        ' approvedMaxDatabaseBytes=' + $approvedMaxBytes)

    $currentStage = 'PostgreSQL'
    [void](Invoke-IsolatedStage -Stage 'PostgreSQL' -ExtraArguments @(
        '-Directory', $runDirectory,
        '-ApprovedAuditBodySha256', $approvedAuditHash,
        '-ApprovedAuthorizationBodiesSha256', $approvedAuthorizationHash,
        '-ApprovedMaxDatabaseBytes', [string]$approvedMaxBytes
    ))
    $postgresArtifact = Assert-ExternalEvidenceFile -RunDir $runDirectory -StageName 'PostgreSQL' `
        -FileName 'postgresql-validation.json' -ExpectedSchema 'acc01-iam-p01-pg-validation-v1'
    if ($postgresArtifact.Document.taskId -cne [string]$owned.runId -or
        $postgresArtifact.Document.clusterId -cne [string]$owned.clusterId -or
        $postgresArtifact.Document.revision -cne 'acc01_008') {
        throw 'PostgreSQL evidence is not bound to the current engineering target.'
    }
    Set-StageRecordEvidence -StageName 'PostgreSQL' -Record (Get-ExternalReportRecord -RunDir $runDirectory -StageName 'PostgreSQL')

    $currentStage = 'FrontendBuild'
    $consoleIndex = Join-Path $consoleDir 'index.html'
    $consoleAssets = Join-Path $consoleDir 'assets'
    $needBuild = -not (Test-Path -LiteralPath $consoleIndex -PathType Leaf) -or
        -not (Test-Path -LiteralPath $consoleAssets -PathType Container) -or
        @(Get-ChildItem -LiteralPath $consoleAssets -File -Force -ErrorAction SilentlyContinue).Count -lt 1
    if ($needBuild) {
        $build = Invoke-EngineeringCapture -Label 'FrontendBuild' -FilePath $pwsh `
            -Arguments @('-NoProfile', '-File', (Join-Path $root 'scripts\fp003-node.ps1'), '-Task', 'build')
        if ($build.Code -ne 0) {
            Write-FailureOutput -Capture $build -Stage 'FrontendBuild'
            throw 'Engineering Frontend build failed.'
        }
    }
    foreach ($itemPath in @($consoleIndex, (Join-Path $consoleDir 'assets'))) {
        $item = Get-Item -LiteralPath $itemPath -Force
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Built Frontend artifacts must not be reparse points.'
        }
    }

    $currentStage = 'Start'
    [void](Invoke-IsolatedStage -Stage 'Start' -ExtraArguments @('-Directory', $runDirectory, '-ConsoleDirectory', $consoleDir))
    $runtimeStatePath = Join-Path $runDirectory 'runtime-process.json'
    $runtimeState = ConvertFrom-SingleJsonDocument -Text ([IO.File]::ReadAllText($runtimeStatePath)) -StageName 'RuntimeState'
    if ($runtimeState.running -ne $true -or [int]$runtimeState.port -lt 1024 -or
        [int]$runtimeState.port -gt 65535 -or
        [string]$runtimeState.consoleDirectory -ine $consoleDir -or
        [string]$runtimeState.taskId -cne [string]$owned.runId) {
        throw 'Engineering runtime process state is not ready and bound to the new target.'
    }

    $currentStage = 'DurableHTTP'
    [void](Invoke-IsolatedStage -Stage 'DurableHTTP' -ExtraArguments @('-Directory', $runDirectory))
    $durableArtifact = Assert-ExternalEvidenceFile -RunDir $runDirectory -StageName 'DurableHTTP' `
        -FileName 'durable-http.json' -ExpectedSchema 'iam-p01-durable-http-v1'
    if ($durableArtifact.Document.productionAllowed -ne $false -or
        $durableArtifact.Document.acceptanceGranted -ne $false -or
        -not (@($durableArtifact.Document.checks) -contains 'directory-denial') -or
        -not (@($durableArtifact.Document.checks) -contains 'identity-lifecycle')) {
        throw 'DurableHTTP evidence is incomplete.'
    }
    Set-StageRecordEvidence -StageName 'DurableHTTP' -Record (Get-ExternalReportRecord -RunDir $runDirectory -StageName 'DurableHTTP')

    $currentStage = 'Restart'
    [void](Invoke-IsolatedStage -Stage 'Restart' -ExtraArguments @('-Directory', $runDirectory))

    $currentStage = 'RestartValidation'
    [void](Invoke-IsolatedStage -Stage 'RestartValidation' -ExtraArguments @('-Directory', $runDirectory))
    $restartPath = Join-Path $runDirectory 'restart-validation.json'
    $restartDoc = ConvertFrom-SingleJsonDocument -Text ([IO.File]::ReadAllText($restartPath)) -StageName 'RestartValidation'
    if ($restartDoc.status -cne 'passed' -or $restartDoc.taskId -cne [string]$owned.runId -or
        $restartDoc.clusterId -cne [string]$owned.clusterId -or
        [int]$restartDoc.previousPid -eq [int]$restartDoc.newPid -or
        $restartDoc.canonicalAuditComplete -ne $true -or
        $restartDoc.persistedVersion -ne 2 -or
        $restartDoc.revokedSessionDeniedBeforeRestart -ne $true -or
        $restartDoc.revokedSessionDeniedAfterRestart -ne $true -or
        $restartDoc.productionAllowed -ne $false) {
        throw 'Restart validation evidence is incomplete or bound to another target.'
    }

    $currentStage = 'Browser'
    [void](Invoke-IsolatedStage -Stage 'Browser' -ExtraArguments @(
        '-Directory', $runDirectory, '-BrowserExecutable', $BrowserExecutable
    ))
    $browserArtifact = Assert-ExternalEvidenceFile -RunDir $runDirectory -StageName 'Browser' `
        -FileName 'browser-journeys.json' -ExpectedSchema 'iam-p01-browser-validation-v1'
    $expectedChecks = @(
        'login', 'users-heading', 'seven-sections',
        'platform-directory-state-or-denied-honest', 'create-user-dialog-receipt',
        'reload-stable-initialization', 'shell-six-groups-twenty-three-entries',
        'no-credential-marker-in-dom'
    )
    $actualChecks = @($browserArtifact.Document.completedChecks)
    if ($browserArtifact.Document.runId -cne [string]$owned.runId -or
        $browserArtifact.Document.candidateSha256 -cne [string]$owned.candidateSha256 -or
        ($actualChecks -join ',') -cne ($expectedChecks -join ',') -or
        $browserArtifact.Document.productionAllowed -ne $false -or
        $browserArtifact.Document.acceptanceGranted -ne $false -or
        $browserArtifact.Document.authenticationEvidence.authenticatedShellReached -ne $true -or
        $browserArtifact.Document.authorizationEvidence.platformIdentityCreationCommitted -ne $true) {
        throw 'Browser journey evidence is incomplete or not bound to the current target.'
    }
    Set-StageRecordEvidence -StageName 'Browser' -Record (Get-ExternalReportRecord -RunDir $runDirectory -StageName 'Browser')

    $currentStage = 'PreSealJournal'
    $journal = [ordered]@{
        schemaVersion = 'iam-p01-h08-pre-seal-stages-v1'
        runId = [string]$owned.runId
        candidateSha256 = [string]$owned.candidateSha256
        revision = 'acc01_008'
        status = 'selected-pre-seal-stages-passed'
        stages = @($stageRecords.ToArray())
        engineeringOnly = $true
        syntheticApprovals = $true
        automaticCleanup = $false
        engineeringAcceptanceGranted = $false
        productionAllowed = $false
    }
    $journalPath = Join-Path $runDirectory 'h08-validation-stages.json'
    if (Test-Path -LiteralPath $journalPath) {
        throw 'Pre-seal journal already exists; refuse to overwrite preserved evidence.'
    }
    [IO.File]::WriteAllText($journalPath, (($journal | ConvertTo-Json -Depth 12) + "`n"),
        [Text.UTF8Encoding]::new($false))

    $currentStage = 'Seal'
    [void](Invoke-IsolatedStage -Stage 'Seal' -ExtraArguments @('-Directory', $runDirectory))
    $sealedPath = Join-Path $runDirectory 'sealed-evidence.json'
    if (-not (Test-Path -LiteralPath $sealedPath -PathType Leaf)) {
        throw 'Sealed engineering evidence manifest missing.'
    }

    $currentStage = 'SealVerificationAndTamperDetection'
    $sealVerificationPath = Join-Path $evidenceDirectoryPath 'seal-verification.json'
    $tamperSandbox = Join-Path $evidenceDirectoryPath 'tamper-sandbox'
    $sealVerify = Invoke-EngineeringCapture -Label 'SealVerification' -FilePath $python `
        -Arguments @('-B', $sealVerifier, '--engineering-only', '--directory', $runDirectory,
            '--output', $sealVerificationPath, '--tamper-sandbox', $tamperSandbox) `
        -Environment @{ PYTHONPATH = $pythonPath; PYTHONDONTWRITEBYTECODE = '1'; PYTHONNOUSERSITE = '1' }
    if ($sealVerify.Code -ne 0) {
        Write-FailureOutput -Capture $sealVerify -Stage $currentStage
        throw 'Engineering seal verification/tamper detection failed.'
    }
    $sealDoc = ConvertFrom-SingleJsonDocument -Text $sealVerify.StandardOutput -StageName 'SealVerification'
    if ($sealDoc.status -cne 'passed' -or
        $sealDoc.tamperDetection.cleanCopyVerified -ne $true -or
        $sealDoc.tamperDetection.tamperedCopyRejected -ne $true -or
        $sealDoc.engineeringOnly -ne $true -or
        $sealDoc.ownerAcceptanceGranted -ne $false -or
        $sealDoc.productionAllowed -ne $false) {
        throw 'Engineering seal verification/tamper detection evidence is incomplete.'
    }
    $sealVerificationSha256 = (Get-FileHash -LiteralPath $sealVerificationPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $record = [ordered]@{
        stage = $currentStage; exitCode = 0; evidenceDirectory = $evidenceDirectoryPath
        reportSha256 = $sealVerificationSha256; reportPresent = $true
    }
    $stageRecords.Add($record)
    $status = 'passed'
}
catch {
    $failureMessage = [string]$_.Exception.Message
    if ([string]::IsNullOrWhiteSpace($failureMessage)) { $failureMessage = 'Engineering validation failed.' }
    [Console]::Error.WriteLine('ENGINEERING VALIDATION FAILED at ' + $currentStage + ': ' + $failureMessage)
}
finally {
    if ($null -ne $evidenceDirectoryPath -and $null -ne $reportPath) {
        $keyFiles = [Collections.Generic.List[object]]::new()
        foreach ($filePath in @($sealVerificationPath, $reportPath)) {
            if ($null -ne $filePath -and (Test-Path -LiteralPath $filePath -PathType Leaf)) {
                $item = Get-Item -LiteralPath $filePath -Force
                if ($null -eq $sealVerificationPath -or $filePath -cne $reportPath) {
                    $keyFiles.Add([ordered]@{
                        name = $item.Name; path = $item.FullName; bytes = [long]$item.Length
                        sha256 = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
                    })
                }
            }
        }
        if ($null -ne $runDirectory -and (Test-Path -LiteralPath $runDirectory -PathType Container)) {
            foreach ($name in @('ownership.json', 'attestation.json', 'audit-review.json',
                                'restart-validation.json', 'sealed-evidence.json')) {
                $path = Join-Path $runDirectory $name
                if (Test-Path -LiteralPath $path -PathType Leaf) {
                    $item = Get-Item -LiteralPath $path -Force
                    $keyFiles.Add([ordered]@{
                        name = $name; path = $item.FullName; bytes = [long]$item.Length
                        sha256 = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
                    })
                }
            }
        }
        $report = [ordered]@{
            schemaVersion = 'iam-p01-engineering-full-validation-v1'
            status = $status
            mode = $Mode
            candidateSha256 = $manifestHash
            pinnedImage = $Image
            browserExecutable = [ordered]@{
                name = Split-Path -Leaf $BrowserExecutable
                sha256 = $browserSha256
            }
            privateParent = $privateParentPath
            runDirectory = $runDirectory
            evidenceDirectory = $evidenceDirectoryPath
            failureStage = if ($status -eq 'passed') { $null } else { $currentStage }
            failureMessage = if ($status -eq 'passed') { $null } else { $failureMessage }
            sourceGates = @($sourceGateRecords.ToArray())
            stages = @($stageRecords.ToArray())
            syntheticApprovals = [ordered]@{
                used = $true
                ownerAcceptanceClaimed = $false
                authorizationBodiesSha256 = $approvedAuthorizationHash
                installedAuditFunctionBodySha256 = $approvedAuditHash
                approvedMaxDatabaseBytes = $approvedMaxBytes
            }
            sealVerification = [ordered]@{
                path = $sealVerificationPath; sha256 = $sealVerificationSha256
                status = if ($null -ne $sealVerificationPath -and
                    (Test-Path -LiteralPath $sealVerificationPath -PathType Leaf)) { 'passed' } else { $null }
            }
            keyEvidenceFiles = @($keyFiles.ToArray())
            engineeringOnly = $true
            syntheticCredentialsOnly = $true
            ownerAcceptanceGranted = $false
            runtimeAcceptanceGranted = $false
            gateA = 'BLOCKED'
            productionAllowed = $false
            automaticRetry = $false
            automaticCleanup = $false
        }
        [IO.File]::WriteAllText($reportPath, (($report | ConvertTo-Json -Depth 12) + "`n"),
            [Text.UTF8Encoding]::new($false))
        Write-Output ('Engineering validation report: ' + $reportPath)
        Write-Output ('Engineering validation status: ' + $status + '; mode=' + $Mode +
            '; runDirectory=' + $runDirectory)
    }
}
if ($status -ne 'passed') { exit 1 }
exit 0
