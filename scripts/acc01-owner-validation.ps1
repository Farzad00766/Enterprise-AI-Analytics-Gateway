# Owner-operated ACC-01 validation. Authoring this file is NOT execution evidence.
# Every stage is explicit; live operations run only on a fresh task-owned demo
# project and never reuse retained/final/capacity FP005 targets or delete volumes.
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('SourceContracts','MemoryHTTP','Console','Fresh','DurableHTTP','Restart','Continue','All')]
    [string]$Stage,
    [switch]$OwnerRun,
    [string]$ConfigFile,
    [string]$Python,
    [string]$TaskId,
    [switch]$RunBootstrap,
    [switch]$UpgradeMembership
)
$ErrorActionPreference = 'Stop'
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
Set-StrictMode -Version Latest
if (-not $OwnerRun) { throw 'Explicit OwnerRun is required; no stage executed.' }

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$rootPrefix = $root.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
function Get-OwnerConfigNames {
    return @(
        'NEXUS_DEMO_TASK_ID','NEXUS_DEMO_CLUSTER_ID','NEXUS_DEMO_INITIAL_ADMIN',
        'NEXUS_DEMO_OPERATOR','NEXUS_NODE_IMAGE','NEXUS_PYTHON_IMAGE',
        'NEXUS_POSTGRES_IMAGE','NEXUS_DEMO_APP_IMAGE','NEXUS_DEMO_MIGRATOR_IMAGE',
        'NEXUS_ACC01_SECRETS_DIR','NEXUS_ACC01_CONFIG_DIR','NEXUS_ACC01_EVIDENCE_DIR'
    )
}
$ownerConfigNames = Get-OwnerConfigNames
$composePath = Join-Path $root 'deployments\local\acc01\compose.yaml'
$snapshot = Join-Path $root 'docs\acc01-source-delta.json'
$nodeWrapper = Join-Path $root 'scripts\fp003-node.ps1'
$runtimeFingerprintVar = 'NEXUS_RUNTIME_FINGERPRINT'
if ([string]::IsNullOrWhiteSpace($Python)) {
    $Python = Join-Path $root '.venv-fp005\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $snapshot -PathType Leaf)) {
    throw 'ACC-01 source delta is missing; review the candidate first.'
}
if (-not (Test-Path -LiteralPath $composePath -PathType Leaf)) {
    throw 'ACC-01 Compose source is missing.'
}

$record = Get-Content -LiteralPath $snapshot -Raw | ConvertFrom-Json
if (-not $record.changedFiles -or @($record.changedFiles).Count -eq 0) {
    throw 'ACC-01 source delta has no changed files.'
}
foreach ($row in $record.changedFiles) {
    $path = Join-Path $root $row.path
    if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
        (Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant() -cne $row.afterSha256) {
        throw ('Candidate source changed: ' + $row.path)
    }
}

$out = Join-Path $env:LOCALAPPDATA ('Temp\opencode\acc01-validation-' + [Guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $out) { throw 'Fresh evidence directory required.' }
$null = [IO.Directory]::CreateDirectory($out)
$beforeEnv = @{}
$composeControlNames = @('COMPOSE_PROJECT_NAME','COMPOSE_FILE','COMPOSE_PROFILES','COMPOSE_ENV_FILES')
$names = @((@(
    'PYTHONPATH','PYTHONHOME','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE',
    $runtimeFingerprintVar
) + $composeControlNames + $ownerConfigNames) | Select-Object -Unique)
foreach ($name in $names) { $beforeEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$results = [Collections.Generic.List[object]]::new()
$probeEvidence = [Collections.Generic.List[string]]::new()
$script:runtimeFingerprint = $null
$script:runtimeEvidence = $null
$script:sourceValidationVerified = $false
$failure = $null
$activeStage = $Stage
$locationPushed = $false
$composeEnvPath = $null

function Invoke-Recorded {
    param([string]$Name,[string]$Executable,[string[]]$Arguments)
    $stdout = Join-Path $script:out ($Name + '.stdout.txt')
    $stderr = Join-Path $script:out ($Name + '.stderr.txt')
    $started = [DateTimeOffset]::UtcNow.ToString('o')
    & $Executable @Arguments 1>$stdout 2>$stderr
    $nativeExit = $LASTEXITCODE
    $script:results.Add([ordered]@{
        name=$Name; stage=$script:activeStage; interactive=$false
        startedUtc=$started; endedUtc=[DateTimeOffset]::UtcNow.ToString('o')
        exitCode=$nativeExit
        stdout=@{path=[IO.Path]::GetFileName($stdout);bytes=(Get-Item -LiteralPath $stdout).Length;sha256=(Get-FileHash -LiteralPath $stdout).Hash.ToLowerInvariant()}
        stderr=@{path=[IO.Path]::GetFileName($stderr);bytes=(Get-Item -LiteralPath $stderr).Length;sha256=(Get-FileHash -LiteralPath $stderr).Hash.ToLowerInvariant()}
        capture='PowerShell redirected text; not claimed byte-exact native streams'
    })
    if ($nativeExit -ne 0) { throw ('Owner command failed: ' + $Name) }
}

function Invoke-Interactive {
    param([string]$Name,[string]$Executable,[string[]]$Arguments)
    $started = [DateTimeOffset]::UtcNow.ToString('o')
    & $Executable @Arguments
    $nativeExit = $LASTEXITCODE
    $script:results.Add([ordered]@{
        name=$Name; stage=$script:activeStage; interactive=$true
        startedUtc=$started; endedUtc=[DateTimeOffset]::UtcNow.ToString('o')
        exitCode=$nativeExit
        capture='Foreground interactive console; prompts/passwords never captured or logged'
    })
    if ($nativeExit -ne 0) { throw ('Owner interactive command failed: ' + $Name) }
}

function Add-SkippedResult {
    param([string]$Name,[string]$Reason)
    $stamp = [DateTimeOffset]::UtcNow.ToString('o')
    $script:results.Add([ordered]@{
        name=$Name; stage=$script:activeStage; interactive=$false; skipped=$true
        reason=$Reason; startedUtc=$stamp; endedUtc=$stamp; exitCode=$null
    })
}

function Assert-ProbeEvidence {
    param([string]$Path,[string]$Mode)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw 'Sanitized probe evidence file missing.'
    }
    try {
        $evidence = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw 'Sanitized probe evidence unreadable.'
    }
    if ($null -eq $evidence -or
        $evidence.schemaVersion -ne 'acc01-probe-evidence-v1' -or
        $evidence.mode -ne $Mode -or
        $evidence.status -ne 'passed' -or
        $null -eq $evidence.summary -or
        [int]$evidence.summary.failed -ne 0 -or
        [int]$evidence.summary.total -lt 1) {
        throw 'Sanitized probe evidence failed status verification.'
    }
    return $evidence
}

function Invoke-Probe {
    param(
        [string]$Name,[string]$Mode,[string]$EvidencePath,
        [string]$AdminId='',[string]$Checkpoint=''
    )
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) {
        throw 'Owner-provisioned FP005 interpreter missing.'
    }
    if ([string]::IsNullOrWhiteSpace($EvidencePath) -or
        (Test-Path -LiteralPath $EvidencePath)) {
        throw 'Fresh sanitized probe evidence path required.'
    }
    $arguments = @(
        '-B',(Join-Path $script:root 'scripts\acc01_durable_probe.py'),$Mode
    )
    if ($Mode -ne 'unavailable') {
        if ([string]::IsNullOrWhiteSpace($AdminId) -or [string]::IsNullOrWhiteSpace($Checkpoint)) {
            throw 'Probe administrator and checkpoint arguments required.'
        }
        $arguments += @('--administrator-id',$AdminId,'--checkpoint',$Checkpoint)
    }
    $arguments += @('--evidence',$EvidencePath)
    $probeFailure = $null
    try {
        if ($Mode -eq 'unavailable') {
            Invoke-Recorded $Name $script:Python $arguments
        } else {
            Invoke-Interactive $Name $script:Python $arguments
        }
    } catch {
        $probeFailure = $_
    }
    $evidenceRecorded = $false
    if (Test-Path -LiteralPath $EvidencePath) {
        $item = Get-Item -LiteralPath $EvidencePath -Force -ErrorAction Stop
        if ($item.PSIsContainer -or
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            if ($null -eq $probeFailure) { throw 'Sanitized probe evidence file invalid.' }
        } else {
            $script:probeEvidence.Add($item.FullName)
            $evidenceRecorded = $true
        }
    }
    if ($null -ne $probeFailure) { throw $probeFailure }
    if (-not $evidenceRecorded) { throw 'Sanitized probe evidence file missing.' }
    Assert-ProbeEvidence -Path $EvidencePath -Mode $Mode | Out-Null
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
    $required = Get-OwnerConfigNames
    foreach ($key in $required) {
        if (-not $map.Contains($key)) { throw ('Missing Owner config key: ' + $key) }
    }
    if ($map['NEXUS_DEMO_TASK_ID'] -cnotmatch '^acc01-[a-f0-9]{32}$') { throw 'Fresh task-owned ACC-01 ID required.' }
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
        throw 'Reviewed Postgres digest reference required.'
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
        if ($item.PSIsContainer -or
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
            $item.Length -lt 24 -or $item.Length -gt 256) {
            throw ('Protected synthetic secret file invalid: ' + $file)
        }
    }
    return $map
}

function Set-OwnerConfigEnvironment {
    param($Map,[string]$ClusterOverride)
    $cluster = if ($PSBoundParameters.ContainsKey('ClusterOverride')) {
        $ClusterOverride
    } else {
        [string]$Map['NEXUS_DEMO_CLUSTER_ID']
    }
    if ($cluster -cnotmatch '^[0-9]+$' -or $cluster -eq '7720300443366457382') {
        throw 'Task-owned non-retained cluster id required.'
    }
    foreach ($key in (Get-OwnerConfigNames)) {
        if (-not $Map.Contains($key)) { throw ('Missing validated Owner config key: ' + $key) }
        $value = if ($key -eq 'NEXUS_DEMO_CLUSTER_ID') { $cluster } else { [string]$Map[$key] }
        if ([string]::IsNullOrWhiteSpace($value) -or $value -match '[\x00-\x1f]') {
            throw ('Invalid validated Owner config value: ' + $key)
        }
        # These are non-secret config values only; secret file contents are never read here.
        [Environment]::SetEnvironmentVariable($key, $value, 'Process')
    }
}

function Restore-OwnerEnvironment {
    param([hashtable]$Before,[string[]]$Names)
    foreach ($name in $Names) {
        [Environment]::SetEnvironmentVariable($name, $Before[$name], 'Process')
    }
}

function Resolve-OwnerConfigCluster {
    param($Map)
    $configured = [string]$Map['NEXUS_DEMO_CLUSTER_ID']
    if ($configured -ne '0') { return $configured }
    $attPath = Join-Path ([IO.Path]::GetFullPath($Map['NEXUS_ACC01_CONFIG_DIR'])) 'attestation.json'
    if (-not (Test-Path -LiteralPath $attPath -PathType Leaf)) {
        throw 'Fresh attestation file missing; run Fresh first.'
    }
    $att = Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json
    if ($att.profile -ne 'acc01-demo-v1' -or
        $att.taskId -ne $Map['NEXUS_DEMO_TASK_ID'] -or
        $att.productionAllowed -ne $false -or
        $att.dockerOwnershipVerified -ne $true -or
        $att.volumeOwnershipVerified -ne $true -or
        ([string]$att.clusterId) -cnotmatch '^[0-9]+$' -or
        [string]$att.clusterId -eq '7720300443366457382') {
        throw 'Task attestation does not match Owner config.'
    }
    return [string]$att.clusterId
}

function Get-CandidateManifestHash {
    if (-not (Test-Path -LiteralPath $script:snapshot -PathType Leaf)) {
        throw 'ACC-01 source delta is missing.'
    }
    return (Get-FileHash -LiteralPath $script:snapshot -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Write-JsonFileExclusive {
    param([string]$Path,$Object)
    $bytes = [Text.UTF8Encoding]::new($false).GetBytes((($Object | ConvertTo-Json -Depth 20) + "`n"))
    $stream = [IO.File]::Open(
        $Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None
    )
    try {
        $stream.Write($bytes,0,$bytes.Length)
        $stream.Flush($true)
    } finally {
        $stream.Dispose()
    }
}

function Assert-SourceValidationReport {
    param([string]$Path = (Join-Path $script:out 'source-validation.json'))
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw 'Source validation report missing.'
    }
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.PSIsContainer -or
        ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Source validation report invalid.'
    }
    try {
        $report = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw 'Source validation report unreadable.'
    }
    $currentCandidate = Get-CandidateManifestHash
    if ($null -eq $report -or
        $report.schemaVersion -ne 'acc01-source-validation-v1' -or
        $report.status -ne 'passed' -or
        [string]$report.candidateDeltaSha256 -cne $currentCandidate -or
        $null -eq $report.sourceContracts -or
        $report.sourceContracts.status -ne 'passed' -or
        [int]$report.sourceContracts.exitCode -ne 0 -or
        [int]$report.sourceContracts.tests -lt 1 -or
        [int]$report.sourceContracts.failures -ne 0 -or
        [int]$report.sourceContracts.errors -ne 0 -or
        $null -eq $report.foundation -or
        $report.foundation.status -ne 'passed' -or
        $report.foundation.passed -ne $true -or
        [int]$report.foundation.errors -ne 0) {
        throw 'Source validation report failed status or candidate identity verification.'
    }
    return $report
}

function Get-RuntimeFingerprint {
    if ($null -ne $script:runtimeFingerprint) { return $script:runtimeFingerprint }
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) {
        throw 'Owner-provisioned FP005 interpreter missing.'
    }
    Invoke-Recorded 'runtime-fingerprint' $script:Python @(
        '-B',(Join-Path $script:root 'scripts\acc01_runtime_fingerprint.py'),'--root',$script:root
    )
    try {
        $info = (Get-Content -LiteralPath (Join-Path $script:out 'runtime-fingerprint.stdout.txt') -Raw) |
            ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw 'Runtime fingerprint output invalid.'
    }
    if ($null -eq $info -or $info.schemaVersion -ne 'acc01-runtime-inputs-v1' -or
        ([string]$info.fingerprint) -cnotmatch '^[a-f0-9]{64}$' -or
        [int]$info.inputs -lt 1) {
        throw 'Runtime fingerprint output invalid.'
    }
    $script:runtimeFingerprint = [ordered]@{
        schemaVersion='acc01-runtime-inputs-v1'
        fingerprint=[string]$info.fingerprint
        inputs=[int]$info.inputs
    }
    $env:NEXUS_RUNTIME_FINGERPRINT = [string]$info.fingerprint
    return $script:runtimeFingerprint
}

function Get-ImageRuntimeFacts {
    param([string]$ImageRef,[switch]$AllowMissing)
    $lines = @(& docker image inspect --format '{{index .Config.Labels "eaag.acc01.runtime.fingerprint"}}|{{.Id}}' $ImageRef 2>$null)
    if ($LASTEXITCODE -ne 0) {
        if ($AllowMissing) { return $null }
        throw 'Application image inspection failed.'
    }
    if (@($lines).Count -ne 1) {
        if ($AllowMissing) { return $null }
        throw 'Application image identity unavailable.'
    }
    $parts = $lines[0].Trim() -split '\|',2
    if (@($parts).Count -ne 2 -or $parts[0] -cnotmatch '^[a-f0-9]{64}$' -or
        $parts[1] -cnotmatch '^sha256:[a-f0-9]{64}$') {
        if ($AllowMissing) { return $null }
        throw 'Application image runtime fingerprint or identity invalid.'
    }
    return [ordered]@{ fingerprint=[string]$parts[0]; imageId=[string]$parts[1] }
}

function Get-AppContainerFacts {
    param([string]$Task,[switch]$AllowMissing)
    try {
        $ids = @(Invoke-DockerCapture @(
            'ps','--no-trunc','--filter',("label=com.docker.compose.project=" + $Task),
            '--filter','label=com.docker.compose.service=app','--filter','status=running','-q'
        ) | Where-Object { $_ })
    } catch {
        if ($AllowMissing) { return $null }
        throw
    }
    if (@($ids).Count -ne 1 -or $ids[0].Trim() -cnotmatch '^[a-f0-9]{64}$') {
        if ($AllowMissing) { return $null }
        throw 'Single running task application container required.'
    }
    $id = $ids[0].Trim()
    $facts = @(& docker inspect --format '{{.State.Running}}|{{.Config.Image}}|{{.Image}}|{{index .Config.Labels "eaag.acc01.runtime.fingerprint"}}|{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}' $id 2>$null)
    if ($LASTEXITCODE -ne 0 -or @($facts).Count -lt 1) {
        if ($AllowMissing) { return $null }
        throw 'Task application container inspection failed.'
    }
    $parts = $facts[0].Trim() -split '\|',6
    if (@($parts).Count -ne 6) {
        if ($AllowMissing) { return $null }
        throw 'Task application runtime identity unavailable.'
    }
    return [ordered]@{
        id=$id; running=[string]$parts[0]; image=[string]$parts[1];
        imageId=[string]$parts[2]; fingerprint=[string]$parts[3];
        project=[string]$parts[4]; service=[string]$parts[5]
    }
}

function Assert-RunningApplication {
    param([string]$Task,[string]$ImageRef)
    $expected = Get-RuntimeFingerprint
    $image = Get-ImageRuntimeFacts $ImageRef
    if ($image.fingerprint -cne $expected.fingerprint) {
        throw 'Application image runtime fingerprint mismatch.'
    }
    $app = Get-AppContainerFacts $Task
    if ($null -eq $app -or $app.running -cne 'true' -or
        $app.image -cne $ImageRef -or $app.imageId -cne $image.imageId -or
        $app.fingerprint -cne $expected.fingerprint -or
        $app.project -cne $Task -or $app.service -cne 'app' -or
        $app.imageId -cnotmatch '^sha256:[a-f0-9]{64}$' -or
        -not (Test-AppReady)) {
        throw 'Running application does not match the required runtime fingerprint.'
    }
    return [ordered]@{
        expectedFingerprint=$expected.fingerprint
        actualFingerprint=$app.fingerprint
        imageFingerprint=$image.fingerprint
        imageId=$image.imageId
        containerId=$app.id
        inputs=$expected.inputs
    }
}

function Ensure-ApplicationRuntime {
    param([string]$Task,[string]$ImageRef,[string[]]$ComposeArgs)
    $expected = Get-RuntimeFingerprint
    $image = Get-ImageRuntimeFacts $ImageRef -AllowMissing
    $built = $false
    if ($null -eq $image -or $image.fingerprint -cne $expected.fingerprint) {
        Invoke-Recorded 'continue-build-app' 'docker' (
            $ComposeArgs + @('--profile','bootstrap','build','app')
        )
        $image = Get-ImageRuntimeFacts $ImageRef
        if ($image.fingerprint -cne $expected.fingerprint) {
            throw 'Built application image runtime fingerprint mismatch.'
        }
        $built = $true
    } else {
        Add-SkippedResult 'continue-build-app' 'runtime_fingerprint_verified'
    }
    $verified = $null
    if (-not $built) {
        try { $verified = Assert-RunningApplication -Task $Task -ImageRef $ImageRef } catch { $verified = $null }
    }
    if ($null -ne $verified) {
        Add-SkippedResult 'continue-recreate-app' 'existing_app_ready_runtime_verified'
        $action = 'skipped_verified'
    } else {
        Invoke-Recorded 'continue-recreate-app' 'docker' (
            $ComposeArgs + @('up','--no-build','--force-recreate','--no-deps','-d','app')
        )
        Wait-AppReady
        $verified = Assert-RunningApplication -Task $Task -ImageRef $ImageRef
        $action = if ($built) { 'built_and_recreated' } else { 'recreated_from_verified_image' }
    }
    $script:runtimeEvidence = [ordered]@{
        schemaVersion='acc01-runtime-integrity-v1'
        expectedFingerprint=$expected.fingerprint
        actualFingerprint=$verified.actualFingerprint
        imageFingerprint=$verified.imageFingerprint
        imageId=$verified.imageId
        containerId=$verified.containerId
        inputs=$expected.inputs
        action=$action
    }
    return $script:runtimeEvidence
}

function Assert-PortFree {
    param([int]$Port)
    $client = [Net.Sockets.TcpClient]::new()
    try {
        $task = $client.ConnectAsync('127.0.0.1', $Port)
        if ($task.Wait(400) -and $client.Connected) { throw ('Required loopback port is in use: ' + $Port) }
    } catch {
        if ($_.Exception.Message -like '*Required loopback port*') { throw }
    } finally { $client.Dispose() }
}

function Invoke-DockerCapture {
    param([string[]]$Arguments)
    $output = @(& docker @Arguments)
    if ($LASTEXITCODE -ne 0) { throw 'Docker read-only inspection failed.' }
    return @($output | Where-Object { $_ -and $_.Trim() })
}

function Wait-PostgresHealthy {
    param([string[]]$ComposeArgs)
    $deadline = [DateTime]::UtcNow.AddSeconds(90)
    while ([DateTime]::UtcNow -lt $deadline) {
        $ids = @(Invoke-DockerCapture ($ComposeArgs + @('ps','-q','postgres')) | Where-Object { $_ })
        if (@($ids).Count -eq 1) {
            $status = @(& docker inspect --format '{{.State.Health.Status}}' $ids[0].Trim())
            if ($LASTEXITCODE -eq 0 -and $status -and $status[0].Trim() -eq 'healthy') { return }
        }
        Start-Sleep -Seconds 1
    }
    throw 'PostgreSQL health check timed out.'
}

function Test-AppReady {
    $ProgressPreference = 'SilentlyContinue'
    try {
        $response = Invoke-WebRequest -NoProxy -UseBasicParsing -TimeoutSec 3 -Uri 'http://127.0.0.1:8765/api/v1/health/ready'
        return $response.StatusCode -eq 200
    } catch {
        return $false
    }
}

function Wait-AppReady {
    $deadline = [DateTime]::UtcNow.AddSeconds(60)
    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-AppReady) { return }
        Start-Sleep -Seconds 1
    }
    throw 'ACC-01 application readiness timed out.'
}

function Invoke-SourceContracts {
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $candidateHash = Get-CandidateManifestHash
    $junitPath = Join-Path $script:out 'source-contracts.junit.xml'
    $tests = @(
        'tests/fp005/test_acc01_composition.py','tests/fp005/test_acc01_console.py',
        'tests/fp005/test_acc01_deployment.py','tests/fp005/test_acc01_management_http.py',
        'tests/fp005/test_http_management.py','tests/fp005/test_wire_management.py',
        'tests/fp005/test_memory_integration.py','tests/fp005/test_resource_unit_of_work.py',
        'tests/fp005/test_management_context_sql.py','tests/fp005/test_initial_administration_sql.py',
        'tests/fp005/test_s06_management_runtime.py','tests/fp005/test_s06_management_execution_source.py',
        'tests/fp005/test_s05_audit_persistence.py','tests/fp005/test_s06_audit_interoperability.py',
        'tests/fp005/test_acc01_owner_validation_environment.py',
        'tests/fp005/test_acc01_bootstrap_diagnostics.py',
        'tests/fp005/test_acc01_durable_probe.py',
        'tests/fp005/test_acc01_runtime_integrity.py',
        'tests/fp005/test_acc01_membership_upgrade.py',
        'tests/architecture'
    )
    $sourceCommandFailure = $null
    $sourceExitCode = 0
    try {
        Invoke-Recorded 'acc01-source' $script:Python (@(
            '-B','-m','pytest','-q','-p','no:cacheprovider','--junitxml',$junitPath
        ) + $tests)
    } catch {
        $sourceCommandFailure = $_
        $sourceExitCode = 1
        $sourceResult = @($script:results | Where-Object { $_.name -eq 'acc01-source' }) | Select-Object -Last 1
        if ($null -ne $sourceResult -and $null -ne $sourceResult.exitCode -and
            [int]$sourceResult.exitCode -ne 0) {
            $sourceExitCode = [int]$sourceResult.exitCode
        }
    }
    $testsCount = 0
    $failuresCount = 0
    $errorsCount = 0
    $skippedCount = 0
    $junitSha = $null
    $sourceReportPassed = $false
    if (Test-Path -LiteralPath $junitPath -PathType Leaf) {
        $junitSha = (Get-FileHash -LiteralPath $junitPath -Algorithm SHA256).Hash.ToLowerInvariant()
        try {
            [xml]$junit = Get-Content -LiteralPath $junitPath -Raw
            foreach ($suite in @($junit.SelectNodes('//testsuite'))) {
                $testsCount += [int]$suite.GetAttribute('tests')
                $failuresCount += [int]$suite.GetAttribute('failures')
                $errorsCount += [int]$suite.GetAttribute('errors')
                $skippedCount += [int]$suite.GetAttribute('skipped')
            }
            $sourceReportPassed = (
                $testsCount -gt 0 -and $testsCount -gt $skippedCount -and
                $failuresCount -eq 0 -and $errorsCount -eq 0
            )
        } catch {
            $sourceReportPassed = $false
        }
    }
    $sourcePassed = ($null -eq $sourceCommandFailure -and $sourceReportPassed)

    $foundationRel = 'docs/acc01-foundation-' + [Guid]::NewGuid().ToString('N') + '.json'
    $foundationPath = Join-Path $script:root $foundationRel
    $foundationCommandFailure = $null
    try {
        Invoke-Recorded 'foundation' $script:Python @(
            '-B','scripts/validate_foundation.py','--require-jsonschema',
            '--require-openapi','--output',$foundationRel
        )
    } catch {
        $foundationCommandFailure = $_
    } finally {
        if (Test-Path -LiteralPath $foundationPath -PathType Leaf) {
            Copy-Item -LiteralPath $foundationPath -Destination (Join-Path $script:out 'foundation.json')
            Remove-Item -LiteralPath $foundationPath -Force
        }
    }
    $foundationOut = Join-Path $script:out 'foundation.json'
    $foundationPassed = $false
    $foundationErrors = 1
    $foundationWarnings = 0
    $foundationStatus = 'failed'
    $foundationSha = $null
    if (Test-Path -LiteralPath $foundationOut -PathType Leaf) {
        $foundationSha = (Get-FileHash -LiteralPath $foundationOut -Algorithm SHA256).Hash.ToLowerInvariant()
        try {
            $foundationReport = Get-Content -LiteralPath $foundationOut -Raw |
                ConvertFrom-Json -ErrorAction Stop
            $foundationErrors = @($foundationReport.errors).Count
            $foundationWarnings = @($foundationReport.warnings).Count
            $foundationPassed = (
                $foundationReport.passed -eq $true -and $foundationErrors -eq 0 -and
                $null -eq $foundationCommandFailure
            )
            if ($foundationPassed) {
                $foundationStatus = 'passed'
            }
        } catch {
            $foundationPassed = $false
        }
    }
    $overallSourcePassed = ($sourcePassed -and $foundationPassed)
    $sourceReport = [ordered]@{
        schemaVersion='acc01-source-validation-v1'
        candidateDeltaSha256=(Get-CandidateManifestHash)
        generatedUtc=[DateTimeOffset]::UtcNow.ToString('o')
        status=$(if ($overallSourcePassed) {'passed'} else {'failed'})
        sourceContracts=[ordered]@{
            status=$(if ($sourcePassed) {'passed'} else {'failed'})
            exitCode=$sourceExitCode
            tests=$testsCount; failures=$failuresCount; errors=$errorsCount; skipped=$skippedCount
            junitSha256=$junitSha
        }
        foundation=[ordered]@{
            status=$foundationStatus; passed=$foundationPassed
            errors=$foundationErrors; warnings=$foundationWarnings
            reportSha256=$foundationSha
        }
    }
    Write-JsonFileExclusive (Join-Path $script:out 'source-validation.json') $sourceReport
    $verified = Assert-SourceValidationReport
    if ($verified.candidateDeltaSha256 -cne $candidateHash) {
        throw 'Source validation candidate identity changed.'
    }
    $script:sourceValidationVerified = $true
}

function Invoke-MemoryHTTP {
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    Invoke-Recorded 'management-memory-http' $script:Python @(
        '-B','-m','pytest','-q','-p','no:cacheprovider',
        'tests/fp005/test_acc01_management_http.py','tests/fp005/test_http_management.py',
        'tests/fp005/test_wire_management.py','tests/fp005/test_memory_integration.py',
        'tests/fp004/test_identity_session.py','tests/fp004/test_boundaries.py','tests/fp004/test_profiles.py'
    )
}

function Invoke-Console {
    if (-not (Test-Path -LiteralPath $script:nodeWrapper -PathType Leaf)) { throw 'Accepted Node wrapper missing.' }
    $pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
    foreach ($task in @('typecheck','test','build')) {
        Invoke-Recorded ('console-' + $task) $pwsh @('-NoProfile','-File',$script:nodeWrapper,'-Task',$task)
    }
}

function Write-ComposeEnv {
    param($Map,[string]$Path,[string]$Cluster)
    $lines = foreach ($key in $Map.Keys) {
        $value = if ($key -eq 'NEXUS_DEMO_CLUSTER_ID') { $Cluster } else { $Map[$key] }
        ($key + '=' + $value)
    }
    [IO.File]::WriteAllText($Path, (($lines -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
}

function Get-ComposeArgs {
    return @('compose','--env-file',$script:composeEnvPath,'-f',$script:composePath)
}

function Invoke-Fresh {
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $cfg = Read-OwnerConfig $script:configPath
    Set-OwnerConfigEnvironment $cfg
    Assert-PortFree 8765
    Assert-PortFree 55489
    $task = $cfg['NEXUS_DEMO_TASK_ID']
    $containers = @(Invoke-DockerCapture @('ps','-aq','--filter',("label=com.docker.compose.project=" + $task)) | Where-Object { $_ })
    if (@($containers).Count -ne 0) { throw 'Task project already has containers; fresh task required.' }
    $volume = $task + '_postgres_data'
    $existingVolumes = @(Invoke-DockerCapture @(
        'volume','ls','--filter',("name=^" + $volume + "$"),'-q'
    ) | Where-Object { $_ -eq $volume })
    if (@($existingVolumes).Count -ne 0) { throw 'Task volume already exists; fresh task required.' }
    $evidence = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    if (-not (Test-Path -LiteralPath $evidence -PathType Container)) {
        $null = New-Item -ItemType Directory -Path $evidence
    }
    if (@(Get-ChildItem -LiteralPath $evidence -Force).Count -ne 0) { throw 'Fresh empty external evidence directory required.' }
    $configDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_CONFIG_DIR'])
    if (-not (Test-Path -LiteralPath $configDir -PathType Container)) { throw 'Attestation config directory missing.' }
    $attestation = Join-Path $configDir 'attestation.json'
    if (Test-Path -LiteralPath $attestation) { throw 'Fresh attestation output path required.' }
    $script:composeEnvPath = Join-Path $script:out 'compose.env'
    $runtimeExpected = Get-RuntimeFingerprint
    # Postgres does not consume the cluster ID; explicitly apply the validated
    # config now and replace the cluster after fresh attestation.
    Write-ComposeEnv $cfg $script:composeEnvPath ([string]$cfg['NEXUS_DEMO_CLUSTER_ID'])
    $composeArgs = Get-ComposeArgs
    Invoke-Recorded 'fresh-compose-config' 'docker' (
        $composeArgs + @('--profile','migrate','--profile','bootstrap','config','--quiet')
    )
    Invoke-Recorded 'fresh-build' 'docker' ($composeArgs + @('--profile','migrate','--profile','bootstrap','build','app','migrate'))
    $builtImage = Get-ImageRuntimeFacts ([string]$cfg['NEXUS_DEMO_APP_IMAGE'])
    if ($builtImage.fingerprint -cne $runtimeExpected.fingerprint) {
        throw 'Fresh application image runtime fingerprint mismatch.'
    }
    Invoke-Recorded 'fresh-postgres-up' 'docker' ($composeArgs + @('up','-d','postgres'))
    Wait-PostgresHealthy $composeArgs
    Invoke-Recorded 'fresh-attestation' $script:Python @(
        '-B',(Join-Path $script:root 'scripts\acc01_attest_target.py'),
        '--task-id',$task,'--output',$attestation
    )
    $att = Get-Content -LiteralPath $attestation -Raw | ConvertFrom-Json
    if ($att.profile -ne 'acc01-demo-v1' -or $att.taskId -ne $task -or
        $att.productionAllowed -ne $false -or
        ([string]$att.clusterId) -notmatch '^[0-9]+$' -or
        [string]$att.clusterId -eq '7720300443366457382' -or
        $att.dockerOwnershipVerified -ne $true -or $att.volumeOwnershipVerified -ne $true) {
        throw 'Fresh attestation identity invalid.'
    }
    $derivedCluster = [string]$att.clusterId
    Write-ComposeEnv $cfg $script:composeEnvPath $derivedCluster
    Set-OwnerConfigEnvironment $cfg $derivedCluster
    $composeArgs = Get-ComposeArgs
    Invoke-Recorded 'fresh-migrate' 'docker' ($composeArgs + @('--profile','migrate','run','--rm','migrate'))
    if (-not (Test-Path -LiteralPath (Join-Path $evidence 'install.json') -PathType Leaf)) {
        throw 'Fresh guarded installation evidence missing.'
    }
    Invoke-Interactive 'fresh-bootstrap' 'docker' ($composeArgs + @('--profile','bootstrap','run','--rm','bootstrap'))
    Invoke-Recorded 'fresh-app-up' 'docker' ($composeArgs + @('up','--no-build','-d','app'))
    Wait-AppReady
    $verified = Assert-RunningApplication -Task $task -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE'])
    $script:runtimeEvidence = [ordered]@{
        schemaVersion='acc01-runtime-integrity-v1'
        expectedFingerprint=$runtimeExpected.fingerprint
        actualFingerprint=$verified.actualFingerprint
        imageFingerprint=$verified.imageFingerprint
        imageId=$verified.imageId
        containerId=$verified.containerId
        inputs=$runtimeExpected.inputs
        action='fresh_built_and_started'
    }
}

function Invoke-MembershipUpgrade {
    param([string]$Task,[string]$Cluster,[string]$Container)
    if ($Task -cnotmatch '^acc01-[a-f0-9]{32}$' -or
        $Cluster -cnotmatch '^[0-9]+$' -or $Cluster -eq '7720300443366457382' -or
        $Container -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Verified upgrade identity required.'
    }
    $migration = [IO.File]::ReadAllText(
        (Join-Path $script:root 'deployments/local/acc01/migrations/acc01_002_membership_execute.sql')
    )
    $sql = @'
BEGIN;
SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';
SELECT pg_advisory_xact_lock(310016);
DO $guard$
BEGIN
 IF current_database()<>'eaag_acc01_demo' OR session_user<>'acc01_provisioner'
 OR current_user<>session_user OR current_setting('port')<>'55489'
 OR current_setting('listen_addresses')<>'127.0.0.1'
 OR (SELECT system_identifier::text FROM pg_control_system())<>'__CLUSTER__'
 OR shobj_description((SELECT oid FROM pg_database WHERE datname=current_database()),
                     'pg_database') IS DISTINCT FROM 'eaag-acc01-task-owned-demo-v1'
 OR NOT EXISTS(SELECT 1 FROM acc01_target.installation
               WHERE task_id='__TASK__' AND cluster_id='__CLUSTER__')
 OR (SELECT count(*) FROM s02_migrations.alembic_version)<>1
 OR (SELECT version_num FROM s02_migrations.alembic_version)
       NOT IN ('acc01_001','acc01_002')
 THEN RAISE EXCEPTION 'upgrade identity rejected'; END IF;
 IF NOT EXISTS(
   SELECT 1 FROM pg_proc p JOIN pg_language l ON l.oid=p.prolang
   WHERE p.oid='organization.acc01_membership(text,text,text)'::regprocedure
   AND p.proowner='eaag_s051_organization_read'::regrole AND p.prosecdef
   AND l.lanname='sql' AND p.provolatile='s'
   AND p.proconfig=ARRAY['search_path=pg_catalog']
   AND regexp_replace(p.prosrc,'\s','','g')=
       'SELECT*FROMorganization.fp005_context_membership(p_digest,p_org,p_ws)'
 ) THEN RAISE EXCEPTION 'membership body rejected'; END IF;
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='eaag_s03_identity'
           AND (rolsuper OR rolbypassrls OR rolinherit OR rolcreaterole OR rolcreatedb))
 OR EXISTS(SELECT 1 FROM pg_auth_members WHERE member='eaag_s03_identity'::regrole)
 THEN RAISE EXCEPTION 'runtime role rejected'; END IF;
END $guard$;
__MIGRATION__
UPDATE s02_migrations.alembic_version SET version_num='acc01_002'
WHERE version_num='acc01_001';
DO $post$
BEGIN
 IF NOT has_schema_privilege('eaag_s03_identity','organization','USAGE')
 OR NOT has_function_privilege('eaag_s03_identity',
       'organization.acc01_membership(text,text,text)','EXECUTE')
 OR (SELECT version_num FROM s02_migrations.alembic_version)<>'acc01_002'
 THEN RAISE EXCEPTION 'upgrade postcondition rejected'; END IF;
 IF EXISTS(
   SELECT 1 FROM unnest(ARRAY[
    'organization.organizations','organization.workspaces',
    'organization.organization_memberships','organization.workspace_memberships',
    'governance.roles','governance.assignments','governance.role_permissions'
   ]) t(name) CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE']) v(priv)
   WHERE has_table_privilege('eaag_s03_identity',t.name,v.priv)
 ) OR EXISTS(
   SELECT 1 FROM pg_proc p,
   LATERAL aclexplode(COALESCE(p.proacl,acldefault('f',p.proowner))) a
   WHERE p.oid='organization.acc01_membership(text,text,text)'::regprocedure
   AND a.grantee=0 AND a.privilege_type='EXECUTE'
 ) THEN RAISE EXCEPTION 'unexpected privilege expansion'; END IF;
END $post$;
COMMIT;
BEGIN READ ONLY;
SELECT json_build_object(
 'revision',(SELECT version_num FROM s02_migrations.alembic_version),
 'membershipExecute',has_function_privilege('eaag_s03_identity',
       'organization.acc01_membership(text,text,text)','EXECUTE'),
 'clusterId',(SELECT system_identifier::text FROM pg_control_system()),
 'taskId',(SELECT task_id FROM acc01_target.installation
            WHERE task_id='__TASK__' AND cluster_id='__CLUSTER__'));
ROLLBACK;
'@
    $sql = $sql.Replace('__TASK__',$Task).Replace('__CLUSTER__',$Cluster).Replace('__MIGRATION__',$migration)
    $runner = @'
export PGPASSWORD="$(cat /run/secrets/provisioner_password)"
exec psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 55489 -U acc01_provisioner -d eaag_acc01_demo
'@
    # Never capture raw PostgreSQL errors or credentials. Every error rolls back
    # the grant and ledger together when psql exits and closes its connection.
    $upgradeLines = @($sql | & docker exec -i $Container sh -c $runner 2>$null)
    $nativeExit = $LASTEXITCODE
    $script:results.Add([ordered]@{
        name='membership-additive-upgrade'; stage=$script:activeStage
        exitCode=$nativeExit; interactive=$false
        revision='acc01_002'; taskId=$Task; clusterId=$Cluster
        migrationSha256=(Get-FileHash -LiteralPath (
            Join-Path $script:root 'deployments/local/acc01/migrations/acc01_002_membership_execute.sql'
        ) -Algorithm SHA256).Hash.ToLowerInvariant()
        productionAllowed=$false
    })
    if ($nativeExit -ne 0) { throw 'Additive membership upgrade failed closed.' }
    try {
        $post = ($upgradeLines -join "`n").Trim() | ConvertFrom-Json -ErrorAction Stop
    } catch { throw 'Upgrade evidence unavailable; do not infer rollback after commit.' }
    if ($post.revision -cne 'acc01_002' -or $post.membershipExecute -ne $true -or
        $post.clusterId -cne $Cluster -or $post.taskId -cne $Task) {
        throw 'Upgrade post-commit evidence failed identity or ACL verification.'
    }
    Write-JsonFileExclusive (Join-Path $script:out 'membership-upgrade.json') ([ordered]@{
        schemaVersion='acc01-membership-upgrade-v1'
        candidateDeltaSha256=(Get-CandidateManifestHash)
        taskId=$post.taskId; clusterId=$post.clusterId
        revision=$post.revision; membershipExecute=$post.membershipExecute
        productionAllowed=$false
        historicalInstallEvidencePreserved=$true
    })
}

function Invoke-Continue {
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $script:activeStage = 'SourceContracts'
    Invoke-SourceContracts
    Assert-SourceValidationReport -Path (Join-Path $script:out 'source-validation.json') | Out-Null
    $script:activeStage = 'Continue'
    $cfg = Read-OwnerConfig $script:configPath
    $task = [string]$cfg['NEXUS_DEMO_TASK_ID']
    if ([string]::IsNullOrWhiteSpace($script:TaskId) -or
        $script:TaskId -cnotmatch '^acc01-[a-f0-9]{32}$' -or $script:TaskId -cne $task) {
        throw 'Continuation requires TaskId matching the validated Owner config.'
    }
    $cluster = Resolve-OwnerConfigCluster $cfg
    Set-OwnerConfigEnvironment $cfg $cluster
    $script:composeEnvPath = Join-Path $script:out 'compose.env'
    Write-ComposeEnv $cfg $script:composeEnvPath $cluster
    $composeArgs = Get-ComposeArgs
    $containers = @(Invoke-DockerCapture @(
        'ps','--no-trunc','--filter',("label=com.docker.compose.project=" + $task),
        '--filter','label=com.docker.compose.service=postgres','--filter','status=running','-q'
    ) | Where-Object { $_ })
    if (@($containers).Count -ne 1 -or $containers[0].Trim() -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Existing task postgres container not positively verified.'
    }
    $postgresId = $containers[0].Trim()
    $running = @(& docker inspect --format '{{.State.Running}}' $postgresId)
    $health = @(& docker inspect --format '{{.State.Health.Status}}' $postgresId)
    if ($LASTEXITCODE -ne 0 -or -not $running -or $running[0].Trim() -ne 'true' -or
        -not $health -or $health[0].Trim() -ne 'healthy') {
        throw 'Existing task postgres container is not running/healthy.'
    }
    $volume = $task + '_postgres_data'
    $volumeJson = (Invoke-DockerCapture @('volume','inspect',$volume)) -join "`n"
    $volumeObject = $volumeJson | ConvertFrom-Json
    if ($volumeObject.Name -cne $volume -or
        $volumeObject.Labels.'eaag.scope' -cne 'acc01-durable-postgresql' -or
        $volumeObject.Labels.'com.docker.compose.project' -cne $task) {
        throw 'Existing task-owned volume verification failed.'
    }
    $configDir = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_CONFIG_DIR'])
    $attPath = Join-Path $configDir 'attestation.json'
    if (-not (Test-Path -LiteralPath $attPath -PathType Leaf)) {
        throw 'Existing fresh attestation evidence is missing.'
    }
    $att = Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json
    if ($att.profile -ne 'acc01-demo-v1' -or $att.taskId -ne $task -or
        $att.productionAllowed -ne $false -or $att.dockerOwnershipVerified -ne $true -or
        $att.volumeOwnershipVerified -ne $true -or $att.volumeName -ne $volume -or
        $att.postgresContainerId -ne $postgresId -or
        ([string]$att.clusterId) -cne $cluster -or
        (([string]$att.postgresImageReference) -notmatch '^(?:docker\.io/library/)?postgres(?::[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}$')) {
        throw 'Existing attestation does not match the task deployment.'
    }
    $evidence = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    $installPath = Join-Path $evidence 'install.json'
    if (-not (Test-Path -LiteralPath $installPath -PathType Leaf)) {
        throw 'Existing guarded installation evidence is missing.'
    }
    $install = Get-Content -LiteralPath $installPath -Raw | ConvertFrom-Json
    if ($install.profile -ne 'acc01-demo-v1' -or $install.taskId -ne $task -or
        $install.revision -notin @('acc01_001','acc01_002') -or $install.productionAllowed -ne $false -or
        -not (@($install.historicalSourceRevisions) -contains 'fp005_008')) {
        throw 'Existing installation evidence does not match the migrated task database.'
    }
    if ($RunBootstrap) { throw 'Bootstrap rerun is forbidden for membership upgrade continuation.' }
    if ($UpgradeMembership) {
        Invoke-MembershipUpgrade -Task $task -Cluster $cluster -Container $postgresId
    }
    $runtimeExpected = Get-RuntimeFingerprint
    Invoke-Recorded 'continue-compose-config' 'docker' (
        $composeArgs + @('--profile','migrate','--profile','bootstrap','config','--quiet')
    )
    Ensure-ApplicationRuntime -Task $task -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE']) -ComposeArgs $composeArgs | Out-Null
    if ($RunBootstrap) {
        Invoke-Interactive 'continue-bootstrap' 'docker' (
            $composeArgs + @('--profile','bootstrap','run','--rm','bootstrap')
        )
        Wait-AppReady
        Assert-RunningApplication -Task $task -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE']) | Out-Null
    } else {
        Add-SkippedResult 'continue-bootstrap' 'existing_bootstrap_not_rerun'
    }
    Invoke-DurableHTTP -Resume
    Invoke-Restart
}

function Invoke-DurableHTTP {
    param([switch]$Resume)
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $cfg = Read-OwnerConfig $script:configPath
    $cluster = Resolve-OwnerConfigCluster $cfg
    Set-OwnerConfigEnvironment $cfg $cluster
    $verified = Assert-RunningApplication -Task $cfg['NEXUS_DEMO_TASK_ID'] -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE'])
    if ($null -eq $script:runtimeEvidence) {
        $script:runtimeEvidence = [ordered]@{
            schemaVersion='acc01-runtime-integrity-v1'
            expectedFingerprint=$verified.expectedFingerprint
            actualFingerprint=$verified.actualFingerprint
            imageFingerprint=$verified.imageFingerprint
            imageId=$verified.imageId
            containerId=$verified.containerId
            inputs=$verified.inputs
            action='verified_existing'
        }
    }
    $evidence = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    $checkpoint = Join-Path $evidence 'durable-journey.json'
    if (-not $Resume -and (Test-Path -LiteralPath $checkpoint)) {
        throw 'Fresh durable journey checkpoint required.'
    }
    $mode = if ($Resume) { 'resume' } else { 'journey' }
    Invoke-Probe -Name 'durable-http-journey' -Mode $mode -AdminId $cfg['NEXUS_DEMO_INITIAL_ADMIN'] -Checkpoint $checkpoint -EvidencePath (Join-Path $script:out ('durable-http-' + $mode + '.evidence.json'))
}

function Invoke-Restart {
    if (-not (Test-Path -LiteralPath $script:Python -PathType Leaf)) { throw 'Owner-provisioned FP005 interpreter missing.' }
    $cfg = Read-OwnerConfig $script:configPath
    $cluster = Resolve-OwnerConfigCluster $cfg
    Set-OwnerConfigEnvironment $cfg $cluster
    $verified = Assert-RunningApplication -Task $cfg['NEXUS_DEMO_TASK_ID'] -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE'])
    if ($null -eq $script:runtimeEvidence) {
        $script:runtimeEvidence = [ordered]@{
            schemaVersion='acc01-runtime-integrity-v1'
            expectedFingerprint=$verified.expectedFingerprint
            actualFingerprint=$verified.actualFingerprint
            imageFingerprint=$verified.imageFingerprint
            imageId=$verified.imageId
            containerId=$verified.containerId
            inputs=$verified.inputs
            action='verified_existing'
        }
    }
    $evidence = [IO.Path]::GetFullPath($cfg['NEXUS_ACC01_EVIDENCE_DIR'])
    $checkpoint = Join-Path $evidence 'durable-journey.json'
    if (-not (Test-Path -LiteralPath $checkpoint -PathType Leaf)) { throw 'Durable journey checkpoint missing; run DurableHTTP first.' }
    if (-not $script:composeEnvPath) {
        $attPath = Join-Path ([IO.Path]::GetFullPath($cfg['NEXUS_ACC01_CONFIG_DIR'])) 'attestation.json'
        if (-not (Test-Path -LiteralPath $attPath -PathType Leaf)) { throw 'Fresh attestation file missing; run Fresh first.' }
        $att = Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json
        if ($att.profile -ne 'acc01-demo-v1' -or $att.taskId -ne $cfg['NEXUS_DEMO_TASK_ID'] -or
            $att.productionAllowed -ne $false -or ([string]$att.clusterId) -notmatch '^[0-9]+$' -or
            [string]$att.clusterId -eq '7720300443366457382' -or
            [string]$att.clusterId -ne $cluster) {
            throw 'Task attestation does not match Owner config.'
        }
        $script:composeEnvPath = Join-Path $script:out 'compose.env'
    }
    Write-ComposeEnv $cfg $script:composeEnvPath $cluster
    $composeArgs = Get-ComposeArgs
    Invoke-Recorded 'restart-app' 'docker' ($composeArgs + @('restart','app'))
    Wait-AppReady
    Assert-RunningApplication -Task $cfg['NEXUS_DEMO_TASK_ID'] -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE']) | Out-Null
    Invoke-Probe -Name 'restart-state-verification' -Mode 'restart' -AdminId $cfg['NEXUS_DEMO_INITIAL_ADMIN'] -Checkpoint $checkpoint -EvidencePath (Join-Path $script:out 'restart-state.evidence.json')
    $postgres = @(Invoke-DockerCapture ($composeArgs + @('ps','--no-trunc','-q','postgres')) | Where-Object { $_ })
    if (@($postgres).Count -ne 1 -or $postgres[0].Trim() -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Single task postgres container required for outage test.'
    }
    $postgresId = $postgres[0].Trim()
    $app = @(Invoke-DockerCapture ($composeArgs + @('ps','--no-trunc','-q','app')) | Where-Object { $_ })
    if (@($app).Count -ne 1 -or $app[0].Trim() -cnotmatch '^[a-f0-9]{64}$') {
        throw 'Single task application container required for outage test.'
    }
    $appId = $app[0].Trim()
    Invoke-Recorded 'outage-stop-postgres' 'docker' @('stop',$postgresId)
    $outageFailure = $null
    try {
        Invoke-Probe -Name 'outage-fail-closed' -Mode 'unavailable' -EvidencePath (Join-Path $script:out 'outage-unavailable.evidence.json')
        $running = @(& docker inspect --format '{{.State.Running}}' $appId)
        if ($LASTEXITCODE -ne 0 -or -not $running -or $running[0].Trim() -ne 'true') {
            throw 'Application unexpectedly exited during dependency outage.'
        }
    } catch {
        $outageFailure = $_
    }
    # Always restore the verified task-owned PostgreSQL container even when
    # the bounded outage assertion fails. Never touch any other container.
    $pgRunning = @(& docker inspect --format '{{.State.Running}}' $postgresId)
    $needsStart = ($LASTEXITCODE -ne 0 -or -not $pgRunning -or $pgRunning[0].Trim() -ne 'true')
    if ($needsStart) {
        if ($null -eq $outageFailure) {
            Invoke-Recorded 'outage-start-postgres' 'docker' @('start',$postgresId)
        } else {
            try {
                Invoke-Recorded 'outage-start-postgres' 'docker' @('start',$postgresId)
            } catch { }
        }
    }
    if ($null -ne $outageFailure) { throw $outageFailure }
    Wait-PostgresHealthy $composeArgs
    Wait-AppReady
    Assert-RunningApplication -Task $cfg['NEXUS_DEMO_TASK_ID'] -ImageRef ([string]$cfg['NEXUS_DEMO_APP_IMAGE']) | Out-Null
    Invoke-Probe -Name 'outage-recovery-verification' -Mode 'recovered' -AdminId $cfg['NEXUS_DEMO_INITIAL_ADMIN'] -Checkpoint $checkpoint -EvidencePath (Join-Path $script:out 'outage-recovered.evidence.json')
}

$configPath = $ConfigFile
try {
    Push-Location -LiteralPath $root
    $locationPushed = $true
    foreach ($name in $composeControlNames) {
        Remove-Item -Path ('Env:' + $name) -ErrorAction SilentlyContinue
    }
    Remove-Item -Path ('Env:' + $runtimeFingerprintVar) -ErrorAction SilentlyContinue
    $env:PYTHONNOUSERSITE = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
    $env:PYTHONPATH = (@(
        'packages/domain/src','packages/application/src','packages/persistence/src',
        'packages/identity-adapters/src','packages/policy-engine/src',
        'apps/control-plane/src','scripts'
    ) | ForEach-Object { Join-Path $script:root $_ }) -join [IO.Path]::PathSeparator
    if ($Stage -eq 'All') {
        $activeStage = 'SourceContracts'; Invoke-SourceContracts
        Assert-SourceValidationReport -Path (Join-Path $script:out 'source-validation.json') | Out-Null
        $activeStage = 'MemoryHTTP'; Invoke-MemoryHTTP
        $activeStage = 'Console'; Invoke-Console
        $activeStage = 'Fresh'; Invoke-Fresh
        $activeStage = 'DurableHTTP'; Invoke-DurableHTTP
        $activeStage = 'Restart'; Invoke-Restart
    } elseif ($Stage -eq 'SourceContracts') {
        Invoke-SourceContracts
    } elseif ($Stage -eq 'MemoryHTTP') {
        Invoke-MemoryHTTP
    } elseif ($Stage -eq 'Console') {
        Invoke-Console
    } elseif ($Stage -eq 'Fresh') {
        Invoke-Fresh
    } elseif ($Stage -eq 'DurableHTTP') {
        Invoke-DurableHTTP
    } elseif ($Stage -eq 'Restart') {
        Invoke-Restart
    } elseif ($Stage -eq 'Continue') {
        Invoke-Continue
    }
} catch {
    # Do not serialize raw exception details that might include private paths.
    $failure = 'OWNER_STAGE_FAILED_OR_PREREQUISITE_UNAVAILABLE'
} finally {
    if ($locationPushed) { Pop-Location }
    Restore-OwnerEnvironment $beforeEnv $names
}
$currentCandidateHash = Get-CandidateManifestHash
$summary = [ordered]@{
    scope='ACC-01 Owner-operated validation';stage=$Stage;failedStage=$(if ($null -ne $failure) {$activeStage} else {$null})
    status=$(if ($null -eq $failure) {'OWNER_STAGE_COMMANDS_COMPLETED_PENDING_RECONCILIATION'} else {'FAILED'})
    candidateDeltaSha256=$currentCandidateHash
    commands=$results.ToArray();failure=$failure
    sourceValidationVerified=$script:sourceValidationVerified
    probeEvidence=@($probeEvidence.ToArray() | ForEach-Object { [IO.Path]::GetFileName($_) })
    runtimeEvidence=$script:runtimeEvidence
    runtimeFingerprintExpected=$(if ($null -ne $script:runtimeEvidence) {$script:runtimeEvidence.expectedFingerprint} else {$null})
    runtimeFingerprintActual=$(if ($null -ne $script:runtimeEvidence) {$script:runtimeEvidence.actualFingerprint} else {$null})
    runtimeImageId=$(if ($null -ne $script:runtimeEvidence) {$script:runtimeEvidence.imageId} else {$null})
    runtimeImageAction=$(if ($null -ne $script:runtimeEvidence) {$script:runtimeEvidence.action} else {$null})
    sourceContractsExecuted=@($results | Where-Object { $_.stage -eq 'SourceContracts' }).Count -gt 0
    durableHttpExecuted=@($results | Where-Object { $_.name -eq 'durable-http-journey' }).Count -gt 0
    restartExecuted=@($results | Where-Object { $_.name -eq 'restart-state-verification' }).Count -gt 0
    outageExecuted=@($results | Where-Object { $_.name -eq 'outage-fail-closed' }).Count -gt 0
    runtimeAcceptanceGranted=$false;fp005Accepted=$false;productionAllowed=$false
}
$reportPath = Join-Path $out 'report.json'
Write-JsonFileExclusive $reportPath $summary
try {
    $writtenReport = Get-Content -LiteralPath $reportPath -Raw | ConvertFrom-Json -ErrorAction Stop
} catch {
    Write-Output 'Owner evidence report could not be verified.'
    exit 1
}
$expectedStatus = if ($null -eq $failure) {
    'OWNER_STAGE_COMMANDS_COMPLETED_PENDING_RECONCILIATION'
} else {
    'FAILED'
}
$reportVerified = ($null -ne $writtenReport -and
    [string]$writtenReport.candidateDeltaSha256 -ceq (Get-CandidateManifestHash) -and
    $writtenReport.status -ceq $expectedStatus)
if ($reportVerified -and $null -eq $failure) {
    if (@('All','Continue','SourceContracts') -contains $Stage -and
        $writtenReport.sourceValidationVerified -ne $true) {
        $reportVerified = $false
    }
    if (@('All','Fresh','DurableHTTP','Restart','Continue') -contains $Stage) {
        $runtime = $writtenReport.runtimeEvidence
        if ($null -eq $runtime -or
            $runtime.schemaVersion -ne 'acc01-runtime-integrity-v1' -or
            ([string]$runtime.expectedFingerprint) -cnotmatch '^[a-f0-9]{64}$' -or
            ([string]$runtime.actualFingerprint) -cne [string]$runtime.expectedFingerprint -or
            ([string]$runtime.imageFingerprint) -cne [string]$runtime.expectedFingerprint -or
            ([string]$runtime.imageId) -cnotmatch '^sha256:[a-f0-9]{64}$' -or
            ([string]$runtime.containerId) -cnotmatch '^[a-f0-9]{64}$' -or
            [int]$runtime.inputs -lt 1 -or
            ([string]$runtime.action) -cnotmatch '^(fresh_built_and_started|built_and_recreated|recreated_from_verified_image|skipped_verified|verified_existing)$') {
            $reportVerified = $false
        }
    }
    if (@('All','DurableHTTP','Restart','Continue') -contains $Stage -and
        ($null -eq $writtenReport.probeEvidence -or
         @($writtenReport.probeEvidence | Where-Object { $_ }).Count -lt 1)) {
        $reportVerified = $false
    }
}
if (-not $reportVerified) {
    Write-Output 'Owner evidence report failed candidate, status or evidence verification.'
    exit 1
}
Write-Output ('Evidence: ' + $out)
if ($null -ne $failure) { exit 1 }
