# ACC-01-ORG Owner-operated consolidated validation. Authoring this file is NOT execution evidence.
# Every stage is explicit; live operations run only on a task-owned demo target and never
# reuse retained/final/capacity targets, delete volumes or bypass production guards.
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('SourceContracts','MemoryHTTP','Console','Upgrade','Fresh','Runtime','DurableHTTP','Restart','Browser','All','R02Upgrade','R02Parity','Readiness')]
    [string]$Stage,
    [switch]$OwnerRun,
    [string]$ConfigFile,
    [string]$Python,
    [string]$TaskId,
    [string]$IsolatedEvidence,
    [string]$IsolatedEvidenceSha256
)
$ErrorActionPreference = 'Stop'
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
Set-StrictMode -Version Latest
if (-not $OwnerRun) { throw 'Explicit OwnerRun is required; no stage executed.' }

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$rootPrefix = $root.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
$manifestPath = Join-Path $root 'docs\acc01-org-source-delta.json'
$migrationManifestPath = Join-Path $root 'deployments\local\acc01\migration-sources.json'
$composePath = Join-Path $root 'deployments\local\acc01\compose.yaml'
$nodeWrapper = Join-Path $root 'scripts\fp003-node.ps1'
$ownerConfigNames = @(
    'NEXUS_DEMO_TASK_ID','NEXUS_DEMO_CLUSTER_ID','NEXUS_DEMO_INITIAL_ADMIN',
    'NEXUS_DEMO_OPERATOR','NEXUS_NODE_IMAGE','NEXUS_PYTHON_IMAGE',
    'NEXUS_POSTGRES_IMAGE','NEXUS_DEMO_APP_IMAGE','NEXUS_DEMO_MIGRATOR_IMAGE',
    'NEXUS_ACC01_SECRETS_DIR','NEXUS_ACC01_CONFIG_DIR','NEXUS_ACC01_EVIDENCE_DIR'
)
if ([string]::IsNullOrWhiteSpace($Python)) {
    $Python = Join-Path $root '.venv-fp005\Scripts\python.exe'
}
foreach ($required in @($manifestPath, $migrationManifestPath, $composePath)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw ('Required ACC-01-ORG source is missing: ' + (Split-Path -Leaf $required))
    }
}
$out = Join-Path $env:LOCALAPPDATA ('Temp\opencode\acc01-org-validation-' + [Guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $out) { throw 'Fresh ACC-01-ORG evidence directory required.' }
$null = [IO.Directory]::CreateDirectory($out)
$results = [Collections.Generic.List[object]]::new()
$probeEvidence = [Collections.Generic.List[string]]::new()
$locationPushed = $false
$script:activeStage = $Stage
$script:failedSubstage = $null
$script:failedExitCode = $null
$script:operation = 'stage-entry'
$script:state = @{ composeEnv = $null; runtime = $null; cfg = $null; cluster = $null }
$script:readinessMetadata = $null
$pathNames = @(
    'PYTHONPATH','PYTHONHOME','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE',
    'NEXUS_RUNTIME_FINGERPRINT','COMPOSE_PROJECT_NAME','COMPOSE_FILE',
    'COMPOSE_PROFILES','COMPOSE_ENV_FILES'
) + $ownerConfigNames
$beforeEnv = @{}
foreach ($name in $pathNames) { $beforeEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

function Write-JsonExclusive {
    param([string]$Path, $Object)
    $bytes = [Text.UTF8Encoding]::new($false).GetBytes((($Object | ConvertTo-Json -Depth 20) + "`n"))
    $stream = [IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $stream.Write($bytes,0,$bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
}

function Set-ValidationOperation {
    param([string]$Operation)
    $script:operation = $Operation
    $script:failedExitCode = $null
}

function New-ValidationFailureDiagnostic {
    param($ErrorRecord)
    # Only source-owned operation IDs and fixed messages leave this boundary.
    # Never serialize ErrorRecord, Exception.Message, invocation text or values.
    $messages = @{
        'stage-entry'='Review the requested stage and required source files.'
        'runtime-config-load'='Check the existing Owner config format and required external paths; do not print its contents.'
        'runtime-task-validation'='Check that the requested task matches the existing Owner config.'
        'cluster-resolution'='Check the existing task attestation and configured cluster identity.'
        'fingerprint-interpreter'='Check that the existing Owner-provisioned Python interpreter is present.'
        'fingerprint-evidence-read'='Inspect the runtime-fingerprint evidence file format.'
        'fingerprint-validation'='Fingerprint output must contain exactly the expected schema, digest and positive input count.'
        'compose-environment-write'='Check that the fresh external evidence directory is writable.'
        'owner-environment-install'='Check the existing Owner environment configuration without printing values.'
        'compose-argument-validation'='Environment preparation must return exactly the five intended Compose arguments.'
        'task-postgres-list'='Check Docker availability and the single running task-owned PostgreSQL container.'
        'task-postgres-inspect'='Check the existing task PostgreSQL identity, ownership labels and health.'
        'runtime-volume-inspect'='Check the existing task volume and its ownership labels; do not recreate it.'
        'runtime-postgres-preservation'='The PostgreSQL container must remain unchanged during application deployment.'
        'runtime-ledger-verification'='Read-only verification must confirm the existing task, cluster and acc01_005 ledger; do not replay migrations.'
        'runtime-image-inspect'='Check the task application image and its runtime fingerprint.'
        'runtime-app-inspect'='Check the existing task application identity and runtime fingerprint.'
        'runtime-readiness'='Check application readiness and the existing Runtime evidence.'
        'runtime-health-verification'='Check application liveness/readiness without changing the database.'
        'runtime-evidence-write'='Check the fresh external runtime evidence output path.'
        'runtime-fingerprint'='Inspect runtime-fingerprint stdout/stderr and the native exit code.'
        'runtime-compose-config'='Inspect runtime-compose-config stdout/stderr; preserve the existing target.'
        'runtime-build-app'='Inspect runtime-build-app stdout/stderr; do not change PostgreSQL or its volume.'
        'runtime-recreate-app'='Inspect runtime-recreate-app stdout/stderr; only the task application may be recreated.'
        'powershell-orchestration-regression'='Inspect the isolated PowerShell regression stdout/stderr.'
        'domain-backend-tests'='Inspect domain/backend test evidence.'
        'acc01-regression-tests'='Inspect ACC-01 regression test evidence.'
        'api-openapi-jsonschema-validation'='Inspect foundation contract-validation evidence.'
        'r02-additive-upgrade'='Inspect UX-R02 additive upgrade evidence; do not replay validated migrations.'
    }
    $operation = 'unclassified'
    $message = 'Inspect the existing stage evidence; do not reset, replay migrations or bypass guards.'
    $runtimeGuardOperations = @(
        'runtime-app-discovery','runtime-app-inspection','runtime-app-running',
        'runtime-app-image-reference','runtime-app-image-id','runtime-app-fingerprint',
        'runtime-app-project','runtime-app-service','runtime-app-readiness-exception',
        'runtime-app-readiness-status','runtime-app-readiness-shape',
        'runtime-app-fingerprint-shape','runtime-app-image-shape','runtime-app-facts-shape'
        'runtime-ready-http-cardinality','runtime-ready-http-status-property',
        'runtime-ready-http-status-type','runtime-ready-helper-cardinality',
        'runtime-ready-helper-type','runtime-ready-fields','runtime-ready-boolean',
        'runtime-ready-reason','runtime-ready-inconsistent','runtime-ready-http-exception',
        'runtime-ready-http-status','runtime-app-guard-complete','runtime-app-integrity-result'
    )
    if ($messages.ContainsKey([string]$script:operation)) {
        $operation = [string]$script:operation
        $message = $messages[$operation]
    }
    if ($script:operation -cin $runtimeGuardOperations) {
        $operation = [string]$script:operation
        $message = 'Runtime guard rejected this specific condition; preserve the existing application and inspect sanitized evidence.'
    }
    $stage = if ($script:activeStage -in @(
        'SourceContracts','MemoryHTTP','Console','Upgrade','Fresh','Runtime',
        'DurableHTTP','Restart','Browser','All','R02Upgrade','R02Parity','Readiness'
    )) { $script:activeStage } else { 'unclassified' }
    $safeId = 'UnhandledFailure'
    $category = 'orchestration_failure'
    $id = [string]$ErrorRecord.FullyQualifiedErrorId
    if ($id -match '^PropertyNotFoundStrict(?:,|$)') { $safeId = 'PropertyNotFoundStrict' }
    elseif ($id -match '^ParameterBinding|^ParameterArgument') { $safeId = 'ParameterBindingFailure' }
    elseif ($id -match '^CommandNotFoundException(?:,|$)') { $safeId = 'CommandNotFound'; $category = 'dependency_unavailable' }
    elseif ($id -match '^UnauthorizedAccessException(?:,|$)') { $safeId = 'AccessDenied'; $category = 'io_failure' }
    elseif ($operation -in @('runtime-config-load','runtime-task-validation','cluster-resolution')) {
        $safeId = 'ConfigurationGuardRejected'; $category = 'configuration_error'
    }
    elseif ($operation -in @('fingerprint-validation','compose-argument-validation')) {
        $safeId = 'ReturnShapeRejected'; $category = 'invalid_state'
    }
    elseif ($operation -eq 'fingerprint-evidence-read') {
        $safeId = 'FingerprintEvidenceRejected'; $category = 'invalid_state'
    }
    elseif ($operation -in @(
        'task-postgres-list','task-postgres-inspect','runtime-volume-inspect',
        'runtime-postgres-preservation','runtime-ledger-verification',
        'runtime-image-inspect','runtime-app-inspect'
    )) {
        $safeId = 'TargetGuardRejected'; $category = 'invalid_state'
    }
    elseif ($operation -cin $runtimeGuardOperations) {
        $safeId = 'TargetGuardRejected'; $category = 'invalid_state'
    }
    if ($null -ne $script:failedExitCode) {
        $category = 'native_process_failure'
        $safeId = 'NativeProcessFailed'
    }
    return [ordered]@{
        stage=$stage; operation=$operation; category=$category
        errorId=$safeId; message=$message
        nativeExitCode=$script:failedExitCode; evidenceDirectory=$out
    }
}

function Get-SafeDiagnosticText {
    param([string]$Text,[int]$MaxLength = 800)
    if ($null -eq $Text) { return '' }
    $value = ([string]$Text) -replace '\x1b\[[0-9;?]*[ -/]*[@-~]', ''
    $value = $value -replace '[\x00-\x08\x0B\x0C\x0E-\x1F]', ''
    $value = $value -replace '(?i)((?:password|passwd|secret|token|cookie|authorization|pgpassword|api[_-]?key)\s*[:=]\s*)[^\s,;]+', '$1[redacted]'
    $value = $value -replace '(?i)postgres(?:ql)?(?:\+[a-z0-9]+)?://[^\s]+', '[redacted-uri]'
    $value = $value -replace '(?i)(bearer\s+)[A-Za-z0-9._~+/-]+=*', '$1[redacted]'
    if ($MaxLength -gt 0 -and $value.Length -gt $MaxLength) {
        $value = $value.Substring(0, $MaxLength) + '...[truncated]'
    }
    return $value
}

function Get-SafeDiagnosticExcerpt {
    param([string]$StdoutPath,[string]$StderrPath,[int]$MaxLines = 80,[int]$MaxChars = 5000)
    $lines = [Collections.Generic.List[string]]::new()
    foreach ($path in @($StdoutPath, $StderrPath)) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        try {
            foreach ($line in @(Get-Content -LiteralPath $path -ErrorAction Stop | Select-Object -Last $MaxLines)) {
                $text = [string]$line
                if ([string]::IsNullOrWhiteSpace($text)) { continue }
                $lines.Add((Get-SafeDiagnosticText -Text $text -MaxLength 500))
            }
        } catch { }
    }
    $joined = $lines -join "`n"
    if ($joined.Length -gt $MaxChars) {
        $joined = $joined.Substring(0, $MaxChars) + "`n...[truncated]"
    }
    return $joined
}

function Get-PytestDiagnostics {
    param([string]$JUnitPath,[string]$StdoutPath,[string]$StderrPath)
    $diag = [ordered]@{
        junitPath=$JUnitPath
        tests=$null; passed=$null; failed=$null; errors=$null; skipped=$null
        failedTests=@()
        excerpt=(Get-SafeDiagnosticExcerpt -StdoutPath $StdoutPath -StderrPath $StderrPath)
    }
    if ([string]::IsNullOrWhiteSpace($JUnitPath)) { return $diag }
    if (-not (Test-Path -LiteralPath $JUnitPath -PathType Leaf)) {
        $diag['junitError'] = 'JUnit XML was not produced by pytest.'
        return $diag
    }
    try {
        $diag['junitSha256'] = (Get-FileHash -LiteralPath $JUnitPath -Algorithm SHA256).Hash.ToLowerInvariant()
        [xml]$xml = Get-Content -LiteralPath $JUnitPath -Raw -ErrorAction Stop
        $suites = @($xml.SelectNodes('//testsuite'))
        if ($suites.Count -gt 0) {
            $tests = 0; $failures = 0; $errors = 0; $skipped = 0
            foreach ($suite in $suites) {
                $tests += [int]$suite.GetAttribute('tests')
                $failures += [int]$suite.GetAttribute('failures')
                $errors += [int]$suite.GetAttribute('errors')
                $skipped += [int]$suite.GetAttribute('skipped')
            }
            $passed = $tests - $failures - $errors - $skipped
            if ($passed -lt 0) { $passed = 0 }
            $diag['tests'] = $tests
            $diag['passed'] = $passed
            $diag['failed'] = $failures
            $diag['errors'] = $errors
            $diag['skipped'] = $skipped
        }
        $failed = [Collections.Generic.List[object]]::new()
        foreach ($case in @($xml.SelectNodes('//testcase'))) {
            $problem = $case.SelectSingleNode('./failure | ./error')
            if ($null -eq $problem) { continue }
            $classname = [string]$case.GetAttribute('classname')
            $name = [string]$case.GetAttribute('name')
            $file = [string]$case.GetAttribute('file')
            $identifier = if ($classname) { $classname + '::' + $name } else { $name }
            $message = [string]$problem.GetAttribute('message')
            $body = [string]$problem.InnerText
            $detail = Get-SafeDiagnosticText -Text (($message + ' ' + $body).Trim()) -MaxLength 900
            $failed.Add([ordered]@{
                test=$identifier; classname=$classname; name=$name
                file=$file; type=[string]$problem.LocalName; message=$detail
            })
        }
        $diag['failedTests'] = $failed.ToArray()
    } catch {
        $diag['junitError'] = 'JUnit XML unreadable; see full stdout/stderr evidence.'
    }
    return $diag
}

function Get-FailureFocusedExcerpt {
    param([string]$StdoutPath,[string]$StderrPath)
    $lines = [Collections.Generic.List[string]]::new()
    if (Test-Path -LiteralPath $StdoutPath -PathType Leaf) {
        try {
            foreach ($line in @(Get-Content -LiteralPath $StdoutPath -ErrorAction Stop | Select-Object -Last 12)) {
                if (-not [string]::IsNullOrWhiteSpace([string]$line)) {
                    $lines.Add((Get-SafeDiagnosticText -Text ([string]$line) -MaxLength 500))
                }
            }
        } catch { }
    }
    if (Test-Path -LiteralPath $StderrPath -PathType Leaf) {
        try {
            $stderrLines = @(Get-Content -LiteralPath $StderrPath -ErrorAction Stop | ForEach-Object {
                Get-SafeDiagnosticText -Text ([string]$_) -MaxLength 500
            })
            $marker = -1
            for ($index = 0; $index -lt $stderrLines.Count; $index++) {
                if ($stderrLines[$index] -match '^\s*FAIL\s' -or $stderrLines[$index] -match 'Failed Tests\s+\d+') {
                    $marker = $index; break
                }
            }
            if ($marker -ge 0) {
                $end = [Math]::Min($stderrLines.Count - 1, $marker + 260)
                foreach ($index in $marker..$end) {
                    if (-not [string]::IsNullOrWhiteSpace($stderrLines[$index])) { $lines.Add($stderrLines[$index]) }
                }
            } else {
                foreach ($line in @($stderrLines | Select-Object -Last 60)) {
                    if (-not [string]::IsNullOrWhiteSpace($line)) { $lines.Add($line) }
                }
            }
        } catch { }
    }
    $joined = $lines -join "`n"
    if ([string]::IsNullOrWhiteSpace($joined)) {
        $joined = Get-SafeDiagnosticExcerpt -StdoutPath $StdoutPath -StderrPath $StderrPath
    }
    if ($joined.Length -gt 6000) { $joined = $joined.Substring(0, 6000) + "`n...[truncated]" }
    return $joined
}

function Get-VitestDiagnostics {
    param([string]$JsonPath,[string]$StdoutPath,[string]$StderrPath)
    $diag = [ordered]@{
        jsonPath=$JsonPath
        testFiles=$null; passedTestFiles=$null; failedTestFiles=$null
        tests=$null; passed=$null; failed=$null; skipped=$null
        failedTests=@()
        excerpt=(Get-FailureFocusedExcerpt -StdoutPath $StdoutPath -StderrPath $StderrPath)
    }
    if ([string]::IsNullOrWhiteSpace($JsonPath)) { return $diag }
    if (-not (Test-Path -LiteralPath $JsonPath -PathType Leaf)) {
        $diag['jsonError'] = 'Vitest JSON report was not produced.'
        return $diag
    }
    try {
        $diag['jsonSha256'] = (Get-FileHash -LiteralPath $JsonPath -Algorithm SHA256).Hash.ToLowerInvariant()
        $report = Get-Content -LiteralPath $JsonPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        $files = @($report.testResults)
        $diag['testFiles'] = $files.Count
        $diag['passedTestFiles'] = @($files | Where-Object { [string]$_.status -eq 'passed' }).Count
        $diag['failedTestFiles'] = @($files | Where-Object { [string]$_.status -eq 'failed' }).Count
        $diag['tests'] = [int]$report.numTotalTests
        $diag['passed'] = [int]$report.numPassedTests
        $diag['failed'] = [int]$report.numFailedTests
        $diag['skipped'] = ([int]$report.numPendingTests + [int]$report.numTodoTests)
        $failed = [Collections.Generic.List[object]]::new()
        foreach ($file in @($report.testResults)) {
            $fileStatus = [string]$file.status
            $filePath = [string]$file.name
            $foundFailed = $false
            foreach ($test in @($file.assertionResults)) {
                if ([string]$test.status -ne 'failed') { continue }
                $foundFailed = $true
                $messages = @($test.failureMessages | ForEach-Object { [string]$_ })
                $detail = Get-SafeDiagnosticText -Text (($messages | Select-Object -First 1) -join "`n") -MaxLength 1200
                $failed.Add([ordered]@{
                    file=$filePath; fullName=[string]$test.fullName; title=[string]$test.title; message=$detail
                })
            }
            if ($fileStatus -eq 'failed' -and -not $foundFailed) {
                $failed.Add([ordered]@{
                    file=$filePath; fullName='(file failure)'; title=''
                    message=(Get-SafeDiagnosticText -Text ([string]$file.message) -MaxLength 1200)
                })
            }
        }
        $diag['failedTests'] = $failed.ToArray()
    } catch {
        $diag['jsonError'] = 'Vitest JSON report unreadable; see full stdout/stderr evidence.'
    }
    return $diag
}

function Invoke-Recorded {
    param([string]$Name,[string]$Executable,[string[]]$Arguments,[string]$JUnitPath,[string]$VitestJsonPath)
    Set-ValidationOperation $Name
    Write-Information ('[ACC-01-ORG] START ' + $script:activeStage + '/' + $Name) -InformationAction Continue
    $stdout = Join-Path $out ($Name + '.stdout.txt')
    $stderr = Join-Path $out ($Name + '.stderr.txt')
    $started = [DateTimeOffset]::UtcNow.ToString('o')
    & $Executable @Arguments 1>$stdout 2>$stderr
    $nativeExit = $LASTEXITCODE
    $ended = [DateTimeOffset]::UtcNow.ToString('o')
    $pytestDiag = $null
    if (-not [string]::IsNullOrWhiteSpace($JUnitPath)) {
        $pytestDiag = Get-PytestDiagnostics -JUnitPath $JUnitPath -StdoutPath $stdout -StderrPath $stderr
    }
    $vitestDiag = $null
    if (-not [string]::IsNullOrWhiteSpace($VitestJsonPath)) {
        $vitestDiag = Get-VitestDiagnostics -JsonPath $VitestJsonPath -StdoutPath $stdout -StderrPath $stderr
    }
    $item = [ordered]@{
        name=$Name; stage=$script:activeStage; substage=$Name; interactive=$false
        startedUtc=$started; endedUtc=$ended
        exitCode=$nativeExit
        stdout=[ordered]@{
            path=[IO.Path]::GetFileName($stdout); fullPath=$stdout
            bytes=(Get-Item -LiteralPath $stdout).Length
            sha256=(Get-FileHash -LiteralPath $stdout -Algorithm SHA256).Hash.ToLowerInvariant()
        }
        stderr=[ordered]@{
            path=[IO.Path]::GetFileName($stderr); fullPath=$stderr
            bytes=(Get-Item -LiteralPath $stderr).Length
            sha256=(Get-FileHash -LiteralPath $stderr -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    if ($null -ne $pytestDiag) { $item['pytest'] = $pytestDiag }
    if ($null -ne $vitestDiag) { $item['vitest'] = $vitestDiag }
    $script:results.Add($item)
    if ($nativeExit -ne 0) {
        $script:failedSubstage = $Name
        $script:failedExitCode = $nativeExit
        Write-Information ('[ACC-01-ORG] FAILED ' + $script:activeStage + '/' + $Name + ' (exit ' + $nativeExit + ')') -InformationAction Continue
        if ($null -ne $pytestDiag) {
            if ($null -ne $pytestDiag.tests) {
                Write-Information ('[ACC-01-ORG] Test totals: total=' + $pytestDiag.tests + ' passed=' + $pytestDiag.passed + ' failed=' + $pytestDiag.failed + ' errors=' + $pytestDiag.errors + ' skipped=' + $pytestDiag.skipped) -InformationAction Continue
            }
            foreach ($failedTest in @($pytestDiag.failedTests)) {
                Write-Information ('[ACC-01-ORG] Failed test: ' + $failedTest.test) -InformationAction Continue
            }
        }
        if ($null -ne $vitestDiag) {
            if ($null -ne $vitestDiag.tests) {
                Write-Information ('[ACC-01-ORG] Test totals: total=' + $vitestDiag.tests + ' passed=' + $vitestDiag.passed + ' failed=' + $vitestDiag.failed + ' skipped=' + $vitestDiag.skipped + '; files total=' + $vitestDiag.testFiles + ' passed=' + $vitestDiag.passedTestFiles) -InformationAction Continue
            }
            foreach ($failedTest in @($vitestDiag.failedTests)) {
                Write-Information ('[ACC-01-ORG] Failed test: ' + $failedTest.file + ' > ' + $failedTest.fullName) -InformationAction Continue
            }
        }
        Write-Information ('[ACC-01-ORG] Stdout: ' + $stdout) -InformationAction Continue
        Write-Information ('[ACC-01-ORG] Stderr: ' + $stderr) -InformationAction Continue
        if ($null -ne $pytestDiag -and -not [string]::IsNullOrWhiteSpace($pytestDiag.excerpt)) {
            Write-Information '[ACC-01-ORG] Bounded sanitized diagnostic excerpt:' -InformationAction Continue
            Write-Information $pytestDiag.excerpt -InformationAction Continue
        } elseif ($null -ne $vitestDiag -and -not [string]::IsNullOrWhiteSpace($vitestDiag.excerpt)) {
            Write-Information '[ACC-01-ORG] Bounded sanitized diagnostic excerpt:' -InformationAction Continue
            Write-Information $vitestDiag.excerpt -InformationAction Continue
        } else {
            $excerpt = Get-SafeDiagnosticExcerpt -StdoutPath $stdout -StderrPath $stderr
            if (-not [string]::IsNullOrWhiteSpace($excerpt)) {
                Write-Information '[ACC-01-ORG] Bounded sanitized diagnostic excerpt:' -InformationAction Continue
                Write-Information $excerpt -InformationAction Continue
            }
        }
        throw ('Owner command failed: ' + $Name)
    }
    Write-Information ('[ACC-01-ORG] PASSED ' + $script:activeStage + '/' + $Name + ' (exit 0)') -InformationAction Continue
    if ($null -ne $pytestDiag -and $null -ne $pytestDiag.tests) {
        Write-Information ('[ACC-01-ORG] Test totals: total=' + $pytestDiag.tests + ' passed=' + $pytestDiag.passed + ' failed=' + $pytestDiag.failed + ' errors=' + $pytestDiag.errors + ' skipped=' + $pytestDiag.skipped) -InformationAction Continue
    }
    if ($null -ne $vitestDiag -and $null -ne $vitestDiag.tests) {
        Write-Information ('[ACC-01-ORG] Test totals: total=' + $vitestDiag.tests + ' passed=' + $vitestDiag.passed + ' failed=' + $vitestDiag.failed + ' skipped=' + $vitestDiag.skipped + '; files total=' + $vitestDiag.testFiles + ' passed=' + $vitestDiag.passedTestFiles + ' failed=' + $vitestDiag.failedTestFiles) -InformationAction Continue
    }
}

function Invoke-Interactive {
    param([string]$Name,[string]$Executable,[string[]]$Arguments)
    Write-Output ('[ACC-01-ORG] START ' + $script:activeStage + '/' + $Name)
    $started = [DateTimeOffset]::UtcNow.ToString('o')
    & $Executable @Arguments
    $nativeExit = $LASTEXITCODE
    $script:results.Add([ordered]@{
        name=$Name; stage=$script:activeStage; substage=$Name; interactive=$true
        startedUtc=$started; endedUtc=[DateTimeOffset]::UtcNow.ToString('o')
        exitCode=$nativeExit
        capture='Foreground interactive console; prompts/passwords never captured or logged'
    })
    if ($nativeExit -ne 0) {
        $script:failedSubstage = $Name
        $script:failedExitCode = $nativeExit
        Write-Output ('[ACC-01-ORG] FAILED ' + $script:activeStage + '/' + $Name + ' (exit ' + $nativeExit + ')')
        throw ('Owner interactive command failed: ' + $Name)
    }
    Write-Output ('[ACC-01-ORG] PASSED ' + $script:activeStage + '/' + $Name + ' (exit 0)')
}

function Get-SourceManifestHash {
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw 'ACC-01-ORG source manifest missing.' }
    return (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Assert-SourceIntegrity {
    $record = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($null -eq $record -or -not $record.changedFiles -or @($record.changedFiles).Count -eq 0) {
        throw 'ACC-01-ORG source manifest has no changed files.'
    }
    foreach ($row in $record.changedFiles) {
        $path = Join-Path $root $row.path
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.afterSha256) {
            throw ('ACC-01-ORG candidate source changed: ' + $row.path)
        }
    }
    if ($record.preservedFiles) {
        foreach ($row in $record.preservedFiles) {
            $path = Join-Path $root $row.path
            if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
                (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.sha256) {
                throw ('Preserved historical source changed: ' + $row.path)
            }
        }
    }
    $migrations = Get-Content -LiteralPath $migrationManifestPath -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($migrations.profile -cne 'acc01-demo-v1') { throw 'ACC-01 migration source profile changed.' }
    foreach ($row in $migrations.files) {
        $path = Join-Path $root $row.path
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.sha256) {
            throw ('Historical/current migration source identity changed: ' + $row.path)
        }
    }
    return (Get-SourceManifestHash)
}

function Read-OwnerConfig {
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path) -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw 'Explicit existing Owner config file is required for live stages.'
    }
    $map = [ordered]@{}
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
        $text = $line.Trim()
        if (-not $text -or $text.StartsWith('#')) { continue }
        $index = $text.IndexOf('=')
        if ($index -lt 1) { throw 'Invalid Owner config line.' }
        $key = $text.Substring(0, $index).Trim()
        $value = $text.Substring($index + 1).Trim()
        if ($key -cnotmatch '^[A-Z][A-Z0-9_]*$' -or $map.Contains($key) -or
            [string]::IsNullOrWhiteSpace($value) -or $value -match '[\x00-\x1f]') {
            throw 'Invalid or duplicate Owner config key/value.'
        }
        $map[$key] = $value
    }
    foreach ($key in $ownerConfigNames) {
        if (-not $map.Contains($key)) { throw ('Missing Owner config key: ' + $key) }
    }
    if ($map['NEXUS_DEMO_TASK_ID'] -cnotmatch '^acc01-[a-f0-9]{32}$') { throw 'Task-owned ACC-01 ID required.' }
    if ($map['NEXUS_DEMO_CLUSTER_ID'] -cnotmatch '^[0-9]+$' -or
        $map['NEXUS_DEMO_CLUSTER_ID'] -eq '7720300443366457382') {
        throw 'Task-owned non-retained cluster id required.'
    }
    if ($map['NEXUS_DEMO_INITIAL_ADMIN'] -cnotmatch '^[a-z][a-z0-9._-]{0,127}$' -or
        $map['NEXUS_DEMO_OPERATOR'] -cnotmatch '^[a-z][a-z0-9._-]{0,127}$' -or
        $map['NEXUS_DEMO_INITIAL_ADMIN'] -eq $map['NEXUS_DEMO_OPERATOR']) {
        throw 'Distinct synthetic principal identifiers required.'
    }
    foreach ($key in @('NEXUS_NODE_IMAGE','NEXUS_PYTHON_IMAGE')) {
        if ($map[$key] -notmatch '^[^\s@]+@sha256:[a-f0-9]{64}$') { throw ('Reviewed digest image required: ' + $key) }
    }
    if ($map['NEXUS_POSTGRES_IMAGE'] -notmatch '^(?:docker\.io/library/)?postgres(?::[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}$') {
        throw 'Reviewed PostgreSQL digest image required.'
    }
    if ($map['NEXUS_DEMO_APP_IMAGE'] -notmatch '^acc01-demo-app:[A-Za-z0-9._-]+$' -or
        $map['NEXUS_DEMO_MIGRATOR_IMAGE'] -notmatch '^acc01-demo-migrator:[A-Za-z0-9._-]+$') {
        throw 'Explicit task-local image tags required.'
    }
    foreach ($key in @('NEXUS_ACC01_SECRETS_DIR','NEXUS_ACC01_CONFIG_DIR','NEXUS_ACC01_EVIDENCE_DIR')) {
        $value = $map[$key]
        if (-not [IO.Path]::IsPathRooted($value)) { throw ('Absolute external path required: ' + $key) }
        $full = [IO.Path]::GetFullPath($value)
        if ($full -ieq $root -or $full.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw ('External non-repository path required: ' + $key)
        }
    }
    $secrets = [IO.Path]::GetFullPath($map['NEXUS_ACC01_SECRETS_DIR'])
    if (-not (Test-Path -LiteralPath $secrets -PathType Container)) { throw 'Owner secrets directory missing.' }
    foreach ($file in @('provisioner_password','identity_password','management_password','operator_password')) {
        $item = Get-Item -LiteralPath (Join-Path $secrets $file) -Force
        if ($item.PSIsContainer -or (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) -or
            $item.Length -lt 24 -or $item.Length -gt 256) {
            throw ('Protected synthetic secret file invalid: ' + $file)
        }
    }
    return $map
}

function Set-OwnerEnvironment {
    param($Map,[string]$Cluster)
    foreach ($key in $ownerConfigNames) {
        $value = if ($key -eq 'NEXUS_DEMO_CLUSTER_ID') { $Cluster } else { [string]$Map[$key] }
        [Environment]::SetEnvironmentVariable($key, $value, 'Process')
    }
}

function Resolve-Cluster {
    param($Map)
    if ([string]$Map['NEXUS_DEMO_CLUSTER_ID'] -ne '0') { return [string]$Map['NEXUS_DEMO_CLUSTER_ID'] }
    $attPath = Join-Path ([IO.Path]::GetFullPath($Map['NEXUS_ACC01_CONFIG_DIR'])) 'attestation.json'
    if (-not (Test-Path -LiteralPath $attPath -PathType Leaf)) { throw 'Existing attestation file missing.' }
    $att = Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($att.profile -ne 'acc01-demo-v1' -or $att.taskId -ne $Map['NEXUS_DEMO_TASK_ID'] -or
        $att.productionAllowed -ne $false -or ([string]$att.clusterId) -cnotmatch '^[0-9]+$' -or
        [string]$att.clusterId -eq '7720300443366457382') {
        throw 'Task attestation does not match Owner config.'
    }
    return [string]$att.clusterId
}

function Write-ComposeEnv {
    param([string]$Path,$Map,[string]$Cluster,[string]$Fingerprint)
    $lines = foreach ($key in $ownerConfigNames) {
        $value = if ($key -eq 'NEXUS_DEMO_CLUSTER_ID') { $Cluster } else { [string]$Map[$key] }
        ($key + '=' + $value)
    }
    $lines += ('NEXUS_RUNTIME_FINGERPRINT=' + $Fingerprint)
    [IO.File]::WriteAllText($Path, (($lines -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
}

function Assert-RuntimeFingerprint {
    param($Value)
    Set-ValidationOperation 'fingerprint-validation'
    if ($Value -is [Collections.IDictionary]) {
        $keys = @($Value.Keys)
    } elseif ($Value -is [pscustomobject]) {
        $keys = @($Value.PSObject.Properties.Name)
    } else { throw 'Runtime fingerprint return shape invalid.' }
    if ($keys.Count -ne 3 -or
        @($keys | Where-Object { $_ -notin @('schemaVersion','fingerprint','inputs') }).Count -ne 0 -or
        $Value.schemaVersion -cne 'acc01-runtime-inputs-v1' -or
        $Value.fingerprint -isnot [string] -or $Value.fingerprint -cnotmatch '^[a-f0-9]{64}$' -or
        ($Value.inputs -isnot [int] -and $Value.inputs -isnot [long]) -or $Value.inputs -lt 1) {
        throw 'Runtime fingerprint return shape invalid.'
    }
}

function Get-RuntimeFingerprint {
    if ($null -ne $script:state.runtime) {
        Set-ValidationOperation 'fingerprint-validation'
        if ($script:state.runtime -isnot [Collections.IDictionary]) {
            throw 'Cached runtime fingerprint return type invalid.'
        }
        Assert-RuntimeFingerprint $script:state.runtime
        $env:NEXUS_RUNTIME_FINGERPRINT = [string]$script:state.runtime.fingerprint
        return $script:state.runtime
    }
    Set-ValidationOperation 'fingerprint-interpreter'
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    Invoke-Recorded 'runtime-fingerprint' $Python @(
        '-B',(Join-Path $root 'scripts\acc01_runtime_fingerprint.py'),'--root',$root
    )
    Set-ValidationOperation 'fingerprint-evidence-read'
    $stdout = Join-Path $out 'runtime-fingerprint.stdout.txt'
    $info = Get-Content -LiteralPath $stdout -Raw | ConvertFrom-Json -ErrorAction Stop
    Assert-RuntimeFingerprint $info
    $script:state.runtime = [ordered]@{
        schemaVersion='acc01-runtime-inputs-v1'; fingerprint=[string]$info.fingerprint; inputs=[int]$info.inputs
    }
    $env:NEXUS_RUNTIME_FINGERPRINT = [string]$info.fingerprint
    return $script:state.runtime
}

function Invoke-DockerCapture {
    param([string[]]$Arguments)
    $output = @(& docker @Arguments 2>$null)
    if ($LASTEXITCODE -ne 0) {
        $script:failedExitCode = $LASTEXITCODE
        throw 'Docker read-only inspection failed.'
    }
    foreach ($line in $output) {
        if ($line -isnot [string]) { throw 'Docker inspection output type rejected.' }
        if (-not [string]::IsNullOrWhiteSpace($line)) { $line }
    }
}

function Get-ImageFacts {
    param([string]$Image)
    Set-ValidationOperation 'runtime-image-inspect'
    try {
        $lines = @(Invoke-DockerCapture @('image','inspect','--format','{{index .Config.Labels "eaag.acc01.runtime.fingerprint"}}|{{.Id}}',$Image))
    } catch { return $null }
    if ($lines.Count -ne 1 -or $lines[0] -isnot [string]) { return $null }
    $parts = $lines[0].Trim() -split '\|',2
    if (@($parts).Count -ne 2 -or $parts[0] -cnotmatch '^[a-f0-9]{64}$' -or $parts[1] -cnotmatch '^sha256:[a-f0-9]{64}$') { return $null }
    return [ordered]@{ fingerprint=[string]$parts[0]; imageId=[string]$parts[1] }
}

function Get-TaskPostgresId {
    param([string]$Task)
    Set-ValidationOperation 'task-postgres-list'
    $ids = @(Invoke-DockerCapture @(
        'ps','--no-trunc','--filter',('label=com.docker.compose.project=' + $Task),
        '--filter','label=com.docker.compose.service=postgres','--filter','status=running','-q'
    ) | Where-Object { $_ })
    if (@($ids).Count -ne 1 -or $ids[0].Trim() -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Single running task-owned PostgreSQL container required.'
    }
    $id = $ids[0].Trim()
    Set-ValidationOperation 'task-postgres-inspect'
    $state = @(& docker inspect --format '{{.State.Running}}|{{.State.Health.Status}}|{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}|{{index .Config.Labels "eaag.scope"}}' $id 2>$null)
    if ($LASTEXITCODE -ne 0) {
        $script:failedExitCode = $LASTEXITCODE
        throw 'PostgreSQL inspection failed.'
    }
    if (@($state).Count -lt 1) { throw 'PostgreSQL inspection failed.' }
    $p = $state[0].Trim() -split '\|',5
    if (@($p).Count -ne 5 -or $p[0] -cne 'true' -or $p[1] -cne 'healthy' -or $p[2] -cne $Task -or
        $p[3] -cne 'postgres' -or $p[4] -cne 'acc01-durable-postgresql') {
        throw 'Task-owned PostgreSQL identity/ownership/health invalid.'
    }
    return $id
}

function Get-TaskAppFacts {
    param([string]$Task)
    Set-ValidationOperation 'runtime-app-discovery'
    $ids = @(Invoke-DockerCapture @(
        'ps','--no-trunc','--filter',('label=com.docker.compose.project=' + $Task),
        '--filter','label=com.docker.compose.service=app','--filter','status=running','-q'
    ) | Where-Object { $_ })
    if (@($ids).Count -ne 1 -or $ids[0] -isnot [string] -or
        $ids[0].Trim() -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Runtime application discovery rejected.'
    }
    $id = $ids[0].Trim()
    Set-ValidationOperation 'runtime-app-inspection'
    $raw = @(Invoke-DockerCapture @('inspect','--format','{{.State.Running}}|{{.Config.Image}}|{{.Image}}|{{index .Config.Labels "eaag.acc01.runtime.fingerprint"}}|{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}',$id))
    if ($raw.Count -ne 1 -or $raw[0] -isnot [string]) { throw 'Runtime application inspection shape rejected.' }
    $p = $raw[0].Trim() -split '\|',6
    if (@($p).Count -ne 6) { throw 'Runtime application inspection shape rejected.' }
    return [ordered]@{ id=$id; running=[string]$p[0]; image=[string]$p[1]; imageId=[string]$p[2]; fingerprint=[string]$p[3]; project=[string]$p[4]; service=[string]$p[5] }
}

function Get-AppReadiness {
    $ProgressPreference = 'SilentlyContinue'
    # Fixed scalar metadata only. Never copy a response/exception/command object.
    $script:readinessMetadata = [ordered]@{
        httpCount=0; httpType='None'; statusProperty=$false; statusType='None'; status=0
        helperCount=0; helperType='None'; fieldsValid=$false; readyBoolean=$false
        reasonValid=$false; consistent=$false; webCommand='Other'
    }
    try {
        $command = Get-Command Invoke-WebRequest -ErrorAction Stop
        if ($command.CommandType -eq 'Cmdlet' -and $command.Source -ceq 'Microsoft.PowerShell.Utility') {
            $script:readinessMetadata.webCommand = 'UtilityCmdlet'
        }
        # Explicitly bypass all ambient proxies; never follow readiness redirects.
        $responses = @(Invoke-WebRequest -NoProxy -UseBasicParsing -TimeoutSec 3 `
            -MaximumRedirection 0 -SkipHttpErrorCheck -ErrorAction Stop `
            -Uri 'http://127.0.0.1:8765/api/v1/health/ready')
        $script:readinessMetadata.httpCount = [Math]::Min($responses.Count, 1000)
        if ($responses.Count -ne 1) {
            return [ordered]@{ready=$false; reason='shape'; status=0; failure='http-cardinality'}
        }
        $response = $responses[0]
        $script:readinessMetadata.httpType = if ($null -ne $response -and
            $response.GetType().FullName -ceq 'Microsoft.PowerShell.Commands.BasicHtmlWebResponseObject'
        ) { 'BasicHtmlWebResponseObject' } elseif ($response -is [pscustomobject]) { 'PSCustomObject' } else { 'Other' }
        if ($null -eq $response -or $null -eq $response.PSObject.Properties['StatusCode']) {
            return [ordered]@{ready=$false; reason='shape'; status=0; failure='http-status-property'}
        }
        $script:readinessMetadata.statusProperty = $true
        $rawStatus = $response.StatusCode
        $statusType = if ($rawStatus -is [int]) { 'Int32' } elseif (
            $rawStatus -is [System.Net.HttpStatusCode]
        ) { 'HttpStatusCode' } else { 'Other' }
        $script:readinessMetadata.statusType = $statusType
        if ($statusType -ceq 'Other') {
            return [ordered]@{ready=$false; reason='shape'; status=0; failure='http-status-type'}
        }
        $status = [int]$rawStatus
        if ($status -lt 100 -or $status -gt 599) {
            return [ordered]@{ready=$false; reason='shape'; status=0; failure='http-status-type'}
        }
        $script:readinessMetadata.status = $status
        return [ordered]@{ready=($status -eq 200); reason='status'; status=$status}
    } catch {
        # Do not serialize exception text, URLs, response bodies, headers or proxy settings.
        return [ordered]@{ready=$false; reason='exception'; status=0}
    }
}

function Test-AppReady {
    $values = @(Get-AppReadiness)
    if ($values.Count -ne 1 -or $values[0] -isnot [Collections.IDictionary]) { return $false }
    return ($values[0]['ready'] -is [bool] -and $values[0]['ready'] -and
        $values[0]['reason'] -ceq 'status' -and $values[0]['status'] -eq 200)
}

function Assert-AppReady {
    $values = @(Get-AppReadiness)
    if ($null -eq $script:readinessMetadata) { $script:readinessMetadata = [ordered]@{} }
    $script:readinessMetadata['helperCount'] = [Math]::Min($values.Count, 1000)
    $script:readinessMetadata['helperType'] = if ($values.Count -eq 1 -and
        $values[0] -is [Collections.IDictionary]) { 'IDictionary' } else { 'Other' }
    Set-ValidationOperation 'runtime-ready-helper-cardinality'
    if ($values.Count -ne 1) { throw 'Readiness helper cardinality rejected.' }
    Set-ValidationOperation 'runtime-ready-helper-type'
    if ($values[0] -isnot [Collections.IDictionary]) {
        throw 'Readiness helper type rejected.'
    }
    $value = $values[0]
    if ($null -eq $script:readinessMetadata) {
        $script:readinessMetadata = [ordered]@{}
    }
    $script:readinessMetadata['helperCount'] = [Math]::Min($values.Count, 1000)
    $script:readinessMetadata['helperType'] = 'IDictionary'
    Set-ValidationOperation 'runtime-ready-fields'
    foreach ($key in @('ready','reason','status')) {
        if (-not $value.Contains($key)) { throw 'Readiness dictionary field missing.' }
    }
    if ($value['status'] -isnot [int] -or $value['status'] -lt 0 -or $value['status'] -gt 599) {
        throw 'Readiness dictionary status rejected.'
    }
    $script:readinessMetadata['fieldsValid'] = $true
    Set-ValidationOperation 'runtime-ready-boolean'
    if ($value['ready'] -isnot [bool]) { throw 'Readiness Boolean rejected.' }
    $script:readinessMetadata['readyBoolean'] = $true
    Set-ValidationOperation 'runtime-ready-reason'
    if ($value['reason'] -isnot [string] -or $value['reason'] -cnotin @('exception','status','shape')) {
        throw 'Readiness reason rejected.'
    }
    $script:readinessMetadata['reasonValid'] = $true
    Set-ValidationOperation 'runtime-ready-inconsistent'
    if (($value['reason'] -ceq 'status' -and (
            $value['status'] -lt 100 -or
            $value['ready'] -ne ($value['status'] -eq 200))) -or
        ($value['reason'] -cne 'status' -and ($value['ready'] -or $value['status'] -ne 0))) {
        throw 'Runtime readiness evidence inconsistent.'
    }
    if (-not $value['ready']) {
        if ($value['reason'] -ceq 'shape') {
            Set-ValidationOperation 'runtime-ready-fields'
            if (-not $value.Contains('failure') -or $value['failure'] -cnotin @(
                'http-cardinality','http-status-property','http-status-type'
            )) { throw 'Readiness failure code rejected.' }
            Set-ValidationOperation ('runtime-ready-' + $value['failure'])
        } elseif ($value['reason'] -ceq 'exception') {
            Set-ValidationOperation 'runtime-ready-http-exception'
        } else {
            Set-ValidationOperation 'runtime-ready-http-status'
        }
        throw 'Runtime readiness rejected.'
    }
    Set-ValidationOperation 'runtime-ready-inconsistent'
    if ($value['reason'] -cne 'status' -or $value['status'] -ne 200) {
        throw 'Runtime readiness evidence inconsistent.'
    }
    $script:readinessMetadata['consistent'] = $true
    Set-ValidationOperation 'runtime-app-guard-complete'
}

function Wait-AppReady {
    Set-ValidationOperation 'runtime-readiness'
    $deadline = [DateTime]::UtcNow.AddSeconds(60)
    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-AppReady) { return }
        Start-Sleep -Seconds 1
    }
    Assert-AppReady
}

function Wait-PostgresHealthy {
    $deadline = [DateTime]::UtcNow.AddSeconds(90)
    while ([DateTime]::UtcNow -lt $deadline) {
        $ids = @(Invoke-DockerCapture @('ps','-q','--filter',('label=com.docker.compose.project=' + $script:state.cfg['NEXUS_DEMO_TASK_ID']),'--filter','label=com.docker.compose.service=postgres') | Where-Object { $_ })
        if (@($ids).Count -eq 1) {
            $health = @(& docker inspect --format '{{.State.Health.Status}}' $ids[0].Trim() 2>$null)
            if ($LASTEXITCODE -eq 0 -and @($health).Count -ge 1 -and $health[0].Trim() -eq 'healthy') { return }
        }
        Start-Sleep -Seconds 1
    }
    throw 'PostgreSQL health check timed out.'
}

function Use-OwnerEnvironment {
    param($Map)
    Set-ValidationOperation 'cluster-resolution'
    $cluster = Resolve-Cluster $Map
    $script:state.cfg = $Map; $script:state.cluster = $cluster
    $runtimeResult = @(Get-RuntimeFingerprint)
    Set-ValidationOperation 'fingerprint-validation'
    if ($runtimeResult.Count -ne 1) { throw 'Runtime fingerprint return cardinality invalid.' }
    $runtime = $runtimeResult[0]
    Assert-RuntimeFingerprint $runtime
    Set-ValidationOperation 'compose-environment-write'
    $writerOutput = @(Write-ComposeEnv (Join-Path $out 'compose.env') $Map $cluster $runtime.fingerprint)
    if ($writerOutput.Count -ne 0) { throw 'Compose writer returned unexpected success output.' }
    $script:state.composeEnv = Join-Path $out 'compose.env'
    Set-ValidationOperation 'owner-environment-install'
    $installerOutput = @(Set-OwnerEnvironment $Map $cluster)
    if ($installerOutput.Count -ne 0) { throw 'Environment installer returned unexpected success output.' }
    $env:NEXUS_RUNTIME_FINGERPRINT = $runtime.fingerprint
    foreach ($name in @('COMPOSE_PROJECT_NAME','COMPOSE_FILE','COMPOSE_PROFILES','COMPOSE_ENV_FILES')) {
        Remove-Item -Path ('Env:' + $name) -ErrorAction SilentlyContinue
    }
    Set-ValidationOperation 'compose-argument-validation'
    $arguments = @('compose','--env-file',$script:state.composeEnv,'-f',$composePath)
    if ($arguments.Count -ne 5 -or @($arguments | Where-Object {
        $_ -isnot [string] -or [string]::IsNullOrWhiteSpace($_)
    }).Count -ne 0) { throw 'Compose argument return shape invalid.' }
    return $arguments
}

function Get-ReadOnlyLedger {
    param([string]$PostgresId,[string]$Task,[string]$Cluster,[string]$ExpectedRevision = 'acc01_005')
    Set-ValidationOperation 'runtime-ledger-verification'
    $runner = @'
export PGPASSWORD="$(cat /run/secrets/provisioner_password)"
export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=5000 -c lock_timeout=1500"
exec psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 55489 -U acc01_provisioner -d eaag_acc01_demo
'@
    $sql = "SELECT current_database()||'|'||(SELECT system_identifier::text FROM pg_control_system())||'|'||(SELECT version_num FROM s02_migrations.alembic_version)||'|'||(SELECT task_id FROM acc01_target.installation WHERE task_id='$Task');"
    $raw = @($sql | & docker exec -i $PostgresId sh -c $runner 2>$null)
    if ($LASTEXITCODE -ne 0) {
        $script:failedExitCode = $LASTEXITCODE
        throw 'Read-only database ledger verification failed.'
    }
    $parts = (($raw -join "`n").Trim()) -split '\|',4
    if (@($parts).Count -ne 4 -or $parts[0] -cne 'eaag_acc01_demo' -or
        $parts[1] -cne $Cluster -or $parts[2] -cne $ExpectedRevision -or $parts[3] -cne $Task) {
        throw 'Existing database identity, cluster or required revision verification failed.'
    }
    return [ordered]@{ database=$parts[0]; clusterId=$parts[1]; revision=$parts[2]; taskId=$parts[3] }
}

function Assert-ProbeEvidence {
    param([string]$Path,[string]$Mode)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw 'Sanitized probe evidence file missing.' }
    try { $evidence = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json -ErrorAction Stop }
    catch { throw 'Sanitized probe evidence unreadable.' }
    if ($null -eq $evidence -or $evidence.schemaVersion -ne 'acc01-probe-evidence-v1' -or
        $evidence.mode -ne $Mode -or $evidence.status -ne 'passed' -or
        $null -eq $evidence.summary -or [int]$evidence.summary.failed -ne 0 -or
        [int]$evidence.summary.total -lt 1) {
        throw 'Sanitized probe evidence failed status verification.'
    }
    return $evidence
}

function Invoke-SourceContracts {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'SourceContracts'
    Write-Output ('[ACC-01-ORG] START ' + $script:activeStage + '/source-integrity')
    $manifestHash = Assert-SourceIntegrity
    $script:results.Add([ordered]@{
        name='source-integrity'; stage=$script:activeStage; substage='source-integrity'; exitCode=0
        manifestSha256=$manifestHash; preservationVerified=$true
    })
    Write-Output ('[ACC-01-ORG] PASSED ' + $script:activeStage + '/source-integrity (exit 0)')
    $pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
    Invoke-Recorded 'powershell-orchestration-regression' $pwsh @(
        '-NoProfile','-File',(Join-Path $root 'tests\fp005\acc01-org-orchestration.tests.ps1')
    )
    Invoke-Recorded 'powershell-runtime-guard-regression' $pwsh @(
        '-NoProfile','-File',(Join-Path $root 'tests\fp005\acc01-runtime-guard.tests.ps1')
    )
    $newTests = @(
        'tests/fp005/test_acc01_org_domain.py','tests/fp005/test_acc01_org_memory.py',
        'tests/fp005/test_acc01_org_http.py','tests/fp005/test_acc01_org_sql.py',
        'tests/fp005/test_acc01_org_probe.py','tests/fp005/test_acc01_org_h01.py',
        'tests/fp005/test_acc01_org_r09.py',
        'tests/fp005/test_ux_r02_reference_data.py','tests/fp005/test_ux_r02_discovery.py',
        'tests/fp005/test_ux_r02_postgresql.py','tests/fp005/test_ux_r02_boundaries.py',
        'tests/fp005/test_ux_r03_creation_response.py',
        'tests/fp005/test_isolated_validation.py'
    )
    $domainJunit = Join-Path $out 'domain-backend-tests.junit.xml'
    Invoke-Recorded 'domain-backend-tests' $Python -Arguments (@(
        '-B','-m','pytest','-q','-p','no:cacheprovider',
        ('--junitxml=' + $domainJunit)
    ) + $newTests) -JUnitPath $domainJunit
    $regression = @(
        'tests/fp005/test_acc01_composition.py','tests/fp005/test_acc01_console.py',
        'tests/fp005/test_acc01_deployment.py','tests/fp005/test_acc01_management_http.py',
        'tests/fp005/test_http_management.py','tests/fp005/test_wire_management.py',
        'tests/fp005/test_memory_integration.py','tests/fp005/test_resource_primitives.py',
        'tests/fp005/test_resource_unit_of_work.py','tests/fp005/test_management_context_sql.py',
        'tests/fp005/test_initial_administration_sql.py','tests/fp005/test_s06_management_runtime.py',
        'tests/fp005/test_s06_management_execution_source.py','tests/fp005/test_s05_audit_persistence.py',
        'tests/fp005/test_s06_audit_interoperability.py','tests/fp005/test_acc01_owner_validation_environment.py',
        'tests/fp005/test_acc01_bootstrap_diagnostics.py','tests/fp005/test_acc01_durable_probe.py',
        'tests/fp005/test_acc01_runtime_integrity.py','tests/fp005/test_acc01_membership_upgrade.py',
        'tests/architecture'
    )
    $regressionJunit = Join-Path $out 'acc01-regression-tests.junit.xml'
    Invoke-Recorded 'acc01-regression-tests' $Python -Arguments (@(
        '-B','-m','pytest','-q','-p','no:cacheprovider',
        ('--junitxml=' + $regressionJunit)
    ) + $regression) -JUnitPath $regressionJunit
    $foundationRel = 'docs/acc01-org-foundation-' + [Guid]::NewGuid().ToString('N') + '.json'
    $foundationPath = Join-Path $root $foundationRel
    try {
        Invoke-Recorded 'api-openapi-jsonschema-validation' $Python @(
            '-B','scripts/validate_foundation.py','--require-jsonschema',
            '--require-openapi','--output',$foundationRel
        )
        if (-not (Test-Path -LiteralPath $foundationPath -PathType Leaf)) { throw 'Foundation validation report missing.' }
        $foundation = Get-Content -LiteralPath $foundationPath -Raw | ConvertFrom-Json -ErrorAction Stop
        Copy-Item -LiteralPath $foundationPath -Destination (Join-Path $out 'foundation.json') -Force
        if ($foundation.passed -ne $true -or @($foundation.errors).Count -ne 0) {
            throw 'Foundation JSON Schema/OpenAPI validation did not pass.'
        }
    } finally {
        if (Test-Path -LiteralPath $foundationPath -PathType Leaf) {
            Remove-Item -LiteralPath $foundationPath -Force
        }
    }
    Write-JsonExclusive (Join-Path $out 'source-validation.json') ([ordered]@{
        schemaVersion='acc01-org-source-validation-v1'
        status='passed'
        candidateDeltaSha256=$manifestHash
        productionAllowed=$false
        results=@($script:results | Where-Object { $_.stage -eq 'SourceContracts' })
    })
}

function Invoke-MemoryHTTP {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'MemoryHTTP'
    $memoryJunit = Join-Path $out 'memory-http-tests.junit.xml'
    Invoke-Recorded 'memory-http-tests' $Python -Arguments @(
        '-B','-m','pytest','-q','-p','no:cacheprovider',
        ('--junitxml=' + $memoryJunit),
        'tests/fp005/test_acc01_org_domain.py','tests/fp005/test_acc01_org_memory.py',
        'tests/fp005/test_acc01_org_http.py','tests/fp005/test_acc01_org_h01.py',
        'tests/fp005/test_acc01_management_http.py',
        'tests/fp005/test_http_management.py','tests/fp005/test_wire_management.py',
        'tests/fp005/test_memory_integration.py'
    ) -JUnitPath $memoryJunit
}

function Invoke-Console {
    $script:activeStage = 'Console'
    $pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
    foreach ($task in @('typecheck','test','build')) {
        if ($task -eq 'test' -and (Test-Path -LiteralPath $nodeWrapper -PathType Leaf)) {
            $vitestJson = Join-Path $out 'console-test.json'
            Invoke-Recorded 'console-test' $pwsh @(
                '-NoProfile','-File',$nodeWrapper,'-Task','test','-TestJsonReport',$vitestJson
            ) -VitestJsonPath $vitestJson
        } else {
            Invoke-Recorded ('console-' + $task) $pwsh @('-NoProfile','-File',$nodeWrapper,'-Task',$task)
        }
    }
}

function Invoke-Fresh {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'Fresh'
    $cfg = Read-OwnerConfig $ConfigFile
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    if ($TaskId -and $TaskId -cne $task) { throw 'TaskId does not match Owner config.' }
    $script:state.cfg = $cfg
    $clusterPlaceholder = [string]$cfg['NEXUS_DEMO_CLUSTER_ID']
    $runtime = Get-RuntimeFingerprint
    Write-ComposeEnv (Join-Path $out 'compose.env') $cfg $clusterPlaceholder $runtime.fingerprint
    $script:state.composeEnv = Join-Path $out 'compose.env'
    Set-OwnerEnvironment $cfg $clusterPlaceholder
    $env:NEXUS_RUNTIME_FINGERPRINT = $runtime.fingerprint
    $composeArgs = @('compose','--env-file',$script:state.composeEnv,'-f',$composePath)
    foreach ($port in @(8765,55489)) {
        $client = [Net.Sockets.TcpClient]::new()
        try {
            $wait = $client.ConnectAsync('127.0.0.1',$port)
            if ($wait.Wait(400) -and $client.Connected) { throw ('Required loopback port is in use: ' + $port) }
        } catch {
            if ($_.Exception.Message -like '*Required loopback port*') { throw }
        } finally { $client.Dispose() }
    }
    $containers = @(Invoke-DockerCapture @('ps','-aq','--filter',('label=com.docker.compose.project=' + $task)) | Where-Object { $_ })
    if (@($containers).Count -ne 0) { throw 'Task project already has containers; fresh task required.' }
    $volume = $task + '_postgres_data'
    if (@(Invoke-DockerCapture @('volume','ls','--filter',('name=^' + $volume + '$'),'-q')).Count -ne 0) {
        throw 'Task volume already exists; fresh task required.'
    }
    $evidence = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    if (-not (Test-Path -LiteralPath $evidence -PathType Container)) { $null = New-Item -ItemType Directory -Path $evidence }
    if (@(Get-ChildItem -LiteralPath $evidence -Force).Count -ne 0) { throw 'Fresh empty external evidence directory required.' }
    $configDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_CONFIG_DIR'])
    if (-not (Test-Path -LiteralPath $configDir -PathType Container)) { throw 'Attestation config directory missing.' }
    $attestation = Join-Path $configDir 'attestation.json'
    if (Test-Path -LiteralPath $attestation) { throw 'Fresh attestation output path required.' }
    Invoke-Recorded 'fresh-compose-config' 'docker' ($composeArgs + @('--profile','migrate','--profile','bootstrap','config','--quiet'))
    Invoke-Recorded 'fresh-build' 'docker' ($composeArgs + @('--profile','migrate','--profile','bootstrap','build','app','migrate'))
    $image = Get-ImageFacts ([string]$cfg['NEXUS_DEMO_APP_IMAGE'])
    if ($null -eq $image -or $image.fingerprint -cne $runtime.fingerprint) { throw 'Fresh application image fingerprint mismatch.' }
    Invoke-Recorded 'fresh-postgres-up' 'docker' ($composeArgs + @('up','-d','postgres'))
    Wait-PostgresHealthy
    Invoke-Recorded 'fresh-attestation' $Python @(
        '-B',(Join-Path $root 'scripts\acc01_attest_target.py'),'--task-id',$task,'--output',$attestation
    )
    $att = Get-Content -LiteralPath $attestation -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($att.profile -ne 'acc01-demo-v1' -or $att.taskId -ne $task -or $att.productionAllowed -ne $false -or
        ([string]$att.clusterId) -notmatch '^[0-9]+$' -or [string]$att.clusterId -eq '7720300443366457382' -or
        $att.dockerOwnershipVerified -ne $true -or $att.volumeOwnershipVerified -ne $true) {
        throw 'Fresh attestation identity invalid.'
    }
    $script:state.cluster = [string]$att.clusterId
    Write-ComposeEnv $script:state.composeEnv $cfg $script:state.cluster $runtime.fingerprint
    Set-OwnerEnvironment $cfg $script:state.cluster
    $composeArgs = @('compose','--env-file',$script:state.composeEnv,'-f',$composePath)
    Invoke-Recorded 'fresh-migrate' 'docker' ($composeArgs + @('--profile','migrate','run','--rm','migrate'))
    if (-not (Test-Path -LiteralPath (Join-Path $evidence 'install.json') -PathType Leaf)) {
        throw 'Fresh guarded installation evidence missing.'
    }
    Invoke-Interactive 'fresh-bootstrap' 'docker' ($composeArgs + @('--profile','bootstrap','run','--rm','bootstrap'))
    Invoke-Recorded 'fresh-app-up' 'docker' ($composeArgs + @('up','--no-build','-d','app'))
    Wait-AppReady
}

function Assert-RunningApplication {
    param($Map,[string[]]$ComposeArgs)
    $runtimeValues = @(Get-RuntimeFingerprint)
    Set-ValidationOperation 'runtime-app-fingerprint-shape'
    if ($runtimeValues.Count -ne 1) { throw 'Runtime fingerprint cardinality rejected.' }
    $runtime = $runtimeValues[0]
    Assert-RuntimeFingerprint $runtime
    $task = [string]$Map['NEXUS_DEMO_TASK_ID']
    $imageRef = [string]$Map['NEXUS_DEMO_APP_IMAGE']
    $images = @(Get-ImageFacts $imageRef)
    Set-ValidationOperation 'runtime-app-image-shape'
    if ($images.Count -ne 1 -or $images[0] -isnot [Collections.IDictionary]) {
        throw 'Runtime image evidence shape rejected.'
    }
    $image = $images[0]
    Set-ValidationOperation 'runtime-app-fingerprint'
    if ($image['fingerprint'] -cne $runtime.fingerprint) { throw 'Runtime image fingerprint rejected.' }
    $apps = @(Get-TaskAppFacts $task)
    Set-ValidationOperation 'runtime-app-facts-shape'
    if ($apps.Count -ne 1 -or $apps[0] -isnot [Collections.IDictionary]) {
        throw 'Runtime application evidence shape rejected.'
    }
    $app = $apps[0]
    foreach ($condition in @(
        @('runtime-app-running', ($app['running'] -ceq 'true')),
        @('runtime-app-image-reference', ($app['image'] -ceq $imageRef)),
        @('runtime-app-image-id', ($app['imageId'] -cmatch '^sha256:[a-f0-9]{64}$' -and $app['imageId'] -ceq $image['imageId'])),
        @('runtime-app-fingerprint', ($app['fingerprint'] -ceq $runtime.fingerprint)),
        @('runtime-app-project', ($app['project'] -ceq $task)),
        @('runtime-app-service', ($app['service'] -ceq 'app'))
    )) {
        Set-ValidationOperation $condition[0]
        if (-not $condition[1]) { throw 'Running application does not match required runtime fingerprint.' }
    }
    Assert-AppReady
    Set-ValidationOperation 'runtime-app-integrity-result'
    return [ordered]@{
        schemaVersion='acc01-org-runtime-integrity-v1'
        expectedFingerprint=$runtime.fingerprint
        actualFingerprint=$app.fingerprint
        imageFingerprint=$image.fingerprint
        imageId=$image.imageId
        containerId=$app.id
        inputs=$runtime.inputs
    }
}

function Ensure-Runtime {
    param($Map,[string[]]$ComposeArgs)
    $runtime = Get-RuntimeFingerprint
    $task = [string]$Map['NEXUS_DEMO_TASK_ID']
    $imageRef = [string]$Map['NEXUS_DEMO_APP_IMAGE']
    $image = Get-ImageFacts $imageRef
    $built = $false
    if ($null -eq $image -or $image.fingerprint -cne $runtime.fingerprint) {
        Invoke-Recorded 'runtime-build-app' 'docker' ($ComposeArgs + @('--profile','bootstrap','build','app'))
        $image = Get-ImageFacts $imageRef
        if ($null -eq $image -or $image.fingerprint -cne $runtime.fingerprint) { throw 'Built application image runtime fingerprint mismatch.' }
        $built = $true
    }
    # Discovery rejection permits Runtime's existing repair path only. Acceptance
    # callers never catch it or recreate resources to bypass a failed guard.
    try { $app = Get-TaskAppFacts $task } catch { $app = $null }
    if (-not $built -and $null -ne $app -and $app.fingerprint -ceq $runtime.fingerprint -and
        $app.image -ceq $imageRef -and $app.imageId -ceq $image.imageId -and $app.running -ceq 'true' -and (Test-AppReady)) {
        return Assert-RunningApplication $Map $ComposeArgs
    }
    Invoke-Recorded 'runtime-recreate-app' 'docker' ($ComposeArgs + @('up','--no-build','--force-recreate','--no-deps','-d','app'))
    Wait-AppReady
    return Assert-RunningApplication $Map $ComposeArgs
}

function Invoke-Upgrade {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'Upgrade'
    $cfg = Read-OwnerConfig $ConfigFile
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    if ([string]::IsNullOrWhiteSpace($TaskId) -or $TaskId -cnotmatch '^acc01-[a-f0-9]{32}$' -or $TaskId -cne $task) {
        throw 'Upgrade requires TaskId matching the validated Owner config.'
    }
    $cluster = Resolve-Cluster $cfg
    $script:state.cfg = $cfg; $script:state.cluster = $cluster
    $evidenceDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    $installPath = Join-Path $evidenceDir 'install.json'
    if (-not (Test-Path -LiteralPath $installPath -PathType Leaf)) { throw 'Existing guarded installation evidence is missing.' }
    $install = Get-Content -LiteralPath $installPath -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($install.profile -ne 'acc01-demo-v1' -or $install.taskId -ne $task -or $install.productionAllowed -ne $false -or
        -not (@($install.historicalSourceRevisions) -contains 'fp005_008')) {
        throw 'Existing installation evidence does not match the task database.'
    }
    $configDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_CONFIG_DIR'])
    $attPath = Join-Path $configDir 'attestation.json'
    if (-not (Test-Path -LiteralPath $attPath -PathType Leaf)) { throw 'Existing task attestation is missing.' }
    $postgresBefore = Get-TaskPostgresId $task
    # R09 read-only checks share the existing Upgrade stage and its Owner guards.
    # Validate the actual container/image/volume against the existing attestation.
    $att = Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json -ErrorAction Stop
    $facts = @(Invoke-DockerCapture @('inspect','--format','{{.Id}}|{{.Image}}|{{.Config.Image}}|{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}',$postgresBefore))
    $volume = $task + '_postgres_data'
    $volumeFacts = @(Invoke-DockerCapture @('volume','inspect','--format','{{.Name}}|{{index .Labels "eaag.scope"}}|{{index .Labels "com.docker.compose.project"}}',$volume))
    if ($facts.Count -ne 1 -or $facts[0].Trim() -cne ($postgresBefore + '|' + $att.postgresImageId + '|' + $att.postgresImageReference + '|' + $volume) -or
        $att.postgresContainerId -cne $postgresBefore -or $att.clusterId -cne $cluster -or
        $att.taskId -cne $task -or $att.volumeName -cne $volume -or
        $att.dockerOwnershipVerified -ne $true -or $att.volumeOwnershipVerified -ne $true -or
        $volumeFacts.Count -ne 1 -or $volumeFacts[0].Trim() -cne ($volume + '|acc01-durable-postgresql|' + $task)) {
        throw 'R09 existing target container/image/volume attestation mismatch.'
    }
    $pgRegression = Join-Path $root 'scripts\acc01_org_pg_regression.py'
    $pgBefore = Join-Path $out 'r09-postgresql-before.json'
    $pgArgs = @(
        '-B',$pgRegression,'--confirm','VERIFY-ACC01-ORG-R09-TASK-OWNED-DEMO',
        '--attestation',$attPath,
        '--secrets',([IO.Path]::GetFullPath($cfg['NEXUS_ACC01_SECRETS_DIR']))
    )
    Invoke-Recorded 'r09-postgresql-before' $Python ($pgArgs + @('--mode','before','--output',$pgBefore))
    $upgradeEvidence = Join-Path $out 'acc01-org-upgrade.json'
    if (Test-Path -LiteralPath $upgradeEvidence) { throw 'Fresh upgrade evidence path required.' }
    Invoke-Recorded 'acc01-org-additive-upgrade' $Python @(
        '-B',(Join-Path $root 'scripts\acc01_org_upgrade.py'),
        '--confirm','UPGRADE-ACC01-ORG-TASK-OWNED-DEMO',
        '--attestation',$attPath,
        '--secrets',([IO.Path]::GetFullPath($cfg['NEXUS_ACC01_SECRETS_DIR'])),
        '--output',$upgradeEvidence
    )
    $postgresAfter = Get-TaskPostgresId $task
    if ($postgresAfter -cne $postgresBefore) { throw 'PostgreSQL container changed unexpectedly during additive upgrade.' }
    $upgrade = Get-Content -LiteralPath $upgradeEvidence -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($upgrade.revision -cne 'acc01_004' -or $upgrade.taskId -cne $task -or
        $upgrade.clusterId -cne $cluster -or $upgrade.productionAllowed -ne $false) {
        throw 'ACC-01-ORG upgrade evidence identity verification failed.'
    }
    $ledger = Get-ReadOnlyLedger $postgresAfter $task $cluster 'acc01_004'
    if ($upgrade.fromRevision -cne 'acc01_002' -or
        @($upgrade.upgradeSources).Count -ne 2 -or
        $upgrade.upgradeSources[0].path -cne 'deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql' -or
        $upgrade.upgradeSources[1].path -cne 'deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql') {
        throw 'R09 requires both additive migrations from the verified acc01_002 predecessor.'
    }
    Invoke-Recorded 'r09-postgresql-after' $Python ($pgArgs + @(
        '--mode','after','--baseline',$pgBefore,'--output',(Join-Path $out 'r09-postgresql-after.json')
    ))
    Write-JsonExclusive (Join-Path $out 'upgrade-verification.json') ([ordered]@{
        schemaVersion='acc01-org-upgrade-verification-v1'
        status='passed'; taskId=$task; clusterId=$cluster; revision=$ledger.revision
        postgresContainerPreserved=$true; productionAllowed=$false
    })
}

function Invoke-R02Upgrade {
    param([switch]$VerifyOnly)
    $script:activeStage = if ($VerifyOnly) { 'R02Parity' } else { 'R02Upgrade' }
    Assert-SourceIntegrity | Out-Null
    if ([string]::IsNullOrWhiteSpace($IsolatedEvidence) -or
        $IsolatedEvidenceSha256 -cnotmatch '^[a-f0-9]{64}$') {
        throw 'VAL-AD-001 requires sealed isolated evidence and its exact SHA-256 before retained structural verification/migration.'
    }
    $cfg = Read-OwnerConfig $ConfigFile
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    if ([string]::IsNullOrWhiteSpace($TaskId) -or $TaskId -cne $task) {
        throw 'R02 upgrade requires TaskId matching the validated Owner config.'
    }
    $cluster = Resolve-Cluster $cfg
    $attPath = Join-Path ([IO.Path]::GetFullPath($cfg['NEXUS_ACC01_CONFIG_DIR'])) 'attestation.json'
    $att = Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json -ErrorAction Stop
    $postgres = Get-TaskPostgresId $task
    $volume = $task + '_postgres_data'
    $facts = @(Invoke-DockerCapture @('inspect','--format','{{.Id}}|{{.Image}}|{{.Config.Image}}|{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}',$postgres))
    $volumes = @(Invoke-DockerCapture @('volume','inspect','--format','{{.Name}}|{{index .Labels "eaag.scope"}}|{{index .Labels "com.docker.compose.project"}}',$volume))
    if ($facts.Count -ne 1 -or $facts[0].Trim() -cne ($postgres + '|' + $att.postgresImageId + '|' + $att.postgresImageReference + '|' + $volume) -or
        $att.postgresContainerId -cne $postgres -or $att.clusterId -cne $cluster -or
        $att.taskId -cne $task -or $att.volumeName -cne $volume -or
        $att.dockerOwnershipVerified -ne $true -or $att.volumeOwnershipVerified -ne $true -or
        $volumes.Count -ne 1 -or $volumes[0].Trim() -cne ($volume + '|acc01-durable-postgresql|' + $task)) {
        throw 'R02 existing task container/image/volume attestation mismatch.'
    }
    $predecessor = if ($VerifyOnly) { 'acc01_005' } else { 'acc01_004' }
    $null = Get-ReadOnlyLedger $postgres $task $cluster $predecessor
    $r02Args = @(
        '-B',(Join-Path $root 'scripts\acc01_r02_structural_migration.py'),
        '--owner-run','--confirm','STRUCTURAL-ACC01-R02-NO-FIXTURES',
        '--isolated-evidence',$IsolatedEvidence,'--evidence-sha256',$IsolatedEvidenceSha256,
        '--attestation',$attPath,'--secrets',([IO.Path]::GetFullPath($cfg['NEXUS_ACC01_SECRETS_DIR'])),
        '--output',(Join-Path $out $(if ($VerifyOnly) { 'r02-parity.json' } else { 'r02-upgrade.json' }))
    )
    if ($VerifyOnly) { $r02Args += '--verify-only' }
    Invoke-Recorded 'r02-additive-upgrade' $Python $r02Args
    if ((Get-TaskPostgresId $task) -cne $postgres) { throw 'PostgreSQL container changed during R02 upgrade.' }
    $null = Get-ReadOnlyLedger $postgres $task $cluster 'acc01_005'
}

function Invoke-Runtime {
    $script:activeStage = 'Runtime'
    Set-ValidationOperation 'runtime-config-load'
    $cfg = Read-OwnerConfig $ConfigFile
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    Set-ValidationOperation 'runtime-task-validation'
    if ([string]::IsNullOrWhiteSpace($TaskId) -or $TaskId -cnotmatch '^acc01-[a-f0-9]{32}$' -or $TaskId -cne $task) {
        throw 'Runtime requires TaskId matching the validated Owner config.'
    }
    $composeArgs = Use-OwnerEnvironment $cfg
    $postgresBefore = Get-TaskPostgresId $task
    # Confirm the existing upgraded target before any application build/recreate.
    $null = Get-ReadOnlyLedger $postgresBefore $task $script:state.cluster
    $volume = $task + '_postgres_data'
    Set-ValidationOperation 'runtime-volume-inspect'
    $volumeBefore = @(Invoke-DockerCapture @('volume','inspect','--format','{{.Name}}|{{index .Labels "eaag.scope"}}|{{index .Labels "com.docker.compose.project"}}',$volume))
    if (@($volumeBefore).Count -ne 1 -or $volumeBefore[0].Trim() -cne ($volume + '|acc01-durable-postgresql|' + $task)) {
        throw 'Existing task-owned volume verification failed.'
    }
    Invoke-Recorded 'runtime-compose-config' 'docker' ($composeArgs + @('--profile','migrate','--profile','bootstrap','config','--quiet'))
    $verified = Ensure-Runtime $cfg $composeArgs
    $runtime = Get-RuntimeFingerprint
    $postgresAfter = Get-TaskPostgresId $task
    Set-ValidationOperation 'runtime-postgres-preservation'
    if ($postgresAfter -cne $postgresBefore) { throw 'PostgreSQL container changed during runtime deployment.' }
    $ledger = Get-ReadOnlyLedger $postgresAfter $task $script:state.cluster
    Set-ValidationOperation 'runtime-health-verification'
    $live = Invoke-WebRequest -NoProxy -UseBasicParsing -TimeoutSec 5 -Uri 'http://127.0.0.1:8765/api/v1/health/live'
    $ready = Invoke-WebRequest -NoProxy -UseBasicParsing -TimeoutSec 5 -Uri 'http://127.0.0.1:8765/api/v1/health/ready'
    if ($live.StatusCode -ne 200 -or $ready.StatusCode -ne 200) { throw 'Application liveness/readiness verification failed.' }
    $script:state.runtime = $runtime
    Set-ValidationOperation 'runtime-evidence-write'
    Write-JsonExclusive (Join-Path $out 'runtime-deployment.json') ([ordered]@{
        schemaVersion='acc01-org-runtime-deploy-v1'
        status='DEPLOYED_PENDING_OWNER_BROWSER_ACCEPTANCE'
        taskId=$task; clusterId=$script:state.cluster; database=$ledger.database; revision=$ledger.revision
        postgresContainerId=$postgresAfter; postgresVolume=$volume
        runtime=$verified; productionAllowed=$false; memoryFallbackEnabled=$false
    })
}

function Invoke-DurableHTTP {
    param([switch]$ReadinessOnly)
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'DurableHTTP'
    $cfg = Read-OwnerConfig $ConfigFile
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    if ($ReadinessOnly) {
        Assert-SourceIntegrity | Out-Null
        if ($TaskId -cne $task) { throw 'Read-only readiness TaskId must match Owner config.' }
    }
    $composeArgs = Use-OwnerEnvironment $cfg
    $integrity = Assert-RunningApplication $cfg $composeArgs
    if ($ReadinessOnly) {
        Write-JsonExclusive (Join-Path $out 'full-context-readiness.json') ([ordered]@{
            schemaVersion='acc01-full-context-readiness-v1'; status='passed'
            candidateDeltaSha256=(Get-SourceManifestHash)
            runtimeIntegrity=$integrity; readiness=$script:readinessMetadata
            context='DurableHTTP'; journeyExecuted=$false; productionAllowed=$false
        })
        return
    }
    $evidenceDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    $checkpoint = Join-Path $evidenceDir 'acc01-org-hierarchy-checkpoint.json'
    if (Test-Path -LiteralPath $checkpoint) { throw 'Fresh hierarchical journey checkpoint required.' }
    $evidencePath = Join-Path $out 'durable-hierarchy-journey.evidence.json'
    Invoke-Interactive 'durable-hierarchical-journey' $Python @(
        '-B',(Join-Path $root 'scripts\acc01_org_probe.py'),'journey',
        '--administrator-id',[string]$cfg['NEXUS_DEMO_INITIAL_ADMIN'],
        '--checkpoint',$checkpoint,'--evidence',$evidencePath
    )
    Assert-ProbeEvidence -Path $evidencePath -Mode 'journey' | Out-Null
    $script:probeEvidence.Add($evidencePath)
    $state = Get-Content -LiteralPath $checkpoint -Raw | ConvertFrom-Json -ErrorAction Stop
    $persisted = Assert-HierarchyPersistence (Get-TaskPostgresId $task) $task $script:state.cluster $state ([string]$cfg['NEXUS_DEMO_INITIAL_ADMIN'])
    Write-JsonExclusive (Join-Path $out 'r09-durable-provisioning.json') $persisted
}

function Assert-HierarchyPersistence {
    param([string]$PostgresId,[string]$Task,[string]$Cluster,$State,[string]$InitialAdmin)
    foreach ($value in @($State.organizationId,$State.defaultWorkspaceId,$State.childWorkspaceId,$State.rootWorkspaceId,$InitialAdmin)) {
        if ($value -cnotmatch '^[a-z][a-z0-9._-]{0,127}$') { throw 'Checkpoint or initial administrator identifier invalid.' }
    }
    $runner = @'
export PGPASSWORD="$(cat /run/secrets/provisioner_password)"
export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=5000 -c lock_timeout=1500"
exec psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 55489 -U acc01_provisioner -d eaag_acc01_demo
'@
    $child = $State.childWorkspaceId
    $root = $State.rootWorkspaceId
    $org = $State.organizationId
    $sql = -join @(
        "SELECT json_build_object("
        "'organizationId',(SELECT organization_id FROM organization.workspaces WHERE workspace_id='" + $child + "'),"
        "'parentWorkspaceId',(SELECT parent_workspace_id FROM organization.workspaces WHERE workspace_id='" + $child + "'),"
        "'defaultWorkspaceId',(SELECT workspace_id FROM organization.workspaces WHERE workspace_id='" + $State.defaultWorkspaceId + "'),"
        "'revision',(SELECT version_num FROM s02_migrations.alembic_version),"
        "'taskId',(SELECT task_id FROM acc01_target.installation WHERE task_id='" + $Task + "' AND cluster_id='" + $Cluster + "'),"
        "'initialAdminWorkspaceMemberships',(SELECT count(*) FROM organization.workspace_memberships m WHERE m.organization_id='" + $org + "' AND m.workspace_id IN ('" + $child + "','" + $root + "') AND m.principal_id='" + $InitialAdmin + "' AND m.status='active'),"
        "'initialAdminSelfRoles',(SELECT count(*) FROM governance.roles r WHERE r.organization_id='" + $org + "' AND r.workspace_id IN ('" + $child + "','" + $root + "') AND r.scope_type='workspace' AND r.name='Initial workspace administrator' AND (SELECT count(*) FROM governance.role_permissions rp WHERE rp.organization_id=r.organization_id AND rp.role_id=r.role_id)=4),"
        "'initialAdminSelfAssignments',(SELECT count(*) FROM governance.assignments a JOIN governance.roles r ON r.organization_id=a.organization_id AND r.role_id=a.role_id AND r.scope_type=a.scope_type AND r.workspace_id IS NOT DISTINCT FROM a.workspace_id WHERE a.organization_id='" + $org + "' AND a.workspace_id IN ('" + $child + "','" + $root + "') AND a.principal_id='" + $InitialAdmin + "' AND a.principal_type='human-user' AND a.scope_type='workspace' AND a.status='active' AND a.inheritance_scope='self' AND r.name='Initial workspace administrator'),"
        "'initialAdminExactPermissions',(SELECT count(*) FROM governance.role_permissions rp JOIN governance.roles r ON r.organization_id=rp.organization_id AND r.role_id=rp.role_id WHERE r.organization_id='" + $org + "' AND r.workspace_id IN ('" + $child + "','" + $root + "') AND r.name='Initial workspace administrator' AND rp.scope_type='workspace' AND rp.permission_id IN ('workspace.read','workspace.update','workspace.suspend','workspace.reactivate')),"
        "'pairedProvisioningAudit',(SELECT count(*) FROM audit.events c JOIN audit.events a ON a.request_id=c.request_id AND a.correlation_id=c.correlation_id AND a.action='workspace.initial-administration' AND a.outcome='succeeded' AND a.resource_id='" + $InitialAdmin + "' AND a.resource_kind='principal' JOIN audit.outbox co ON co.audit_event_id=c.audit_event_id JOIN audit.outbox ao ON ao.audit_event_id=a.audit_event_id WHERE c.action='workspace.create' AND c.outcome='succeeded' AND c.resource_kind='workspace' AND c.resource_id IN ('" + $child + "','" + $root + "')),"
        "'rejectedProvisioningRows',(SELECT count(*) FROM organization.workspaces WHERE organization_id='" + $org + "' AND name='R09 Rejected " + $Task + "'));"
    )
    $raw = @($sql | & docker exec -i $PostgresId sh -c $runner 2>$null)
    if ($LASTEXITCODE -ne 0) { throw 'Hierarchy persistence read-only verification failed.' }
    try { $value = (($raw -join "`n").Trim()) | ConvertFrom-Json -ErrorAction Stop }
    catch { throw 'Hierarchy persistence evidence unreadable.' }
    if ($value.organizationId -cne $State.organizationId -or
        $value.parentWorkspaceId -cne $State.defaultWorkspaceId -or
        $value.defaultWorkspaceId -cne $State.defaultWorkspaceId -or
        $value.revision -cne 'acc01_005' -or $value.taskId -cne $Task -or
        [int]$value.initialAdminWorkspaceMemberships -ne 2 -or
        [int]$value.initialAdminSelfRoles -ne 2 -or
        [int]$value.initialAdminSelfAssignments -ne 2 -or
        [int]$value.initialAdminExactPermissions -ne 8 -or
        [int]$value.pairedProvisioningAudit -ne 2 -or
        [int]$value.rejectedProvisioningRows -ne 0) {
        throw 'Persisted workspace hierarchy and initial-administration verification failed.'
    }
    return $value
}

function Invoke-Restart {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'Restart'
    $cfg = Read-OwnerConfig $ConfigFile
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    $composeArgs = Use-OwnerEnvironment $cfg
    Assert-RunningApplication $cfg $composeArgs | Out-Null
    $evidenceDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    $checkpointPath = Join-Path $evidenceDir 'acc01-org-hierarchy-checkpoint.json'
    if (-not (Test-Path -LiteralPath $checkpointPath -PathType Leaf)) {
        throw 'Hierarchical journey checkpoint missing; run DurableHTTP first.'
    }
    $checkpoint = Get-Content -LiteralPath $checkpointPath -Raw | ConvertFrom-Json -ErrorAction Stop
    $postgresId = Get-TaskPostgresId $task
    Invoke-Recorded 'restart-app' 'docker' ($composeArgs + @('restart','app'))
    Wait-AppReady
    Assert-RunningApplication $cfg $composeArgs | Out-Null
    $evidencePath = Join-Path $out 'durable-hierarchy-restart.evidence.json'
    Invoke-Interactive 'durable-hierarchy-restart' $Python @(
        '-B',(Join-Path $root 'scripts\acc01_org_probe.py'),'restart',
        '--administrator-id',[string]$cfg['NEXUS_DEMO_INITIAL_ADMIN'],
        '--checkpoint',$checkpointPath,'--evidence',$evidencePath
    )
    Assert-ProbeEvidence -Path $evidencePath -Mode 'restart' | Out-Null
    $script:probeEvidence.Add($evidencePath)
    $persisted = Assert-HierarchyPersistence $postgresId $task $script:state.cluster $checkpoint ([string]$cfg['NEXUS_DEMO_INITIAL_ADMIN'])
    # PostgreSQL outage must fail closed and then recover without deleting the task volume.
    $outageEvidence = Join-Path $out 'outage-fail-closed.evidence.json'
    $restored = $false
    try {
        Invoke-Recorded 'outage-stop-postgres' 'docker' @('stop',$postgresId)
        $deadline = [DateTime]::UtcNow.AddSeconds(20)
        while ([DateTime]::UtcNow -lt $deadline -and (Test-AppReady)) { Start-Sleep -Milliseconds 500 }
        if (Test-AppReady) { throw 'Application remained ready during PostgreSQL outage.' }
        Invoke-Recorded 'outage-probe' $Python @(
            '-B',(Join-Path $root 'scripts\acc01_durable_probe.py'),'unavailable','--evidence',$outageEvidence
        )
        Assert-ProbeEvidence -Path $outageEvidence -Mode 'unavailable' | Out-Null
        $script:probeEvidence.Add($outageEvidence)
    } finally {
        $ids = @(Invoke-DockerCapture @('ps','-aq','--filter',('label=com.docker.compose.project=' + $task),'--filter','label=com.docker.compose.service=postgres') | Where-Object { $_ })
        if (@($ids).Count -eq 1) {
            & docker start $ids[0].Trim() | Out-Null
            $restored = ($LASTEXITCODE -eq 0)
        }
        if ($restored) {
            Wait-PostgresHealthy
            Wait-AppReady
            Assert-RunningApplication $cfg $composeArgs | Out-Null
            $persisted = Assert-HierarchyPersistence $postgresId $task $script:state.cluster $checkpoint ([string]$cfg['NEXUS_DEMO_INITIAL_ADMIN'])
        }
    }
    if (-not $restored -or $persisted.revision -cne 'acc01_005') {
        throw 'PostgreSQL outage recovery was not verified.'
    }
    Write-JsonExclusive (Join-Path $out 'hierarchy-restart-persistence.json') ([ordered]@{
        schemaVersion='acc01-org-restart-persistence-v1'
        status='passed'; taskId=$task; clusterId=$script:state.cluster
        organizationId=$persisted.organizationId; childWorkspaceId=$checkpoint.childWorkspaceId
        childParentWorkspaceId=$persisted.parentWorkspaceId; revision=$persisted.revision
        initialAdminWorkspaceMemberships=[int]$persisted.initialAdminWorkspaceMemberships
        initialAdminSelfRoles=[int]$persisted.initialAdminSelfRoles
        initialAdminSelfAssignments=[int]$persisted.initialAdminSelfAssignments
        postgresContainerPreserved=$true; volumePreserved=$true; productionAllowed=$false
    })
}

function Invoke-Browser {
    $script:activeStage = 'Browser'
    $cfg = Read-OwnerConfig $ConfigFile
    $composeArgs = Use-OwnerEnvironment $cfg
    Assert-RunningApplication $cfg $composeArgs | Out-Null
    $checklist = @(
        'Open http://localhost:8765/login and sign in.',
        'Open /organizations; verify search, stored-status filter, server pagination and three-step Create Organization dialog.',
        'Verify /organizations/<id> tabs Overview, Workspaces, Settings and Lifecycle; rename/save and lifecycle confirmation are explicit.',
        'Hard reload /overview, /organizations, /organizations/<id>?tab=settings, /organizations/<id>/workspaces and a workspace detail.',
        'Verify Workspace Explorer lazy expand/collapse, flattened search results, root/child create dialogs with explicit initial administrator ID, and honest restricted/empty states.',
        'Create a root or child workspace with an authorized initial administrator; verify immediate authorized Workspace details, discovery and management actions, and safe rejection of non-member/unapproved principals without simulated principal discovery.',
        'Verify stored vs effective lifecycle and safe blocking after Organization/Workspace suspend/reactivate.',
        'Verify header management context switcher names, search, management-only statement and no implicit operational context activation.',
        'Verify English LTR, Persian RTL, light/dark themes, keyboard focus/Escape dialogs, no duplicate breadcrumbs/pagination.',
        'Verify unknown SPA route shows Not Found, API unknown path JSON 404, missing static asset HTTP 404.'
    )
    Write-JsonExclusive (Join-Path $out 'browser-acceptance-pending.json') ([ordered]@{
        schemaVersion='acc01-org-browser-acceptance-v1'
        status='PENDING_OWNER_BROWSER_ACCEPTANCE'
        checklist=$checklist
        productionAllowed=$false
        ownerAcceptanceGranted=$false
    })
    Write-Output '[ACC-01-ORG] Browser acceptance remains PENDING_OWNER_BROWSER_ACCEPTANCE; checklist written to evidence.'
}

function Invoke-All {
    Invoke-SourceContracts
    Invoke-MemoryHTTP
    Invoke-Console
    Invoke-Fresh
    Invoke-DurableHTTP
    Invoke-Restart
    Invoke-Browser
}

$failure = $null
$failureDiagnostic = $null
try {
    Push-Location $root
    $locationPushed = $true
    $env:PYTHONNOUSERSITE = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
    $env:PYTHONPATH = (@(
        'packages/domain/src','packages/application/src','packages/persistence/src',
        'packages/identity-adapters/src','packages/policy-engine/src',
        'apps/control-plane/src','scripts'
    ) | ForEach-Object { Join-Path $root $_ }) -join [IO.Path]::PathSeparator
    switch ($Stage) {
        'SourceContracts' { Invoke-SourceContracts }
        'MemoryHTTP' { Invoke-MemoryHTTP }
        'Console' { Invoke-Console }
        'Upgrade' { Invoke-SourceContracts; Invoke-Upgrade }
        'Fresh' { Invoke-SourceContracts; Invoke-Fresh }
        'Runtime' { Invoke-SourceContracts; Invoke-Runtime }
        'R02Upgrade' { Invoke-R02Upgrade }
        'R02Parity' { Invoke-R02Upgrade -VerifyOnly }
        'DurableHTTP' { Invoke-DurableHTTP }
        'Readiness' { Invoke-DurableHTTP -ReadinessOnly }
        'Restart' { Invoke-Restart }
        'Browser' { Invoke-Browser }
        'All' { Invoke-All }
    }
} catch {
    $failure = $_
    $failureDiagnostic = New-ValidationFailureDiagnostic $_
} finally {
    foreach ($name in $pathNames) {
        [Environment]::SetEnvironmentVariable($name, $beforeEnv[$name], 'Process')
    }
    try {
        $reportStatus = if ($null -eq $failure) { 'passed' } else { 'failed' }
        $failedStage = if ($null -eq $failure) { $null } else { $script:activeStage }
        $failedSubstage = if ($null -eq $failure) { $null } else { $script:failedSubstage }
        $failedExitCode = if ($null -eq $failure) { $null } else { $script:failedExitCode }
        $failedResult = $null
        if ($null -ne $failure -and $null -ne $failedSubstage) {
            $failedResult = @($script:results | Where-Object { $_.stage -eq $failedStage -and $_.name -eq $failedSubstage } | Select-Object -Last 1)
            if ($failedResult.Count -eq 0) { $failedResult = $null } else { $failedResult = $failedResult[0] }
        }
        $failedDiagnostics = $null
        if ($null -ne $failedResult) {
            $failedDiagnostics = [ordered]@{
                substage=$failedSubstage; exitCode=$failedExitCode
            }
            if ($failedResult.Contains('stdout')) {
                $failedDiagnostics['stdoutPath']=$failedResult.stdout.fullPath
                $failedDiagnostics['stderrPath']=$failedResult.stderr.fullPath
            }
            if ($failedResult.Contains('pytest')) {
                $p = $failedResult.pytest
                $failedDiagnostics['tests']=$p.tests
                $failedDiagnostics['passed']=$p.passed
                $failedDiagnostics['failed']=$p.failed
                $failedDiagnostics['errors']=$p.errors
                $failedDiagnostics['skipped']=$p.skipped
                $failedDiagnostics['junitPath']=$p.junitPath
                $failedDiagnostics['failedTests']=@($p.failedTests)
                $failedDiagnostics['excerpt']=$p.excerpt
            } elseif ($failedResult.Contains('vitest')) {
                $v = $failedResult.vitest
                $failedDiagnostics['tests']=$v.tests
                $failedDiagnostics['passed']=$v.passed
                $failedDiagnostics['failed']=$v.failed
                $failedDiagnostics['skipped']=$v.skipped
                $failedDiagnostics['testFiles']=$v.testFiles
                $failedDiagnostics['passedTestFiles']=$v.passedTestFiles
                $failedDiagnostics['failedTestFiles']=$v.failedTestFiles
                $failedDiagnostics['jsonPath']=$v.jsonPath
                $failedDiagnostics['jsonSha256']=$v.jsonSha256
                $failedDiagnostics['failedTests']=@($v.failedTests)
                $failedDiagnostics['excerpt']=$v.excerpt
            } elseif ($failedResult.Contains('stdout')) {
                $failedDiagnostics['excerpt']=(Get-SafeDiagnosticExcerpt -StdoutPath $failedResult.stdout.fullPath -StderrPath $failedResult.stderr.fullPath)
            } elseif ($failedResult.Contains('capture')) {
                $failedDiagnostics['capture']=$failedResult.capture
            }
        }
        if ($null -ne $failureDiagnostic) {
            if ($null -eq $failedDiagnostics) { $failedDiagnostics = [ordered]@{} }
            $failedDiagnostics['failure'] = $failureDiagnostic
        }
        $sanitizedFailure = if ($null -eq $failure) { $null } else { 'Owner stage failed closed; inspect stage stdout/stderr evidence and source without exposing secrets.' }
        if ($null -ne $failedDiagnostics -and $failedDiagnostics.Contains('excerpt') -and -not [string]::IsNullOrWhiteSpace($failedDiagnostics.excerpt)) {
            $sanitizedFailure = 'Failed substage ' + [string]$failedSubstage + ' (exit ' + [string]$failedExitCode + '). ' + $sanitizedFailure
        }
        $report = [ordered]@{
            schemaVersion='acc01-org-owner-validation-v1'
            requestedStage=$Stage
            status=$reportStatus
            failedStage=$failedStage
            failedSubstage=$failedSubstage
            failedExitCode=$failedExitCode
            evidenceDirectory=$out
            candidateDeltaSha256=(Get-SourceManifestHash)
            productionAllowed=$false
            results=@($script:results)
            probeEvidence=@($script:probeEvidence)
            failedDiagnostics=$failedDiagnostics
            failureContext=$failureDiagnostic
            readinessMetadata=$script:readinessMetadata
            sanitizedFailure=$sanitizedFailure
        }
        Write-JsonExclusive (Join-Path $out 'report.json') $report
    } catch {
        if ($null -eq $failure) { $failure = $_ }
    }
    if ($locationPushed) { Pop-Location }
}
if ($null -ne $failure) {
    $failedLabel = if ($script:failedSubstage) { $script:activeStage + '/' + $script:failedSubstage } else { $script:activeStage }
    $failedCode = if ($null -ne $script:failedExitCode) { [string]$script:failedExitCode } else { 'unknown' }
    Write-Output ('[ACC-01-ORG] Stage failed closed: ' + $failedLabel + ' (exit ' + $failedCode + '); evidence: ' + $out + '; report: ' + (Join-Path $out 'report.json'))
    if ($null -ne $failureDiagnostic) {
        Write-Information ('[ACC-01-ORG] Failure diagnostic: ' + ($failureDiagnostic | ConvertTo-Json -Compress)) -InformationAction Continue
    }
    throw ('ACC-01-ORG Owner validation failed closed at stage: ' + $failedLabel)
}
Write-Output ('[ACC-01-ORG] Stage completed: ' + $Stage + '; evidence: ' + $out + '; report: ' + (Join-Path $out 'report.json'))
