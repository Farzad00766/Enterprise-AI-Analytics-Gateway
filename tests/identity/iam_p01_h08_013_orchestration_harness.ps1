# IAM-P01-H08/013 offline orchestration harness.
# Exercises the actual production capture/argument helpers with synthetic
# PowerShell child processes and temporary synthetic evidence only.
# No Docker, live database, SQL, runtime, browser or preserved target is used.
param([string]$WorkRoot)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
. (Join-Path $repoRoot 'scripts\iam-p01-output-contract.ps1')
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
if ([string]::IsNullOrWhiteSpace($WorkRoot)) {
    $WorkRoot = Join-Path $env:LOCALAPPDATA ('Temp\opencode\h08 013 harness ' + [Guid]::NewGuid().ToString('N'))
}
$null = [IO.Directory]::CreateDirectory($WorkRoot)

function Assert-Harness {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function Invoke-ExpectedFailure {
    param([scriptblock]$Action)
    try {
        & $Action | Out-Null
        return $null
    } catch {
        return $_.Exception.Message
    }
}

$syntheticIsolated = Join-Path $WorkRoot 'synthetic-isolated-owner.ps1'
$syntheticIsolatedContent = @'
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Preflight','Prepare','Upgrade','InspectEnrollment','AuthorizationCatalog','SQLRegression','AuditReview','PostgreSQL','Start','DurableHTTP','Restart','RestartValidation','Browser','Seal','Cleanup','RecoverCleanupBinding')]
    [string]$Stage,
    [Parameter(Mandatory = $true)][switch]$OwnerRun,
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
    [string]$Python
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { Write-Error 'synthetic OwnerRun required'; exit 9 }
$entry = [ordered]@{
    stage = $Stage; ownerRun = [bool]$OwnerRun; directory = $Directory; image = $Image
    upgradeFrom = $UpgradeFrom; approvedAuditBodySha256 = $ApprovedAuditBodySha256
    approvedAuthorizationBodiesSha256 = $ApprovedAuthorizationBodiesSha256
    approvedMaxDatabaseBytes = [long]$ApprovedMaxDatabaseBytes
    browserExecutable = $BrowserExecutable; consoleDirectory = $ConsoleDirectory
    organizationId = $OrganizationId; admittedSubject = $AdmittedSubject
    python = $Python
}
$log = $env:H08_013_LOG
if (-not [string]::IsNullOrWhiteSpace($log)) {
    [IO.File]::AppendAllText($log, (($entry | ConvertTo-Json -Depth 6 -Compress) + "`n"), [Text.UTF8Encoding]::new($false))
}
if ($env:H08_013_FAIL_STAGE -eq $Stage) {
    [Console]::Error.WriteLine('synthetic child failure at ' + $Stage)
    exit 2
}
if ($env:H08_013_MALFORMED_STAGE -eq $Stage) {
    Write-Output '{"synthetic":true} trailing content'
    exit 0
}
switch ($Stage) {
    'Prepare' {
        $syntheticRun = Join-Path $Directory 'synthetic-run'
        $null = [IO.Directory]::CreateDirectory($syntheticRun)
        Write-Output ('Isolated run directory: ' + $syntheticRun)
        Write-Output ('Isolated prepare complete: ' + $syntheticRun)
    }
    'Upgrade' {
        $syntheticRun = Join-Path $Directory 'synthetic-upgrade-run'
        $null = [IO.Directory]::CreateDirectory($syntheticRun)
        Write-Output ('Isolated run directory: ' + $syntheticRun)
        Write-Output ('Isolated upgrade complete: ' + $syntheticRun)
    }
    'AuthorizationCatalog' {
        $doc = [ordered]@{
            schemaVersion = 'iam-p01-authorization-contracts-v1'; passed = $true
            readOnly = $true; productionAllowed = $false; revision = 'acc01_008'
            catalogEnvelopeVerified = $true; installedBodiesMatchPinnedSource = $true
            diagnosticsFile = 'authorization-catalog-diagnostics.json'
            authorizationBodiesSha256 = ('d' * 64)
            runId = $env:H08_013_RUN_ID; candidateSha256 = $env:H08_013_CANDIDATE
        }
        Write-Output ($doc | ConvertTo-Json -Depth 4)
        [Console]::Error.WriteLine('AuthorizationCatalog diagnostics: ' +
            (Join-Path $Directory 'authorization-catalog-diagnostics.json') +
            ' sha256=' + ('e' * 64))
    }
    'SQLRegression' {
        $sqlDoc = [ordered]@{
            schemaVersion = 'iam-p01-h08-sql-regression-v1'; passed = $true
            readOnly = $true; productionAllowed = $false
            runId = $env:H08_013_RUN_ID; candidateSha256 = $env:H08_013_CANDIDATE
            revision = 'acc01_008'
            h08 = [ordered]@{ privateActivityAndAppendDenied = $true; historicalPoliciesUnchanged = $true }
        }
        Write-Output ($sqlDoc | ConvertTo-Json -Depth 6)
    }
    'Preflight' { Write-Output '{"syntheticPreflight":true}' }
    default { Write-Output ('synthetic stage: ' + $Stage) }
}
exit 0
'@
[IO.File]::WriteAllText($syntheticIsolated, $syntheticIsolatedContent, [Text.UTF8Encoding]::new($false))

$syntheticRunner = Join-Path $WorkRoot 'synthetic-runner.ps1'
$syntheticRunnerContent = @'
param(
    [Parameter(Mandatory = $true)][switch]$OwnerRun,
    [Parameter(Mandatory = $true)][ValidateSet('PostgreSQL','DurableHTTP','Browser')][string]$Stage,
    [string]$Attestation,
    [string]$Secrets,
    [string]$Python,
    [string]$ApprovedAuditBodySha256,
    [string]$ApprovedAuthorizationBodiesSha256,
    [long]$ApprovedMaxDatabaseBytes = 0,
    [string]$BaseUrl,
    [string]$Account,
    [string]$PasswordFile,
    [string]$OrganizationId,
    [string]$AdmittedSubject,
    [string]$BrowserExecutable
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { Write-Error 'synthetic runner OwnerRun required'; exit 9 }
$entry = [ordered]@{
    stage = $Stage; ownerRun = [bool]$OwnerRun; attestation = $Attestation
    secrets = $Secrets; python = $Python
    approvedAuditBodySha256 = $ApprovedAuditBodySha256
    approvedAuthorizationBodiesSha256 = $ApprovedAuthorizationBodiesSha256
    approvedMaxDatabaseBytes = [long]$ApprovedMaxDatabaseBytes
    baseUrl = $BaseUrl; account = $Account; passwordFile = $PasswordFile
    organizationId = $OrganizationId; admittedSubject = $AdmittedSubject
    browserExecutable = $BrowserExecutable
}
[IO.File]::WriteAllText((Join-Path $PSScriptRoot ('runner-received-' + $Stage + '.json')),
    ($entry | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))
if ($env:H08_013_RUNNER_FAIL -eq '1') {
    [Console]::Error.WriteLine('synthetic runner diagnostic for ' + $Stage)
    exit 7
}
if ($env:H08_013_RUNNER_NOEVIDENCE -eq '1') {
    Write-Output 'runner produced no evidence line'
    exit 0
}
$evidenceDir = Join-Path $PSScriptRoot ('evidence-' + $Stage)
$null = [IO.Directory]::CreateDirectory($evidenceDir)
Write-Output ('Evidence: ' + $evidenceDir)
exit 0
'@
[IO.File]::WriteAllText($syntheticRunner, $syntheticRunnerContent, [Text.UTF8Encoding]::new($false))

$results = [ordered]@{}
$oldLog = $env:H08_013_LOG; $oldRunId = $env:H08_013_RUN_ID; $oldCandidate = $env:H08_013_CANDIDATE
$oldFail = $env:H08_013_FAIL_STAGE; $oldMalformed = $env:H08_013_MALFORMED_STAGE
$oldRunnerFail = $env:H08_013_RUNNER_FAIL; $oldRunnerNoEvidence = $env:H08_013_RUNNER_NOEVIDENCE
try {
    $browserPath = Join-Path $WorkRoot 'browser executable (synthetic).cmd'
    [IO.File]::WriteAllText($browserPath, "@echo off`r`nexit /b 0`r`n", [Text.UTF8Encoding]::new($false))
    $consoleDir = Join-Path $WorkRoot 'console directory with spaces'
    $null = [IO.Directory]::CreateDirectory($consoleDir)
    $image = 'postgres@sha256:' + ('a' * 64)
    $approvedAuth = 'b' * 64
    $approvedAudit = 'c' * 64
    $approvedBound = [long]536870912

    function Invoke-SyntheticFlow {
        param([string]$FlowName, [string]$PrepareStage, [string]$UpgradeFrom, [string]$RunId, [string]$Candidate)
        $parent = Join-Path $WorkRoot ($FlowName + ' private parent with spaces')
        $null = [IO.Directory]::CreateDirectory($parent)
        $log = Join-Path $WorkRoot ($FlowName + '-invocations.jsonl')
        if (Test-Path -LiteralPath $log) { Remove-Item -LiteralPath $log -Force }
        $env:H08_013_LOG = $log; $env:H08_013_RUN_ID = $RunId; $env:H08_013_CANDIDATE = $Candidate
        $env:H08_013_FAIL_STAGE = $null; $env:H08_013_MALFORMED_STAGE = $null
        $stages = @('Preflight', $PrepareStage, 'AuthorizationCatalog', 'SQLRegression',
                    'AuditReview', 'PostgreSQL', 'Start', 'DurableHTTP', 'Restart',
                    'RestartValidation', 'Browser', 'Seal')
        $runDir = $null
        $expectedDirectories = [ordered]@{}
        foreach ($stage in $stages) {
            $directory = if ($stage -in @('Preflight', $PrepareStage)) { $parent } else { $runDir }
            Assert-Harness (-not [string]::IsNullOrWhiteSpace($directory)) ('missing run directory before stage ' + $stage)
            $arguments = New-IsolatedOwnerInvocationArguments -Stage $stage -Directory $directory `
                -Image $(if ($stage -in @('Preflight', $PrepareStage)) { $image } else { $null }) `
                -UpgradeFrom $(if ($stage -eq 'Upgrade') { $UpgradeFrom } else { $null }) `
                -ApprovedAuditBodySha256 $(if ($stage -eq 'PostgreSQL') { $approvedAudit } else { $null }) `
                -ApprovedAuthorizationBodiesSha256 $(if ($stage -eq 'PostgreSQL') { $approvedAuth } else { $null }) `
                -ApprovedMaxDatabaseBytes $(if ($stage -eq 'PostgreSQL') { $approvedBound } else { 0 }) `
                -ConsoleDirectory $(if ($stage -eq 'Start') { $consoleDir } else { $null }) `
                -BrowserExecutable $(if ($stage -eq 'Browser') { $browserPath } else { $null })
            $capture = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $syntheticIsolated -Arguments $arguments
            Assert-Harness ($capture.Code -eq 0) ($FlowName + ' stage failed: ' + $stage + ' code=' + $capture.Code + ' stderr=' + $capture.StandardError)
            if ($stage -in @('Prepare', 'Upgrade')) {
                $lines = @($capture.Output | Select-String -Pattern '^Isolated (run|006 run|upgrade) (directory|complete):\s+(.+)$')
                $runLine = @($lines | Where-Object { $_.Line -match 'directory:' } | Select-Object -Last 1)
                Assert-Harness ($runLine.Count -eq 1) ($FlowName + ' run directory capture')
                $runDir = $runLine[0].Matches[0].Groups[3].Value.Trim()
                Assert-Harness (Test-Path -LiteralPath $runDir -PathType Container) ($FlowName + ' synthetic run dir missing')
                $expectedDirectories[$stage] = $directory
            } else {
                $expectedDirectories[$stage] = $directory
            }
            if ($stage -eq 'AuthorizationCatalog') {
                $doc = ConvertFrom-SingleJsonDocument -Text $capture.StandardOutput -StageName 'AuthorizationCatalog'
                Assert-AuthorizationCatalogSuccessDocument -Document $doc -Owned ([pscustomobject]@{
                    runId = $RunId; candidateSha256 = $Candidate })
                Assert-Harness ($capture.StandardError -match 'AuthorizationCatalog diagnostics:') ($FlowName + ' catalog diagnostic stderr missing')
                Assert-Harness ($capture.StandardOutput -notmatch 'AuthorizationCatalog diagnostics:') ($FlowName + ' catalog diagnostic contaminated stdout')
            }
            if ($stage -eq 'SQLRegression') {
                $sqlDoc = ConvertFrom-SingleJsonDocument -Text $capture.StandardOutput -StageName 'SQLRegression'
                Assert-Harness ($sqlDoc.passed -eq $true -and $sqlDoc.runId -ceq $RunId -and
                    $sqlDoc.candidateSha256 -ceq $Candidate -and $sqlDoc.revision -ceq 'acc01_008') ($FlowName + ' SQL doc binding')
            }
        }
        $records = @(Get-Content -LiteralPath $log | ForEach-Object { $_ | ConvertFrom-Json })
        Assert-Harness ($records.Count -eq $stages.Count) ($FlowName + ' invocation count')
        for ($index = 0; $index -lt $stages.Count; $index++) {
            $stage = $stages[$index]; $row = $records[$index]
            Assert-Harness ($row.stage -ceq $stage) ($FlowName + ' stage order at ' + $index)
            Assert-Harness ($row.ownerRun -eq $true) ($FlowName + ' OwnerRun switch at ' + $stage)
            Assert-Harness ($row.directory -ceq $expectedDirectories[$stage]) ($FlowName + ' directory at ' + $stage)
            if ($stage -in @('Preflight', $PrepareStage)) {
                Assert-Harness ($row.image -ceq $image) ($FlowName + ' image at ' + $stage)
            }
            if ($stage -eq 'Upgrade') {
                Assert-Harness ($row.upgradeFrom -ceq $UpgradeFrom) ($FlowName + ' UpgradeFrom mismatch')
            }
            if ($stage -eq 'PostgreSQL') {
                Assert-Harness ($row.approvedAuditBodySha256 -ceq $approvedAudit) ($FlowName + ' audit body hash')
                Assert-Harness ($row.approvedAuthorizationBodiesSha256 -ceq $approvedAuth) ($FlowName + ' auth body set hash')
                Assert-Harness ([long]$row.approvedMaxDatabaseBytes -eq $approvedBound) ($FlowName + ' database bound')
            }
            if ($stage -eq 'Start') {
                Assert-Harness ($row.consoleDirectory -ceq $consoleDir) ($FlowName + ' console directory')
            }
            if ($stage -eq 'Browser') {
                Assert-Harness ($row.browserExecutable -ceq $browserPath) ($FlowName + ' browser executable')
            }
        }
        return [ordered]@{ runDirectory = $runDir; parent = $parent; log = $log; stages = $stages }
    }

    $fresh = Invoke-SyntheticFlow -FlowName 'fresh' -PrepareStage 'Prepare' -UpgradeFrom '' `
        -RunId ('nexus-val-' + ('1' * 32)) -Candidate ('a' * 64)
    $results['freshValidationOrchestration'] = $true
    $upgrade7 = Invoke-SyntheticFlow -FlowName 'upgrade-007' -PrepareStage 'Upgrade' -UpgradeFrom 'acc01_007' `
        -RunId ('nexus-val-' + ('2' * 32)) -Candidate ('a' * 64)
    $results['upgradeFrom007Orchestration'] = $true
    $upgrade6 = Invoke-SyntheticFlow -FlowName 'upgrade-006' -PrepareStage 'Upgrade' -UpgradeFrom 'acc01_006' `
        -RunId ('nexus-val-' + ('3' * 32)) -Candidate ('a' * 64)
    $results['upgradeFrom006Orchestration'] = $true

    # Failure progression and preservation of synthetic run evidence.
    $failureRoot = Join-Path $WorkRoot 'failure flow with spaces'
    $null = [IO.Directory]::CreateDirectory($failureRoot)
    $failureLog = Join-Path $WorkRoot 'failure-invocations.jsonl'
    $env:H08_013_LOG = $failureLog; $env:H08_013_RUN_ID = ('nexus-val-' + ('4' * 32))
    $env:H08_013_CANDIDATE = ('a' * 64); $env:H08_013_FAIL_STAGE = 'SQLRegression'
    $failureStages = @()
    $failureDir = $null
    foreach ($stage in @('Preflight', 'Prepare', 'AuthorizationCatalog', 'SQLRegression')) {
        $dir = if ($stage -in @('Preflight', 'Prepare')) { $failureRoot } else { $failureDir }
        $arguments = New-IsolatedOwnerInvocationArguments -Stage $stage -Directory $dir `
            -Image $(if ($stage -in @('Preflight', 'Prepare')) { $image } else { $null })
        $capture = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $syntheticIsolated -Arguments $arguments
        if ($stage -in @('Prepare')) {
            $runLine = @($capture.Output | Select-String -Pattern '^Isolated run directory:\s+(.+)$' | Select-Object -Last 1)
            $failureDir = $runLine[0].Matches[0].Groups[1].Value.Trim()
            [IO.File]::WriteAllText((Join-Path $failureDir 'synthetic-failure-marker.txt'), 'preserve', [Text.UTF8Encoding]::new($false))
        }
        if ($stage -eq 'SQLRegression') {
            Assert-Harness ($capture.Code -eq 2) 'failure flow child exit code'
            Assert-Harness ($capture.StandardError -match 'synthetic child failure at SQLRegression') 'failure flow stderr'
            break
        }
        Assert-Harness ($capture.Code -eq 0) ('failure flow pre-stage failed: ' + $stage)
        $failureStages += $stage
    }
    $failureRecords = @(Get-Content -LiteralPath $failureLog | ForEach-Object { $_ | ConvertFrom-Json })
    Assert-Harness ($failureRecords.Count -eq 4) 'failure progression stop'
    Assert-Harness ((@($failureRecords | Select-Object -ExpandProperty stage) -join ',') -ceq 'Preflight,Prepare,AuthorizationCatalog,SQLRegression') 'failure stage order'
    Assert-Harness (Test-Path -LiteralPath (Join-Path $failureDir 'synthetic-failure-marker.txt') -PathType Leaf) 'failure preservation'
    $env:H08_013_FAIL_STAGE = $null
    $results['failureProgressionAndPreservation'] = $true

    # Malformed JSON rejection with strict single-document parser.
    $malformedArgs = New-IsolatedOwnerInvocationArguments -Stage 'AuthorizationCatalog' -Directory $fresh.runDirectory
    $env:H08_013_MALFORMED_STAGE = 'AuthorizationCatalog'
    $malformed = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $syntheticIsolated -Arguments $malformedArgs
    $env:H08_013_MALFORMED_STAGE = $null
    $malformedMessage = Invoke-ExpectedFailure { ConvertFrom-SingleJsonDocument -Text $malformed.StandardOutput -StageName 'AuthorizationCatalog' }
    Assert-Harness ($malformedMessage -match 'not a single strict JSON document') 'malformed JSON rejection'
    $results['malformedJsonRejection'] = $true

    # Candidate/run binding rejection through actual production predicate.
    $badDoc = [pscustomobject]@{
        schemaVersion = 'iam-p01-authorization-contracts-v1'; passed = $true; readOnly = $true
        productionAllowed = $false; revision = 'acc01_008'; catalogEnvelopeVerified = $true
        installedBodiesMatchPinnedSource = $true; diagnosticsFile = 'authorization-catalog-diagnostics.json'
        authorizationBodiesSha256 = ('d' * 64); runId = 'wrong-run'; candidateSha256 = ('a' * 64)
    }
    $bindingMessage = Invoke-ExpectedFailure {
        Assert-AuthorizationCatalogSuccessDocument -Document $badDoc -Owned ([pscustomobject]@{
            runId = ('nexus-val-' + ('1' * 32)); candidateSha256 = ('a' * 64) })
    }
    Assert-Harness ($bindingMessage -ceq 'Authorization catalog evidence has incorrect binding.') 'binding rejection'
    $results['candidateAndRunBindingRejection'] = $true

    # Actual runner stage process helper with synthetic runner (all consumers).
    $pgArgs = @('-OwnerRun', '-Stage', 'PostgreSQL', '-Attestation', (Join-Path $WorkRoot 'attestation with spaces.json'),
        '-Secrets', (Join-Path $WorkRoot 'secrets with spaces'), '-Python', (Join-Path $WorkRoot 'synthetic python.cmd'),
        '-ApprovedAuditBodySha256', ('f' * 64), '-ApprovedAuthorizationBodiesSha256', ('0' * 64),
        '-ApprovedMaxDatabaseBytes', '536870912')
    $pgResult = Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $syntheticRunner -StageName 'PostgreSQL' -Arguments $pgArgs
    $receivedPg = Get-Content -LiteralPath (Join-Path $WorkRoot 'runner-received-PostgreSQL.json') -Raw | ConvertFrom-Json
    Assert-Harness ($receivedPg.ownerRun -eq $true -and $receivedPg.stage -ceq 'PostgreSQL') 'runner PostgreSQL binding'
    Assert-Harness ($receivedPg.approvedAuditBodySha256 -ceq ('f' * 64) -and
        $receivedPg.approvedAuthorizationBodiesSha256 -ceq ('0' * 64) -and
        [long]$receivedPg.approvedMaxDatabaseBytes -eq 536870912) 'runner PostgreSQL approvals'
    Assert-Harness ($pgResult.Code -eq 0 -and (Test-Path -LiteralPath $pgResult.EvidenceDirectory -PathType Container)) 'runner PostgreSQL evidence'

    $httpArgs = @('-OwnerRun', '-Stage', 'DurableHTTP', '-Python', (Join-Path $WorkRoot 'synthetic python.cmd'),
        '-BaseUrl', 'http://127.0.0.1:54321', '-Account', 'synthetic-account',
        '-PasswordFile', (Join-Path $WorkRoot 'synthetic password file.txt'),
        '-OrganizationId', 'synthetic-org', '-AdmittedSubject', 'synthetic-subject')
    $httpResult = Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $syntheticRunner -StageName 'DurableHTTP' -Arguments $httpArgs
    $receivedHttp = Get-Content -LiteralPath (Join-Path $WorkRoot 'runner-received-DurableHTTP.json') -Raw | ConvertFrom-Json
    Assert-Harness ($receivedHttp.ownerRun -eq $true -and $receivedHttp.stage -ceq 'DurableHTTP' -and
        $receivedHttp.organizationId -ceq 'synthetic-org' -and $receivedHttp.admittedSubject -ceq 'synthetic-subject') 'runner DurableHTTP binding'
    Assert-Harness ($httpResult.Code -eq 0) 'runner DurableHTTP evidence'

    $browserArgs = @('-OwnerRun', '-Stage', 'Browser', '-Python', (Join-Path $WorkRoot 'synthetic python.cmd'),
        '-BaseUrl', 'http://127.0.0.1:54321', '-Account', 'synthetic-account',
        '-PasswordFile', (Join-Path $WorkRoot 'synthetic password file.txt'),
        '-BrowserExecutable', $browserPath)
    $browserResult = Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $syntheticRunner -StageName 'Browser' -Arguments $browserArgs
    $receivedBrowser = Get-Content -LiteralPath (Join-Path $WorkRoot 'runner-received-Browser.json') -Raw | ConvertFrom-Json
    Assert-Harness ($receivedBrowser.ownerRun -eq $true -and $receivedBrowser.stage -ceq 'Browser' -and
        $receivedBrowser.browserExecutable -ceq $browserPath) 'runner Browser binding'
    Assert-Harness ($browserResult.Code -eq 0) 'runner Browser evidence'
    $results['runnerStageNamedForwarding'] = $true

    $env:H08_013_RUNNER_FAIL = '1'
    $runnerFailure = Invoke-ExpectedFailure {
        Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $syntheticRunner -StageName 'PostgreSQL' -Arguments $pgArgs
    }
    $env:H08_013_RUNNER_FAIL = $null
    Assert-Harness ($runnerFailure -ceq 'Owner validation stage failed: PostgreSQL') 'runner nonzero exit'
    $env:H08_013_RUNNER_NOEVIDENCE = '1'
    $runnerMissing = Invoke-ExpectedFailure {
        Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh -RunnerPath $syntheticRunner -StageName 'DurableHTTP' -Arguments $httpArgs
    }
    $env:H08_013_RUNNER_NOEVIDENCE = $null
    Assert-Harness ($runnerMissing -ceq 'Owner validation stage did not report evidence path: DurableHTTP') 'runner missing evidence'
    $results['runnerFailureAndMissingEvidence'] = $true

    # Owner approval / cancellation helper rejection (synthetic values only).
    $expectedAuthMessage = 'Independent explicit Owner approval of 008 Audit capability bodies is required.'
    Assert-Harness ((Invoke-ExpectedFailure { Assert-OwnerHashApproval -Value '' -Expected ('d' * 64) -Message $expectedAuthMessage }) -ceq $expectedAuthMessage) 'blank auth approval'
    Assert-Harness ((Invoke-ExpectedFailure { Assert-OwnerHashApproval -Value ('e' * 64) -Expected ('d' * 64) -Message $expectedAuthMessage }) -ceq $expectedAuthMessage) 'wrong auth approval'
    Assert-Harness ((Assert-OwnerHashApproval -Value (' ' + ('d' * 64) + ' ') -Expected ('d' * 64) -Message $expectedAuthMessage) -ceq ('d' * 64)) 'trimmed auth approval'
    Assert-Harness ((Invoke-ExpectedFailure { ConvertTo-ApprovedDatabaseBound -Value '' -CurrentDatabaseBytes 100 }) -ceq 'Explicit Owner database-size bound is required.') 'blank bound'
    Assert-Harness ((Invoke-ExpectedFailure { ConvertTo-ApprovedDatabaseBound -Value 'not-a-number' -CurrentDatabaseBytes 100 }) -ceq 'Owner database-size bound must be a positive integer at least the current database size.') 'invalid bound'
    Assert-Harness ((Invoke-ExpectedFailure { ConvertTo-ApprovedDatabaseBound -Value '99' -CurrentDatabaseBytes 100 }) -ceq 'Owner database-size bound must be a positive integer at least the current database size.') 'low bound'
    Assert-Harness ((ConvertTo-ApprovedDatabaseBound -Value ' 536870912 ' -CurrentDatabaseBytes 100) -eq 536870912) 'valid bound'
    $results['ownerApprovalRejectionAndCancellation'] = $true

    # Verbatim JSON evidence must preserve deep structures exactly.
    $deepText = '{"schemaVersion":"synthetic","nested":[[[[[[[[[[[[["deep-value"]]]]]]]]]]]]]]}' + "`n"
    $deepPath = Join-Path $WorkRoot 'deep-evidence.json'
    Write-VerbatimJsonEvidence -Path $deepPath -Text $deepText
    $readBack = [IO.File]::ReadAllText($deepPath)
    Assert-Harness ($readBack -ceq $deepText) 'verbatim JSON exact preservation'
    Assert-Harness ($readBack.Contains('deep-value') -and -not $readBack.Contains('System.Object[]')) 'verbatim JSON no depth truncation'
    $results['verbatimEvidenceNoTruncation'] = $true

    [ordered]@{
        schemaVersion = 'iam-p01-h08-013-offline-harness-v1'
        status = 'passed'
        workRoot = $WorkRoot
        results = $results
        syntheticFixturesOnly = $true
        productionAllowed = $false
        engineeringAcceptanceGranted = $false
    } | ConvertTo-Json -Depth 10
    exit 0
} finally {
    $env:H08_013_LOG = $oldLog; $env:H08_013_RUN_ID = $oldRunId; $env:H08_013_CANDIDATE = $oldCandidate
    $env:H08_013_FAIL_STAGE = $oldFail; $env:H08_013_MALFORMED_STAGE = $oldMalformed
    $env:H08_013_RUNNER_FAIL = $oldRunnerFail; $env:H08_013_RUNNER_NOEVIDENCE = $oldRunnerNoEvidence
}
