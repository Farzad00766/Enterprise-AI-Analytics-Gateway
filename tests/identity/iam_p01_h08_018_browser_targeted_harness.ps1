# IAM-P01-H08/018 offline synthetic harness for the Targeted Live Browser runner.
# Exercises the actual production Browser-targeted workflow and shared
# output-contract/orchestration helpers with synthetic child processes only.
# No Docker, live database, SQL, runtime, real Browser or preserved target.
param([string]$WorkRoot)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$runnerPath = Join-Path $repoRoot 'scripts\iam-p01-h08-browser-targeted-owner.ps1'
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$python = Join-Path $repoRoot '.venv-fp005\Scripts\python.exe'
$manifestSource = Join-Path $repoRoot 'docs\acc01-iam-p01-source-delta.json'
$pinnedImage = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$approvedRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Temp\opencode'))
if ([string]::IsNullOrWhiteSpace($WorkRoot)) {
    $WorkRoot = Join-Path $approvedRoot ('h08 018 browser targeted harness ' + [Guid]::NewGuid().ToString('N'))
}
$WorkRoot = [IO.Path]::GetFullPath($WorkRoot)
$null = [IO.Directory]::CreateDirectory($WorkRoot)
if (-not $WorkRoot.StartsWith($approvedRoot + [IO.Path]::DirectorySeparatorChar,
        [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Harness WorkRoot must be under the approved temporary root.'
}
$stageLog = Join-Path $WorkRoot 'stage-log.txt'
$isolatedLog = Join-Path $WorkRoot 'isolated-log.txt'
$buildLog = Join-Path $WorkRoot 'frontend-build-log.txt'

function Assert-Harness {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

$controlNames = @(
    'H08_018_STAGE_LOG', 'H08_018_ISOLATED_LOG', 'H08_018_SOURCE_INTEGRITY_FAIL',
    'H08_018_SOURCE_INTEGRITY_CODE', 'H08_018_FAIL_STAGE', 'H08_018_FAIL_CODE',
    'H08_018_ISOLATED_FAIL_STAGE', 'H08_018_ISOLATED_FAIL_CODE',
    'H08_018_MANIFEST_HASH', 'H08_018_BUILD_FAIL', 'H08_018_BUILD_MODE',
    'H08_018_BUILD_LOG', 'H08_018_SYNTHETIC_ROOT', 'H08_018_SOURCE_EVIDENCE_ROOT',
    'H08_018_BROWSER_EVIDENCE_ROOT', 'H08_018_BROWSER_MODE',
    'H08_018_BROWSER_CLASSIFICATION', 'H08_018_BROWSER_CHECK_ID',
    'H08_018_BROWSER_EXIT_CODE', 'H08_018_READINESS_MODE',
    'H08_018_READINESS_EXIT_CODE', 'H08_018_DOCKER_FAIL',
    'H08_018_DOCKER_NO_DIGEST', 'H08_018_PINNED_IMAGE',
    'H08_018_START_WRONG_CONSOLE', 'H08_018_SYNTHETIC_CANARY'
)
function Reset-Controls {
    foreach ($name in $controlNames) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
        Remove-Item -Path ('Env:' + $name) -ErrorAction SilentlyContinue
    }
    $global:H08_018_PromptQueue = [Collections.Generic.Queue[string]]::new()
}
function Set-Control {
    param([string]$Name, [string]$Value)
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
}
function Set-Prompts {
    param([string[]]$Prompts)
    $global:H08_018_PromptQueue = [Collections.Generic.Queue[string]]::new()
    foreach ($value in $Prompts) { $global:H08_018_PromptQueue.Enqueue($value) }
}
function Read-StageLog {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return @() }
    return @(Get-Content -LiteralPath $Path | Where-Object { $_ -ne '' })
}

try {
    $syntheticRoot = Join-Path $WorkRoot 'synthetic repo with spaces'
    $syntheticScripts = Join-Path $syntheticRoot 'scripts'
    $syntheticDocs = Join-Path $syntheticRoot 'docs'
    $syntheticProtected = Join-Path $WorkRoot 'synthetic OwnerProtected'
    $browserEvidenceRoot = Join-Path $WorkRoot 'synthetic browser evidence with spaces'
    $sourceEvidenceRoot = Join-Path $WorkRoot 'synthetic source evidence with spaces'
    foreach ($dir in @($syntheticRoot, $syntheticScripts, $syntheticDocs,
                      $syntheticProtected, $browserEvidenceRoot, $sourceEvidenceRoot)) {
        $null = [IO.Directory]::CreateDirectory($dir)
    }
    $manifestPath = Join-Path $syntheticDocs 'acc01-iam-p01-source-delta.json'
    Copy-Item -LiteralPath $manifestSource -Destination $manifestPath
    $manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $dummyBrowser = Join-Path $WorkRoot 'synthetic browser executable with spaces.exe'
    [IO.File]::WriteAllText($dummyBrowser, 'synthetic browser placeholder; never executed',
        [Text.UTF8Encoding]::new($false))
    $canary = 'SYNTHETIC-H08-018-CANARY-NEVER-DISCLOSE-0123456789'

    # Synthetic source-integrity helper invoked by the production manifest predicate.
    [IO.File]::WriteAllText((Join-Path $syntheticScripts 'iam_p01_isolated_owner.py'), @'
import hashlib, json, os, sys
from pathlib import Path
if os.environ.get("H08_018_SOURCE_INTEGRITY_FAIL"):
    print("synthetic candidate manifest failure", file=sys.stderr)
    sys.exit(int(os.environ.get("H08_018_SOURCE_INTEGRITY_CODE", "4")))
manifest = Path(__file__).resolve().parents[1] / "docs" / "acc01-iam-p01-source-delta.json"
digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
print(json.dumps({
    "schemaVersion": "iam-p01-source-integrity-v1",
    "candidateSha256": digest,
    "status": "IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION",
    "baselineCommit": "9ce8e8944783296704c2366d16ebf4ff8ef666a6",
    "taskPathCount": 245,
    "targetRevision": "acc01_008",
    "productionAllowed": False,
}))
'@, [Text.UTF8Encoding]::new($false))

    $stageRunner = Join-Path $syntheticScripts 'acc01-iam-p01-owner-validation.ps1'
    [IO.File]::WriteAllText($stageRunner, @'
param([switch]$OwnerRun,[string]$Stage,[string]$Python)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { exit 9 }
if ($env:H08_018_STAGE_LOG) {
    [IO.File]::AppendAllText($env:H08_018_STAGE_LOG, ($Stage + "`n"), [Text.UTF8Encoding]::new($false))
}
$code = 0
if ($env:H08_018_FAIL_STAGE -ceq $Stage) {
    $code = if ($env:H08_018_FAIL_CODE) { [int]$env:H08_018_FAIL_CODE } else { 2 }
}
$evidenceDir = Join-Path $env:H08_018_SOURCE_EVIDENCE_ROOT ($Stage + '-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($evidenceDir)
$report = [ordered]@{
    schemaVersion = 'iam-p01-partial-validation-v2'; stage = $Stage
    status = if ($code -eq 0) { 'passed' } else { 'failed' }
    sourceInventorySha256 = $env:H08_018_MANIFEST_HASH
    productionAllowed = $false; runtimeAcceptanceGranted = $false
    engineeringAcceptanceGranted = $false
}
[IO.File]::WriteAllText((Join-Path $evidenceDir 'report.json'),
    (($report | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
Write-Output ('Evidence: ' + $evidenceDir)
exit $code
'@, [Text.UTF8Encoding]::new($false))

    $syntheticIsolated = Join-Path $syntheticScripts 'iam-p01-isolated-owner.ps1'
    [IO.File]::WriteAllText($syntheticIsolated, @'
param(
    [switch]$OwnerRun, [string]$Stage, [string]$Directory, [string]$Image,
    [string]$ConsoleDirectory, [string]$BrowserExecutable
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { exit 9 }
if ($env:H08_018_ISOLATED_LOG) {
    [IO.File]::AppendAllText($env:H08_018_ISOLATED_LOG, ($Stage + "`n"), [Text.UTF8Encoding]::new($false))
}
$fail = ($env:H08_018_ISOLATED_FAIL_STAGE -ceq $Stage)
$failCode = if ($env:H08_018_ISOLATED_FAIL_CODE) { [int]$env:H08_018_ISOLATED_FAIL_CODE } else { 3 }
if ($fail -and $Stage -ne 'Browser') { exit $failCode }
switch ($Stage) {
    'Preflight' { Write-Output '{"syntheticPreflight":true}'; exit 0 }
    'Prepare' {
        $runId = 'nexus-val-' + [Guid]::NewGuid().ToString('N').ToLowerInvariant()
        $runDir = Join-Path $Directory $runId
        $null = [IO.Directory]::CreateDirectory($runDir)
        $null = [IO.Directory]::CreateDirectory((Join-Path $runDir 'credentials'))
        [IO.File]::WriteAllText((Join-Path $runDir 'credentials\fixture_actor'),
            [string]$env:H08_018_SYNTHETIC_CANARY, [Text.UTF8Encoding]::new($false))
        $owned = [ordered]@{
            schemaVersion = 'isolated-integration-v1'; authorization = 'ORG-R05-H02-OWNER-AUTH-001'
            runId = $runId; database = ('nexus_val_' + $runId.Substring(10))
            marker = ('nexus-validation:' + $runId); candidateSha256 = $env:H08_018_MANIFEST_HASH
            image = $Image; revision = 'acc01_008'; productionAllowed = $false
            state = 'VALIDATION_MIGRATION_VERIFIED'; events = @(); port = 32775
            clusterId = '12345678901234567'
        }
        [IO.File]::WriteAllText((Join-Path $runDir 'ownership.json'),
            (($owned | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        $att = [ordered]@{
            schemaVersion = 'iam-p01-isolated-attestation-v1'; profile = 'nexus-isolated-validation-v1'
            taskId = $runId; clusterId = '12345678901234567'; database = $owned.database
            marker = $owned.marker; revision = 'acc01_008'; candidateSha256 = $owned.candidateSha256
            productionAllowed = $false
        }
        [IO.File]::WriteAllText((Join-Path $runDir 'attestation.json'),
            (($att | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        $fx = [ordered]@{
            schemaVersion = 'iam-p01-isolated-fixture-v1'; actorId = 'val-actor-synthetic'
            operatorId = 'val-operator-synthetic'; initialAdministratorId = 'val-actor-synthetic'
            actorPasswordFile = 'credentials/fixture_actor'; authorization = 'IAM-P01-OWNER-AUTH-001'
        }
        [IO.File]::WriteAllText((Join-Path $runDir 'fixtures.json'),
            (($fx | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        Write-Output ('Isolated run directory: ' + $runDir)
        Write-Output ('Isolated prepare complete: ' + $runDir)
        exit 0
    }
    'AuthorizationCatalog' {
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        [IO.File]::WriteAllText((Join-Path $Directory 'authorization-catalog-diagnostics.json'),
            '{"synthetic":true}' + "`n", [Text.UTF8Encoding]::new($false))
        $doc = [ordered]@{
            schemaVersion = 'iam-p01-authorization-contracts-v1'; passed = $true
            readOnly = $true; productionAllowed = $false; revision = 'acc01_008'
            catalogEnvelopeVerified = $true; installedBodiesMatchPinnedSource = $true
            diagnosticsFile = 'authorization-catalog-diagnostics.json'
            authorizationBodiesSha256 = ('d' * 64); runId = [string]$owned.runId
            candidateSha256 = [string]$owned.candidateSha256
        }
        Write-Output ($doc | ConvertTo-Json -Depth 6)
        exit 0
    }
    'SQLRegression' {
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $doc = [ordered]@{
            schemaVersion = 'iam-p01-h08-sql-regression-v1'; passed = $true; readOnly = $true
            productionAllowed = $false; runId = [string]$owned.runId
            candidateSha256 = [string]$owned.candidateSha256; revision = 'acc01_008'
            h08 = [ordered]@{ privateActivityAndAppendDenied = $true; historicalPoliciesUnchanged = $true }
        }
        Write-Output ($doc | ConvertTo-Json -Depth 6)
        exit 0
    }
    'AuditReview' {
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $review = [ordered]@{
            schemaVersion = 'iam-p01-audit-review-v1'; runId = [string]$owned.runId
            clusterId = [string]$owned.clusterId; candidateSha256 = [string]$owned.candidateSha256
            revision = 'acc01_008'; installedAuditFunctionBodySha256 = ('a' * 64)
            auditOwner = 'eaag_s02_owner'; securityDefiner = $false
            searchPath = @('search_path=pg_catalog'); chainIntegrityVerified = $true
            platformEventCount = 1; platformHeadSequence = 1; pendingOutboxEvents = 0
            databaseBytes = 123456; storageHeadroomBytes = $null
            storageHeadroomNote = 'synthetic'; proposedApprovedMaxDatabaseBytes = $null
            ownerApprovalRequired = $true; autoApprovalGranted = $false
            productionAllowed = $false; authorizationBodiesSha256 = ('d' * 64)
        }
        [IO.File]::WriteAllText((Join-Path $Directory 'audit-review.json'),
            (($review | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        Write-Output ($review | ConvertTo-Json -Depth 6)
        exit 0
    }
    'Start' {
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $console = if ($env:H08_018_START_WRONG_CONSOLE -eq '1') {
            Join-Path $Directory 'wrong-console'
        } else { $ConsoleDirectory }
        $state = [ordered]@{
            schemaVersion = 'iam-p01-isolated-runtime-process-v1'; pid = 12345; port = 54321
            running = $true; taskId = [string]$owned.runId; database = [string]$owned.database
            marker = [string]$owned.marker; revision = 'acc01_008'
            attestationSha256 = (Get-FileHash -LiteralPath (Join-Path $Directory 'attestation.json') -Algorithm SHA256).Hash.ToLowerInvariant()
            consoleDirectory = $console; startedAt = 1
        }
        [IO.File]::WriteAllText((Join-Path $Directory 'runtime-process.json'),
            (($state | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        Write-Output ($state | ConvertTo-Json -Depth 6)
        exit 0
    }
    'Browser' {
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $expected = @(
            'login','users-heading','seven-sections',
            'platform-directory-state-or-denied-honest','create-user-dialog-receipt',
            'reload-stable-initialization','shell-six-groups-twenty-three-entries',
            'no-credential-marker-in-dom'
        )
        $selectors = @(
            'login.form','login.username','login.password','login.submit',
            'users.heading','users.iamSectionsNav','users.directoryTable',
            'users.createControl','users.dialog','users.dialogPrincipalInput',
            'users.dialogDisplayNameInput','users.dialogPasswordInput',
            'users.dialogSubmit','shell.sidebar','shell.sixGroups',
            'shell.twentyThreeEntries','health.heading'
        )
        $name = Split-Path -Leaf $BrowserExecutable
        if ($name -notmatch '^[A-Za-z0-9._ -]{1,120}$') { $name = 'redacted' }
        $mode = [string]$env:H08_018_BROWSER_MODE
        $classification = [string]$env:H08_018_BROWSER_CLASSIFICATION
        $checkId = [string]$env:H08_018_BROWSER_CHECK_ID
        if ($fail) { if (-not $classification) { $classification = 'BROWSER_JOURNEY_ASSERTION_FAILED' }; if (-not $checkId) { $checkId = 'journey.login-form' }; $code = $failCode }
        elseif ($env:H08_018_BROWSER_EXIT_CODE) { $code = [int]$env:H08_018_BROWSER_EXIT_CODE }
        elseif ($classification) { $code = 1 }
        else { $code = 0 }
        $stageFailed = ($code -ne 0)
        $evidence = Join-Path $env:H08_018_BROWSER_EVIDENCE_ROOT ('browser stage ' + [Guid]::NewGuid().ToString('N'))
        $null = [IO.Directory]::CreateDirectory($evidence)
        $checks = @($expected)
        if ($mode -ceq 'empty-inventory') { $checks = @() }
        elseif ($mode -ceq 'partial-inventory') { $checks = @($expected[0..5]) }
        elseif ($mode -ceq 'duplicate-inventory') { $checks = @($expected[0], $expected[0], $expected[1], $expected[2], $expected[3], $expected[4], $expected[5]) }
        elseif ($mode -ceq 'mismatched-inventory') { $checks = @('unexpected-check') + @($expected[1..7]) }
        $runId = [string]$owned.runId
        $candidate = [string]$owned.candidateSha256
        $revision = 'acc01_008'
        if ($mode -ceq 'mismatch-run') { $runId = 'nexus-val-' + ('0' * 32) }
        if ($mode -ceq 'mismatch-candidate') { $candidate = ('f' * 64) }
        if ($mode -ceq 'mismatch-revision') { $revision = 'acc01_007' }
        $predicates = [ordered]@{}
        foreach ($id in $expected) { $predicates[$id] = $true }
        $journey = [ordered]@{
            schemaVersion = 'iam-p01-browser-validation-v1'
            status = if (-not $stageFailed) { 'passed' } else { 'failed' }
            runId = $runId; candidateSha256 = $candidate; installedRevision = $revision
            expectedChecks = $expected; checks = $checks; completedChecks = $checks
            journeyPredicates = $predicates
            authenticationEvidence = [ordered]@{ authenticatedShellReached = $true; sessionCredentialMarkerAbsent = $true }
            authorizationEvidence = [ordered]@{ directoryStateOrHonestDenial = $true; platformIdentityCreationCommitted = $true }
            browserExecutableSupplied = $true; browserExecutableName = $name
            productionAllowed = $false; acceptanceGranted = $false
        }
        $presence = [ordered]@{}
        foreach ($id in $selectors) { $presence[$id] = $true }
        $diagnostics = [ordered]@{
            schemaVersion = 'iam-p01-browser-validation-diagnostics-v1'; stage = 'Browser'
            status = if (-not $stageFailed) { 'passed' } else { 'failed' }
            runId = $runId; candidateSha256 = $candidate; installedRevision = $revision
            failureClassification = if (-not $stageFailed) { $null } else { if ($classification) { $classification } else { 'BROWSER_JOURNEY_ASSERTION_FAILED' } }
            failedCheckId = if (-not $stageFailed) { $null } else { if ($checkId) { $checkId } else { 'journey.login-form' } }
            journeyPhase = 'complete'; expectedRoute = '/system-health'; observedRoute = '/system-health'
            loopbackOrigin = 'http://127.0.0.1:54321'; httpStatus = 200; contentTypeClass = 'html'
            documentReadiness = 'complete'; expectedSelectorIds = @('shell.sidebar')
            selectorPresence = $presence; failedAssetCount = 0; javascriptErrorCount = 0
            errorCategories = @(); elapsedMs = 10; timeoutCategory = 'none'
            completedCheckIds = if ($mode -ceq 'empty-inventory') { @() } else { $expected }
            completedCheckCount = if ($mode -ceq 'empty-inventory') { 0 } else { $expected.Count }
            checksCompleted = if ($mode -ceq 'empty-inventory') { 0 } else { $expected.Count }
            browserExecutableSupplied = $true; browserExecutableName = $name
            safeProcessExit = [ordered]@{ validatorExitCode = if (-not $stageFailed) { 0 } else { 1 }; browserProcessExited = $false; browserProcessExitCode = $null }
            redaction = [ordered]@{
                credentialValuesIncluded = $false; rawBrowserSessionTokensExcluded = $true
                cookiesExcluded = $true; connectionStringsExcluded = $true
                rawExceptionExcluded = $true; rawDomOrRequestBodyExcluded = $true; bounded = $true
            }
            productionAllowed = $false; acceptanceGranted = $false
        }
        $journeyPath = Join-Path $evidence 'browser-journeys.json'
        $diagPath = Join-Path $evidence 'browser-validation-diagnostics.json'
        $reportPath = Join-Path $evidence 'report.json'
        [IO.File]::WriteAllText($journeyPath, (($journey | ConvertTo-Json -Depth 12) + "`n"), [Text.UTF8Encoding]::new($false))
        if ($mode -ceq 'malformed-diagnostics') {
            [IO.File]::WriteAllText($diagPath, '{"broken":', [Text.UTF8Encoding]::new($false))
        } else {
            [IO.File]::WriteAllText($diagPath, (($diagnostics | ConvertTo-Json -Depth 12) + "`n"), [Text.UTF8Encoding]::new($false))
        }
        $diagSha = (Get-FileHash -LiteralPath $diagPath -Algorithm SHA256).Hash.ToLowerInvariant()
        $report = [ordered]@{
            schemaVersion = 'iam-p01-partial-validation-v2'; stage = 'Browser'
            status = if (-not $stageFailed) { 'passed' } else { 'failed' }
            diagnostic = if ($code -eq 0) { 'selected-source-stage-only' } else { 'owner-check-failed' }
            evidenceDirectory = $evidence
            diagnosticsExpected = $true; diagnosticsPresent = $true
            diagnosticsPath = $diagPath; diagnosticsSha256 = $diagSha
            sourceInventorySha256 = $env:H08_018_MANIFEST_HASH
            results = @([ordered]@{ name = 'browser-journeys'; exitCode = $code })
            memorySourcePathImplemented = $true; durableSourcePathImplemented = $true
            runtimeAcceptanceGranted = $false; engineeringAcceptanceGranted = $false
            productionAllowed = $false
        }
        [IO.File]::WriteAllText($reportPath, (($report | ConvertTo-Json -Depth 10) + "`n"), [Text.UTF8Encoding]::new($false))
        [IO.File]::WriteAllText((Join-Path $evidence 'browser-journeys.stdout.txt'), '', [Text.UTF8Encoding]::new($false))
        [IO.File]::WriteAllText((Join-Path $evidence 'browser-journeys.stderr.txt'), '', [Text.UTF8Encoding]::new($false))
        if (-not $stageFailed) {
            Write-Output ('Stage passed: Browser; external evidence: ' + $evidence)
        } else {
            $reportSha = (Get-FileHash -LiteralPath $reportPath -Algorithm SHA256).Hash.ToLowerInvariant()
            $marker = [ordered]@{
                schemaVersion = 'iam-p01-h08-failed-stage-evidence-v1'; stage = 'Browser'
                exitCode = $code; evidenceDirectory = $evidence; reportPresent = $true
                reportSha256 = $reportSha; diagnosticsExpected = $true
                diagnosticsPresent = $true; diagnosticsPath = $diagPath
                diagnosticsSha256 = $diagSha; evidenceMissing = $false
            }
            [Console]::Error.WriteLine('Stage failure evidence: ' + ($marker | ConvertTo-Json -Compress -Depth 8))
            exit $code
        }
        exit 0
    }
    default { exit 0 }
}
'@, [Text.UTF8Encoding]::new($false))

    $fakeDocker = Join-Path $WorkRoot 'fake-docker.ps1'
    [IO.File]::WriteAllText($fakeDocker, @'
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
if ($env:H08_018_DOCKER_FAIL) { exit ([int]$env:H08_018_DOCKER_FAIL) }
if ($env:H08_018_DOCKER_NO_DIGEST -eq '1') { Write-Output '[]'; exit 0 }
Write-Output ('["' + [string]$env:H08_018_PINNED_IMAGE + '"]')
exit 0
'@, [Text.UTF8Encoding]::new($false))

    $fakeFrontendBuild = Join-Path $WorkRoot 'fake frontend build.ps1'
    [IO.File]::WriteAllText($fakeFrontendBuild, @'
param([string]$Task)
if ($env:H08_018_BUILD_LOG) {
    [IO.File]::AppendAllText($env:H08_018_BUILD_LOG, ($Task + "`n"), [Text.UTF8Encoding]::new($false))
}
if ($env:H08_018_BUILD_FAIL) { exit ([int]$env:H08_018_BUILD_FAIL) }
if ($env:H08_018_BUILD_MODE -ceq 'missing') { exit 0 }
$dist = Join-Path (Join-Path $env:H08_018_SYNTHETIC_ROOT 'apps\web-console') 'dist'
$assets = Join-Path $dist 'assets'
$null = [IO.Directory]::CreateDirectory($assets)
[IO.File]::WriteAllText((Join-Path $dist 'index.html'),
    '<!doctype html><html><body><div id="root"></div><script type="module" src="/assets/app.js"></script><link rel="stylesheet" href="/assets/app.css"></body></html>',
    [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $assets 'app.js'), 'console.log("synthetic");',
    [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $assets 'app.css'), 'body{}',
    [Text.UTF8Encoding]::new($false))
exit 0
'@, [Text.UTF8Encoding]::new($false))

    $fakeReadiness = Join-Path $WorkRoot 'fake_browser_readiness.py'
    [IO.File]::WriteAllText($fakeReadiness, @'
import argparse, hashlib, json, os, sys
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument("--owner-run", action="store_true", required=True)
parser.add_argument("--directory", required=True)
parser.add_argument("--console-directory", required=True)
parser.add_argument("--output", required=True)
parser.add_argument("--timeout", type=int, default=10)
args = parser.parse_args()
run = Path(args.directory)
owned = json.loads((run / "ownership.json").read_text("utf-8"))
att = json.loads((run / "attestation.json").read_text("utf-8"))
state = json.loads((run / "runtime-process.json").read_text("utf-8"))
mode = os.environ.get("H08_018_READINESS_MODE", "success")
out = Path(args.output)
classification = None
check = None
if mode == "malformed":
    out.write_text('{"broken":', encoding="utf-8")
    raise SystemExit(4)
if mode == "frontend-unavailable":
    classification, check = "FRONTEND_UNAVAILABLE", "frontend.login-connection"
elif mode == "unexpected-content-type":
    classification, check = "UNEXPECTED_CONTENT_TYPE", "frontend.login-content-type"
passed = classification is None
doc = {
    "schemaVersion": "iam-p01-browser-readiness-v1",
    "stage": "BrowserReadiness",
    "status": "passed" if passed else "failed",
    "runId": owned["runId"],
    "candidateSha256": owned["candidateSha256"],
    "installedRevision": "acc01_008",
    "targetAttestationBinding": {
        "taskId": att["taskId"], "clusterId": att["clusterId"],
        "database": att["database"], "marker": att["marker"],
        "revision": att["revision"],
        "attestationSha256": hashlib.sha256((run / "attestation.json").read_bytes()).hexdigest(),
    },
    "runtimeIdentity": {
        "pid": state["pid"], "port": state["port"], "taskId": state["taskId"],
        "consoleDirectory": state["consoleDirectory"], "running": True,
        "loopbackOrigin": "http://127.0.0.1:" + str(state["port"]),
    },
    "backendReadiness": {
        "passed": True,
        "live": {"ok": True, "statusCode": 200, "contentTypeClass": "json", "bodyStatus": "alive", "timeout": False},
        "ready": {"ok": True, "statusCode": 200, "contentTypeClass": "json", "bodyStatus": "ready", "timeout": False},
    },
    "frontendReadiness": {
        "passed": passed, "consoleDirectoryMatches": True, "consoleDirectoryName": "dist",
        "localIndexSha256": "a" * 64, "servedIndexSha256": "a" * 64,
        "indexMatches": True,
        "loginResponse": {"statusCode": 200, "contentTypeClass": "html", "htmlDocumentPresent": True},
        "assetCount": 2, "assetsExpected": 2, "assetsServed": 2 if passed else 0,
        "failedAssetCount": 0 if passed else 2, "assetIdentityVerified": passed,
    },
    "failureClassification": classification,
    "failedCheckId": check,
    "errorCategories": [] if passed else ["frontend_unavailable"],
    "elapsedMs": 5, "timeoutCategory": "none",
    "redaction": {
        "credentialValuesIncluded": False, "rawHtmlExcluded": True,
        "rawHeadersExcluded": True, "rawConnectionStringExcluded": True,
        "rawExceptionExcluded": True, "bounded": True,
    },
    "productionAllowed": False, "engineeringAcceptanceGranted": False,
    "runtimeAcceptanceGranted": False,
}
out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
if not passed:
    print("Browser readiness diagnostic: " + json.dumps({
        "schemaVersion": "iam-p01-browser-readiness-v1", "status": "failed",
        "failureClassification": classification, "failedCheckId": check,
    }, separators=(",", ":")), file=sys.stderr)
    raise SystemExit(int(os.environ.get("H08_018_READINESS_EXIT_CODE") or "4"))
'@, [Text.UTF8Encoding]::new($false))

    . $runnerPath
    Reset-Controls
    Set-Control 'H08_018_MANIFEST_HASH' $manifestHash
    Set-Control 'H08_018_PINNED_IMAGE' $pinnedImage
    Set-Control 'H08_018_STAGE_LOG' $stageLog
    Set-Control 'H08_018_ISOLATED_LOG' $isolatedLog
    Set-Control 'H08_018_BUILD_LOG' $buildLog
    Set-Control 'H08_018_SYNTHETIC_ROOT' $syntheticRoot
    Set-Control 'H08_018_BROWSER_EVIDENCE_ROOT' $browserEvidenceRoot
    Set-Control 'H08_018_SOURCE_EVIDENCE_ROOT' $sourceEvidenceRoot
    Set-Control 'H08_018_SYNTHETIC_CANARY' $canary

    function Invoke-BrowserCase {
        param(
            [hashtable]$Settings = @{},
            [string[]]$Prompts = @(('d' * 64), ('a' * 64)),
            [string[]]$SourceGates = @('SourceIntegrity'),
            [string]$ConsoleDirectory = '',
            [switch]$SyntheticOnly
        )
        Reset-Controls
        Set-Control 'H08_018_MANIFEST_HASH' $manifestHash
        Set-Control 'H08_018_PINNED_IMAGE' $pinnedImage
        Set-Control 'H08_018_STAGE_LOG' $stageLog
        Set-Control 'H08_018_ISOLATED_LOG' $isolatedLog
        Set-Control 'H08_018_BUILD_LOG' $buildLog
        Set-Control 'H08_018_SYNTHETIC_ROOT' $syntheticRoot
        Set-Control 'H08_018_BROWSER_EVIDENCE_ROOT' $browserEvidenceRoot
        Set-Control 'H08_018_SOURCE_EVIDENCE_ROOT' $sourceEvidenceRoot
        Set-Control 'H08_018_SYNTHETIC_CANARY' $canary
        foreach ($logPath in @($stageLog, $isolatedLog, $buildLog)) {
            if (Test-Path -LiteralPath $logPath -PathType Leaf) { Remove-Item -LiteralPath $logPath -Force }
        }
        $existingDist = Join-Path $syntheticRoot 'apps\web-console\dist'
        if (Test-Path -LiteralPath $existingDist) {
            Remove-Item -LiteralPath $existingDist -Recurse -Force
        }
        foreach ($key in $Settings.Keys) {
            if ($null -eq $Settings[$key]) {
                [Environment]::SetEnvironmentVariable($key, $null, 'Process')
                Remove-Item -Path ('Env:' + $key) -ErrorAction SilentlyContinue
            } else { Set-Control $key ([string]$Settings[$key]) }
        }
        Set-Prompts $Prompts
        $readBlock = {
            param([string]$Prompt)
            if ($global:H08_018_PromptQueue.Count -lt 1) { throw 'unexpected approval prompt' }
            return $global:H08_018_PromptQueue.Dequeue()
        }
        $parent = Join-Path $syntheticProtected ('IAM-P01-H08-018-browser-targeted-' + [Guid]::NewGuid().ToString('N'))
        $evidence = Join-Path $WorkRoot ('evidence-' + [Guid]::NewGuid().ToString('N'))
        $actualConsole = if ([string]::IsNullOrWhiteSpace($ConsoleDirectory)) {
            Join-Path $syntheticRoot 'apps\web-console\dist'
        } else { $ConsoleDirectory }
        $code = Invoke-BrowserTargetedOwnerWorkflow -OwnerRun $true `
            -PrivateParent $parent -Image $pinnedImage -BrowserExecutable $dummyBrowser `
            -ConsoleDirectory $actualConsole `
            -Root $syntheticRoot -ManifestPath $manifestPath `
            -StageRunnerPath $stageRunner -IsolatedOwnerPath $syntheticIsolated `
            -Python $python -ProtectedRoot $syntheticProtected `
            -PowerShellPath $pwsh -FrontendBuildScript $fakeFrontendBuild `
            -ReadinessScript $fakeReadiness -DockerCommand $pwsh `
            -DockerArgumentsPrefix @('-NoProfile', '-File', $fakeDocker) `
            -ReadHostPrompt $readBlock -EvidenceDirectory $evidence `
            -SourceGates $SourceGates -SyntheticProcessOnly:$SyntheticOnly 6>$null
        $reportPath = Join-Path $evidence 'report.json'
        $report = if (Test-Path -LiteralPath $reportPath -PathType Leaf) {
            Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json
        } else { $null }
        $validationPath = Join-Path $evidence 'targeted-browser-validation.json'
        $validation = if (Test-Path -LiteralPath $validationPath -PathType Leaf) {
            Get-Content -LiteralPath $validationPath -Raw | ConvertFrom-Json
        } else { $null }
        return [pscustomobject]@{
            Code = [int]$code; Evidence = $evidence; Parent = $parent
            Report = $report; Validation = $validation
            RemainingPrompts = $global:H08_018_PromptQueue.Count
        }
    }

    $results = [ordered]@{}

    # 1. Successful synthetic orchestration and exact stage/evidence contract.
    $success = Invoke-BrowserCase -SyntheticOnly -Prompts @(('d' * 64), ('a' * 64)) -SourceGates @(
        'SourceIntegrity', 'Preservation', 'Application', 'Boundaries',
        'Contracts', 'MemoryHTTP', 'Domain', 'Console', 'AuthorizationContracts'
    )
    Assert-Harness ($success.Code -eq 0) ('success code ' + $success.Code)
    Assert-Harness ($null -ne $success.Report) 'success report missing'
    Assert-Harness ($success.Report.status -ceq 'passed' -and
        $success.Report.exitCode -eq 0 -and
        $success.Report.schemaVersion -ceq 'iam-p01-h08-018-browser-targeted-owner-v1') 'success report contract'
    Assert-Harness ($success.Validation.schemaVersion -ceq 'iam-p01-h08-targeted-browser-validation-v1' -and
        $success.Validation.status -ceq 'passed' -and
        $success.Validation.exitCode -eq 0 -and
        $success.Validation.liveExecuted -eq $false -and
        $success.Validation.syntheticProcessOnly -eq $true -and
        $success.Validation.fullOwnerValidationSubstituted -eq $false -and
        $success.Validation.engineeringAcceptanceGranted -eq $false -and
        $success.Validation.productionAllowed -eq $false) 'success targeted evidence contract'
    Assert-Harness ((@($success.Validation.exactExpectedBrowserJourneyInventory) -join ',') -ceq
        (@($script:BrowserTargetedExpectedJourneys) -join ',')) 'expected inventory binding'
    Assert-Harness ((@($success.Validation.actualCompletedBrowserJourneyInventory) -join ',') -ceq
        (@($script:BrowserTargetedExpectedJourneys) -join ',')) 'actual inventory binding'
    Assert-Harness ((@($success.Validation.authenticationAndAuthorizationEvidence.PSObject.Properties |
        Where-Object { $_.Value -ne $true })).Count -eq 0) 'auth/authz evidence booleans'
    Assert-Harness ($success.Validation.diagnosticsSha256 -cmatch '^[a-f0-9]{64}$' -and
        $success.Validation.diagnosticsPath -match 'browser-validation-diagnostics\.json$') 'diagnostics hash binding'
    Assert-Harness ($success.Report.evidence.targetedBrowserValidation.present -eq $true -and
        $success.Report.evidence.browserReadiness.present -eq $true -and
        $success.Report.evidence.browserReport.present -eq $true -and
        $success.Report.evidence.browserJourney.present -eq $true -and
        $success.Report.evidence.browserDiagnostics.present -eq $true -and
        $success.Report.evidence.ownership.present -eq $true -and
        $success.Report.evidence.attestation.present -eq $true -and
        $success.Report.evidence.runtimeProcess.present -eq $true) 'success evidence registry'
    Assert-Harness ($success.RemainingPrompts -eq 0) 'success prompts consumed'
    $expectedStages = @(
        'SourceIntegrity','Preservation','Application','Boundaries','Contracts',
        'MemoryHTTP','Domain','Console','AuthorizationContracts',
        'Preflight','Prepare','AuthorizationCatalog','SQLRegression','AuditReview',
        'FrontendBuild','FrontendArtifacts','FrontendServing','Start',
        'BrowserReadiness','Browser'
    )
    $actualStages = @($success.Report.stages | ForEach-Object { [string]$_.stage })
    Assert-Harness (($actualStages -join ',') -ceq ($expectedStages -join ',')) ('success stage order: ' + ($actualStages -join ','))
    Assert-Harness ((@(Read-StageLog $isolatedLog) -join ',') -ceq
        'Preflight,Prepare,AuthorizationCatalog,SQLRegression,AuditReview,Start,Browser') 'isolated stage invocation order'
    Assert-Harness ((@(Read-StageLog $buildLog) -join ',') -ceq 'build') 'frontend build invocation'
    $results['successfulSyntheticJourneyOrchestration'] = $true

    # 2. Fresh parent enforcement.
    $existing = Join-Path $syntheticProtected ('existing-' + [Guid]::NewGuid().ToString('N'))
    $null = [IO.Directory]::CreateDirectory($existing)
    $existingCode = Invoke-BrowserTargetedOwnerWorkflow -OwnerRun $true `
        -PrivateParent $existing -Image $pinnedImage -BrowserExecutable $dummyBrowser `
        -ConsoleDirectory '' -Root $syntheticRoot -ManifestPath $manifestPath `
        -StageRunnerPath $stageRunner -IsolatedOwnerPath $syntheticIsolated `
        -Python $python -ProtectedRoot $syntheticProtected -PowerShellPath $pwsh `
        -FrontendBuildScript $fakeFrontendBuild -ReadinessScript $fakeReadiness `
        -DockerCommand $pwsh -DockerArgumentsPrefix @('-NoProfile', '-File', $fakeDocker) `
        -ReadHostPrompt { param([string]$Prompt) '' } `
        -EvidenceDirectory (Join-Path $WorkRoot ('evidence-existing-' + [Guid]::NewGuid().ToString('N'))) `
        -SourceGates @('SourceIntegrity') -SyntheticProcessOnly 6>$null
    Assert-Harness ($existingCode -eq 1 -and (Test-Path -LiteralPath $existing -PathType Container)) 'fresh parent enforcement'
    $results['freshParentEnforcement'] = $true

    # 3. Candidate manifest mismatch before source gates/parent effects.
    $manifestBad = Invoke-BrowserCase -Settings @{
        H08_018_SOURCE_INTEGRITY_FAIL = '1'; H08_018_SOURCE_INTEGRITY_CODE = '4'
    }
    Assert-Harness ($manifestBad.Code -eq 4 -and $manifestBad.Report.failedStage -ceq 'CandidateManifest' -and
        -not (Test-Path -LiteralPath $manifestBad.Parent) -and
        (@(Read-StageLog $stageLog)).Count -eq 0) 'candidate manifest mismatch'
    $results['candidateManifestMismatch'] = $true

    # 4. Mandatory source gate failure preserves authoritative code and creates no parent.
    $gateBad = Invoke-BrowserCase -SourceGates @('SourceIntegrity','Preservation') `
        -Settings @{ H08_018_FAIL_STAGE = 'Preservation'; H08_018_FAIL_CODE = '6' }
    Assert-Harness ($gateBad.Code -eq 6 -and $gateBad.Report.failedStage -ceq 'Preservation' -and
        -not (Test-Path -LiteralPath $gateBad.Parent) -and
        (@(Read-StageLog $isolatedLog)).Count -eq 0) 'source gate failure'
    $results['mandatorySourceGateFailure'] = $true

    # 5. Preparation failure preserves parent and authoritative code.
    $prepareBad = Invoke-BrowserCase -Settings @{
        H08_018_ISOLATED_FAIL_STAGE = 'Prepare'; H08_018_ISOLATED_FAIL_CODE = '5'
    }
    Assert-Harness ($prepareBad.Code -eq 5 -and $prepareBad.Report.failedStage -ceq 'Prepare' -and
        (Test-Path -LiteralPath $prepareBad.Parent -PathType Container)) 'preparation failure preservation'
    $results['preparationFailurePreserved'] = $true

    # 6. Approval rejection stops before FrontendBuild/Start/Browser.
    $approvalBad = Invoke-BrowserCase -Prompts @('wrong-authorization-approval', ('a' * 64))
    Assert-Harness ($approvalBad.Code -eq 1 -and $approvalBad.Report.failedStage -ceq 'OwnerApprovals' -and
        $approvalBad.Report.validation.approvalsValidated -eq $false -and
        (@(Read-StageLog $buildLog)).Count -eq 0 -and
        (@(Read-StageLog $isolatedLog)) -notcontains 'Start' -and
        (@(Read-StageLog $isolatedLog)) -notcontains 'Browser') 'approval rejection'
    $results['approvalRejection'] = $true

    # 7. Missing Frontend build artifacts fail closed after build.
    $missingBuild = Invoke-BrowserCase -Settings @{ H08_018_BUILD_MODE = 'missing' }
    Assert-Harness ($missingBuild.Code -eq 1 -and $missingBuild.Report.failedStage -ceq 'FrontendArtifacts' -and
        (@(Read-StageLog $isolatedLog)) -notcontains 'Start') 'missing frontend build'
    $results['missingFrontendBuild'] = $true

    # 8. Incorrect Frontend serving directory rejected before runtime start.
    $wrongServing = Invoke-BrowserCase -ConsoleDirectory (Join-Path $syntheticRoot 'wrong-console')
    Assert-Harness ($wrongServing.Code -eq 1 -and $wrongServing.Report.failedStage -ceq 'FrontendServing' -and
        (@(Read-StageLog $isolatedLog)) -notcontains 'Start') 'incorrect frontend serving directory'
    $results['incorrectFrontendServingDirectory'] = $true

    # 9. Backend ready but Frontend unavailable readiness failure.
    $frontendUnavailable = Invoke-BrowserCase -Settings @{ H08_018_READINESS_MODE = 'frontend-unavailable' }
    Assert-Harness ($frontendUnavailable.Code -eq 4 -and
        $frontendUnavailable.Report.failedStage -ceq 'BrowserReadiness' -and
        $frontendUnavailable.Report.failureClassification -ceq 'FRONTEND_UNAVAILABLE' -and
        $frontendUnavailable.Report.evidence.browserReadiness.present -eq $true -and
        (@(Read-StageLog $isolatedLog)) -notcontains 'Browser') 'frontend unavailable readiness'
    $results['backendReadyFrontendUnavailable'] = $true

    # 10. Unexpected content type readiness failure.
    $contentTypeBad = Invoke-BrowserCase -Settings @{ H08_018_READINESS_MODE = 'unexpected-content-type' }
    Assert-Harness ($contentTypeBad.Code -eq 4 -and
        $contentTypeBad.Report.failureClassification -ceq 'UNEXPECTED_CONTENT_TYPE') 'unexpected content type readiness'
    $results['unexpectedContentType'] = $true

    # 11-14. Browser failure classification cases: missing form, selector mismatch, readiness timeout, process failure.
    $browserFailureCases = [ordered]@{
        missingLoginForm = @{ classification = 'LOGIN_FORM_MISSING'; check = 'journey.login-form' }
        selectorMismatch = @{ classification = 'LOGIN_FORM_SELECTOR_MISMATCH'; check = 'journey.login-form.selector' }
        readinessTimeout = @{ classification = 'DOM_READINESS_TIMEOUT'; check = 'journey.login-form.readiness' }
        browserProcessFailure = @{ classification = 'BROWSER_LAUNCH_FAILED'; check = 'browser.spawn'; exitCode = '9' }
        failureInLaterJourney = @{ classification = 'BROWSER_JOURNEY_ASSERTION_FAILED'; check = 'journey.create-user-dialog-receipt' }
    }
    foreach ($caseName in $browserFailureCases.Keys) {
        $spec = $browserFailureCases[$caseName]
        $settings = @{
            H08_018_BROWSER_CLASSIFICATION = $spec.classification
            H08_018_BROWSER_CHECK_ID = $spec.check
        }
        if ($spec.ContainsKey('exitCode')) { $settings['H08_018_BROWSER_EXIT_CODE'] = $spec.exitCode }
        $case = Invoke-BrowserCase -Settings $settings
        $expectedCode = if ($spec.ContainsKey('exitCode')) { [int]$spec.exitCode } else { 1 }
        Assert-Harness ($case.Code -eq $expectedCode) ($caseName + ' code')
        Assert-Harness ($case.Report.failedStage -ceq 'Browser') ($caseName + ' stage')
        Assert-Harness ($case.Report.failureClassification -ceq $spec.classification) ($caseName + ' classification')
        Assert-Harness ($case.Report.failedCheckId -ceq $spec.check) ($caseName + ' check')
        Assert-Harness ($case.Report.evidence.browserDiagnostics.present -eq $true) ($caseName + ' diagnostics evidence')
        Assert-Harness ($case.Validation.status -ceq 'failed' -and
            $case.Validation.exitCode -eq $expectedCode) ($caseName + ' targeted evidence')
        Assert-Harness (Test-Path -LiteralPath $case.Report.runDirectory -PathType Container) ($caseName + ' preserved target')
    }
    $results['missingLoginForm'] = $true
    $results['selectorMismatch'] = $true
    $results['readinessTimeout'] = $true
    $results['browserProcessFailure'] = $true
    $results['failureInLaterJourney'] = $true

    # 15-18. Journey inventory rejection cases.
    $inventoryModes = @{
        emptyJourneyInventoryRejected = 'empty-inventory'
        partialJourneyInventoryRejected = 'partial-inventory'
        duplicateJourneyInventoryRejected = 'duplicate-inventory'
        mismatchedJourneyInventoryRejected = 'mismatched-inventory'
    }
    foreach ($key in $inventoryModes.Keys) {
        $case = Invoke-BrowserCase -Settings @{ H08_018_BROWSER_MODE = $inventoryModes[$key] }
        Assert-Harness ($case.Code -eq 1 -and $case.Report.failedStage -ceq 'BrowserEvidence') $key
        Assert-Harness ($case.Report.evidence.browserDiagnostics.present -eq $true) ($key + ' evidence')
        $results[$key] = $true
    }

    # 19-20. Malformed diagnostics and run/candidate/revision mismatch rejection.
    $malformed = Invoke-BrowserCase -Settings @{ H08_018_BROWSER_MODE = 'malformed-diagnostics' }
    Assert-Harness ($malformed.Code -eq 1 -and $malformed.Report.failedStage -ceq 'BrowserEvidence' -and
        $malformed.Report.evidence.browserDiagnostics.present -eq $true) 'malformed diagnostics rejection'
    $results['malformedDiagnosticsRejected'] = $true
    foreach ($mode in @('mismatch-run','mismatch-candidate','mismatch-revision')) {
        $case = Invoke-BrowserCase -Settings @{ H08_018_BROWSER_MODE = $mode }
        Assert-Harness ($case.Code -eq 1 -and $case.Report.failedStage -ceq 'BrowserEvidence') ('mismatch ' + $mode)
    }
    $results['runCandidateRevisionMismatchRejected'] = $true

    # 21. Credential redaction across generated targeted/Browser evidence.
    foreach ($file in Get-ChildItem -LiteralPath $WorkRoot -Recurse -File -Force) {
        if ($file.FullName -match '\\credentials\\') { continue }
        if ($file.Length -gt 2MB) { continue }
        $text = [IO.File]::ReadAllText($file.FullName)
        Assert-Harness (-not $text.Contains($canary)) ('credential disclosure: ' + $file.FullName)
    }
    $results['credentialRedaction'] = $true

    # 22. Evidence registration on failure and authoritative nonzero exit.
    $evidenceFailure = Invoke-BrowserCase -Settings @{
        H08_018_BROWSER_CLASSIFICATION = 'HTTP_RESPONSE_FAILED'
        H08_018_BROWSER_CHECK_ID = 'journey.navigation.http'
        H08_018_BROWSER_EXIT_CODE = '7'
    }
    Assert-Harness ($evidenceFailure.Code -eq 7 -and
        (Test-Path -LiteralPath (Join-Path $evidenceFailure.Evidence 'report.json') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $evidenceFailure.Evidence 'targeted-browser-validation.json') -PathType Leaf) -and
        $evidenceFailure.Report.evidence.targetedBrowserValidation.present -eq $true -and
        $evidenceFailure.Report.evidence.browserDiagnostics.present -eq $true -and
        $evidenceFailure.Validation.status -ceq 'failed') 'failure evidence registration'
    $results['evidenceRegistrationOnFailure'] = $true
    $results['authoritativeNonzeroExit'] = $true

    # 23. No automatic retry, adoption, cleanup or target reuse.
    Assert-Harness ($success.Report.automaticRetry -eq $false -and
        $success.Report.automaticAdoption -eq $false -and
        $success.Report.automaticCleanup -eq $false -and
        $success.Report.targetedTargetReusableForFullValidation -eq $false) 'no automatic retry/adoption/cleanup flags'
    Assert-Harness (@(@(Read-StageLog $isolatedLog) | Where-Object { $_ -ceq 'Prepare' }).Count -eq 1 -and
        @(@(Read-StageLog $isolatedLog) | Where-Object { $_ -ceq 'Browser' }).Count -eq 1) 'single live attempt'
    Assert-Harness (Test-Path -LiteralPath $success.Report.runDirectory -PathType Container) 'success target preserved'
    $results['noAutomaticRetryAdoptionCleanupOrReuse'] = $true

    [ordered]@{
        schemaVersion = 'iam-p01-h08-018-browser-targeted-offline-harness-v1'
        status = 'passed'
        workRoot = $WorkRoot
        results = $results
        syntheticFixturesOnly = $true
        realBrowserJourneyValidated = $false
        productionAllowed = $false
        engineeringAcceptanceGranted = $false
    } | ConvertTo-Json -Depth 12
    exit 0
} finally {
    Reset-Controls
} 