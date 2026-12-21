# Owner-only pure PowerShell regressions. Load AST functions, never dispatcher.
# No Docker, HTTP, SQL, deployment or application effects: external calls mocked.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$tokens = $null; $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $root 'scripts\acc01-org-owner-validation.ps1'),[ref]$tokens,[ref]$errors)
if (@($errors).Count -ne 0) { throw 'Runtime guard source parse rejected.' }
foreach ($name in @(
    'Set-ValidationOperation','Assert-RuntimeFingerprint','Get-RuntimeFingerprint',
    'Use-OwnerEnvironment','Get-TaskAppFacts','Get-ImageFacts','Get-AppReadiness',
    'New-ValidationFailureDiagnostic',
    'Test-AppReady','Assert-AppReady','Assert-RunningApplication'
)) {
    $nodes = @($ast.FindAll({
        param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name
    },$true))
    if ($nodes.Count -ne 1) { throw 'Runtime guard helper missing or duplicated.' }
    . ([scriptblock]::Create($nodes[0].Extent.Text))
}
$script:passed = 0
$script:operation = 'stage-entry'
$script:failedExitCode = $null
$script:activeStage = 'Runtime'
$script:state = @{runtime=$null;cfg=$null;cluster=$null;composeEnv=$null}
$task = 'acc01-' + ('a' * 32)
$fingerprint = 'b' * 64
$container = 'c' * 64
$imageId = 'sha256:' + ('d' * 64)
$cfg = @{ NEXUS_DEMO_TASK_ID=$task; NEXUS_DEMO_APP_IMAGE='fixture/app:test' }
$fixture = [ordered]@{schemaVersion='acc01-runtime-inputs-v1';fingerprint=$fingerprint;inputs=307}
$script:noise = ''
$script:bad = ''
$script:httpMode = 'ok'
$script:httpCalls = 0
$script:discovery = @($container)
$script:inspectLines = @()
function Check { param([bool]$Value)
    if (-not $Value) { throw 'Runtime guard regression failed.' }
    $script:passed++
}
function Invoke-DockerCapture {
    param([string[]]$Arguments)
    if ($Arguments[0] -ceq 'ps') { return $script:discovery }
    if ($Arguments[0] -ceq 'image') {
        if ($script:noise -ceq 'image') { 'unexpected output' }
        if ($script:bad -ceq 'image-fingerprint') { "$('e' * 64)|$imageId"; return }
        "$fingerprint|$imageId"
        return
    }
    if ($Arguments[0] -ceq 'inspect') {
        if ($script:noise -ceq 'app') { 'unexpected output' }
        if ($script:inspectLines.Count -gt 0) { return $script:inspectLines }
        $running='true'; $reference='fixture/app:test'; $id=$imageId
        $fp=$fingerprint; $project=$task; $service='app'
        switch ($script:bad) {
            'running' { $running='false' }
            'image-reference' { $reference='fixture/other:test' }
            'image-id' { $id='sha256:' + ('e' * 64) }
            'fingerprint' { $fp='f' * 64 }
            'project' { $project='foreign-project' }
            'service' { $service='postgres' }
        }
        "$running|$reference|$id|$fp|$project|$service"
        return
    }
    throw 'Unexpected mocked Docker operation.'
}
function Invoke-WebRequest {
    param([switch]$NoProxy,[switch]$UseBasicParsing,[int]$TimeoutSec,
          [int]$MaximumRedirection,[switch]$SkipHttpErrorCheck,[string]$Uri,[string]$ErrorAction)
    Check ($NoProxy -and $UseBasicParsing -and $SkipHttpErrorCheck)
    Check ($MaximumRedirection -eq 0 -and $TimeoutSec -eq 3)
    Check ($Uri -ceq 'http://127.0.0.1:8765/api/v1/health/ready')
    $script:httpCalls++
    switch ($script:httpMode) {
        'exception' { throw 'secret=must-not-be-emitted' }
        'status' { return [pscustomobject]@{StatusCode=503} }
        'redirect' { return [pscustomobject]@{StatusCode=302} }
        'noise' { 'unwanted output'; return [pscustomobject]@{StatusCode=200} }
        'missing-status' { return [pscustomobject]@{Other=200} }
        'status-string' { return [pscustomobject]@{StatusCode='200'} }
        default { return [pscustomobject]@{StatusCode=200} }
    }
}
function Expect-Rejected {
    param([scriptblock]$Action,[string]$Operation)
    $rejected=$false
    try { & $Action | Out-Null } catch {
        $rejected=$true
        Check (-not $_.Exception.Message.Contains('must-not-be-emitted'))
    }
    Check $rejected
    Check ($script:operation -ceq $Operation)
}
$savedFingerprint=$env:NEXUS_RUNTIME_FINGERPRINT
$savedProxy=$env:HTTP_PROXY
$savedCompose=@{}
foreach ($key in @('COMPOSE_PROJECT_NAME','COMPOSE_FILE','COMPOSE_PROFILES','COMPOSE_ENV_FILES')) {
    $savedCompose[$key]=[Environment]::GetEnvironmentVariable($key,'Process')
}
try {
    # Real cache branch and real guard, with no external native call.
    $script:state.runtime=$fixture
    $env:NEXUS_RUNTIME_FINGERPRINT='stale'
    $value=@(Assert-RunningApplication $cfg @())
    Check ($value.Count -eq 1 -and $value[0] -is [Collections.IDictionary])
    Check ($value[0].containerId -ceq $container -and $value[0].imageId -ceq $imageId)
    Check ($script:operation -ceq 'runtime-app-integrity-result')
    Check ($script:readinessMetadata.consistent -eq $true)
    Check ($env:NEXUS_RUNTIME_FINGERPRINT -ceq $fingerprint)
    foreach ($condition in @('running','image-reference','image-id','fingerprint','project','service')) {
        $script:bad=$condition
        Expect-Rejected { Assert-RunningApplication $cfg @() } ('runtime-app-' + $condition)
    }
    $script:bad=''
    $script:bad='image-fingerprint'
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-fingerprint'
    $script:bad=''
    $script:discovery=@()
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-discovery'
    $script:discovery=@($container,$container)
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-discovery'
    $script:discovery=@($container)
    $script:inspectLines=@('not-six-fields')
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-inspection'
    $script:inspectLines=@()
    $script:noise='app'
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-inspection'
    $script:noise='image'
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-image-shape'
    $script:noise=''
    foreach ($mode in @('exception','status','redirect','noise','missing-status','status-string')) {
        $script:httpMode=$mode
        $operation = switch ($mode) {
            'exception' {'runtime-ready-http-exception'}
            'noise' {'runtime-ready-http-cardinality'}
            'missing-status' {'runtime-ready-http-status-property'}
            'status-string' {'runtime-ready-http-status-type'}
            default {'runtime-ready-http-status'}
        }
        Expect-Rejected { Assert-RunningApplication $cfg @() } $operation
        Check (-not (Test-AppReady))
    }
    $script:httpMode='ok'
    $out='fixture-evidence'
    $script:failedExitCode=$null
    Set-ValidationOperation 'runtime-app-readiness-exception'
    try { throw 'secret=must-not-be-emitted' } catch {
        $diagnostic=New-ValidationFailureDiagnostic $_
    }
    Check ($diagnostic.operation -ceq 'runtime-app-readiness-exception')
    Check ($diagnostic.errorId -ceq 'TargetGuardRejected')
    Check (($diagnostic | ConvertTo-Json -Compress) -notmatch 'must-not-be-emitted|secret=')
    # Exercise shared setup for all acceptance callers. Writer/installer are
    # stubs with zero success output; actual Use-OwnerEnvironment validates this.
    function Resolve-Cluster { param($Map) '7720967072081985574' }
    function Write-ComposeEnv { param($Path,$Map,$Cluster,$Fingerprint) }
    function Set-OwnerEnvironment { param($Map,$Cluster) }
    $out=Join-Path $env:LOCALAPPDATA ('Temp\opencode\runtime-guard-unit-' + [Guid]::NewGuid().ToString('N'))
    $null=[IO.Directory]::CreateDirectory($out)
    $Python=[Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
    $composePath='fixture-compose'
    $script:fingerprintCalls=0
    function Invoke-Recorded {
        param($Name,$Executable,$Arguments)
        if ($Name -cne 'runtime-fingerprint') { throw 'Unexpected mocked native operation.' }
        $script:fingerprintCalls++
        [IO.File]::WriteAllText(
            (Join-Path $out 'runtime-fingerprint.stdout.txt'),
            ($fixture | ConvertTo-Json -Compress))
    }
    foreach ($stage in @('Runtime','DurableHTTP','Restart','Browser')) {
        $script:activeStage=$stage
        $script:state=@{runtime=$null;cfg=$null;cluster=$null;composeEnv=$null}
        $env:HTTP_PROXY='http://invalid-proxy.invalid'
        $arguments=@(Use-OwnerEnvironment $cfg)
        Check ($arguments.Count -eq 5)
        $result=@(Assert-RunningApplication $cfg $arguments)
        Check ($result.Count -eq 1 -and $result[0].expectedFingerprint -ceq $fingerprint)
    }
    Check ($script:fingerprintCalls -eq 4) # Cold setup once, cached assertion in each stage.
    # Reject fingerprint success-stream contamination before image inspection.
    function Get-RuntimeFingerprint { 'unexpected'; $fixture }
    Expect-Rejected { Assert-RunningApplication $cfg @() } 'runtime-app-fingerprint-shape'
    function Get-AppReadiness { $script:readinessFixture }
    foreach ($case in @(
        @{value=@(); operation='runtime-ready-helper-cardinality'},
        @{value=@('noise',@{ready=$true;reason='status';status=200}); operation='runtime-ready-helper-cardinality'},
        @{value='noise'; operation='runtime-ready-helper-type'},
        @{value=@{ready=$true;reason='status'}; operation='runtime-ready-fields'},
        @{value=@{ready=$true;reason='status';status='200'}; operation='runtime-ready-fields'},
        @{value=@{ready='true';reason='status';status=200}; operation='runtime-ready-boolean'},
        @{value=@{ready=$true;reason='unexpected';status=200}; operation='runtime-ready-reason'},
        @{value=@{ready=$true;reason='status';status=503}; operation='runtime-ready-inconsistent'}
    )) {
        $script:readinessFixture=$case.value
        Expect-Rejected { Assert-AppReady } $case.operation
    }
} finally {
    $env:NEXUS_RUNTIME_FINGERPRINT=$savedFingerprint
    $env:HTTP_PROXY=$savedProxy
    foreach ($key in $savedCompose.Keys) {
        [Environment]::SetEnvironmentVariable($key,$savedCompose[$key],'Process')
    }
}
Write-Output ("Runtime guard pure regressions passed: " + $script:passed)
