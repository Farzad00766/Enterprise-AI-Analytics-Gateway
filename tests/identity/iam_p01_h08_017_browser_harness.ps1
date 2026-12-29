# IAM-P01-H08/017 offline Browser input/orchestration harness.
# Exercises the actual production stdin input module, Browser validator,
# runner, output-contract helpers and isolated-owner Browser/Seal boundary with
# synthetic credentials, synthetic processes and temporary approved evidence.
# No Docker, live database, SQL, runtime server, real browser, external service
# or preserved target is accessed. Real Browser journey validation is NOT claimed.
param([string]$WorkRoot)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
. (Join-Path $repoRoot 'scripts\iam-p01-output-contract.ps1')
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$node = Join-Path $repoRoot '.tools\node-v26.15.0-verified\node.exe'
$runner = Join-Path $repoRoot 'scripts\acc01-iam-p01-owner-validation.ps1'
$isolated = Join-Path $repoRoot 'scripts\iam-p01-isolated-owner.ps1'
$inputModule = Join-Path $repoRoot 'scripts\iam-p01-browser-input.mjs'
$browserScript = Join-Path $repoRoot 'scripts\iam-p01-browser-validation.mjs'
$manifestPath = Join-Path $repoRoot 'docs\acc01-iam-p01-source-delta.json'
$approvedRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Temp\opencode'))
if ([string]::IsNullOrWhiteSpace($WorkRoot)) {
    $WorkRoot = Join-Path $approvedRoot ('h08 017 browser harness ' + [Guid]::NewGuid().ToString('N'))
}
$WorkRoot = [IO.Path]::GetFullPath($WorkRoot)
$null = [IO.Directory]::CreateDirectory($WorkRoot)
if (-not $WorkRoot.StartsWith($approvedRoot + [IO.Path]::DirectorySeparatorChar,
        [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Harness WorkRoot must be under the approved temporary root.'
}
$manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
$runId = 'nexus-val-' + ('7' * 32)
$canary = 'SYNTHETIC-H08-017-CANARY-NEVER-DISCLOSE-0123456789'
$scanRoots = [Collections.Generic.List[string]]::new()
$results = [ordered]@{}

function Assert-Harness {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
}

function Assert-NoCanary {
    param([string]$Text, [string]$Label)
    Assert-Harness (-not ([string]$Text).Contains($canary)) ('credential disclosure in ' + $Label)
}

function Register-ScanRoot {
    param([string]$Path)
    if (-not [string]::IsNullOrWhiteSpace($Path) -and (Test-Path -LiteralPath $Path)) {
        $scanRoots.Add([IO.Path]::GetFullPath($Path))
    }
}

function Read-StrictJsonFile {
    param([string]$Path, [string]$StageName)
    $text = [IO.File]::ReadAllText($Path)
    Assert-NoCanary -Text $text -Label $Path
    return (ConvertFrom-SingleJsonDocument -Text $text -StageName $StageName)
}

function Get-FileEvidenceRow {
    param([string]$Directory, [string]$Name)
    $path = Join-Path $Directory $Name
    $item = Get-Item -LiteralPath $path -Force
    return [ordered]@{
        name = $Name
        bytes = [long]$item.Length
        sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}

$oldSyntheticRoot = $env:H08_017_SYNTHETIC_EVIDENCE_ROOT
$oldSyntheticReceived = $env:H08_017_SYNTHETIC_RECEIVED

try {
    $syntheticParent = Join-Path $WorkRoot 'synthetic run parent with spaces'
    $syntheticRoot = Join-Path $syntheticParent $runId
    $syntheticScripts = Join-Path $WorkRoot 'synthetic scripts with spaces'
    $syntheticEvidenceRoot = Join-Path $WorkRoot 'synthetic evidence with spaces'
    foreach ($dir in @($syntheticRoot, $syntheticScripts, $syntheticEvidenceRoot,
                      (Join-Path $syntheticRoot 'credentials'),
                      (Join-Path $syntheticRoot 'synthetic evidence'),
                      (Join-Path $WorkRoot 'direct browser evidence with spaces'))) {
        $null = [IO.Directory]::CreateDirectory($dir)
    }
    $pathsContainSpaces = ($WorkRoot -match ' ') -and ($syntheticRoot -match ' ') -and
        ($syntheticScripts -match ' ') -and ($syntheticEvidenceRoot -match ' ')
    Assert-Harness $pathsContainSpaces 'paths with spaces setup'

    $dummyBrowser = Join-Path $WorkRoot 'synthetic browser executable with spaces.exe'
    [IO.File]::WriteAllText($dummyBrowser,
        'synthetic placeholder; never a real browser and never executed',
        [Text.UTF8Encoding]::new($false))

    $passwordFile = Join-Path $syntheticRoot 'credentials\fixture actor password.txt'
    [IO.File]::WriteAllText($passwordFile, $canary, [Text.UTF8Encoding]::new($false))

    $fakePython = Join-Path $syntheticScripts 'synthetic python shim.cmd'
    [IO.File]::WriteAllText($fakePython,
        "@echo off`r`nexit /b 0`r`n", [Text.Encoding]::ASCII)

    $fixture = [ordered]@{
        actorId = 'synthetic-actor'
        actorPasswordFile = 'credentials\fixture actor password.txt'
        operatorId = 'synthetic-operator'
        initialAdministratorId = 'synthetic-actor'
    }
    $fixture | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $syntheticRoot 'fixtures.json') -Encoding utf8NoBOM
    $attestation = [ordered]@{
        schemaVersion = 'iam-p01-isolated-attestation-v1'
        profile = 'nexus-isolated-validation-v1'
        taskId = $runId
        database = 'nexus_val_' + ('7' * 32)
        port = 54321
        clusterId = '12345678901234567'
        marker = 'nexus-validation:' + $runId
        revision = 'acc01_008'
        candidateSha256 = $manifestHash
        productionAllowed = $false
    }
    $syntheticConsole = Join-Path $WorkRoot 'synthetic frontend dist with spaces'
    $null = [IO.Directory]::CreateDirectory((Join-Path $syntheticConsole 'assets'))
    [IO.File]::WriteAllText((Join-Path $syntheticConsole 'index.html'),
        '<!doctype html><html><body><div id="root"></div><script src="/assets/app.js"></script></body></html>',
        [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $syntheticConsole 'assets\app.js'),
        'console.log("synthetic")', [Text.UTF8Encoding]::new($false))
    $runtimeState = [ordered]@{
        running = $true
        port = 54321
        taskId = $runId
        database = $attestation.database
        marker = $attestation.marker
        revision = 'acc01_008'
        consoleDirectory = $syntheticConsole
    }
    $ownership = [ordered]@{
        schemaVersion = 'isolated-integration-v1'
        runId = $runId
        candidateSha256 = $manifestHash
        clusterId = '12345678901234567'
        revision = 'acc01_008'
    }
    $attestation | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $syntheticRoot 'attestation.json') -Encoding utf8NoBOM
    $runtimeState | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $syntheticRoot 'runtime-process.json') -Encoding utf8NoBOM
    $ownership | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $syntheticRoot 'ownership.json') -Encoding utf8NoBOM

    # 1. Production Node input module through production ProcessStartInfo helper.
    $inputUrl = ([Uri]::new($inputModule)).AbsoluteUri
    $inputDriver = @"
import { readBrowserPassword } from "$inputUrl";
try {
  const value = await readBrowserPassword(process.stdin, { timeoutMs: 500 });
  if (value.length >= 15 && value.startsWith("SYNTHETIC-") && value.endsWith("0123456789")) {
    console.log("INPUT_OK");
  } else {
    console.log("INPUT_UNEXPECTED");
    process.exitCode = 1;
  }
} catch (error) {
  console.log("INPUT_FAIL " + error.classification + " " + error.checkId);
  process.exitCode = 1;
}
"@
    $inputSuccess = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $inputDriver) `
        -WorkingDirectory $repoRoot -StandardInputText ($canary + "`n")
    Assert-Harness ($inputSuccess.Code -eq 0 -and
        $inputSuccess.StandardOutput.Trim() -ceq 'INPUT_OK' -and
        [string]::IsNullOrEmpty($inputSuccess.StandardError)) 'successful newline credential delivery'
    Assert-NoCanary $inputSuccess.StandardOutput 'input success stdout'
    Assert-NoCanary $inputSuccess.StandardError 'input success stderr'

    $inputEofSuccess = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $inputDriver) `
        -WorkingDirectory $repoRoot -StandardInputText $canary
    Assert-Harness ($inputEofSuccess.Code -eq 0 -and
        $inputEofSuccess.StandardOutput.Trim() -ceq 'INPUT_OK') 'EOF-terminated successful credential input'
    $results['successfulCredentialDelivery'] = $true
    $results['inputCompletionAndEof'] = $true

    $inputEmptyEof = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $inputDriver) `
        -WorkingDirectory $repoRoot -StandardInputText ''
    Assert-Harness ($inputEmptyEof.Code -ne 0 -and
        $inputEmptyEof.StandardOutput.Trim() -ceq 'INPUT_FAIL INPUT_EOF input.eof') 'empty EOF input rejection'

    $inputEmptyLine = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $inputDriver) `
        -WorkingDirectory $repoRoot -StandardInputText "`n"
    Assert-Harness ($inputEmptyLine.Code -ne 0 -and
        $inputEmptyLine.StandardOutput.Trim() -ceq 'INPUT_FAIL INPUT_INVALID input.empty') 'empty line rejection'

    $inputShort = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $inputDriver) `
        -WorkingDirectory $repoRoot -StandardInputText "short`n"
    Assert-Harness ($inputShort.Code -ne 0 -and
        $inputShort.StandardOutput.Trim() -ceq 'INPUT_FAIL INPUT_INVALID input.length') 'malformed short input rejection'

    $inputMalformed = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $inputDriver) `
        -WorkingDirectory $repoRoot -StandardInputText ($canary + "`nextra-line`n")
    Assert-Harness ($inputMalformed.Code -ne 0 -and
        $inputMalformed.StandardOutput.Trim() -ceq 'INPUT_FAIL INPUT_INVALID input.malformed') 'malformed multiline rejection'
    $results['emptyAndMalformedInputRejected'] = $true

    $streamDriver = @"
import { EventEmitter } from "node:events";
import { readBrowserPassword } from "$inputUrl";
function stream() {
  const s = new EventEmitter();
  s.resume = () => {};
  s.pause = () => {};
  s.destroy = () => { s.destroyed = true; s.emit("close"); };
  return s;
}
async function run(mode) {
  const s = stream();
  if (mode === "abort") {
    const controller = new AbortController();
    const promise = readBrowserPassword(s, { timeoutMs: 180, signal: controller.signal });
    setImmediate(() => controller.abort());
    try { await promise; return "UNEXPECTED_OK"; }
    catch (e) { return e.classification + " " + e.checkId; }
  }
  const promise = readBrowserPassword(s, { timeoutMs: 180 });
  if (mode === "cancel") setImmediate(() => s.emit("close"));
  if (mode === "error") setImmediate(() => s.emit("error", new Error("synthetic stream error")));
  try { await promise; return "UNEXPECTED_OK"; }
  catch (e) { return e.classification + " " + e.checkId; }
}
for (const mode of ["cancel", "error", "abort", "timeout"]) {
  console.log(mode.toUpperCase() + "=" + await run(mode));
}
"@
    $streamResult = Invoke-IsolatedProcessCapture -FilePath $node `
        -Arguments @('--input-type=module', '-e', $streamDriver) `
        -WorkingDirectory $repoRoot
    Assert-Harness ($streamResult.Code -eq 0) ('input stream lifecycle driver: ' + $streamResult.StandardError)
    Assert-Harness ($streamResult.StandardOutput -match 'CANCEL=INPUT_CANCELLED input\.cancelled') 'input cancellation classification'
    Assert-Harness ($streamResult.StandardOutput -match 'ERROR=INPUT_ERROR input\.error') 'input error classification'
    Assert-Harness ($streamResult.StandardOutput -match 'ABORT=INPUT_CANCELLED input\.cancelled') 'input abort classification'
    Assert-Harness ($streamResult.StandardOutput -match 'TIMEOUT=INPUT_UNAVAILABLE input\.timeout') 'input timeout classification'
    Assert-NoCanary $streamResult.StandardOutput 'input stream stdout'
    $results['inputLifecycleCancellationErrorsAndTimeout'] = $true

    # 2. Actual Browser validator through production helper (synthetic dummy browser).
    function Invoke-DirectBrowser {
        param([string]$OutputDirectory, [AllowNull()][AllowEmptyString()][string]$StandardInput)
        $directArgs = @(
            $browserScript, '--owner-run', '--browser', $dummyBrowser,
            '--base-url', 'http://127.0.0.1:1', '--account', 'synthetic-account',
            '--output', $OutputDirectory, '--run-id', $runId,
            '--candidate-sha256', $manifestHash
        )
        return Invoke-IsolatedProcessCapture -FilePath $node -Arguments $directArgs `
            -WorkingDirectory $repoRoot -StandardInputText $StandardInput
    }
    $directOut = Join-Path $WorkRoot 'direct browser evidence with spaces\run one'
    $null = [IO.Directory]::CreateDirectory($directOut)
    $direct = Invoke-DirectBrowser -OutputDirectory $directOut -StandardInput ($canary + "`n")
    Assert-Harness ($direct.Code -eq 1) ('actual Browser validator expected failure code 1, got ' + $direct.Code)
    Assert-Harness ([string]::IsNullOrEmpty($direct.StandardOutput)) 'Browser validator stdout must stay empty'
    Assert-Harness (-not ($direct.StandardError -match 'unsettled top-level await')) 'no unsettled top-level await'
    Assert-Harness ($direct.StandardError -match 'Browser validation diagnostic:') 'sanitized Browser stderr diagnostic'
    Assert-Harness ($direct.StandardError -match 'BROWSER_LAUNCH_FAILED') 'Browser launch failure classification'
    Assert-NoCanary $direct.StandardOutput 'direct Browser stdout'
    Assert-NoCanary $direct.StandardError 'direct Browser stderr'
    $directJourney = Read-StrictJsonFile (Join-Path $directOut 'browser-journeys.json') 'Browser'
    $directDiagnostics = Read-StrictJsonFile (Join-Path $directOut 'browser-validation-diagnostics.json') 'Browser'
    Assert-Harness ($directJourney.status -ceq 'failed' -and
        $directJourney.failureClassification -ceq 'BROWSER_LAUNCH_FAILED' -and
        $directJourney.failedCheckId -ceq 'browser.spawn') 'Browser journey failure evidence'
    Assert-Harness ($directDiagnostics.stage -ceq 'Browser' -and
        $directDiagnostics.runId -ceq $runId -and
        $directDiagnostics.candidateSha256 -ceq $manifestHash -and
        $directDiagnostics.failureClassification -ceq 'BROWSER_LAUNCH_FAILED' -and
        $directDiagnostics.failedCheckId -ceq 'browser.spawn' -and
        $directDiagnostics.safeProcessExit.validatorExitCode -eq 1 -and
        $directDiagnostics.redaction.credentialValuesIncluded -eq $false -and
        $directDiagnostics.redaction.rawExceptionExcluded -eq $true) 'Browser diagnostics binding'
    Assert-Harness ($directDiagnostics.browserExecutableName -ceq
        'synthetic browser executable with spaces.exe') 'browser executable argument forwarded to validator'
    Register-ScanRoot $directOut

    $directEofOut = Join-Path $WorkRoot 'direct browser evidence with spaces\run eof'
    $null = [IO.Directory]::CreateDirectory($directEofOut)
    $directEof = Invoke-DirectBrowser -OutputDirectory $directEofOut -StandardInput ''
    Assert-Harness ($directEof.Code -eq 1 -and [string]::IsNullOrEmpty($directEof.StandardOutput)) 'direct empty EOF failure'
    $directEofDiagnostics = Read-StrictJsonFile (Join-Path $directEofOut 'browser-validation-diagnostics.json') 'Browser'
    Assert-Harness ($directEofDiagnostics.failureClassification -ceq 'INPUT_EOF' -and
        $directEofDiagnostics.failedCheckId -ceq 'input.eof') 'direct EOF diagnostic'
    Assert-NoCanary $directEof.StandardError 'direct EOF stderr'
    Register-ScanRoot $directEofOut

    $directInvalidOut = Join-Path $WorkRoot 'direct browser evidence with spaces\run invalid'
    $null = [IO.Directory]::CreateDirectory($directInvalidOut)
    $directInvalid = Invoke-DirectBrowser -OutputDirectory $directInvalidOut -StandardInput "short`n"
    Assert-Harness ($directInvalid.Code -eq 1) 'direct invalid input failure'
    $directInvalidDiagnostics = Read-StrictJsonFile (Join-Path $directInvalidOut 'browser-validation-diagnostics.json') 'Browser'
    Assert-Harness ($directInvalidDiagnostics.failureClassification -ceq 'INPUT_INVALID' -and
        $directInvalidDiagnostics.failedCheckId -ceq 'input.length') 'direct invalid input diagnostic'
    Assert-NoCanary $directInvalid.StandardError 'direct invalid stderr'
    Register-ScanRoot $directInvalidOut
    $results['pathsWithSpaces'] = $true
    $results['browserExecutableArgumentForwarding'] = $true
    $results['strictJsonStreamSeparation'] = $true
    $results['noUnresolvedTopLevelAwait'] = $true
    $results['noIndefiniteWaitOrDeadlock'] = $true

    # 3. Actual production runner Browser stage through ProcessStartInfo (failure).
    $browserRunnerArgs = @(
        '-NoProfile', '-File', $runner, '-OwnerRun', '-Stage', 'Browser',
        '-Python', $fakePython, '-BaseUrl', 'http://127.0.0.1:1',
        '-Account', 'synthetic-actor', '-BrowserExecutable', $dummyBrowser,
        '-PasswordFile', $passwordFile, '-RunId', $runId,
        '-CandidateSha256', $manifestHash
    )
    $runnerCapture = Invoke-IsolatedProcessCapture -FilePath $pwsh -Arguments $browserRunnerArgs `
        -WorkingDirectory $repoRoot
    Assert-Harness ($runnerCapture.Code -ne 0) 'actual runner Browser failure must be nonzero'
    Assert-Harness (-not ($runnerCapture.StandardError -match 'unsettled top-level await')) 'runner stderr no unsettled await'
    Assert-Harness (-not ($runnerCapture.StandardError -match [regex]::Escape($canary))) 'runner stderr no credential'
    Assert-Harness (-not ($runnerCapture.StandardOutput -match [regex]::Escape($canary))) 'runner stdout no credential'
    $runnerOutMatch = [regex]::Match($runnerCapture.StandardOutput, '(?m)^Evidence:\s+(.+)$')
    Assert-Harness $runnerOutMatch.Success 'runner Browser evidence path reported'
    $runnerOut = $runnerOutMatch.Groups[1].Value.Trim()
    $runnerOutLines = @($runnerCapture.StandardOutput -split "\r?\n" | Where-Object { $_ -ne '' })
    Assert-Harness ($runnerOutLines.Count -eq 1 -and $runnerOutLines[0] -ceq ('Evidence: ' + $runnerOut)) 'runner stdout strict single evidence line'
    $runnerReport = Read-StrictJsonFile (Join-Path $runnerOut 'report.json') 'Browser'
    Assert-Harness ($runnerReport.stage -ceq 'Browser' -and $runnerReport.status -ceq 'failed' -and
        $runnerReport.diagnosticsExpected -eq $true -and $runnerReport.diagnosticsPresent -eq $true -and
        $runnerReport.diagnosticsPath -ceq (Join-Path $runnerOut 'browser-validation-diagnostics.json') -and
        $runnerReport.diagnosticsSha256 -ceq
            (Get-FileHash -LiteralPath (Join-Path $runnerOut 'browser-validation-diagnostics.json') -Algorithm SHA256).Hash.ToLowerInvariant()) 'runner Browser diagnostics registration'
    $browserRow = @($runnerReport.results | Where-Object { $_.name -ceq 'browser-journeys' })
    Assert-Harness ($browserRow.Count -eq 1 -and [int]$browserRow[0].exitCode -eq 1) 'runner records Browser child exit code'
    $runnerJourney = Read-StrictJsonFile (Join-Path $runnerOut 'browser-journeys.json') 'Browser'
    $runnerDiagnostics = Read-StrictJsonFile (Join-Path $runnerOut 'browser-validation-diagnostics.json') 'Browser'
    Assert-Harness ($runnerJourney.status -ceq 'failed' -and
        $runnerDiagnostics.failureClassification -ceq 'BROWSER_LAUNCH_FAILED') 'runner Browser failure classification'
    $runnerStdoutFile = Join-Path $runnerOut 'browser-journeys.stdout.txt'
    $runnerStderrFile = Join-Path $runnerOut 'browser-journeys.stderr.txt'
    Assert-Harness ((Get-Item -LiteralPath $runnerStdoutFile).Length -eq 0) 'Browser stdout file must be empty'
    $runnerStderrText = [IO.File]::ReadAllText($runnerStderrFile)
    Assert-Harness ($runnerStderrText -match 'Browser validation diagnostic:') 'Browser stderr file diagnostic only'
    Assert-NoCanary $runnerStderrText 'Browser stderr file'
    Register-ScanRoot $runnerOut
    $results['nestedProcessStartInfoInvocation'] = $true
    $results['childProcessNonzeroExit'] = $true
    $results['browserStageRunnerFailureEvidence'] = $true

    # 4. Missing credential producer: runner fails before Node/Browser launch, sanitized evidence.
    $missingProducerCapture = Invoke-IsolatedProcessCapture -FilePath $pwsh -Arguments @(
        '-NoProfile', '-File', $runner, '-OwnerRun', '-Stage', 'Browser',
        '-Python', $fakePython, '-BaseUrl', 'http://127.0.0.1:1',
        '-Account', 'synthetic-actor', '-BrowserExecutable', $dummyBrowser,
        '-PasswordFile', (Join-Path $WorkRoot 'missing credential producer.txt'),
        '-RunId', $runId, '-CandidateSha256', $manifestHash
    ) -WorkingDirectory $repoRoot
    Assert-Harness ($missingProducerCapture.Code -ne 0) 'missing credential producer must fail'
    $missingMatch = [regex]::Match($missingProducerCapture.StandardOutput, '(?m)^Evidence:\s+(.+)$')
    Assert-Harness $missingMatch.Success 'missing producer runner evidence path'
    $missingOut = $missingMatch.Groups[1].Value.Trim()
    $missingReport = Read-StrictJsonFile (Join-Path $missingOut 'report.json') 'Browser'
    Assert-Harness ($missingReport.diagnosticsPresent -eq $true) 'missing producer diagnostics registered'
    $missingDiagnostics = Read-StrictJsonFile (Join-Path $missingOut 'browser-validation-diagnostics.json') 'Browser'
    Assert-Harness ($missingDiagnostics.failureClassification -ceq 'INPUT_UNAVAILABLE' -and
        $missingDiagnostics.failedCheckId -ceq 'input.producer') 'missing producer diagnostic classification'
    Assert-Harness (-not (Test-Path -LiteralPath (Join-Path $missingOut 'browser-journeys.stdout.txt'))) 'missing producer never invokes Node'
    Assert-NoCanary $missingProducerCapture.StandardOutput 'missing producer stdout'
    Assert-NoCanary $missingProducerCapture.StandardError 'missing producer stderr'
    Register-ScanRoot $missingOut
    $results['missingCredentialProducer'] = $true

    # 5. Full nested isolated-owner -> ProcessStartInfo runner -> Node Browser failure chain.
    $isolatedCapture = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh `
        -ScriptPath $isolated -Arguments @(
            '-OwnerRun', '-Stage', 'Browser', '-Directory', $syntheticRoot,
            '-Python', $fakePython, '-BrowserExecutable', $dummyBrowser
        )
    Assert-Harness ($isolatedCapture.Code -ne 0) 'isolated-owner Browser failure must be nonzero'
    Assert-Harness (-not ($isolatedCapture.StandardError -match 'unsettled top-level await')) 'isolated stderr no unsettled await'
    Assert-NoCanary $isolatedCapture.StandardOutput 'isolated stdout'
    Assert-NoCanary $isolatedCapture.StandardError 'isolated stderr'
    $markerLines = @($isolatedCapture.StandardError -split "\r?\n" |
        Where-Object { $_.StartsWith('Stage failure evidence: ', [StringComparison]::Ordinal) })
    Assert-Harness ($markerLines.Count -eq 1) 'isolated owner emits exactly one failure marker'
    $marker = ConvertFrom-SingleJsonDocument -Text ($markerLines[0].Substring('Stage failure evidence: '.Length)) -StageName 'Browser'
    Assert-Harness ($marker.schemaVersion -ceq 'iam-p01-h08-failed-stage-evidence-v1' -and
        $marker.stage -ceq 'Browser' -and $marker.exitCode -ne 0 -and
        $marker.reportPresent -eq $true -and $marker.reportSha256 -cmatch '^[a-f0-9]{64}$' -and
        $marker.diagnosticsExpected -eq $true -and $marker.diagnosticsPresent -eq $true -and
        $marker.diagnosticsSha256 -cmatch '^[a-f0-9]{64}$' -and
        $marker.evidenceMissing -eq $false) 'isolated owner failed-stage evidence marker'
    $isolatedEvidenceDir = [string]$marker.evidenceDirectory
    Assert-Harness (Test-Path -LiteralPath (Join-Path $isolatedEvidenceDir 'report.json') -PathType Leaf) 'isolated evidence report exists'
    Assert-Harness ((Get-FileHash -LiteralPath (Join-Path $isolatedEvidenceDir 'report.json') -Algorithm SHA256).Hash.ToLowerInvariant() -ceq
        [string]$marker.reportSha256) 'isolated marker report hash'
    Assert-Harness ((Get-FileHash -LiteralPath ([string]$marker.diagnosticsPath) -Algorithm SHA256).Hash.ToLowerInvariant() -ceq
        [string]$marker.diagnosticsSha256) 'isolated marker diagnostics hash'
    $journal = Read-StrictJsonFile (Join-Path $syntheticRoot 'stage-failure-evidence.json') 'Browser'
    Assert-Harness ($journal.schemaVersion -ceq 'iam-p01-h08-failed-stage-evidence-journal-v1' -and
        $journal.runId -ceq $runId -and @($journal.failures).Count -eq 1 -and
        $journal.failures[0].stage -ceq 'Browser' -and
        $journal.failures[0].diagnosticsPresent -eq $true -and
        $journal.failures[0].diagnosticsExpected -eq $true) 'isolated failed-stage evidence journal'
    Assert-Harness (-not (Test-Path -LiteralPath (Join-Path $syntheticRoot 'external-evidence.json'))) 'failed Browser not registered as successful external evidence'
    Register-ScanRoot $isolatedEvidenceDir
    $results['failedStageEvidenceRegistration'] = $true
    $results['failedBrowserStageOrchestration'] = $true

    # 6. Successful Browser stage orchestration mechanics via production helper and synthetic runner.
    $syntheticRunner = Join-Path $syntheticScripts 'synthetic Browser runner.ps1'
    $syntheticRunnerContent = @'
param(
    [switch]$OwnerRun,
    [string]$Stage,
    [string]$Python,
    [string]$BaseUrl,
    [string]$Account,
    [string]$PasswordFile,
    [string]$BrowserExecutable,
    [string]$RunId,
    [string]$CandidateSha256
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun -or $Stage -cne 'Browser') { exit 9 }
if ([string]::IsNullOrWhiteSpace($env:H08_017_SYNTHETIC_RECEIVED)) { exit 8 }
$received = [ordered]@{
    stage = $Stage; ownerRun = [bool]$OwnerRun; baseUrl = $BaseUrl; account = $Account
    browserExecutable = $BrowserExecutable; runId = $RunId
    candidateSha256 = $CandidateSha256
    passwordFileProvided = -not [string]::IsNullOrWhiteSpace($PasswordFile)
}
[IO.File]::WriteAllText($env:H08_017_SYNTHETIC_RECEIVED,
    ($received | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))
$evidence = Join-Path $env:H08_017_SYNTHETIC_EVIDENCE_ROOT ('synthetic browser stage evidence ' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($evidence)
$report = [ordered]@{
    schemaVersion = 'iam-p01-partial-validation-v2'; stage = 'Browser'; status = 'passed'
    sourceInventorySha256 = $CandidateSha256; productionAllowed = $false
    runtimeAcceptanceGranted = $false; engineeringAcceptanceGranted = $false
}
$journey = [ordered]@{
    schemaVersion = 'iam-p01-browser-validation-v1'; status = 'passed'
    runId = $RunId; candidateSha256 = $CandidateSha256; checks = @('synthetic-process-only')
    productionAllowed = $false; acceptanceGranted = $false
}
$diagnostics = [ordered]@{
    schemaVersion = 'iam-p01-browser-validation-diagnostics-v1'; stage = 'Browser'
    status = 'passed'; runId = $RunId; candidateSha256 = $CandidateSha256
    productionAllowed = $false; acceptanceGranted = $false
}
[IO.File]::WriteAllText((Join-Path $evidence 'report.json'), ($report | ConvertTo-Json -Depth 6) + "`n", [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $evidence 'browser-journeys.json'), ($journey | ConvertTo-Json -Depth 6) + "`n", [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $evidence 'browser-validation-diagnostics.json'), ($diagnostics | ConvertTo-Json -Depth 6) + "`n", [Text.UTF8Encoding]::new($false))
Write-Output ('Evidence: ' + $evidence)
exit 0
'@
    [IO.File]::WriteAllText($syntheticRunner, $syntheticRunnerContent, [Text.UTF8Encoding]::new($false))
    $syntheticReceived = Join-Path $WorkRoot 'synthetic Browser runner received with spaces.json'
    $env:H08_017_SYNTHETIC_EVIDENCE_ROOT = $syntheticEvidenceRoot
    $env:H08_017_SYNTHETIC_RECEIVED = $syntheticReceived
    $successArgs = @(
        '-OwnerRun', '-Stage', 'Browser', '-Python', $fakePython,
        '-BaseUrl', 'http://127.0.0.1:1', '-Account', 'synthetic-actor',
        '-PasswordFile', $passwordFile, '-BrowserExecutable', $dummyBrowser,
        '-RunId', $runId, '-CandidateSha256', $manifestHash
    )
    $successOrchestration = Invoke-IsolatedRunnerStageProcess -PowerShellPath $pwsh `
        -RunnerPath $syntheticRunner -StageName 'Browser' -Arguments $successArgs
    Assert-Harness ($successOrchestration.Code -eq 0 -and
        (Test-Path -LiteralPath $successOrchestration.EvidenceDirectory -PathType Container)) 'successful Browser stage orchestration'
    $received = Read-StrictJsonFile $syntheticReceived 'Browser'
    Assert-Harness ($received.stage -ceq 'Browser' -and $received.ownerRun -eq $true -and
        $received.browserExecutable -ceq $dummyBrowser -and
        $received.runId -ceq $runId -and $received.candidateSha256 -ceq $manifestHash -and
        $received.passwordFileProvided -eq $true) 'Browser stage named argument forwarding'
    $results['successfulBrowserStageOrchestration'] = $true

    # 7. Seal eligibility requires successful required stages, including Browser.
    $sealParent = Join-Path $WorkRoot 'seal run parent with spaces'
    $sealRun = Join-Path $sealParent $runId
    $sealEvidence = Join-Path $WorkRoot 'seal evidence with spaces'
    foreach ($dir in @($sealRun, $sealEvidence)) {
        $null = [IO.Directory]::CreateDirectory($dir)
    }
    $sealOwnership = [ordered]@{
        runId = $runId; candidateSha256 = $manifestHash
        clusterId = '12345678901234567'; revision = 'acc01_008'
    }
    $sealOwnership | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $sealRun 'ownership.json') -Encoding utf8NoBOM
    $sealAtt = [ordered]@{
        taskId = $runId; database = $attestation.database; port = 54321
        clusterId = '12345678901234567'; marker = $attestation.marker
        revision = 'acc01_008'; candidateSha256 = $manifestHash
    }
    $sealState = [ordered]@{
        running = $true; port = 54321; taskId = $runId
        database = $attestation.database; marker = $attestation.marker; revision = 'acc01_008'
    }
    $sealAtt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $sealRun 'attestation.json') -Encoding utf8NoBOM
    $sealState | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $sealRun 'runtime-process.json') -Encoding utf8NoBOM
    [ordered]@{ passed = $true; runId = $runId; candidateSha256 = $manifestHash; revision = 'acc01_008' } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $sealRun 'authorization-contracts.json') -Encoding utf8NoBOM
    [ordered]@{ passed = $true; runId = $runId; candidateSha256 = $manifestHash; revision = 'acc01_008' } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $sealRun 'permission-validation.json') -Encoding utf8NoBOM
    [ordered]@{ status = 'passed' } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $sealRun 'audit-review.json') -Encoding utf8NoBOM
    [ordered]@{ status = 'passed'; taskId = $runId; clusterId = '12345678901234567' } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $sealRun 'restart-validation.json') -Encoding utf8NoBOM
    [ordered]@{
        schemaVersion = 'iam-p01-h08-pre-seal-stages-v1'; status = 'selected-pre-seal-stages-passed'
        runId = $runId; candidateSha256 = $manifestHash; stages = @(
            [ordered]@{ stage = 'Browser'; exitCode = 0 }
        )
    } | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $sealRun 'h08-validation-stages.json') -Encoding utf8NoBOM

    $pgEvidence = Join-Path $sealEvidence 'postgresql evidence'
    $httpEvidence = Join-Path $sealEvidence 'durablehttp evidence'
    $browserEvidence = Join-Path $sealEvidence 'browser evidence'
    foreach ($dir in @($pgEvidence, $httpEvidence, $browserEvidence)) {
        $null = [IO.Directory]::CreateDirectory($dir)
    }
    function Write-SealEvidence {
        param([string]$Directory, [string]$StageName, [string]$ArtifactName,
            [hashtable]$Artifact)
        $report = [ordered]@{
            schemaVersion = 'iam-p01-partial-validation-v2'; stage = $StageName
            status = 'passed'; diagnostic = 'selected-source-stage-only'
            sourceInventorySha256 = $manifestHash; productionAllowed = $false
            runtimeAcceptanceGranted = $false; engineeringAcceptanceGranted = $false
        }
        [IO.File]::WriteAllText((Join-Path $Directory 'report.json'),
            ($report | ConvertTo-Json -Depth 6) + "`n", [Text.UTF8Encoding]::new($false))
        [IO.File]::WriteAllText((Join-Path $Directory $ArtifactName),
            ($Artifact | ConvertTo-Json -Depth 6) + "`n", [Text.UTF8Encoding]::new($false))
    }
    Write-SealEvidence -Directory $pgEvidence -StageName 'PostgreSQL' `
        -ArtifactName 'postgresql-validation.json' -Artifact ([ordered]@{
            schemaVersion = 'iam-p01-peer'; status = 'passed'; taskId = $runId
            clusterId = '12345678901234567'; revision = 'acc01_008'
            candidateSha256 = $manifestHash; productionAllowed = $false
        })
    Write-SealEvidence -Directory $httpEvidence -StageName 'DurableHTTP' `
        -ArtifactName 'durable-http.json' -Artifact ([ordered]@{
            status = 'passed'; runId = $runId; candidateSha256 = $manifestHash
            productionAllowed = $false
        })
    Write-SealEvidence -Directory $browserEvidence -StageName 'Browser' `
        -ArtifactName 'browser-journeys.json' -Artifact ([ordered]@{
            schemaVersion = 'iam-p01-browser-validation-v1'; status = 'passed'
            runId = $runId; candidateSha256 = $manifestHash
            productionAllowed = $false; acceptanceGranted = $false
        })
    function Write-ExternalRegistry {
        param([string]$BrowserStatus = 'passed')
        Write-SealEvidence -Directory $browserEvidence -StageName 'Browser' `
            -ArtifactName 'browser-journeys.json' -Artifact ([ordered]@{
                schemaVersion = 'iam-p01-browser-validation-v1'; status = $BrowserStatus
                runId = $runId; candidateSha256 = $manifestHash
                productionAllowed = $false; acceptanceGranted = $false
            })
        $entries = @(
            [ordered]@{ stage = 'PostgreSQL'; directory = $pgEvidence; files = @(
                (Get-FileEvidenceRow -Directory $pgEvidence -Name 'report.json'),
                (Get-FileEvidenceRow -Directory $pgEvidence -Name 'postgresql-validation.json')
            ) },
            [ordered]@{ stage = 'DurableHTTP'; directory = $httpEvidence; files = @(
                (Get-FileEvidenceRow -Directory $httpEvidence -Name 'report.json'),
                (Get-FileEvidenceRow -Directory $httpEvidence -Name 'durable-http.json')
            ) },
            [ordered]@{ stage = 'Browser'; directory = $browserEvidence; files = @(
                (Get-FileEvidenceRow -Directory $browserEvidence -Name 'report.json'),
                (Get-FileEvidenceRow -Directory $browserEvidence -Name 'browser-journeys.json')
            ) }
        )
        $entries | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $sealRun 'external-evidence.json') -Encoding utf8NoBOM
    }
    Write-ExternalRegistry -BrowserStatus 'failed'
    $sealFailed = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $isolated `
        -Arguments @('-OwnerRun', '-Stage', 'Seal', '-Directory', $sealRun, '-Python', $fakePython)
    Assert-Harness ($sealFailed.Code -ne 0) 'Seal must reject failed Browser evidence'
    Assert-Harness (-not (Test-Path -LiteralPath (Join-Path $sealRun 'sealed-evidence.json'))) 'failed Seal writes no sealed evidence'
    Assert-Harness (($sealFailed.StandardError -match 'Failed external evidence cannot be sealed') -or
        ($sealFailed.StandardError -match 'external evidence')) 'Seal failure reason present'
    Assert-NoCanary $sealFailed.StandardOutput 'failed seal stdout'
    Assert-NoCanary $sealFailed.StandardError 'failed seal stderr'
    Write-ExternalRegistry -BrowserStatus 'passed'
    $sealPassed = Invoke-IsolatedOwnerCapture -PowerShellPath $pwsh -ScriptPath $isolated `
        -Arguments @('-OwnerRun', '-Stage', 'Seal', '-Directory', $sealRun, '-Python', $fakePython)
    Assert-Harness ($sealPassed.Code -eq 0) ('Seal with all passed stages failed: ' + $sealPassed.StandardError)
    $sealedPath = Join-Path $sealRun 'sealed-evidence.json'
    Assert-Harness (Test-Path -LiteralPath $sealedPath -PathType Leaf) 'Seal writes sealed evidence'
    $sealed = Read-StrictJsonFile $sealedPath 'Browser'
    Assert-Harness ($sealed.schemaVersion -ceq 'iam-p01-isolated-sealed-evidence-v2' -and
        @($sealed.files | Where-Object { $_.source -ceq 'external' }).Count -eq 6) 'Seal includes all external evidence hashes'
    Register-ScanRoot $sealRun
    Register-ScanRoot $sealEvidence
    $results['sealEligibilityRequiresSuccessfulRequiredStages'] = $true

    # 8. Final disclosure scan across all generated evidence directories.
    foreach ($root in $scanRoots) {
        if (-not (Test-Path -LiteralPath $root)) { continue }
        foreach ($file in Get-ChildItem -LiteralPath $root -Recurse -File -Force) {
            if ($file.FullName -ieq [IO.Path]::GetFullPath($passwordFile)) { continue }
            if ($file.Length -gt 2MB) { continue }
            $text = [IO.File]::ReadAllText($file.FullName)
            Assert-NoCanary $text ('evidence file ' + $file.FullName)
        }
    }
    $results['noCredentialDisclosure'] = $true

    [ordered]@{
        schemaVersion = 'iam-p01-h08-017-browser-offline-harness-v1'
        status = 'passed'
        workRoot = $WorkRoot
        results = $results
        syntheticFixturesOnly = $true
        realBrowserJourneyValidated = $false
        productionAllowed = $false
        engineeringAcceptanceGranted = $false
    } | ConvertTo-Json -Depth 10
    exit 0
} finally {
    [Environment]::SetEnvironmentVariable('H08_017_SYNTHETIC_EVIDENCE_ROOT', $oldSyntheticRoot, 'Process')
    [Environment]::SetEnvironmentVariable('H08_017_SYNTHETIC_RECEIVED', $oldSyntheticReceived, 'Process')
    if (Test-Path -LiteralPath $passwordFile -PathType Leaf) {
        Remove-Item -LiteralPath $passwordFile -Force -ErrorAction SilentlyContinue
    }
}
