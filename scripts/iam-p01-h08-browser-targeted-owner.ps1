# Owner-operated targeted live Browser validation runner (H08/018).
# Uses a fresh isolated target, production migration/attestation path, mandatory
# source gates, fresh Owner approvals, actual Frontend build/serving, actual
# backend readiness, and the production Browser validator. No automatic retry,
# adoption, cleanup, Seal or full-validation substitution.
param(
    [switch]$OwnerRun,
    [string]$PrivateParent,
    [string]$Image,
    [string]$BrowserExecutable,
    [string]$ConsoleDirectory
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
# The shared H08 helper script declares its own top-level param block. Dot-sourcing
# it without preserving the caller's parameters overwrites OwnerRun/PrivateParent/
# Image in this script's scope and makes the official CLI reject every invocation.
$browserTargetedSavedOwnerRun = $OwnerRun
$browserTargetedSavedPrivateParent = $PrivateParent
$browserTargetedSavedImage = $Image
. (Join-Path $PSScriptRoot 'iam-p01-h08-targeted-owner.ps1')
$OwnerRun = $browserTargetedSavedOwnerRun
$PrivateParent = $browserTargetedSavedPrivateParent
$Image = $browserTargetedSavedImage
Remove-Variable browserTargetedSavedOwnerRun, browserTargetedSavedPrivateParent, browserTargetedSavedImage

$script:BrowserTargetedPinnedImage =
    'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$script:BrowserTargetedInstalledRevision = 'acc01_008'
$script:BrowserTargetedExpectedJourneys = @(
    'login',
    'users-heading',
    'seven-sections',
    'platform-directory-state-or-denied-honest',
    'create-user-dialog-receipt',
    'reload-stable-initialization',
    'shell-six-groups-twenty-three-entries',
    'no-credential-marker-in-dom'
)
$script:BrowserTargetedExpectedSelectors = @(
    'login.form', 'login.username', 'login.password', 'login.submit',
    'users.heading', 'users.iamSectionsNav', 'users.directoryTable',
    'users.createControl', 'users.dialog', 'users.dialogPrincipalInput',
    'users.dialogDisplayNameInput', 'users.dialogPasswordInput',
    'users.dialogSubmit', 'shell.sidebar', 'shell.sixGroups',
    'shell.twentyThreeEntries', 'health.heading'
)
$script:BrowserTargetedSourceGates = @(
    'SourceIntegrity', 'Preservation', 'Application', 'Boundaries',
    'Contracts', 'MemoryHTTP', 'Domain', 'Console', 'AuthorizationContracts'
)
$script:BrowserTargetedReadinessFile = 'browser-readiness.json'
$script:BrowserTargetedDiagnosticsFile = 'browser-validation-diagnostics.json'
$script:BrowserTargetedJourneyFile = 'browser-journeys.json'
$script:BrowserTargetedValidationFile = 'targeted-browser-validation.json'
$script:BrowserTargetedReadinessSchema = 'iam-p01-browser-readiness-v1'
$script:BrowserTargetedDiagnosticsSchema = 'iam-p01-browser-validation-diagnostics-v1'
$script:BrowserTargetedJourneySchema = 'iam-p01-browser-validation-v1'
$script:BrowserTargetedValidationSchema = 'iam-p01-h08-targeted-browser-validation-v1'
$script:BrowserTargetedCycleSchema = 'iam-p01-h08-018-browser-targeted-owner-v1'
$script:BrowserTargetedAllowedClassifications = @(
    'INPUT_UNAVAILABLE', 'INPUT_EOF', 'INPUT_INVALID', 'INPUT_CANCELLED',
    'INPUT_ERROR', 'PROCESS_INVOCATION_FAILED', 'BROWSER_LAUNCH_FAILED',
    'BROWSER_CDP_FAILED', 'NAVIGATION_FAILED', 'HTTP_RESPONSE_FAILED',
    'UNEXPECTED_CONTENT_TYPE', 'UNEXPECTED_ROUTE_OR_REDIRECT',
    'BACKEND_UNAVAILABLE', 'FRONTEND_UNAVAILABLE',
    'STATIC_ASSET_LOADING_FAILED', 'JAVASCRIPT_INITIALIZATION_FAILED',
    'DOM_READINESS_TIMEOUT', 'LOGIN_FORM_MISSING',
    'LOGIN_FORM_SELECTOR_MISMATCH', 'AUTHENTICATION_FAILED',
    'BROWSER_JOURNEY_ASSERTION_FAILED', 'EVIDENCE_GENERATION_FAILED',
    'UNEXPECTED_FAILURE'
)

function Get-BrowserTargetedDefaultConfiguration {
    $root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    return @{
        Root = $root
        ManifestPath = Join-Path $root 'docs\acc01-iam-p01-source-delta.json'
        StageRunnerPath = Join-Path $root 'scripts\acc01-iam-p01-owner-validation.ps1'
        IsolatedOwnerPath = Join-Path $root 'scripts\iam-p01-isolated-owner.ps1'
        Python = Join-Path $root '.venv-fp005\Scripts\python.exe'
        ProtectedRoot = 'C:\OwnerProtected'
        PowerShellPath = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
        DockerCommand = 'docker'
        DockerArgumentsPrefix = @()
        FrontendBuildScript = Join-Path $root 'scripts\fp003-node.ps1'
        ReadinessScript = Join-Path $root 'scripts\iam_p01_browser_readiness.py'
    }
}

function ConvertTo-BrowserTargetedStringSha256 {
    param([AllowEmptyString()][string]$Text)
    $bytes = [Text.Encoding]::UTF8.GetBytes($Text)
    $hash = [Security.Cryptography.SHA256]::Create()
    try {
        return (-join ($hash.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }))
    } finally {
        $hash.Dispose()
    }
}

function Assert-BrowserTargetedNoReparseAncestors {
    param([Parameter(Mandatory = $true)][string]$Path)
    $full = [IO.Path]::GetFullPath($Path)
    $item = Get-Item -LiteralPath $full -Force -ErrorAction Stop
    $node = $item
    while ($null -ne $node) {
        if (($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Frontend path contains a reparse point.'
        }
        if ($null -eq $node.Parent -or $node.FullName -eq $node.Parent.FullName) { break }
        $node = $node.Parent
    }
    return $full
}

function Get-BrowserTargetedFrontendIdentity {
    param([Parameter(Mandatory = $true)][string]$Directory)
    $full = Assert-BrowserTargetedNoReparseAncestors -Path $Directory
    $dirItem = Get-Item -LiteralPath $full -Force -ErrorAction Stop
    if (-not $dirItem.PSIsContainer) { throw 'Frontend build directory missing.' }
    $indexPath = Join-Path $full 'index.html'
    $indexItem = Get-Item -LiteralPath $indexPath -Force -ErrorAction Stop
    if ($indexItem.PSIsContainer -or
        ($indexItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
        $indexItem.Length -lt 1) {
        throw 'Frontend build index.html missing.'
    }
    $assetsPath = Join-Path $full 'assets'
    $assetsItem = Get-Item -LiteralPath $assetsPath -Force -ErrorAction Stop
    if (-not $assetsItem.PSIsContainer -or
        ($assetsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Frontend build assets directory missing.'
    }
    $assetFiles = @(Get-ChildItem -LiteralPath $assetsPath -File -Recurse -Force)
    if ($assetFiles.Count -lt 1) { throw 'Frontend build assets missing.' }
    $indexText = [IO.File]::ReadAllText($indexPath)
    if ($indexText -notmatch '<div\s+id=["'']root["'']' -or
        $indexText -notmatch '/assets/') {
        throw 'Frontend index shell contract missing.'
    }
    $files = @(Get-ChildItem -LiteralPath $full -File -Recurse -Force |
        Sort-Object { $_.FullName.Substring($full.Length).TrimStart('\').Replace('\','/') })
    $manifestLines = [Collections.Generic.List[string]]::new()
    foreach ($file in $files) {
        if (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'Frontend build contains a reparse point.'
        }
        $relative = $file.FullName.Substring($full.Length).TrimStart('\').Replace('\','/')
        $sha = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $manifestLines.Add($relative + '=' + $sha)
    }
    $treeSha = ConvertTo-BrowserTargetedStringSha256 -Text (($manifestLines.ToArray()) -join "`n")
    return [ordered]@{
        servingDirectoryBasename = Split-Path -Leaf $full
        indexSha256 = (Get-FileHash -LiteralPath $indexPath -Algorithm SHA256).Hash.ToLowerInvariant()
        buildTreeSha256 = $treeSha
        fileCount = $files.Count
        assetFileCount = $assetFiles.Count
        indexBytes = [long]$indexItem.Length
    }
}

function Assert-BrowserTargetedJourneyDocument {
    param(
        [Parameter(Mandatory = $true)]$Document,
        [Parameter(Mandatory = $true)]$Ownership,
        [Parameter(Mandatory = $true)][string]$ManifestHash
    )
    if ($Document.schemaVersion -cne $script:BrowserTargetedJourneySchema -or
        $Document.status -cne 'passed' -or
        $Document.runId -cne [string]$Ownership.runId -or
        $Document.candidateSha256 -cne $ManifestHash -or
        $Document.installedRevision -cne $script:BrowserTargetedInstalledRevision -or
        $Document.browserExecutableSupplied -ne $true -or
        $Document.productionAllowed -ne $false -or
        $Document.acceptanceGranted -ne $false) {
        throw 'Browser journey evidence binding failed.'
    }
    $expected = @($script:BrowserTargetedExpectedJourneys)
    $checks = @($Document.checks)
    if ($checks.Count -ne $expected.Count -or
        (@($checks | Select-Object -Unique)).Count -ne $checks.Count -or
        (($checks -join ',') -cne ($expected -join ','))) {
        throw 'Browser journey completed inventory mismatch or duplicate.'
    }
    $expectedChecks = @($Document.expectedChecks)
    if ($expectedChecks.Count -ne $expected.Count -or
        (($expectedChecks -join ',') -cne ($expected -join ','))) {
        throw 'Browser journey expected inventory mismatch.'
    }
    $completed = @($Document.completedChecks)
    if ($completed.Count -ne $expected.Count -or
        (($completed -join ',') -cne ($expected -join ','))) {
        throw 'Browser journey completed checks mismatch.'
    }
    if ($null -eq $Document.journeyPredicates) {
        throw 'Browser per-journey predicates missing.'
    }
    $predicateNames = @($Document.journeyPredicates.PSObject.Properties |
        ForEach-Object { [string]$_.Name } | Sort-Object)
    $expectedSorted = @($expected | Sort-Object)
    if (($predicateNames -join ',') -cne ($expectedSorted -join ',')) {
        throw 'Browser per-journey predicate inventory mismatch.'
    }
    foreach ($property in $Document.journeyPredicates.PSObject.Properties) {
        if ($property.Value -isnot [bool] -or $property.Value -ne $true) {
            throw 'Browser per-journey predicate did not pass.'
        }
    }
    if ($null -eq $Document.authenticationEvidence -or
        $Document.authenticationEvidence.authenticatedShellReached -ne $true -or
        $Document.authenticationEvidence.sessionCredentialMarkerAbsent -ne $true) {
        throw 'Browser authentication evidence failed.'
    }
    if ($null -eq $Document.authorizationEvidence -or
        $Document.authorizationEvidence.directoryStateOrHonestDenial -ne $true -or
        $Document.authorizationEvidence.platformIdentityCreationCommitted -ne $true) {
        throw 'Browser authorization evidence failed.'
    }
}

function Assert-BrowserTargetedDiagnosticsDocument {
    param(
        [Parameter(Mandatory = $true)]$Document,
        [Parameter(Mandatory = $true)]$Ownership,
        [Parameter(Mandatory = $true)][string]$ManifestHash,
        [Parameter(Mandatory = $true)][string]$ExpectedBrowserName
    )
    if ($Document.schemaVersion -cne $script:BrowserTargetedDiagnosticsSchema -or
        $Document.stage -cne 'Browser' -or
        $Document.status -cne 'passed' -or
        $Document.runId -cne [string]$Ownership.runId -or
        $Document.candidateSha256 -cne $ManifestHash -or
        $Document.installedRevision -cne $script:BrowserTargetedInstalledRevision -or
        $null -ne $Document.failureClassification -or
        $null -ne $Document.failedCheckId -or
        $Document.browserExecutableSupplied -ne $true -or
        $Document.browserExecutableName -cne $ExpectedBrowserName -or
        $Document.productionAllowed -ne $false -or
        $Document.acceptanceGranted -ne $false) {
        throw 'Browser diagnostics binding failed.'
    }
    $expected = @($script:BrowserTargetedExpectedJourneys)
    $completed = @($Document.completedCheckIds)
    if ($completed.Count -ne $expected.Count -or
        (@($completed | Select-Object -Unique)).Count -ne $completed.Count -or
        (($completed -join ',') -cne ($expected -join ','))) {
        throw 'Browser diagnostics completed inventory mismatch or duplicate.'
    }
    if ([int]$Document.completedCheckCount -ne $expected.Count -or
        [int]$Document.checksCompleted -ne $expected.Count) {
        throw 'Browser diagnostics completed count mismatch.'
    }
    if (@($Document.errorCategories).Count -ne 0) {
        throw 'Passed Browser diagnostics contain error categories.'
    }
    if ($null -ne $Document.expectedSelectorIds) {
        foreach ($id in @($Document.expectedSelectorIds)) {
            if ([string]$id -cnotin $script:BrowserTargetedExpectedSelectors) {
                throw 'Browser diagnostics expected selector allowlist mismatch.'
            }
        }
    }
    if ($null -eq $Document.selectorPresence) {
        throw 'Browser diagnostics selector presence missing.'
    }
    foreach ($property in $Document.selectorPresence.PSObject.Properties) {
        if ([string]$property.Name -cnotin $script:BrowserTargetedExpectedSelectors -or
            $property.Value -isnot [bool]) {
            throw 'Browser diagnostics selector presence contract failed.'
        }
    }
    if ($null -eq $Document.redaction -or
        $Document.redaction.credentialValuesIncluded -ne $false -or
        $Document.redaction.rawBrowserSessionTokensExcluded -ne $true -or
        $Document.redaction.cookiesExcluded -ne $true -or
        $Document.redaction.connectionStringsExcluded -ne $true -or
        $Document.redaction.rawExceptionExcluded -ne $true -or
        $Document.redaction.rawDomOrRequestBodyExcluded -ne $true -or
        $Document.redaction.bounded -ne $true) {
        throw 'Browser diagnostics redaction contract failed.'
    }
    if ($null -eq $Document.safeProcessExit -or
        [int]$Document.safeProcessExit.validatorExitCode -ne 0) {
        throw 'Browser diagnostics safe process exit failed.'
    }
}

function Assert-BrowserTargetedRunnerReport {
    param(
        [Parameter(Mandatory = $true)]$Report,
        [Parameter(Mandatory = $true)]$Ownership,
        [Parameter(Mandatory = $true)][string]$ManifestHash,
        [Parameter(Mandatory = $true)][string]$DiagnosticsPath,
        [Parameter(Mandatory = $true)][string]$DiagnosticsSha256
    )
    if ($Report.schemaVersion -cne 'iam-p01-partial-validation-v2' -or
        $Report.stage -cne 'Browser' -or $Report.status -cne 'passed' -or
        $Report.sourceInventorySha256 -cne $ManifestHash -or
        $Report.diagnosticsExpected -ne $true -or
        $Report.diagnosticsPresent -ne $true -or
        [string]$Report.diagnosticsPath -ine $DiagnosticsPath -or
        [string]$Report.diagnosticsSha256 -cne $DiagnosticsSha256 -or
        $Report.productionAllowed -ne $false -or
        $Report.runtimeAcceptanceGranted -ne $false -or
        $Report.engineeringAcceptanceGranted -ne $false) {
        throw 'Browser runner report evidence binding failed.'
    }
    $browserRow = @($Report.results | Where-Object { $_.name -ceq 'browser-journeys' })
    if ($browserRow.Count -ne 1 -or [int]$browserRow[0].exitCode -ne 0) {
        throw 'Browser runner report child exit code failed.'
    }
}

function Assert-BrowserTargetedReadinessDocument {
    param(
        [Parameter(Mandatory = $true)]$Document,
        [Parameter(Mandatory = $true)]$Ownership,
        [Parameter(Mandatory = $true)][string]$ManifestHash,
        [Parameter(Mandatory = $true)][string]$ConsoleDirectory,
        [Parameter(Mandatory = $true)][long]$Port
    )
    if ($Document.schemaVersion -cne $script:BrowserTargetedReadinessSchema -or
        $Document.stage -cne 'BrowserReadiness' -or
        $Document.status -cne 'passed' -or
        $Document.runId -cne [string]$Ownership.runId -or
        $Document.candidateSha256 -cne $ManifestHash -or
        $Document.installedRevision -cne $script:BrowserTargetedInstalledRevision -or
        $null -ne $Document.failureClassification -or
        $null -ne $Document.failedCheckId -or
        $Document.productionAllowed -ne $false -or
        $Document.runtimeAcceptanceGranted -ne $false -or
        $Document.engineeringAcceptanceGranted -ne $false) {
        throw 'Browser readiness evidence binding failed.'
    }
    $binding = $Document.targetAttestationBinding
    if ($null -eq $binding -or
        $binding.taskId -cne [string]$Ownership.runId -or
        $binding.clusterId -cne [string]$Ownership.clusterId -or
        $binding.database -cne [string]$Ownership.database -or
        $binding.marker -cne [string]$Ownership.marker -or
        $binding.revision -cne $script:BrowserTargetedInstalledRevision -or
        [string]$binding.attestationSha256 -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Browser readiness attestation binding failed.'
    }
    $backend = $Document.backendReadiness
    if ($null -eq $backend -or $backend.passed -ne $true -or
        $null -eq $backend.live -or $backend.live.ok -ne $true -or
        $null -eq $backend.ready -or $backend.ready.ok -ne $true) {
        throw 'Browser backend readiness failed.'
    }
    $frontend = $Document.frontendReadiness
    if ($null -eq $frontend -or $frontend.passed -ne $true -or
        $frontend.consoleDirectoryMatches -ne $true -or
        $frontend.indexMatches -ne $true -or
        $frontend.assetIdentityVerified -ne $true -or
        [int]$frontend.assetsExpected -lt 1 -or
        [int]$frontend.failedAssetCount -ne 0) {
        throw 'Browser frontend readiness failed.'
    }
    $runtime = $Document.runtimeIdentity
    if ($null -eq $runtime -or $runtime.running -ne $true -or
        [long]$runtime.port -ne $Port -or
        $runtime.taskId -cne [string]$Ownership.runId -or
        [string]$runtime.consoleDirectory -ine $ConsoleDirectory -or
        [string]$runtime.loopbackOrigin -cne ('http://127.0.0.1:' + [string]$Port)) {
        throw 'Browser runtime readiness identity failed.'
    }
    if ($null -eq $Document.redaction -or
        $Document.redaction.credentialValuesIncluded -ne $false -or
        $Document.redaction.rawHtmlExcluded -ne $true -or
        $Document.redaction.rawHeadersExcluded -ne $true -or
        $Document.redaction.rawConnectionStringExcluded -ne $true -or
        $Document.redaction.rawExceptionExcluded -ne $true -or
        $Document.redaction.bounded -ne $true) {
        throw 'Browser readiness redaction failed.'
    }
}

function Invoke-BrowserTargetedOwnerWorkflow {
    param(
        [Parameter(Mandatory = $true)][bool]$OwnerRun,
        [Parameter(Mandatory = $true)][string]$PrivateParent,
        [Parameter(Mandatory = $true)][string]$Image,
        [Parameter(Mandatory = $true)][string]$BrowserExecutable,
        [string]$ConsoleDirectory,
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$ManifestPath,
        [Parameter(Mandatory = $true)][string]$StageRunnerPath,
        [Parameter(Mandatory = $true)][string]$IsolatedOwnerPath,
        [Parameter(Mandatory = $true)][string]$Python,
        [Parameter(Mandatory = $true)][string]$ProtectedRoot,
        [Parameter(Mandatory = $true)][string]$PowerShellPath,
        [Parameter(Mandatory = $true)][string]$FrontendBuildScript,
        [Parameter(Mandatory = $true)][string]$ReadinessScript,
        [string]$DockerCommand = 'docker',
        [string[]]$DockerArgumentsPrefix = @(),
        [scriptblock]$ReadHostPrompt = { param([string]$Prompt) Read-Host $Prompt },
        [string]$EvidenceDirectory,
        [string[]]$SourceGates,
        [switch]$SyntheticProcessOnly
    )
    $stageResults = [Collections.Generic.List[object]]::new()
    $manifestHash = $null
    $runDirectory = $null
    $parentPath = $null
    $evidenceDirectoryPath = $null
    $approvedAuthorization = $null
    $approvedAudit = $null
    $ownership = $null
    $attestation = $null
    $attestationSha256 = $null
    $frontendIdentity = $null
    $runtimeIdentity = $null
    $readinessDocument = $null
    $browserEvidence = [ordered]@{
        evidenceDirectory = $null
        reportPresent = $false
        reportSha256 = $null
        reportBytes = $null
        journeyPath = $null
        journeySha256 = $null
        diagnosticsPath = $null
        diagnosticsSha256 = $null
        diagnosticsPresent = $false
        stdoutPath = $null
        stdoutSha256 = $null
        stderrPath = $null
        stderrSha256 = $null
    }
    $completedChecks = @()
    $perJourneyPredicates = [ordered]@{}
    $authenticationEvidence = [ordered]@{
        authenticatedShellReached = $false
        sessionCredentialMarkerAbsent = $false
    }
    $authorizationEvidence = [ordered]@{
        directoryStateOrHonestDenial = $false
        platformIdentityCreationCommitted = $false
    }
    $browserValidated = $false
    $readinessValidated = $false
    $currentStage = 'Initialization'
    $exitCode = 1
    $failureMessage = $null
    $failureClassification = $null
    $failedCheckId = $null
    $runtimeStarted = $false
    $browserStageInvoked = $false
    $beforeEnvironment = $null
    $environmentSet = $false
    $validationWritten = $false
    $consoleDirectoryPath = $null
    $expectedConsoleDirectory = $null
    $browserName = 'redacted'
    $browserSha256 = $null
    $targetedValidationDocument = $null

    function Get-BrowserName {
        param([string]$Path)
        try {
            $name = Split-Path -Leaf $Path
            if ($name -match '^[A-Za-z0-9._ -]{1,120}$') { return $name }
        } catch {}
        return 'redacted'
    }

    function Get-FriendlyFailure {
        param($ErrorRecord)
        $message = [string]$ErrorRecord.Exception.Message
        if ([string]::IsNullOrWhiteSpace($message)) {
            $message = 'Targeted Browser validation failed closed.'
        }
        if ($message.Length -gt 300) { $message = $message.Substring(0, 300) }
        return $message
    }

    function New-BrowserValidationDocument {
        param([string]$Status, [int]$Code)
        $expected = @($script:BrowserTargetedExpectedJourneys)
        $actual = @($completedChecks)
        $predicates = [ordered]@{}
        foreach ($id in $expected) {
            $predicates[$id] = [bool]($actual -ccontains $id)
        }
        $attestationBinding = if ($null -ne $ownership) {
            [ordered]@{
                taskId = [string]$ownership.runId
                clusterId = [string]$ownership.clusterId
                database = [string]$ownership.database
                marker = [string]$ownership.marker
                revision = [string]$ownership.revision
                attestationSha256 = $attestationSha256
            }
        } else { $null }
        return [ordered]@{
            schemaVersion = $script:BrowserTargetedValidationSchema
            status = $Status
            exitCode = $Code
            runId = if ($null -ne $ownership) { [string]$ownership.runId } else { $null }
            candidateSha256 = $manifestHash
            installedRevision = $script:BrowserTargetedInstalledRevision
            targetAttestationBinding = $attestationBinding
            frontendBuildOrServingIdentity = $frontendIdentity
            runtimeIdentity = $runtimeIdentity
            browserExecutableIdentity = [ordered]@{
                supplied = $true
                name = $browserName
                sha256 = $browserSha256
            }
            liveExecuted = [bool]((-not $SyntheticProcessOnly) -and $runtimeStarted -and $browserStageInvoked)
            syntheticProcessOnly = [bool]$SyntheticProcessOnly
            backendReadinessResult = if ($null -ne $readinessDocument) { $readinessDocument.backendReadiness } else { $null }
            frontendReadinessResult = if ($null -ne $readinessDocument) { $readinessDocument.frontendReadiness } else { $null }
            exactExpectedBrowserJourneyInventory = $expected
            actualCompletedBrowserJourneyInventory = $actual
            perJourneySuccessPredicates = $predicates
            authenticationAndAuthorizationEvidence = [ordered]@{
                loginCompleted = [bool]($actual -ccontains 'login')
                authenticatedShellReached = [bool]$authenticationEvidence.authenticatedShellReached
                sessionCredentialMarkerAbsent = [bool]$authenticationEvidence.sessionCredentialMarkerAbsent
                platformDirectoryStateHonest = [bool]$authorizationEvidence.directoryStateOrHonestDenial
                platformIdentityCreationCommitted = [bool]$authorizationEvidence.platformIdentityCreationCommitted
            }
            diagnosticsPath = $browserEvidence.diagnosticsPath
            diagnosticsSha256 = $browserEvidence.diagnosticsSha256
            browserEvidence = $browserEvidence
            failureClassification = $failureClassification
            failedCheckId = $failedCheckId
            failureMessage = if ($Status -eq 'passed') { $null } else { $failureMessage }
            redactionContract = [ordered]@{
                credentialValuesIncluded = $false
                rawBrowserSessionTokensExcluded = $true
                cookiesExcluded = $true
                connectionStringsExcluded = $true
                rawExceptionExcluded = $true
                bounded = $true
            }
            fullOwnerValidationSubstituted = $false
            engineeringAcceptanceGranted = $false
            productionAllowed = $false
            runtimeAcceptanceGranted = $false
        }
    }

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
        if ($Image -cne $script:BrowserTargetedPinnedImage) {
            throw (New-TargetedOwnerFailure -Message 'Image must equal the exact existing pinned PostgreSQL image.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        if ([string]::IsNullOrWhiteSpace($BrowserExecutable)) {
            throw (New-TargetedOwnerFailure -Message 'Explicit Owner-reviewed Browser executable is required.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        $browserItem = Get-Item -LiteralPath $BrowserExecutable -Force -ErrorAction Stop
        if ($browserItem.PSIsContainer -or
            ($browserItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
            $browserItem.Length -lt 1) {
            throw (New-TargetedOwnerFailure -Message 'Regular Owner-reviewed Browser executable required.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        $browserName = Get-BrowserName -Path $browserItem.FullName
        $browserSha256 = (Get-FileHash -LiteralPath $browserItem.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $expectedConsoleDirectory = [IO.Path]::GetFullPath(
            (Join-Path $Root 'apps\web-console\dist')
        )
        if ([string]::IsNullOrWhiteSpace($ConsoleDirectory)) {
            $consoleDirectoryPath = $expectedConsoleDirectory
        } elseif ([IO.Path]::IsPathRooted($ConsoleDirectory)) {
            $consoleDirectoryPath = [IO.Path]::GetFullPath($ConsoleDirectory)
        } else {
            $consoleDirectoryPath = [IO.Path]::GetFullPath((Join-Path $Root $ConsoleDirectory))
        }
        if ([string]::IsNullOrWhiteSpace($EvidenceDirectory)) {
            $requestedEvidenceDirectory = Join-Path $env:LOCALAPPDATA (
                'Temp\opencode\iam-p01-h08-018-browser-targeted-' +
                [Guid]::NewGuid().ToString('N')
            )
        } else {
            $requestedEvidenceDirectory = [IO.Path]::GetFullPath($EvidenceDirectory)
        }
        if (Test-Path -LiteralPath $requestedEvidenceDirectory) {
            throw (New-TargetedOwnerFailure -Message 'Targeted Browser evidence directory already exists; preserve it and use a fresh path.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        $null = [IO.Directory]::CreateDirectory($requestedEvidenceDirectory)
        $approvedEvidenceDirectory = Resolve-ApprovedEvidenceDirectory $requestedEvidenceDirectory
        if ($null -eq $approvedEvidenceDirectory) {
            throw (New-TargetedOwnerFailure -Message 'Targeted Browser evidence directory is outside the approved temporary root.' `
                -ExitCode 1 -FailureStage 'Initialization')
        }
        $evidenceDirectoryPath = $approvedEvidenceDirectory
        foreach ($requiredPath in @($Python, $ManifestPath, $StageRunnerPath,
            $IsolatedOwnerPath, $FrontendBuildScript, $ReadinessScript)) {
            $item = Get-Item -LiteralPath $requiredPath -Force -ErrorAction Stop
            if ($item.PSIsContainer -or
                ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw (New-TargetedOwnerFailure -Message 'Required orchestration/readiness helper is missing or unsafe.' `
                    -ExitCode 1 -FailureStage 'Initialization')
            }
        }
        if ($consoleDirectoryPath -ine $expectedConsoleDirectory) {
            throw (New-TargetedOwnerFailure -Message 'Incorrect Frontend serving directory; expected the built repository console directory.' `
                -ExitCode 1 -FailureStage 'FrontendServing')
        }
        $environment = Get-TargetedOwnerProcessEnvironment -Root $Root
        $beforeEnvironment = Set-TargetedOwnerEnvironment -Environment $environment
        $environmentSet = $true

        $currentStage = 'CandidateManifest'
        $manifestHash = Assert-TargetedOwnerCandidateManifest -Root $Root `
            -ManifestPath $ManifestPath -Python $Python -FailureStage $currentStage

        $selectedSourceGates = if ($null -eq $SourceGates -or $SourceGates.Count -eq 0) {
            @($script:BrowserTargetedSourceGates)
        } else { @($SourceGates) }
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
        $preflight = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'Preflight' -Directory $parentPath -Image $Image)
        Write-TargetedOwnerCapturedOutput $preflight
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'Preflight' -Directory '' `
            -ExitCode $preflight.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($preflight.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'H08 Browser targeted Preflight failed.' `
                -ExitCode $preflight.Code -FailureStage $currentStage)
        }

        $currentStage = 'Prepare'
        $prepare = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'Prepare' -Directory $parentPath -Image $Image)
        Write-TargetedOwnerCapturedOutput $prepare
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'Prepare' -Directory '' `
            -ExitCode $prepare.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($prepare.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'H08 Browser targeted Prepare failed; preserve parent and do not retry.' `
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
        $ownership = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($ownershipPath)
        ) -StageName 'Ownership'
        if ($ownership.schemaVersion -cne 'isolated-integration-v1' -or
            $ownership.authorization -cne 'ORG-R05-H02-OWNER-AUTH-001' -or
            $ownership.runId -cne (Split-Path -Leaf $runDirectory) -or
            $ownership.candidateSha256 -cne $manifestHash -or
            $ownership.revision -cne $script:BrowserTargetedInstalledRevision -or
            $ownership.image -cne $Image -or
            $ownership.productionAllowed -ne $false -or
            $ownership.database -cne ('nexus_val_' + ([string]$ownership.runId -replace '^nexus-val-', '')) -or
            $ownership.marker -cne ('nexus-validation:' + [string]$ownership.runId)) {
            throw (New-TargetedOwnerFailure -Message 'Prepared ownership is not bound to the current candidate/run/image.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $attestationPath = Join-Path $runDirectory 'attestation.json'
        $attestationItem = Get-Item -LiteralPath $attestationPath -Force -ErrorAction Stop
        if ($attestationItem.PSIsContainer -or
            ($attestationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Prepared attestation evidence missing or unsafe.' `
                -ExitCode 1 -FailureStage 'TargetAttestation')
        }
        $attestation = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($attestationPath)
        ) -StageName 'Attestation'
        $attestationSha256 = (Get-FileHash -LiteralPath $attestationPath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($attestation.schemaVersion -cne 'iam-p01-isolated-attestation-v1' -or
            $attestation.profile -cne 'nexus-isolated-validation-v1' -or
            $attestation.taskId -cne [string]$ownership.runId -or
            $attestation.database -cne [string]$ownership.database -or
            $attestation.marker -cne [string]$ownership.marker -or
            $attestation.revision -cne $script:BrowserTargetedInstalledRevision -or
            $attestation.candidateSha256 -cne $manifestHash -or
            $attestation.clusterId -cne [string]$ownership.clusterId -or
            $attestation.productionAllowed -ne $false) {
            throw (New-TargetedOwnerFailure -Message 'Prepared target attestation is not current-run/candidate bound.' `
                -ExitCode 1 -FailureStage 'TargetAttestation')
        }

        $currentStage = 'AuthorizationCatalog'
        $catalogCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'AuthorizationCatalog' -Directory $runDirectory)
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
        Assert-AuthorizationCatalogSuccessDocument -Document $authorizationDocument -Owned $ownership
        $authorizationEvidencePath = Join-Path $runDirectory 'authorization-contracts.json'
        if (Test-Path -LiteralPath $authorizationEvidencePath) {
            $existingAuthorization = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText($authorizationEvidencePath)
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
            Write-VerbatimJsonEvidence -Path $authorizationEvidencePath `
                -Text $catalogCapture.StandardOutput
        }

        $currentStage = 'SQLRegression'
        $sqlCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'SQLRegression' -Directory $runDirectory)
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
            $sqlDocument.passed -ne $true -or
            $sqlDocument.readOnly -ne $true -or
            $sqlDocument.productionAllowed -ne $false -or
            $sqlDocument.runId -cne [string]$ownership.runId -or
            $sqlDocument.candidateSha256 -cne [string]$ownership.candidateSha256 -or
            $sqlDocument.revision -cne $script:BrowserTargetedInstalledRevision -or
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
        $auditCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'AuditReview' -Directory $runDirectory)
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
            $reviewData.runId -cne [string]$ownership.runId -or
            $reviewData.candidateSha256 -cne $manifestHash -or
            $reviewData.revision -cne $script:BrowserTargetedInstalledRevision -or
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

        $currentStage = 'OwnerApprovals'
        Write-Host ('Authorization body-set SHA256: ' + $reviewData.authorizationBodiesSha256)
        Write-Host ('Installed Audit body SHA256: ' + $reviewData.installedAuditFunctionBodySha256)
        $approvedAuthorization = Assert-OwnerHashApproval `
            -Value (& $ReadHostPrompt 'Type the exact independently Owner-reviewed authorization body-set SHA256; blank aborts') `
            -Expected ([string]$reviewData.authorizationBodiesSha256) `
            -Message 'Independent explicit Owner approval of 008 Audit capability bodies is required.'
        $approvedAudit = Assert-OwnerHashApproval `
            -Value (& $ReadHostPrompt 'Type the exact Owner-approved installed Audit body SHA256; blank aborts') `
            -Expected ([string]$reviewData.installedAuditFunctionBodySha256) `
            -Message 'Explicit matching Owner Audit-body approval is required.'

        $currentStage = 'FrontendBuild'
        $buildCapture = Invoke-IsolatedProcessCapture -FilePath $PowerShellPath `
            -Arguments @('-NoProfile', '-File', $FrontendBuildScript, '-Task', 'build') `
            -WorkingDirectory $Root
        Write-TargetedOwnerCapturedOutput $buildCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'FrontendBuild' `
            -Directory '' -ExitCode $buildCapture.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($buildCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Frontend build failed; no runtime started.' `
                -ExitCode $buildCapture.Code -FailureStage $currentStage)
        }

        $currentStage = 'FrontendArtifacts'
        try {
            $frontendIdentity = Get-BrowserTargetedFrontendIdentity -Directory $consoleDirectoryPath
        } catch {
            throw (New-TargetedOwnerFailure -Message ('Missing Frontend build artifacts: ' + $_.Exception.Message) `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'FrontendArtifacts' `
            -Directory '' -ExitCode 0 -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)

        $currentStage = 'FrontendServing'
        if ($consoleDirectoryPath -ine $expectedConsoleDirectory) {
            throw (New-TargetedOwnerFailure -Message 'Incorrect Frontend serving directory.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'FrontendServing' `
            -Directory '' -ExitCode 0 -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)

        $currentStage = 'Start'
        $startCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'Start' -Directory $runDirectory -ConsoleDirectory $consoleDirectoryPath)
        Write-TargetedOwnerCapturedOutput $startCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'Start' `
            -Directory '' -ExitCode $startCapture.Code -EvidenceReported $false
        $entry.evidenceMissing = $false
        $stageResults.Add($entry)
        if ($startCapture.Code -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Isolated runtime start with Frontend serving directory failed.' `
                -ExitCode $startCapture.Code -FailureStage $currentStage)
        }
        $runtimeStatePath = Join-Path $runDirectory 'runtime-process.json'
        $runtimeStateItem = Get-Item -LiteralPath $runtimeStatePath -Force -ErrorAction Stop
        if ($runtimeStateItem.PSIsContainer -or
            ($runtimeStateItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw (New-TargetedOwnerFailure -Message 'Runtime state evidence missing or unsafe.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $runtimeState = ConvertFrom-SingleJsonDocument -Text (
            [IO.File]::ReadAllText($runtimeStatePath)
        ) -StageName 'RuntimeState'
        if ($runtimeState.schemaVersion -cne 'iam-p01-isolated-runtime-process-v1' -or
            $runtimeState.running -ne $true -or
            $runtimeState.taskId -cne [string]$ownership.runId -or
            $runtimeState.database -cne [string]$ownership.database -or
            $runtimeState.marker -cne [string]$ownership.marker -or
            $runtimeState.revision -cne $script:BrowserTargetedInstalledRevision -or
            [string]::IsNullOrWhiteSpace([string]$runtimeState.consoleDirectory) -or
            [int]$runtimeState.port -lt 1024 -or [int]$runtimeState.port -gt 65535) {
            throw (New-TargetedOwnerFailure -Message 'Runtime state is not bound to the attestation/candidate and Frontend directory.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        if ([IO.Path]::GetFullPath([string]$runtimeState.consoleDirectory) -ine $consoleDirectoryPath) {
            throw (New-TargetedOwnerFailure -Message 'Runtime did not start with the required Frontend serving directory.' `
                -ExitCode 1 -FailureStage 'FrontendServing')
        }
        $runtimeStarted = $true
        $runtimeIdentity = [ordered]@{
            pid = [int]$runtimeState.pid
            port = [int]$runtimeState.port
            taskId = [string]$runtimeState.taskId
            consoleDirectory = [string]$runtimeState.consoleDirectory
            loopbackOrigin = 'http://127.0.0.1:' + [string]$runtimeState.port
            running = $true
        }

        $currentStage = 'BrowserReadiness'
        $readinessPath = Join-Path $evidenceDirectoryPath $script:BrowserTargetedReadinessFile
        $readinessCapture = Invoke-IsolatedProcessCapture -FilePath $Python -Arguments @(
            $ReadinessScript, '--owner-run', '--directory', $runDirectory,
            '--console-directory', $consoleDirectoryPath, '--output', $readinessPath
        ) -WorkingDirectory $Root
        Write-TargetedOwnerCapturedOutput $readinessCapture
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'BrowserReadiness' `
            -Directory $evidenceDirectoryPath -ExitCode $readinessCapture.Code `
            -EvidenceReported $true -ReportFileName $script:BrowserTargetedReadinessFile
        if ($null -eq $entry.reportSha256) { $entry.evidenceMissing = $true }
        $stageResults.Add($entry)
        if ($readinessCapture.Code -ne 0) {
            if (Test-Path -LiteralPath $readinessPath -PathType Leaf) {
                try {
                    $parsedReadiness = ConvertFrom-SingleJsonDocument -Text (
                        [IO.File]::ReadAllText($readinessPath)
                    ) -StageName 'BrowserReadiness'
                    if ($parsedReadiness.failureClassification -and
                        ([string]$parsedReadiness.failureClassification) -cin $script:BrowserTargetedAllowedClassifications) {
                        $failureClassification = [string]$parsedReadiness.failureClassification
                    }
                    if ($parsedReadiness.failedCheckId -and
                        ([string]$parsedReadiness.failedCheckId) -cmatch '^[a-z][a-z0-9_.-]{0,127}$') {
                        $failedCheckId = [string]$parsedReadiness.failedCheckId
                    }
                } catch {}
            }
            throw (New-TargetedOwnerFailure -Message 'Backend/Frontend readiness failed; preserve runtime and evidence.' `
                -ExitCode $readinessCapture.Code -FailureStage $currentStage)
        }
        if (-not [bool]$entry.reportPresent) {
            throw (New-TargetedOwnerFailure -Message 'Browser readiness evidence missing.' `
                -ExitCode 1 -FailureStage $currentStage)
        }
        try {
            $readinessDocument = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText($readinessPath)
            ) -StageName 'BrowserReadiness'
            Assert-BrowserTargetedReadinessDocument -Document $readinessDocument `
                -Ownership $ownership -ManifestHash $manifestHash `
                -ConsoleDirectory $consoleDirectoryPath -Port ([long]$runtimeState.port)
        } catch {
            throw (New-TargetedOwnerFailure -Message ('Browser readiness evidence rejected: ' + $_.Exception.Message) `
                -ExitCode 1 -FailureStage $currentStage)
        }
        $readinessValidated = $true

        $currentStage = 'Browser'
        $browserCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath `
            -ScriptPath $IsolatedOwnerPath -Arguments (New-IsolatedOwnerInvocationArguments `
                -Stage 'Browser' -Directory $runDirectory -BrowserExecutable $BrowserExecutable)
        Write-TargetedOwnerCapturedOutput $browserCapture
        $browserStageInvoked = $true
        $browserEvidenceDir = $null
        if ($browserCapture.Code -eq 0) {
            $browserEvidenceDir = Get-StageSuccessEvidenceDirectoryFromStdout `
                -Text $browserCapture.StandardOutput -ExpectedStage 'Browser'
        } else {
            $failureMarker = Get-StageFailureEvidenceFromStderr `
                -Text $browserCapture.StandardError -ExpectedStage 'Browser'
            if ($null -ne $failureMarker -and
                -not [string]::IsNullOrWhiteSpace([string]$failureMarker.evidenceDirectory)) {
                $browserEvidenceDir = [string]$failureMarker.evidenceDirectory
            }
        }
        if (-not [string]::IsNullOrWhiteSpace($browserEvidenceDir)) {
            $approvedBrowserDir = Resolve-ApprovedEvidenceDirectory $browserEvidenceDir
            if ($null -ne $approvedBrowserDir) {
                $browserEvidence.evidenceDirectory = $approvedBrowserDir
                $reportPath = Join-Path $approvedBrowserDir 'report.json'
                $journeyPath = Join-Path $approvedBrowserDir 'browser-journeys.json'
                $diagnosticsPath = Join-Path $approvedBrowserDir $script:BrowserTargetedDiagnosticsFile
                $stdoutPath = Join-Path $approvedBrowserDir 'browser-journeys.stdout.txt'
                $stderrPath = Join-Path $approvedBrowserDir 'browser-journeys.stderr.txt'
                if (Test-Path -LiteralPath $reportPath -PathType Leaf) {
                    $reportRecord = Get-ApprovedEvidenceFileRecord -Directory $approvedBrowserDir -Name 'report.json'
                    $browserEvidence.reportPresent = [bool]$reportRecord.present
                    $browserEvidence.reportSha256 = if ($reportRecord.present) { [string]$reportRecord.sha256 } else { $null }
                    $browserEvidence.reportBytes = if ($reportRecord.present) { [long]$reportRecord.bytes } else { $null }
                }
                if (Test-Path -LiteralPath $journeyPath -PathType Leaf) {
                    $journeyRecord = Get-ApprovedEvidenceFileRecord -Directory $approvedBrowserDir -Name 'browser-journeys.json'
                    if ($journeyRecord.present) {
                        $browserEvidence.journeyPath = [string]$journeyRecord.path
                        $browserEvidence.journeySha256 = [string]$journeyRecord.sha256
                    }
                }
                if (Test-Path -LiteralPath $diagnosticsPath -PathType Leaf) {
                    $diagRecord = Get-ApprovedEvidenceFileRecord -Directory $approvedBrowserDir `
                        -Name $script:BrowserTargetedDiagnosticsFile
                    if ($diagRecord.present) {
                        $browserEvidence.diagnosticsPath = [string]$diagRecord.path
                        $browserEvidence.diagnosticsSha256 = [string]$diagRecord.sha256
                        $browserEvidence.diagnosticsPresent = $true
                    }
                }
                if (Test-Path -LiteralPath $stdoutPath -PathType Leaf) {
                    $browserEvidence.stdoutPath = $stdoutPath
                    $browserEvidence.stdoutSha256 = (Get-FileHash -LiteralPath $stdoutPath -Algorithm SHA256).Hash.ToLowerInvariant()
                }
                if (Test-Path -LiteralPath $stderrPath -PathType Leaf) {
                    $browserEvidence.stderrPath = $stderrPath
                    $browserEvidence.stderrSha256 = (Get-FileHash -LiteralPath $stderrPath -Algorithm SHA256).Hash.ToLowerInvariant()
                }
            }
        }
        $entry = Get-IsolatedStageEvidenceRecord -StageName 'Browser' `
            -Directory $browserEvidence.evidenceDirectory -ExitCode $browserCapture.Code `
            -EvidenceReported (-not [string]::IsNullOrWhiteSpace($browserEvidence.evidenceDirectory))
        if (-not [bool]$entry.reportPresent) {
            $entry.reportPresent = [bool]$browserEvidence.reportPresent
            $entry.reportSha256 = $browserEvidence.reportSha256
            $entry.reportBytes = $browserEvidence.reportBytes
        }
        if ($browserEvidence.diagnosticsPresent) {
            $entry.diagnosticsPresent = $true
            $entry.diagnosticsExpected = $true
            $entry.diagnosticsPath = $browserEvidence.diagnosticsPath
            $entry.diagnosticsSha256 = $browserEvidence.diagnosticsSha256
            $entry.evidenceMissing = $false
        }
        $stageResults.Add($entry)
        if ($browserCapture.Code -ne 0) {
            if ($browserEvidence.diagnosticsPresent) {
                try {
                    $failedDiagnostics = ConvertFrom-SingleJsonDocument -Text (
                        [IO.File]::ReadAllText([string]$browserEvidence.diagnosticsPath)
                    ) -StageName 'BrowserDiagnostics'
                    if ($failedDiagnostics.failureClassification -and
                        ([string]$failedDiagnostics.failureClassification) -cin $script:BrowserTargetedAllowedClassifications) {
                        $failureClassification = [string]$failedDiagnostics.failureClassification
                    }
                    if ($failedDiagnostics.failedCheckId -and
                        ([string]$failedDiagnostics.failedCheckId) -cmatch '^[a-z][a-z0-9_.-]{0,127}$') {
                        $failedCheckId = [string]$failedDiagnostics.failedCheckId
                    }
                } catch {}
            }
            $message = 'Browser validation stage failed closed.'
            if ($failureClassification) { $message += ' classification=' + $failureClassification }
            if ($failedCheckId) { $message += ' check=' + $failedCheckId }
            throw (New-TargetedOwnerFailure -Message $message `
                -ExitCode $browserCapture.Code -FailureStage $currentStage)
        }
        if ([string]::IsNullOrWhiteSpace($browserEvidence.evidenceDirectory) -or
            -not $browserEvidence.reportPresent -or
            -not $browserEvidence.diagnosticsPresent -or
            [string]::IsNullOrWhiteSpace($browserEvidence.journeyPath)) {
            throw (New-TargetedOwnerFailure -Message 'Browser evidence report, journey or diagnostics missing.' `
                -ExitCode 1 -FailureStage 'BrowserEvidence')
        }
        try {
            $runnerReport = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText((Join-Path $browserEvidence.evidenceDirectory 'report.json'))
            ) -StageName 'BrowserReport'
            Assert-BrowserTargetedRunnerReport -Report $runnerReport -Ownership $ownership `
                -ManifestHash $manifestHash -DiagnosticsPath ([string]$browserEvidence.diagnosticsPath) `
                -DiagnosticsSha256 ([string]$browserEvidence.diagnosticsSha256)
            $diagnosticsDocument = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText([string]$browserEvidence.diagnosticsPath)
            ) -StageName 'BrowserDiagnostics'
            Assert-BrowserTargetedDiagnosticsDocument -Document $diagnosticsDocument `
                -Ownership $ownership -ManifestHash $manifestHash `
                -ExpectedBrowserName $browserName
            $journeyDocument = ConvertFrom-SingleJsonDocument -Text (
                [IO.File]::ReadAllText([string]$browserEvidence.journeyPath)
            ) -StageName 'BrowserJourney'
            Assert-BrowserTargetedJourneyDocument -Document $journeyDocument `
                -Ownership $ownership -ManifestHash $manifestHash
            $completedChecks = @($journeyDocument.checks)
            $perJourneyPredicates = [ordered]@{}
            foreach ($property in $journeyDocument.journeyPredicates.PSObject.Properties) {
                $perJourneyPredicates[[string]$property.Name] = [bool]$property.Value
            }
            $authenticationEvidence = [ordered]@{
                authenticatedShellReached = [bool]$journeyDocument.authenticationEvidence.authenticatedShellReached
                sessionCredentialMarkerAbsent = [bool]$journeyDocument.authenticationEvidence.sessionCredentialMarkerAbsent
            }
            $authorizationEvidence = [ordered]@{
                directoryStateOrHonestDenial = [bool]$journeyDocument.authorizationEvidence.directoryStateOrHonestDenial
                platformIdentityCreationCommitted = [bool]$journeyDocument.authorizationEvidence.platformIdentityCreationCommitted
            }
        } catch {
            throw (New-TargetedOwnerFailure -Message ('Browser evidence rejected: ' + $_.Exception.Message) `
                -ExitCode 1 -FailureStage 'BrowserEvidence')
        }
        $browserValidated = $true

        $currentStage = 'TargetedEvidence'
        $targetedValidationDocument = New-BrowserValidationDocument -Status 'passed' -Code 0
        $validationPath = Join-Path $evidenceDirectoryPath $script:BrowserTargetedValidationFile
        Write-VerbatimJsonEvidence -Path $validationPath `
            -Text (($targetedValidationDocument | ConvertTo-Json -Depth 16) + "`n")
        $validationWritten = $true
        $currentStage = 'Completed'
        $exitCode = 0
    } catch {
        $failureInfo = Get-TargetedOwnerFailureInfo -ErrorRecord $_ -FallbackStage $currentStage
        $exitCode = $failureInfo.ExitCode
        $currentStage = $failureInfo.FailureStage
        $failureMessage = Get-FriendlyFailure -ErrorRecord $_
        if ([string]::IsNullOrWhiteSpace($failureClassification) -or
            $failureClassification -cnotin $script:BrowserTargetedAllowedClassifications) {
            $failureClassification = 'UNEXPECTED_FAILURE'
        }
        [Console]::Error.WriteLine($failureMessage)
    } finally {
        if ($environmentSet) {
            Restore-TargetedOwnerEnvironment -Before $beforeEnvironment
        }
        if (-not [string]::IsNullOrWhiteSpace($evidenceDirectoryPath) -and
            (Test-Path -LiteralPath $evidenceDirectoryPath -PathType Container)) {
            if (-not $validationWritten) {
                try {
                    $targetedValidationDocument = New-BrowserValidationDocument `
                        -Status 'failed' -Code $exitCode
                    Write-VerbatimJsonEvidence -Path (
                        Join-Path $evidenceDirectoryPath $script:BrowserTargetedValidationFile
                    ) -Text (($targetedValidationDocument | ConvertTo-Json -Depth 16) + "`n")
                } catch {
                    [Console]::Error.WriteLine('Failed to persist failed targeted Browser validation evidence.')
                }
            }
            $authorizationContractsRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'authorization-contracts.json'
            }
            $permissionValidationRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'permission-validation.json'
            }
            $auditReviewRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'audit-review.json'
            }
            $catalogDiagnosticsRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'authorization-catalog-diagnostics.json'
            }
            $ownershipRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'ownership.json'
            }
            $attestationRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'attestation.json'
            }
            $runtimeProcessRecord = if ([string]::IsNullOrWhiteSpace($runDirectory)) {
                $null
            } else {
                Get-ApprovedEvidenceFileRecord -Directory $runDirectory -Name 'runtime-process.json'
            }
            $registry = [ordered]@{
                targetedBrowserValidation = Get-ApprovedEvidenceFileRecord `
                    -Directory $evidenceDirectoryPath -Name $script:BrowserTargetedValidationFile
                browserReadiness = Get-ApprovedEvidenceFileRecord `
                    -Directory $evidenceDirectoryPath -Name $script:BrowserTargetedReadinessFile
                browserReport = if ([string]::IsNullOrWhiteSpace([string]$browserEvidence.evidenceDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory ([string]$browserEvidence.evidenceDirectory) -Name 'report.json'
                }
                browserJourney = if ([string]::IsNullOrWhiteSpace([string]$browserEvidence.evidenceDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory ([string]$browserEvidence.evidenceDirectory) -Name 'browser-journeys.json'
                }
                browserDiagnostics = if ([string]::IsNullOrWhiteSpace([string]$browserEvidence.evidenceDirectory)) {
                    $null
                } else {
                    Get-ApprovedEvidenceFileRecord -Directory ([string]$browserEvidence.evidenceDirectory) `
                        -Name $script:BrowserTargetedDiagnosticsFile
                }
                authorizationContracts = $authorizationContractsRecord
                permissionValidation = $permissionValidationRecord
                auditReview = $auditReviewRecord
                authorizationCatalogDiagnostics = $catalogDiagnosticsRecord
                ownership = $ownershipRecord
                attestation = $attestationRecord
                runtimeProcess = $runtimeProcessRecord
            }
            $report = [ordered]@{
                schemaVersion = $script:BrowserTargetedCycleSchema
                status = if ($exitCode -eq 0) { 'passed' } else { 'failed' }
                exitCode = $exitCode
                ownerRun = [bool]$OwnerRun
                candidateSha256 = $manifestHash
                installedRevision = $script:BrowserTargetedInstalledRevision
                image = $Image
                privateParent = $PrivateParent
                runDirectory = $runDirectory
                browserExecutableName = $browserName
                browserExecutableSha256 = $browserSha256
                consoleDirectory = $consoleDirectoryPath
                failedStage = if ($exitCode -eq 0) { $null } else { $currentStage }
                failureMessage = if ($exitCode -eq 0) { $null } else { $failureMessage }
                failureClassification = if ($exitCode -eq 0) { $null } else { $failureClassification }
                failedCheckId = if ($exitCode -eq 0) { $null } else { $failedCheckId }
                stages = @($stageResults.ToArray())
                evidence = $registry
                validation = [ordered]@{
                    expectedBrowserJourneyInventory = @($script:BrowserTargetedExpectedJourneys)
                    completedBrowserJourneyInventory = @($completedChecks)
                    browserEvidenceValidated = [bool]$browserValidated
                    readinessValidated = [bool]$readinessValidated
                    approvalsRequired = $true
                    approvalsValidated = [bool](
                        -not [string]::IsNullOrWhiteSpace($approvedAuthorization) -and
                        -not [string]::IsNullOrWhiteSpace($approvedAudit)
                    )
                }
                syntheticProcessOnly = [bool]$SyntheticProcessOnly
                automaticRetry = $false
                automaticAdoption = $false
                automaticCleanup = $false
                targetedTargetReusableForFullValidation = $false
                fullOwnerValidationSubstituted = $false
                engineeringAcceptanceGranted = $false
                productionAllowed = $false
                runtimeAcceptanceGranted = $false
            }
            try {
                Write-VerbatimJsonEvidence -Path (
                    Join-Path $evidenceDirectoryPath 'report.json'
                ) -Text (($report | ConvertTo-Json -Depth 16) + "`n")
            } catch {
                [Console]::Error.WriteLine('Failed to persist targeted Browser owner cycle report.')
                if ($exitCode -eq 0) { $exitCode = 1 }
            }
            Write-Host ('Evidence: ' + $evidenceDirectoryPath)
        }
    }
    return [int]$exitCode
}

function Invoke-BrowserTargetedOwnerMain {
    param(
        [bool]$OwnerRun,
        [string]$PrivateParent,
        [string]$Image,
        [string]$BrowserExecutable,
        [string]$ConsoleDirectory
    )
    if (-not $OwnerRun) {
        [Console]::Error.WriteLine('OwnerRun required; no stage executed.')
        return 1
    }
    $configuration = Get-BrowserTargetedDefaultConfiguration
    return Invoke-BrowserTargetedOwnerWorkflow -OwnerRun $OwnerRun `
        -PrivateParent $PrivateParent -Image $Image `
        -BrowserExecutable $BrowserExecutable -ConsoleDirectory $ConsoleDirectory `
        -Root $configuration.Root `
        -ManifestPath $configuration.ManifestPath `
        -StageRunnerPath $configuration.StageRunnerPath `
        -IsolatedOwnerPath $configuration.IsolatedOwnerPath `
        -Python $configuration.Python `
        -ProtectedRoot $configuration.ProtectedRoot `
        -PowerShellPath $configuration.PowerShellPath `
        -DockerCommand $configuration.DockerCommand `
        -DockerArgumentsPrefix $configuration.DockerArgumentsPrefix `
        -FrontendBuildScript $configuration.FrontendBuildScript `
        -ReadinessScript $configuration.ReadinessScript
}

if ($MyInvocation.InvocationName -ne '.') {
    $code = Invoke-BrowserTargetedOwnerMain -OwnerRun ([bool]$OwnerRun) `
        -PrivateParent $PrivateParent -Image $Image `
        -BrowserExecutable $BrowserExecutable -ConsoleDirectory $ConsoleDirectory
    exit $code
}
