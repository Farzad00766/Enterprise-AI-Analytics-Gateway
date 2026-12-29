# IAM-P01-H08/016 targeted-owner offline synthetic orchestration harness.
# Exercises the actual production runner script and its production helpers with
# synthetic PowerShell/Python child processes and temporary synthetic evidence.
# No Docker, live database, SQL, runtime, browser or preserved target is used.
param([string]$WorkRoot)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$runnerPath = Join-Path $repoRoot 'scripts\iam-p01-h08-targeted-owner.ps1'
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$python = Join-Path $repoRoot '.venv-fp005\Scripts\python.exe'
$pinnedImage = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
$manifestSource = Join-Path $repoRoot 'docs\acc01-iam-p01-source-delta.json'
if ([string]::IsNullOrWhiteSpace($WorkRoot)) {
    $WorkRoot = Join-Path $env:LOCALAPPDATA (
        'Temp\opencode\h08 016 targeted harness ' + [Guid]::NewGuid().ToString('N')
    )
}
$WorkRoot = [IO.Path]::GetFullPath($WorkRoot)
$null = [IO.Directory]::CreateDirectory($WorkRoot)
$stageLog = Join-Path $WorkRoot 'stage-log.txt'
$isolatedLog = Join-Path $WorkRoot 'isolated-log.txt'
$harnessLog = Join-Path $WorkRoot 'harness-log.txt'

function Assert-Harness {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function Reset-Controls {
    foreach ($name in @(
        'H08_016_MANIFEST_FAIL', 'H08_016_MANIFEST_FAIL_CODE',
        'H08_016_FAIL_STAGE', 'H08_016_FAIL_CODE', 'H08_016_STAGE_NO_EVIDENCE',
        'H08_016_BAD_STAGE_REPORT', 'H08_016_STAGE_LOG', 'H08_016_ISOLATED_LOG',
        'H08_016_SOURCE_EVIDENCE_ROOT', 'H08_016_MANIFEST_HASH',
        'H08_016_ISOLATED_FAIL_STAGE', 'H08_016_ISOLATED_FAIL_CODE',
        'H08_016_BAD_CATALOG_DOCUMENT', 'H08_016_BAD_SQL_DOCUMENT',
        'H08_016_HARNESS_EXIT', 'H08_016_HARNESS_MODE', 'H08_016_HARNESS_LOG',
        'H08_016_DOCKER_FAIL', 'H08_016_DOCKER_NO_DIGEST', 'H08_016_PINNED_IMAGE'
    )) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    $global:H08_016_PromptQueue = [Collections.Generic.Queue[string]]::new()
}

function Set-Control {
    param([string]$Name, [string]$Value)
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
}

function Set-Prompts {
    param([string[]]$Prompts)
    $global:H08_016_PromptQueue = [Collections.Generic.Queue[string]]::new()
    foreach ($value in $Prompts) { $global:H08_016_PromptQueue.Enqueue($value) }
}

function Invoke-TargetedCase {
    param(
        [hashtable]$Settings = @{},
        [string[]]$Prompts = @(),
        [string[]]$SourceGates = @('SourceIntegrity')
    )
    Reset-Controls
    Set-Control 'H08_016_MANIFEST_HASH' $manifestHash
    Set-Control 'H08_016_PINNED_IMAGE' $pinnedImage
    Set-Control 'H08_016_SOURCE_EVIDENCE_ROOT' (Join-Path $WorkRoot 'source-evidence')
    Set-Control 'H08_016_STAGE_LOG' $stageLog
    Set-Control 'H08_016_ISOLATED_LOG' $isolatedLog
    Set-Control 'H08_016_HARNESS_LOG' $harnessLog
    foreach ($logPath in @($stageLog, $isolatedLog, $harnessLog)) {
        if (Test-Path -LiteralPath $logPath -PathType Leaf) { Remove-Item -LiteralPath $logPath -Force }
    }
    foreach ($key in $Settings.Keys) {
        if ($null -eq $Settings[$key]) {
            [Environment]::SetEnvironmentVariable($key, $null, 'Process')
        } else {
            Set-Control $key ([string]$Settings[$key])
        }
    }
    Set-Prompts $Prompts
    $readBlock = {
        param([string]$Prompt)
        if ($global:H08_016_PromptQueue.Count -lt 1) {
            throw 'unexpected approval prompt'
        }
        return $global:H08_016_PromptQueue.Dequeue()
    }
    $protected = Join-Path $WorkRoot 'synthetic-OwnerProtected'
    $parent = Join-Path $protected ('IAM-P01-H08-016-targeted-' + [Guid]::NewGuid().ToString('N'))
    $evidence = Join-Path $WorkRoot ('evidence-' + [Guid]::NewGuid().ToString('N'))
    $code = Invoke-TargetedOwnerWorkflow -OwnerRun $true `
        -PrivateParent $parent -Image $pinnedImage `
        -Root $syntheticRoot -ManifestPath $manifestPath `
        -StageRunnerPath $stageRunner -IsolatedOwnerPath $isolatedOwner `
        -HarnessPath $syntheticHarness -Python $python `
        -ProtectedRoot $protected -PowerShellPath $pwsh `
        -DockerCommand $pwsh -DockerArgumentsPrefix @('-NoProfile', '-File', $fakeDocker) `
        -ReadHostPrompt $readBlock -EvidenceDirectory $evidence `
        -SourceGates $SourceGates 6>$null
    $reportPath = Join-Path $evidence 'report.json'
    $report = $null
    if (Test-Path -LiteralPath $reportPath -PathType Leaf) {
        $report = Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json
    }
    return [pscustomobject]@{
        Code = [int]$code
        Evidence = $evidence
        Parent = $parent
        Report = $report
        RemainingPrompts = $global:H08_016_PromptQueue.Count
    }
}

function Read-StageLog {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return @() }
    return @(Get-Content -LiteralPath $Path | Where-Object { $_ -ne '' })
}

try {
    $syntheticRoot = Join-Path $WorkRoot 'synthetic-repo'
    $syntheticScripts = Join-Path $syntheticRoot 'scripts'
    $syntheticDocs = Join-Path $syntheticRoot 'docs'
    foreach ($dir in @($syntheticRoot, $syntheticScripts, $syntheticDocs,
                      (Join-Path $WorkRoot 'synthetic-OwnerProtected'),
                      (Join-Path $WorkRoot 'source-evidence'))) {
        $null = [IO.Directory]::CreateDirectory($dir)
    }
    $manifestPath = Join-Path $syntheticDocs 'acc01-iam-p01-source-delta.json'
    Copy-Item -LiteralPath $manifestSource -Destination $manifestPath
    $manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Control 'H08_016_MANIFEST_HASH' $manifestHash
    Set-Control 'H08_016_PINNED_IMAGE' $pinnedImage
    Set-Control 'H08_016_SOURCE_EVIDENCE_ROOT' (Join-Path $WorkRoot 'source-evidence')
    Set-Control 'H08_016_STAGE_LOG' $stageLog
    Set-Control 'H08_016_HARNESS_LOG' $harnessLog

    $sourceIntegrityScript = Join-Path $syntheticScripts 'iam_p01_isolated_owner.py'
    [IO.File]::WriteAllText($sourceIntegrityScript, @'
import hashlib, json, os, sys
from pathlib import Path
if os.environ.get("H08_016_MANIFEST_FAIL"):
    print("synthetic candidate manifest failure", file=sys.stderr)
    sys.exit(int(os.environ.get("H08_016_MANIFEST_FAIL_CODE", "4")))
manifest = Path(__file__).resolve().parents[1] / "docs" / "acc01-iam-p01-source-delta.json"
digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
print(json.dumps({
    "schemaVersion": "iam-p01-source-integrity-v1",
    "candidateSha256": digest,
    "status": "IAM-P01-H08-017_OFFLINE_VALIDATED_PENDING_OWNER_BROWSER_AND_FULL_VALIDATION",
    "baselineCommit": "9ce8e8944783296704c2366d16ebf4ff8ef666a6",
    "taskPathCount": 222,
    "targetRevision": "acc01_008",
    "productionAllowed": False,
}))
'@, [Text.UTF8Encoding]::new($false))

    $syntheticHarness = Join-Path $syntheticScripts 'iam_p01_h08_live_harness.py'
    [IO.File]::WriteAllText($syntheticHarness, @'
import json, os, sys
from pathlib import Path

def value(flag):
    return sys.argv[sys.argv.index(flag) + 1]

directory = Path(value("--directory"))
output = Path(value("--output"))
owned = json.loads((directory / "ownership.json").read_text("utf-8"))
log = os.environ.get("H08_016_HARNESS_LOG")
if log:
    with open(log, "a", encoding="utf-8") as stream:
        stream.write("targeted\n")
(directory / "targeted-integration-attempt.json").write_text(
    json.dumps({"schemaVersion": "iam-p01-h08-targeted-attempt-v1"}),
    encoding="utf-8",
)
diagnostics_path = output.parent / "postgresql-validation-diagnostics.json"
scenarios = {
    "identityCreate": True,
    "identityPreferencesUpdate": True,
    "managedDisableGuardTrigger": True,
    "subjectIsManagedRootExecution": True,
    "positiveAuthorization": True,
    "negativeAuthorization": True,
    "crossTenantDenial": True,
    "auditAndReceiptConsistency": True,
    "transactionAtomicity": True,
}
mode = os.environ.get("H08_016_HARNESS_MODE", "")
if mode == "missing-scenario":
    scenarios.pop("identityCreate")
elif mode == "empty-scenarios":
    scenarios = {}
elif mode == "unexpected-scenario":
    scenarios["unexpectedScenario"] = True
elif mode == "false-scenario":
    scenarios["negativeAuthorization"] = False
elif mode == "nonbool-scenario":
    scenarios["identityCreate"] = "true"
report = {
    "schemaVersion": "iam-p01-h08-targeted-postgresql-integration-v1",
    "status": "passed",
    "mode": "targeted",
    "runId": owned["runId"],
    "clusterId": owned["clusterId"],
    "database": owned["database"],
    "candidateSha256": owned["candidateSha256"],
    "revision": "acc01_008",
    "pinnedPostgresqlImage": owned["image"],
    "liveExecuted": True,
    "httpOrBrowserRequired": False,
    "fullRuntimeStarted": False,
    "fullOwnerValidationSubstituted": False,
    "productionAllowed": False,
    "engineeringAcceptanceGranted": False,
    "runtimeAcceptanceGranted": False,
    "targetedScenarios": scenarios,
    "catalogFacts": {
        "managedGuardEnabled": True,
        "managedGuardSecurityInvoker": True,
        "managedGuardPredicatePresent": True,
        "rootExecuteOnSubjectIsManaged": True,
        "publicExecuteOnSubjectIsManaged": False,
        "iamExecuteOwner": "eaag_s02_owner",
        "iamExecuteSecurityDefiner": True,
    },
    "capacityAdmission": {
        "protectedWorkloadAdmitted": True,
        "plannedEvents": 64,
        "productionAllowed": False,
    },
    "completedScenarioIds": sorted(scenarios),
    "diagnosticsFile": "postgresql-validation-diagnostics.json",
    "diagnosticsSchema": "iam-p01-pg-validation-diagnostics-v1",
    "attemptMarkerFile": "targeted-integration-attempt.json",
}
diagnostics = {
    "schemaVersion": "iam-p01-pg-validation-diagnostics-v1",
    "stageId": "PostgreSQL",
    "status": "passed",
    "runId": owned["runId"],
    "candidateSha256": owned["candidateSha256"],
    "installedRevision": "acc01_008",
    "productionAllowed": False,
    "failedCheckId": None,
    "completedCheckIds": ["targeted.identity-create", "targeted.evidence-write"],
    "redaction": {
        "rawExceptionExcluded": True,
        "sqlAndParameterValuesExcluded": True,
        "credentialsAndConnectionStringsExcluded": True,
        "rowContentsExcluded": True,
    },
}
if mode == "bad-diagnostics-schema":
    diagnostics["schemaVersion"] = "wrong-schema"
elif mode == "bad-diagnostics-status":
    diagnostics["status"] = "failed"
elif mode == "bad-diagnostics-run":
    diagnostics["runId"] = "nexus-val-" + "0" * 32
elif mode == "bad-diagnostics-candidate":
    diagnostics["candidateSha256"] = "f" * 64
elif mode == "bad-diagnostics-revision":
    diagnostics["installedRevision"] = "acc01_007"
elif mode == "redaction-false":
    diagnostics["redaction"]["rawExceptionExcluded"] = False
elif mode == "redaction-missing":
    diagnostics.pop("redaction")
if mode != "remove-diagnostics":
    diagnostics_path.write_text(json.dumps(diagnostics), encoding="utf-8")
if os.environ.get("H08_016_HARNESS_EXIT"):
    failed_diagnostics = dict(diagnostics)
    failed_diagnostics["status"] = "failed"
    diagnostics_path.write_text(json.dumps(failed_diagnostics), encoding="utf-8")
    sys.exit(int(os.environ["H08_016_HARNESS_EXIT"]))
if mode == "malformed-report":
    output.write_text('{"broken":', encoding="utf-8")
else:
    output.write_text(json.dumps(report), encoding="utf-8")
'@, [Text.UTF8Encoding]::new($false))

    $stageRunner = Join-Path $syntheticScripts 'acc01-iam-p01-owner-validation.ps1'
    [IO.File]::WriteAllText($stageRunner, @'
param(
    [switch]$OwnerRun,
    [string]$Stage,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { [Console]::Error.WriteLine('OwnerRun required; no stage executed.'); exit 9 }
if ($env:H08_016_STAGE_LOG) {
    [IO.File]::AppendAllText($env:H08_016_STAGE_LOG, ($Stage + "`n"), [Text.UTF8Encoding]::new($false))
}
$code = 0
if ($env:H08_016_FAIL_STAGE -ceq $Stage) {
    $code = if ($env:H08_016_FAIL_CODE) { [int]$env:H08_016_FAIL_CODE } else { 2 }
}
if ($env:H08_016_STAGE_NO_EVIDENCE -eq '1' -and $code -ne 0) {
    exit $code
}
$evidenceDir = Join-Path $env:H08_016_SOURCE_EVIDENCE_ROOT ($Stage + '-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($evidenceDir)
$status = if ($code -eq 0) { 'passed' } else { 'failed' }
$diagnostic = if ($code -eq 0) { 'selected-source-stage-only' } else { 'owner-check-failed' }
$inventoryHash = $env:H08_016_MANIFEST_HASH
if ($env:H08_016_BAD_STAGE_REPORT -ceq $Stage) { $inventoryHash = ('f' * 64) }
$report = [ordered]@{
    schemaVersion = 'iam-p01-partial-validation-v2'
    stage = $Stage
    status = $status
    diagnostic = $diagnostic
    sourceInventorySha256 = $inventoryHash
    productionAllowed = $false
    runtimeAcceptanceGranted = $false
    engineeringAcceptanceGranted = $false
}
[IO.File]::WriteAllText((Join-Path $evidenceDir 'report.json'),
    (($report | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
Write-Output ('Evidence: ' + $evidenceDir)
exit $code
'@, [Text.UTF8Encoding]::new($false))

    $isolatedOwner = Join-Path $syntheticScripts 'iam-p01-isolated-owner.ps1'
    [IO.File]::WriteAllText($isolatedOwner, @'
param(
    [switch]$OwnerRun,
    [string]$Stage,
    [string]$Directory,
    [string]$Image
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { [Console]::Error.WriteLine('OwnerRun required; no stage executed.'); exit 9 }
if ($env:H08_016_ISOLATED_LOG) {
    [IO.File]::AppendAllText($env:H08_016_ISOLATED_LOG, ($Stage + "`n"), [Text.UTF8Encoding]::new($false))
}
$fail = ($env:H08_016_ISOLATED_FAIL_STAGE -ceq $Stage)
$code = if ($fail) {
    if ($env:H08_016_ISOLATED_FAIL_CODE) { [int]$env:H08_016_ISOLATED_FAIL_CODE } else { 3 }
} else { 0 }
switch ($Stage) {
    'Preflight' {
        if ($fail) { exit $code }
        Write-Output '{"syntheticPreflight":true}'
        exit 0
    }
    'Prepare' {
        if ($fail) { exit $code }
        $runId = 'nexus-val-' + [Guid]::NewGuid().ToString('N').ToLowerInvariant()
        $runDir = Join-Path $Directory $runId
        $null = [IO.Directory]::CreateDirectory($runDir)
        $null = [IO.Directory]::CreateDirectory((Join-Path $runDir 'credentials'))
        $owned = [ordered]@{
            schemaVersion = 'isolated-integration-v1'
            authorization = 'ORG-R05-H02-OWNER-AUTH-001'
            runId = $runId
            project = $runId
            database = ('nexus_val_' + $runId.Substring(10))
            marker = ('nexus-validation:' + $runId)
            candidateSha256 = $env:H08_016_MANIFEST_HASH
            image = $Image
            revision = 'acc01_008'
            productionAllowed = $false
            state = 'VALIDATION_MIGRATION_VERIFIED'
            events = @()
            port = 32775
            clusterId = '12345678901234567'
        }
        [IO.File]::WriteAllText((Join-Path $runDir 'ownership.json'),
            (($owned | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        Write-Output ('Isolated run directory: ' + $runDir)
        Write-Output ('Isolated prepare complete: ' + $runDir)
        exit 0
    }
    'AuthorizationCatalog' {
        $diagnosticsPath = Join-Path $Directory 'authorization-catalog-diagnostics.json'
        [IO.File]::WriteAllText($diagnosticsPath, '{"synthetic":true}' + "`n",
            [Text.UTF8Encoding]::new($false))
        if ($fail) { exit $code }
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $passed = ($env:H08_016_BAD_CATALOG_DOCUMENT -ne '1')
        $doc = [ordered]@{
            schemaVersion = 'iam-p01-authorization-contracts-v1'
            passed = $passed
            readOnly = $true
            productionAllowed = $false
            revision = 'acc01_008'
            catalogEnvelopeVerified = $true
            installedBodiesMatchPinnedSource = $true
            diagnosticsFile = 'authorization-catalog-diagnostics.json'
            authorizationBodiesSha256 = ('d' * 64)
            runId = [string]$owned.runId
            candidateSha256 = [string]$owned.candidateSha256
        }
        Write-Output ($doc | ConvertTo-Json -Depth 6)
        exit 0
    }
    'SQLRegression' {
        if ($fail) { exit $code }
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $doc = [ordered]@{
            schemaVersion = 'iam-p01-h08-sql-regression-v1'
            passed = $true
            readOnly = $true
            productionAllowed = $false
            runId = [string]$owned.runId
            candidateSha256 = [string]$owned.candidateSha256
            revision = 'acc01_008'
            h08 = [ordered]@{
                privateActivityAndAppendDenied = ($env:H08_016_BAD_SQL_DOCUMENT -ne '1')
                historicalPoliciesUnchanged = $true
            }
        }
        Write-Output ($doc | ConvertTo-Json -Depth 6)
        exit 0
    }
    'AuditReview' {
        if ($fail) { exit $code }
        $owned = Get-Content -LiteralPath (Join-Path $Directory 'ownership.json') -Raw | ConvertFrom-Json
        $review = [ordered]@{
            schemaVersion = 'iam-p01-audit-review-v1'
            runId = [string]$owned.runId
            clusterId = [string]$owned.clusterId
            candidateSha256 = [string]$owned.candidateSha256
            revision = 'acc01_008'
            installedAuditFunctionBodySha256 = ('a' * 64)
            auditOwner = 'eaag_s02_owner'
            securityDefiner = $false
            searchPath = @('search_path=pg_catalog')
            chainIntegrityVerified = $true
            platformEventCount = 1
            platformHeadSequence = 1
            pendingOutboxEvents = 0
            databaseBytes = 123456
            storageHeadroomBytes = $null
            storageHeadroomNote = 'synthetic'
            proposedApprovedMaxDatabaseBytes = $null
            ownerApprovalRequired = $true
            autoApprovalGranted = $false
            productionAllowed = $false
            authorizationBodiesSha256 = ('d' * 64)
        }
        [IO.File]::WriteAllText((Join-Path $Directory 'audit-review.json'),
            (($review | ConvertTo-Json -Depth 6) + "`n"), [Text.UTF8Encoding]::new($false))
        Write-Output ($review | ConvertTo-Json -Depth 6)
        exit 0
    }
    default {
        Write-Output ('synthetic stage: ' + $Stage)
        exit 0
    }
}
'@, [Text.UTF8Encoding]::new($false))

    $fakeDocker = Join-Path $WorkRoot 'fake-docker.ps1'
    [IO.File]::WriteAllText($fakeDocker, @'
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
if ($env:H08_016_DOCKER_FAIL) { exit ([int]$env:H08_016_DOCKER_FAIL) }
if ($env:H08_016_DOCKER_NO_DIGEST -eq '1') {
    Write-Output '[]'
    exit 0
}
Write-Output ('["' + [string]$env:H08_016_PINNED_IMAGE + '"]')
exit 0
'@, [Text.UTF8Encoding]::new($false))

    . $runnerPath
    $results = [ordered]@{}
    $validApprovals = @(('d' * 64), ('a' * 64), '536870912')

    # Successful end-to-end synthetic orchestration.
    $success = Invoke-TargetedCase -Prompts $validApprovals -SourceGates @(
        'SourceIntegrity', 'Preservation', 'Application', 'Boundaries',
        'Contracts', 'MemoryHTTP', 'Domain', 'Console', 'AuthorizationContracts'
    )
    Assert-Harness ($success.Code -eq 0) ('success exit code ' + $success.Code)
    Assert-Harness ($null -ne $success.Report) 'success report missing'
    Assert-Harness ($success.Report.status -ceq 'passed') 'success report status'
    Assert-Harness ($success.Report.exitCode -eq 0) 'success report exitCode'
    Assert-Harness ($success.RemainingPrompts -eq 0) 'success prompts not consumed'
    $expectedStages = @(
        'SourceIntegrity', 'Preservation', 'Application', 'Boundaries',
        'Contracts', 'MemoryHTTP', 'Domain', 'Console', 'AuthorizationContracts',
        'Preflight', 'Prepare', 'AuthorizationCatalog', 'SQLRegression',
        'AuditReview', 'TargetedPostgreSQL'
    )
    $actualStages = @($success.Report.stages | ForEach-Object { [string]$_.stage })
    Assert-Harness (($actualStages -join ',') -ceq ($expectedStages -join ',')) 'success stage order'
    Assert-Harness (@($success.Report.stages | Where-Object { $_.exitCode -ne 0 }).Count -eq 0) 'success stage exit'
    Assert-Harness ($success.Report.validation.scenarioInventoryValidated -eq $true) 'scenario inventory flag'
    Assert-Harness ($success.Report.validation.diagnosticsValidated -eq $true) 'diagnostics flag'
    Assert-Harness ($success.Report.validation.approvalsValidated -eq $true) 'approvals flag'
    Assert-Harness ($success.Report.evidence.targetedReport.present -eq $true) 'targeted report registered'
    Assert-Harness ($success.Report.evidence.diagnostics.present -eq $true) 'diagnostics registered'
    Assert-Harness ($success.Report.evidence.attemptMarker.present -eq $true) 'attempt marker registered'
    Assert-Harness ($success.Report.evidence.authorizationContracts.present -eq $true) 'auth contracts registered'
    Assert-Harness ($success.Report.evidence.permissionValidation.present -eq $true) 'permission evidence registered'
    Assert-Harness ($success.Report.evidence.auditReview.present -eq $true) 'audit review registered'
    Assert-Harness ($success.Report.evidence.authorizationCatalogDiagnostics.present -eq $true) 'catalog diagnostics registered'
    Assert-Harness ((@(Read-StageLog $stageLog)) -join ',' -ceq
        (@('SourceIntegrity','Preservation','Application','Boundaries','Contracts','MemoryHTTP','Domain','Console','AuthorizationContracts') -join ',')) 'source gate invocation order'
    Assert-Harness ((@(Read-StageLog $isolatedLog)) -join ',' -ceq
        'Preflight,Prepare,AuthorizationCatalog,SQLRegression,AuditReview') 'isolated stage invocation order'
    Assert-Harness ((@(Read-StageLog $harnessLog)) -join ',' -ceq 'targeted') 'targeted harness invocation'
    Assert-Harness (Test-Path -LiteralPath (Join-Path $success.Report.runDirectory 'targeted-integration-attempt.json') -PathType Leaf) 'attempt marker file'
    $results['successfulSyntheticOrchestration'] = $true

    # Manifest verification fails before source gates/Docker/parent effects.
    $manifestFail = Invoke-TargetedCase -Settings @{
        H08_016_MANIFEST_FAIL = '1'; H08_016_MANIFEST_FAIL_CODE = '4'
    }
    Assert-Harness ($manifestFail.Code -eq 4) 'manifest failure exit code'
    Assert-Harness ($manifestFail.Report.status -ceq 'failed') 'manifest failure report'
    Assert-Harness ($manifestFail.Report.failedStage -ceq 'CandidateManifest') 'manifest failure stage'
    Assert-Harness (-not (Test-Path -LiteralPath $manifestFail.Parent)) 'manifest failure created parent'
    Assert-Harness ((@(Read-StageLog $stageLog)).Count -eq 0) 'manifest failure reached source gates'
    Assert-Harness ($manifestFail.Report.evidence.targetedReport.present -eq $false) 'manifest failure report evidence'
    Assert-Harness (Test-Path -LiteralPath (Join-Path $manifestFail.Evidence 'report.json') -PathType Leaf) 'manifest failure evidence report'
    $results['candidateManifestFailureBeforeEffects'] = $true

    # Source gate nonzero exit code is preserved; isolation target not created.
    $stageFail = Invoke-TargetedCase -SourceGates @('SourceIntegrity', 'Preservation') -Settings @{
        H08_016_FAIL_STAGE = 'Preservation'; H08_016_FAIL_CODE = '6'
    }
    Assert-Harness ($stageFail.Code -eq 6) 'source gate failure exit code'
    Assert-Harness ($stageFail.Report.failedStage -ceq 'Preservation') 'source gate failure stage'
    Assert-Harness ($stageFail.Report.exitCode -eq 6) 'source gate failure report code'
    Assert-Harness (@($stageFail.Report.stages).Count -eq 2) 'source gate failure stop count'
    Assert-Harness ($stageFail.Report.stages[-1].exitCode -eq 6) 'source gate failure stage code'
    Assert-Harness (-not (Test-Path -LiteralPath $stageFail.Parent)) 'source gate failure created parent'
    Assert-Harness ((@(Read-StageLog $isolatedLog)).Count -eq 0) 'source gate failure reached target'
    Assert-Harness (Test-Path -LiteralPath (Join-Path $stageFail.Evidence 'report.json') -PathType Leaf) 'source gate failure evidence report'
    $results['sourceGateNonzeroExitAndIsolation'] = $true

    # Direct predicate checks for source-gate report binding and missing evidence.
    $badReportDir = Join-Path $WorkRoot ('bad-gate-report-' + [Guid]::NewGuid().ToString('N'))
    $null = [IO.Directory]::CreateDirectory($badReportDir)
    [IO.File]::WriteAllText((Join-Path $badReportDir 'report.json'), (
        [ordered]@{
            schemaVersion = 'iam-p01-partial-validation-v2'
            stage = 'MemoryHTTP'
            status = 'passed'
            sourceInventorySha256 = ('f' * 64)
            productionAllowed = $false
            runtimeAcceptanceGranted = $false
            engineeringAcceptanceGranted = $false
        } | ConvertTo-Json -Depth 5
    ), [Text.UTF8Encoding]::new($false))
    $badReportRejected = $false
    try {
        Assert-TargetedOwnerSourceGateReport -EvidenceDirectory $badReportDir `
            -StageName 'MemoryHTTP' -ManifestHash $manifestHash
    } catch {
        $badReportRejected = $true
    }
    Assert-Harness $badReportRejected 'source gate report predicate accepted drift'
    $missingEvidenceRecord = Get-IsolatedStageEvidenceRecord -StageName 'MemoryHTTP' `
        -Directory '' -ExitCode 0 -EvidenceReported $false
    Assert-Harness ($missingEvidenceRecord.reportPresent -eq $false -and
        $missingEvidenceRecord.evidenceMissing -eq $true) 'missing source evidence record'
    $results['sourceGatePredicateAndEvidenceFailure'] = $true

    # Prepare failure preserves parent and authoritative nonzero exit code.
    $prepareFail = Invoke-TargetedCase -Settings @{
        H08_016_ISOLATED_FAIL_STAGE = 'Prepare'; H08_016_ISOLATED_FAIL_CODE = '5'
    }
    Assert-Harness ($prepareFail.Code -eq 5) 'prepare failure exit code'
    Assert-Harness ($prepareFail.Report.failedStage -ceq 'Prepare') 'prepare failure stage'
    Assert-Harness (Test-Path -LiteralPath $prepareFail.Parent -PathType Container) 'prepare failure parent not preserved'
    Assert-Harness ($prepareFail.Report.stages[-1].stage -ceq 'Prepare') 'prepare failure stage record'
    Assert-Harness ($prepareFail.Report.stages[-1].exitCode -eq 5) 'prepare failure stage code'
    Assert-Harness ($prepareFail.Report.evidence.targetedReport.present -eq $false) 'prepare failure target evidence'
    $results['prepareFailurePreservedAndExitCode'] = $true

    # Catalog predicate rejection preserves already-written verbatim evidence.
    $catalogBad = Invoke-TargetedCase -Settings @{
        H08_016_BAD_CATALOG_DOCUMENT = '1'
    } -Prompts $validApprovals
    Assert-Harness ($catalogBad.Code -eq 1) 'catalog predicate exit code'
    Assert-Harness ($catalogBad.Report.failedStage -ceq 'AuthorizationCatalog') 'catalog predicate stage'
    Assert-Harness ($catalogBad.Report.evidence.targetedReport.present -eq $false) 'catalog predicate targeted evidence'
    Assert-Harness ((@(Read-StageLog $harnessLog)).Count -eq 0) 'catalog predicate ran harness'
    $results['authorizationCatalogPredicatePreserved'] = $true

    # SQL predicate rejection preserves target/evidence and does not reach approvals.
    $sqlBad = Invoke-TargetedCase -Settings @{
        H08_016_BAD_SQL_DOCUMENT = '1'
    } -Prompts $validApprovals
    Assert-Harness ($sqlBad.Code -eq 1) 'sql predicate exit code'
    Assert-Harness ($sqlBad.Report.failedStage -ceq 'SQLRegression') 'sql predicate stage'
    Assert-Harness ($sqlBad.Report.evidence.authorizationContracts.present -eq $true) 'sql predicate lost catalog evidence'
    Assert-Harness ($sqlBad.Report.evidence.permissionValidation.present -eq $false) 'sql predicate wrote permission evidence'
    Assert-Harness ($sqlBad.RemainingPrompts -eq $validApprovals.Count) 'sql predicate prompted approvals'
    $results['sqlRegressionPredicatePreserved'] = $true

    # Approval mismatch fails closed without invoking targeted harness.
    $approvalFail = Invoke-TargetedCase -Prompts @(
        'wrong-authorization-approval', ('a' * 64), '536870912'
    )
    Assert-Harness ($approvalFail.Code -eq 1) 'approval failure exit code'
    Assert-Harness ($approvalFail.Report.failedStage -ceq 'OwnerApprovals') 'approval failure stage'
    Assert-Harness (@($approvalFail.Report.stages | Where-Object { $_.stage -ceq 'TargetedPostgreSQL' }).Count -eq 0) 'approval failure invoked harness'
    Assert-Harness ((@(Read-StageLog $harnessLog)).Count -eq 0) 'approval failure harness log'
    Assert-Harness ($approvalFail.Report.validation.approvalsValidated -eq $false) 'approval failure validated flag'
    $results['freshApprovalRejection'] = $true

    # Targeted harness failure preserves and registers diagnostics + nonzero code.
    $targetFail = Invoke-TargetedCase -Settings @{
        H08_016_HARNESS_EXIT = '7'
    } -Prompts $validApprovals
    Assert-Harness ($targetFail.Code -eq 7) 'targeted failure exit code'
    Assert-Harness ($targetFail.Report.failedStage -ceq 'TargetedPostgreSQL') 'targeted failure stage'
    Assert-Harness ($targetFail.Report.stages[-1].exitCode -eq 7) 'targeted failure stage code'
    Assert-Harness ($targetFail.Report.evidence.targetedReport.present -eq $false) 'targeted failure primary report present'
    Assert-Harness ($targetFail.Report.evidence.diagnostics.present -eq $true) 'targeted failure diagnostics missing'
    Assert-Harness ([string]$targetFail.Report.evidence.diagnostics.sha256 -match '^[a-f0-9]{64}$') 'targeted failure diagnostics hash'
    Assert-Harness ($targetFail.Report.evidence.attemptMarker.present -eq $true) 'targeted failure attempt marker'
    Assert-Harness (Test-Path -LiteralPath (Join-Path $targetFail.Evidence 'report.json') -PathType Leaf) 'targeted failure cycle report'
    $results['targetedFailureEvidenceAndExitCode'] = $true

    # Exact nine scenario inventory and every result true.
    $scenarioMissing = Invoke-TargetedCase -Settings @{
        H08_016_HARNESS_MODE = 'missing-scenario'
    } -Prompts $validApprovals
    Assert-Harness ($scenarioMissing.Code -eq 1) 'scenario inventory code missing-scenario'
    Assert-Harness ($scenarioMissing.Report.failedStage -ceq 'TargetedPostgreSQL') 'scenario inventory stage missing-scenario'
    Assert-Harness ($scenarioMissing.Report.validation.scenarioInventoryValidated -eq $false) 'scenario inventory flag missing-scenario'
    Assert-Harness ($scenarioMissing.Report.evidence.targetedReport.present -eq $true) 'scenario inventory report evidence missing-scenario'
    Assert-Harness ($scenarioMissing.Report.evidence.diagnostics.present -eq $true) 'scenario inventory diagnostics missing-scenario'
    $baseScenarioHash = @{}
    foreach ($id in $script:TargetedOwnerScenarioIds) { $baseScenarioHash[$id] = $true }
    Assert-TargetedOwnerScenarioInventory -Report ([pscustomobject]@{
        targetedScenarios = [pscustomobject]$baseScenarioHash
    })
    $scenarioPredicateCases = @('missing-scenario', 'empty-scenarios',
        'unexpected-scenario', 'false-scenario', 'nonbool-scenario')
    foreach ($mode in $scenarioPredicateCases) {
        $scenarios = @{}
        foreach ($id in $script:TargetedOwnerScenarioIds) { $scenarios[$id] = $true }
        if ($mode -eq 'missing-scenario') { $scenarios.Remove('identityCreate') }
        elseif ($mode -eq 'empty-scenarios') { $scenarios = @{} }
        elseif ($mode -eq 'unexpected-scenario') { $scenarios['unexpectedScenario'] = $true }
        elseif ($mode -eq 'false-scenario') { $scenarios['negativeAuthorization'] = $false }
        elseif ($mode -eq 'nonbool-scenario') { $scenarios['identityCreate'] = 'true' }
        $rejected = $false
        try {
            Assert-TargetedOwnerScenarioInventory -Report ([pscustomobject]@{
                targetedScenarios = [pscustomobject]$scenarios
            })
        } catch {
            $rejected = $true
        }
        Assert-Harness $rejected ('scenario predicate accepted ' + $mode)
    }
    $results['exactNineScenarioInventoryRejection'] = $true

    # Diagnostics invariants and malformed evidence paths.
    $diagnosticsFail = Invoke-TargetedCase -Settings @{
        H08_016_HARNESS_MODE = 'redaction-false'
    } -Prompts $validApprovals
    Assert-Harness ($diagnosticsFail.Code -eq 1) 'diagnostics invariant code redaction-false'
    Assert-Harness ($diagnosticsFail.Report.failedStage -ceq 'TargetedPostgreSQL') 'diagnostics invariant stage redaction-false'
    Assert-Harness ($diagnosticsFail.Report.validation.diagnosticsValidated -eq $false) 'diagnostics invariant flag redaction-false'
    $validOwnership = Get-Content -LiteralPath (Join-Path $diagnosticsFail.Report.runDirectory 'ownership.json') -Raw | ConvertFrom-Json
    $baseDiagnostics = [ordered]@{
        schemaVersion = 'iam-p01-pg-validation-diagnostics-v1'
        status = 'passed'
        runId = [string]$validOwnership.runId
        candidateSha256 = $manifestHash
        installedRevision = 'acc01_008'
        productionAllowed = $false
        failedCheckId = $null
        redaction = [ordered]@{
            rawExceptionExcluded = $true
            sqlAndParameterValuesExcluded = $true
            credentialsAndConnectionStringsExcluded = $true
            rowContentsExcluded = $true
        }
    }
    Assert-TargetedOwnerDiagnostics -Diagnostics ([pscustomobject]$baseDiagnostics) `
        -Ownership $validOwnership -ManifestHash $manifestHash
    foreach ($mutation in @(
        'bad-diagnostics-schema', 'bad-diagnostics-status', 'bad-diagnostics-run',
        'bad-diagnostics-candidate', 'bad-diagnostics-revision', 'redaction-false',
        'redaction-missing'
    )) {
        $diagObject = $baseDiagnostics | ConvertTo-Json -Depth 6 | ConvertFrom-Json
        if ($mutation -eq 'bad-diagnostics-schema') { $diagObject.schemaVersion = 'wrong-schema' }
        elseif ($mutation -eq 'bad-diagnostics-status') { $diagObject.status = 'failed' }
        elseif ($mutation -eq 'bad-diagnostics-run') { $diagObject.runId = 'nexus-val-' + ('0' * 32) }
        elseif ($mutation -eq 'bad-diagnostics-candidate') { $diagObject.candidateSha256 = ('f' * 64) }
        elseif ($mutation -eq 'bad-diagnostics-revision') { $diagObject.installedRevision = 'acc01_007' }
        elseif ($mutation -eq 'redaction-false') { $diagObject.redaction.rawExceptionExcluded = $false }
        elseif ($mutation -eq 'redaction-missing') { $diagObject.PSObject.Properties.Remove('redaction') }
        $rejected = $false
        try {
            Assert-TargetedOwnerDiagnostics -Diagnostics $diagObject `
                -Ownership $validOwnership -ManifestHash $manifestHash
        } catch {
            $rejected = $true
        }
        Assert-Harness $rejected ('diagnostics predicate accepted ' + $mutation)
    }
    $malformed = Invoke-TargetedCase -Settings @{
        H08_016_HARNESS_MODE = 'malformed-report'
    } -Prompts $validApprovals
    Assert-Harness ($malformed.Code -eq 1) 'malformed report exit code'
    Assert-Harness ($malformed.Report.failedStage -ceq 'TargetedPostgreSQL') 'malformed report stage'
    Assert-Harness ($malformed.Report.evidence.targetedReport.present -eq $true) 'malformed report evidence registered'
    $removedDiagnostics = Invoke-TargetedCase -Settings @{
        H08_016_HARNESS_MODE = 'remove-diagnostics'
    } -Prompts $validApprovals
    Assert-Harness ($removedDiagnostics.Code -eq 1) 'missing diagnostics exit code'
    Assert-Harness ($removedDiagnostics.Report.failedStage -ceq 'TargetedPostgreSQL') 'missing diagnostics stage'
    Assert-Harness ($removedDiagnostics.Report.validation.diagnosticsValidated -eq $false) 'missing diagnostics flag'
    $results['diagnosticsInvariantAndMalformedEvidenceRejection'] = $true

    # Missing Docker image local digest is rejected before target effects.
    $imageFail = Invoke-TargetedCase -Settings @{
        H08_016_DOCKER_NO_DIGEST = '1'
    }
    Assert-Harness ($imageFail.Code -eq 1) 'image digest failure exit code'
    Assert-Harness ($imageFail.Report.failedStage -ceq 'ImageAvailability') 'image digest failure stage'
    Assert-Harness (-not (Test-Path -LiteralPath $imageFail.Parent)) 'image digest failure created parent'
    $results['pinnedImageAvailabilityRejected'] = $true

    # Reject non-pinned image before any effect.
    $badImage = Invoke-TargetedOwnerWorkflow -OwnerRun $true `
        -PrivateParent (Join-Path (Join-Path $WorkRoot 'synthetic-OwnerProtected') 'bad-image') `
        -Image ('postgres@sha256:' + ('0' * 64)) `
        -Root $syntheticRoot -ManifestPath $manifestPath `
        -StageRunnerPath $stageRunner -IsolatedOwnerPath $isolatedOwner `
        -HarnessPath $syntheticHarness -Python $python `
        -ProtectedRoot (Join-Path $WorkRoot 'synthetic-OwnerProtected') `
        -PowerShellPath $pwsh -DockerCommand $pwsh `
        -DockerArgumentsPrefix @('-NoProfile', '-File', $fakeDocker) `
        -ReadHostPrompt { param([string]$Prompt) '' } `
        -SourceGates @('SourceIntegrity') `
        -EvidenceDirectory (Join-Path $WorkRoot ('evidence-bad-image-' + [Guid]::NewGuid().ToString('N'))) 6>$null
    Assert-Harness ($badImage -eq 1) 'non-pinned image exit code'
    $results['nonPinnedImageRejected'] = $true

    # Existing parent is rejected without cleanup/reuse.
    $existingParent = Join-Path (Join-Path $WorkRoot 'synthetic-OwnerProtected') (
        'existing-' + [Guid]::NewGuid().ToString('N')
    )
    $null = [IO.Directory]::CreateDirectory($existingParent)
    $existingCode = Invoke-TargetedOwnerWorkflow -OwnerRun $true `
        -PrivateParent $existingParent -Image $pinnedImage `
        -Root $syntheticRoot -ManifestPath $manifestPath `
        -StageRunnerPath $stageRunner -IsolatedOwnerPath $isolatedOwner `
        -HarnessPath $syntheticHarness -Python $python `
        -ProtectedRoot (Join-Path $WorkRoot 'synthetic-OwnerProtected') `
        -PowerShellPath $pwsh -DockerCommand $pwsh `
        -DockerArgumentsPrefix @('-NoProfile', '-File', $fakeDocker) `
        -ReadHostPrompt { param([string]$Prompt) '' } `
        -SourceGates @('SourceIntegrity') `
        -EvidenceDirectory (Join-Path $WorkRoot ('evidence-existing-' + [Guid]::NewGuid().ToString('N'))) 6>$null
    Assert-Harness ($existingCode -eq 1) 'existing parent exit code'
    Assert-Harness (Test-Path -LiteralPath $existingParent -PathType Container) 'existing parent removed'
    $results['existingParentNeverReused'] = $true

    [ordered]@{
        schemaVersion = 'iam-p01-h08-016-targeted-owner-offline-harness-v1'
        status = 'passed'
        workRoot = $WorkRoot
        results = $results
        syntheticFixturesOnly = $true
        productionAllowed = $false
        engineeringAcceptanceGranted = $false
    } | ConvertTo-Json -Depth 12
    exit 0
} finally {
    Reset-Controls
    if (Test-Path -LiteralPath $stageLog -PathType Leaf) { Remove-Item -LiteralPath $stageLog -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $isolatedLog -PathType Leaf) { Remove-Item -LiteralPath $isolatedLog -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $harnessLog -PathType Leaf) { Remove-Item -LiteralPath $harnessLog -Force -ErrorAction SilentlyContinue }
}
