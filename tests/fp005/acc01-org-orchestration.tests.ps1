# Owner-executed, dependency-free PowerShell regressions. Never dot-source the
# validator: load only named function ASTs, not its stage dispatcher or top level.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$source = Join-Path $root 'scripts\acc01-org-owner-validation.ps1'
$tokens = $null; $parseErrors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($source,[ref]$tokens,[ref]$parseErrors)
if (@($parseErrors).Count -ne 0) { throw 'Validator parse failed.' }
foreach ($name in @(
    'Set-ValidationOperation','New-ValidationFailureDiagnostic','Assert-RuntimeFingerprint',
    'Get-RuntimeFingerprint','Use-OwnerEnvironment','Get-SafeDiagnosticText',
    'Get-SafeDiagnosticExcerpt','Invoke-Recorded','Ensure-Runtime'
)) {
    $nodes = @($ast.FindAll({
        param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name
    },$true))
    if ($nodes.Count -ne 1) { throw 'Expected exactly one helper definition.' }
    $definition = $nodes[0].Extent.Text
    if ($name -eq 'Invoke-Recorded') {
        $definition = $definition.Replace('function Invoke-Recorded {','function Invoke-RecordedActual {')
    }
    . ([scriptblock]::Create($definition))
}
$out = Join-Path $env:LOCALAPPDATA ('Temp\opencode\acc01-org-r10-powershell-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($out)
$Python = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$composePath = Join-Path $out 'fixture-compose.yaml'
$script:activeStage = 'Runtime'
$script:failedSubstage = $null; $script:failedExitCode = $null
$script:operation = 'stage-entry'
$script:results = [Collections.Generic.List[object]]::new()
$script:fixture = [ordered]@{
    schemaVersion='acc01-runtime-inputs-v1'; fingerprint=('a' * 64); inputs=307
}
$script:fixtureCalls = 0
$script:writerEntered = $false; $script:installerEntered = $false
$script:leakWriter = $false
$script:passed = 0

function Assert-True {
    param([bool]$Value,[string]$Name)
    if (-not $Value) { throw ('R10 regression failed: ' + $Name) }
    $script:passed++
}
function Reset-Fixture {
    $script:state = @{runtime=$null;cfg=$null;cluster=$null;composeEnv=$null}
    $script:writerEntered = $false; $script:installerEntered = $false
    $script:failedSubstage = $null; $script:failedExitCode = $null
}
function Invoke-FixtureNative {
    # Stub only the external Python command. Actual Invoke-Recorded captures its
    # evidence, status stream and exit handling unchanged.
    $global:LASTEXITCODE = 0
    Write-Output ($script:fixture | ConvertTo-Json -Compress -Depth 10)
}
function Invoke-Recorded {
    param($Name,$Executable,$Arguments)
    if ($Name -cne 'runtime-fingerprint') { throw 'Unexpected fixture operation.' }
    $script:fixtureCalls++
    Invoke-RecordedActual -Name $Name -Executable 'Invoke-FixtureNative' -Arguments @()
}
function Resolve-Cluster { param($Map) '7720967072081985574' }
function Write-ComposeEnv {
    param([string]$Path,$Map,[string]$Cluster,[string]$Fingerprint)
    Assert-True ($Path -ceq (Join-Path $out 'compose.env')) 'compose path'
    Assert-True ($Fingerprint -ceq ('a' * 64)) 'compose fingerprint binding'
    $script:writerEntered = $true
    if ($script:leakWriter) { Write-Output 'unexpected writer output' }
}
function Set-OwnerEnvironment {
    param($Map,[string]$Cluster)
    Assert-True ($Cluster -ceq '7720967072081985574') 'installer cluster binding'
    $script:installerEntered = $true
}

$environmentNames = @('NEXUS_RUNTIME_FINGERPRINT','COMPOSE_PROJECT_NAME','COMPOSE_FILE','COMPOSE_PROFILES','COMPOSE_ENV_FILES')
$saved = @{}
foreach ($name in $environmentNames) { $saved[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
try {
    Reset-Fixture
    $cold = @(Get-RuntimeFingerprint 6> (Join-Path $out 'cold-information.txt'))
    Assert-True ($cold.Count -eq 1) 'cold return cardinality'
    Assert-True ($cold[0] -is [Collections.IDictionary]) 'cold return type'
    Assert-True ($cold[0].fingerprint -ceq ('a' * 64)) 'cold fingerprint'
    Assert-True ($script:fixtureCalls -eq 1) 'cold subprocess count'
    $progress = Get-Content -LiteralPath (Join-Path $out 'cold-information.txt') -Raw
    Assert-True ($progress.Contains('START Runtime/runtime-fingerprint')) 'visible START information stream'
    Assert-True ($progress.Contains('PASSED Runtime/runtime-fingerprint')) 'visible PASSED information stream'
    $cached = @(Get-RuntimeFingerprint)
    Assert-True ($cached.Count -eq 1 -and $cached[0] -is [Collections.IDictionary]) 'cached cardinality/type'
    Assert-True ($cached[0].fingerprint -ceq $cold[0].fingerprint -and $script:fixtureCalls -eq 1) 'cached no subprocess'

    foreach ($mode in @('cold','cached')) {
        Reset-Fixture
        if ($mode -eq 'cached') { $script:state.runtime = $cold[0] }
        $arguments = @(Use-OwnerEnvironment @{} 6> (Join-Path $out ($mode + '-environment-information.txt')))
        Assert-True ($arguments.Count -eq 5) ($mode + ' exact five arguments')
        $expected = @('compose','--env-file',(Join-Path $out 'compose.env'),'-f',$composePath)
        for ($i=0; $i -lt 5; $i++) {
            Assert-True ($arguments[$i] -is [string] -and $arguments[$i] -ceq $expected[$i]) ($mode + ' argument ' + $i)
        }
        Assert-True ($script:writerEntered -and $script:installerEntered) ($mode + ' writer and installer entered')
    }

    foreach ($bad in @(
        [ordered]@{schemaVersion='wrong';fingerprint=('a' * 64);inputs=307},
        [ordered]@{schemaVersion='acc01-runtime-inputs-v1';fingerprint='bad';inputs=307},
        [ordered]@{schemaVersion='acc01-runtime-inputs-v1';fingerprint=('a' * 64);inputs=0},
        [ordered]@{schemaVersion='acc01-runtime-inputs-v1';fingerprint=('a' * 64);inputs='307'},
        [ordered]@{schemaVersion='acc01-runtime-inputs-v1';fingerprint=('a' * 64);inputs=307;extra='rejected'}
    )) {
        Reset-Fixture
        $script:fixture = $bad
        $rejected = $false
        try { $null = @(Use-OwnerEnvironment @{} 6> (Join-Path $out 'malformed-information.txt')) }
        catch {
            $rejected = $true
            $diagnostic = New-ValidationFailureDiagnostic $_
            Assert-True ($diagnostic.errorId -ceq 'ReturnShapeRejected') 'malformed safe identifier'
        }
        Assert-True ($rejected -and -not $script:writerEntered -and -not $script:installerEntered) 'malformed fails before writer'
    }
    Reset-Fixture
    $script:state.runtime = @($cold[0],$cold[0])
    $rejected = $false
    try { $null = @(Get-RuntimeFingerprint) } catch { $rejected = $true }
    Assert-True $rejected 'cached array rejected'
    Reset-Fixture
    $script:state.runtime = [pscustomobject]@{
        schemaVersion='acc01-runtime-inputs-v1';fingerprint=('a' * 64);inputs=307
    }
    $rejected = $false
    try { $null = @(Get-RuntimeFingerprint) } catch { $rejected = $true }
    Assert-True $rejected 'cached non-dictionary type rejected'
    $script:fixture = $cold[0]
    Reset-Fixture
    $script:leakWriter = $true
    $rejected = $false
    try { $null = @(Use-OwnerEnvironment @{} 6> (Join-Path $out 'writer-information.txt')) }
    catch { $rejected = $true }
    Assert-True ($rejected -and -not $script:installerEntered) 'unexpected writer success output rejected'
    $script:leakWriter = $false

    Set-ValidationOperation 'compose-environment-write'
    try { throw 'password=R10_PRIVATE_SENTINEL postgres://private-secret' }
    catch { $diagnostic = New-ValidationFailureDiagnostic $_ }
    Assert-True ($diagnostic.stage -ceq 'Runtime' -and $diagnostic.operation -ceq 'compose-environment-write') 'pre-native location'
    Assert-True ($null -eq $diagnostic.nativeExitCode -and $diagnostic.evidenceDirectory -ceq $out) 'pre-native null exit and evidence'
    Assert-True ($diagnostic.category -ceq 'orchestration_failure' -and $diagnostic.message.Contains('writable')) 'pre-native actionable category/message'
    $json = $diagnostic | ConvertTo-Json -Compress
    Assert-True ($json -notmatch 'PRIVATE_SENTINEL|postgres://|private-secret|password=') 'pre-native no exception payload'
    Set-ValidationOperation 'fingerprint-validation'
    try { $null = ([pscustomobject]@{}).fingerprint }
    catch { $diagnostic = New-ValidationFailureDiagnostic $_ }
    Assert-True ($diagnostic.errorId -ceq 'PropertyNotFoundStrict') 'original safe PowerShell error identifier'
    Set-ValidationOperation 'R10_PRIVATE_SENTINEL'
    try { throw 'another private payload' }
    catch { $diagnostic = New-ValidationFailureDiagnostic $_ }
    Assert-True ($diagnostic.operation -ceq 'unclassified' -and
        ($diagnostic | ConvertTo-Json -Compress) -notmatch 'PRIVATE_SENTINEL|private payload') 'unknown operation is not echoed'

    # Actual native child process, not a simulated exit code. Owner execution only.
    $nativeFailed = $false
    try {
        $null = @(Invoke-RecordedActual 'runtime-build-app' $Python @('-NoProfile','-Command','exit 23') 6> (Join-Path $out 'native-information.txt'))
    } catch {
        $nativeFailed = $true
        $diagnostic = New-ValidationFailureDiagnostic $_
    }
    Assert-True ($nativeFailed -and $diagnostic.nativeExitCode -eq 23) 'native exit preserved'
    Assert-True ($diagnostic.category -ceq 'native_process_failure' -and $diagnostic.errorId -ceq 'NativeProcessFailed') 'native category'
    Assert-True ($diagnostic.operation -ceq 'runtime-build-app' -and $script:failedSubstage -ceq 'runtime-build-app') 'native operation preserved'
    Assert-True ($script:results[$script:results.Count-1].exitCode -eq 23) 'native result evidence'
    $nativeResult = $script:results[$script:results.Count-1]
    Assert-True ((Test-Path -LiteralPath $nativeResult.stdout.fullPath -PathType Leaf) -and
        (Test-Path -LiteralPath $nativeResult.stderr.fullPath -PathType Leaf)) 'native stdout/stderr evidence preserved'
    $nativeProgress = Get-Content -LiteralPath (Join-Path $out 'native-information.txt') -Raw
    Assert-True ($nativeProgress.Contains('FAILED Runtime/runtime-build-app (exit 23)')) 'native failure information stream'

    # The other confirmed captured logger caller: Ensure-Runtime returns an
    # integrity object after build/recreate logging. All deployment effects stubbed.
    function Invoke-Recorded {
        param($Name,$Executable,$Arguments)
        if ($Name -notin @('runtime-build-app','runtime-recreate-app')) {
            throw 'Unexpected deployment fixture operation.'
        }
        Invoke-RecordedActual $Name 'Invoke-FixtureNative' @()
        $script:imageBuilt = $true
    }
    function Get-ImageFacts {
        param($Image)
        if (-not $script:imageBuilt) { return $null }
        return @{fingerprint=('a' * 64);imageId=('sha256:' + ('b' * 64))}
    }
    function Get-TaskAppFacts { param($Task) return $null }
    function Wait-AppReady { }
    function Assert-RunningApplication {
        param($Map,$ComposeArgs)
        return @{schemaVersion='fixture-integrity';fingerprint=('a' * 64)}
    }
    Reset-Fixture
    $script:state.runtime = $cold[0]
    $script:imageBuilt = $false
    $script:fixture = $cold[0]
    $integrity = @(Ensure-Runtime @{
        NEXUS_DEMO_TASK_ID='acc01-fixture';NEXUS_DEMO_APP_IMAGE='fixture-app'
    } @('compose','--env-file','fixture.env','-f','fixture.yaml') 6> (Join-Path $out 'build-information.txt'))
    Assert-True ($integrity.Count -eq 1 -and $integrity[0] -is [Collections.IDictionary]) 'build/recreate integrity return cardinality/type'
    Assert-True ($integrity[0].schemaVersion -ceq 'fixture-integrity') 'build/recreate return not progress text'
    $buildProgress = Get-Content -LiteralPath (Join-Path $out 'build-information.txt') -Raw
    Assert-True ($buildProgress.Contains('PASSED Runtime/runtime-build-app') -and
        $buildProgress.Contains('PASSED Runtime/runtime-recreate-app')) 'build/recreate progress isolated'

    # Existing guard source remains present; these are supplementary to the
    # executable stream tests above, not claims of Docker/SQL validation.
    $body = [IO.File]::ReadAllText($source)
    foreach ($guard in @(
        'Set-StrictMode -Version Latest','Explicit OwnerRun is required',
        'TaskId matching the validated Owner config','Existing task-owned volume verification failed.',
        'PostgreSQL container changed during runtime deployment.',
        'Existing database identity, cluster or required revision verification failed.',
        'Running application does not match required runtime fingerprint.'
    )) { Assert-True ($body.Contains($guard)) 'deployment guard retained' }
    Assert-True ($body.Contains('$failureDiagnostic = New-ValidationFailureDiagnostic $_') -and
        $body.Contains('failureContext=$failureDiagnostic') -and
        $body.Contains("`$failedDiagnostics['failure'] = `$failureDiagnostic")) 'outer catch/report retain sanitized context'
    [ordered]@{
        schemaVersion='acc01-org-r10-powershell-regression-v1'
        status='passed'; assertions=$script:passed; evidenceDirectory=$out
        dockerExecuted=$false; databaseExecuted=$false; productionAllowed=$false
    } | ConvertTo-Json -Compress
} finally {
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name,$saved[$name],'Process')
    }
}
exit 0
