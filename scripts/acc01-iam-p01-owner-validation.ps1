# Owner-operated checks for P01 source; durable integration remains incomplete.
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('SourceIntegrity','AuthorizationContracts','Domain','Application','Boundaries','Preservation','Console','Contracts','MemoryHTTP','PostgreSQL','DurableHTTP','Browser')]
    [string]$Stage,
    [switch]$OwnerRun,
    [string]$Python,
    [string]$Attestation,
    [string]$Secrets,
    [string]$ApprovedAuditBodySha256,
    [string]$ApprovedAuthorizationBodiesSha256,
    [long]$ApprovedMaxDatabaseBytes = 0,
    [string]$BrowserExecutable,
    [string]$BaseUrl = 'http://127.0.0.1:8765',
    [string]$Account,
    [string]$OrganizationId,
    [string]$AdmittedSubject,
    [string]$RunId,
    [string]$CandidateSha256,
    [string]$PasswordFile
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
if (-not $OwnerRun) { throw 'OwnerRun required; no stage executed.' }
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $root 'scripts\iam-p01-output-contract.ps1')
$manifestPath = Join-Path $root 'docs\acc01-iam-p01-source-delta.json'
if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
    throw 'P01 source inventory missing.'
}
if ([string]::IsNullOrWhiteSpace($Python)) {
    $Python = Join-Path $root '.venv-fp005\Scripts\python.exe'
}
$out = Join-Path $env:LOCALAPPDATA ('Temp\opencode\acc01-iam-p01-validation-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($out)
$rows = [Collections.Generic.List[object]]::new()
$status = 'failed'
$diagnostic = 'stage-failed'
$beforePath = $env:PYTHONPATH
$beforeBytecode = $env:PYTHONDONTWRITEBYTECODE
$beforeUserSite = $env:PYTHONNOUSERSITE
$beforeHome = $env:PYTHONHOME
$beforeLocation = Get-Location
$observedInventoryStatus = $null
$observedInventoryBaseline = $null
$expectedInventoryStatus = 'IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION'
$expectedInventoryBaseline = '9ce8e8944783296704c2366d16ebf4ff8ef666a6'

function Assert-Inventory {
    $inventory = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $script:observedInventoryStatus = [string]$inventory.status
    $script:observedInventoryBaseline = [string]$inventory.baselineCommit
    if ($inventory.schemaVersion -cne 'iam-p01-h08-018-source-v1' -or
        $inventory.authorization -cne 'IAM-P01-OWNER-AUTH-001' -or
        $inventory.status -cne $expectedInventoryStatus -or
        $inventory.baselineCommit -cne $expectedInventoryBaseline -or
        $inventory.targetRevision -cne 'acc01_008' -or
        $inventory.inventorySelfExcluded -ne $true -or
        $inventory.totalTaskPaths -ne 245 -or
        @($inventory.changedFiles).Count + @($inventory.preservedFiles).Count -ne 245 -or
        $inventory.testsExecuted -ne $true -or
        $inventory.offlineValidationExecuted -ne $true -or
        $inventory.runtimeValidationExecuted -ne $false -or
        $inventory.runtimeAcceptanceGranted -ne $false -or
        $inventory.engineeringAcceptanceGranted -ne $false -or
        $inventory.productionAllowed -ne $false) {
        throw 'Unexpected P01 inventory baseline/status.'
    }
    $preservedPaths = @($inventory.preservedFiles | ForEach-Object { [string]$_.path })
    if (@($inventory.h08ChangedPaths | Where-Object { $_ -in $preservedPaths }).Count -ne 0) {
        throw 'H08 changed-path contract overlaps a frozen predecessor.'
    }
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($row in @($inventory.changedFiles) + @($inventory.preservedFiles)) {
        $relative = [string]$row.path
        if ($relative -cnotmatch '^[A-Za-z0-9_./-]+$' -or $relative.StartsWith('/') -or
            $relative.Contains('..') -or -not $seen.Add($relative)) {
            throw 'Invalid/duplicate source inventory path.'
        }
        $file = Get-Item -LiteralPath (Join-Path $root $relative) -Force
        if ($file.PSIsContainer -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Regular source files required.'
        }
        if ($file.Length -ne $row.bytes -or
            (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.sha256) {
            throw 'P01 source/preserved identity mismatch.'
        }
    }
}

function Invoke-Check {
    param([string]$Name,[string]$Program,[string[]]$Arguments)
    $stdout = Join-Path $out ($Name + '.stdout.txt')
    $stderr = Join-Path $out ($Name + '.stderr.txt')
    & $Program @Arguments 1> $stdout 2> $stderr
    $code = $LASTEXITCODE
    $rows.Add([ordered]@{
        name=$Name; exitCode=$code
        stdoutSha256=(Get-FileHash -LiteralPath $stdout -Algorithm SHA256).Hash.ToLowerInvariant()
        stderrSha256=(Get-FileHash -LiteralPath $stderr -Algorithm SHA256).Hash.ToLowerInvariant()
    })
    if ($code -ne 0) { throw 'Owner check failed; inspect captured evidence.' }
}

function Read-OwnerPassword {
    param([string]$Prompt)
    if (-not [string]::IsNullOrWhiteSpace($PasswordFile)) {
        $item = Get-Item -LiteralPath $PasswordFile -Force
        if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Regular protected password file required.'
        }
        $value = [IO.File]::ReadAllText($PasswordFile).Trim()
        if ($value.Length -lt 15 -or $value.Length -gt 1024) { throw 'Invalid password file.' }
        return $value
    }
    $secure = Read-Host -AsSecureString $Prompt
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

try {
    Set-Location $root
    Assert-Inventory
    if ($Stage -in @('SourceIntegrity','AuthorizationContracts')) {
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
            $diagnostic = 'owner-python-missing-no-install'
            throw 'Existing Owner interpreter required; do not install automatically.'
        }
        $paths = @(
            'packages/domain/src', 'packages/application/src', 'packages/persistence/src',
            'packages/identity-adapters/src', 'packages/policy-engine/src', 'apps/control-plane/src'
        ) | ForEach-Object { Join-Path $root $_ }
        $env:PYTHONPATH = $paths -join [IO.Path]::PathSeparator
        $env:PYTHONHOME = $null
        $env:PYTHONNOUSERSITE = '1'
        $env:PYTHONDONTWRITEBYTECODE = '1'
        if ($Stage -eq 'SourceIntegrity') {
            Invoke-Check -Name 'fixed-h08-source-inventory-contract' -Program $Python -Arguments @(
                '-B',(Join-Path $root 'scripts\iam_p01_isolated_owner.py'),
                '--owner-run','--action','source-integrity'
            )
        } else {
            Invoke-Check -Name 'authorization-source-contracts' -Program $Python -Arguments @(
                '-B',(Join-Path $root 'scripts\iam_p01_authorization_contracts.py'),
                '--owner-run','--source-only'
            )
        }
    }
    if ($Stage -eq 'PostgreSQL') {
        if ([string]::IsNullOrWhiteSpace($Attestation) -or [string]::IsNullOrWhiteSpace($Secrets) -or
            [string]::IsNullOrWhiteSpace($ApprovedAuditBodySha256) -or
            [string]::IsNullOrWhiteSpace($ApprovedAuthorizationBodiesSha256) -or $ApprovedMaxDatabaseBytes -lt 1) {
            throw 'Exact Owner attestation, secrets, reviewed Audit body pin and database bound required.'
        }
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Existing Owner interpreter required.' }
        $env:PYTHONPATH = @('packages/domain/src','packages/application/src','packages/persistence/src',
            'packages/identity-adapters/src','packages/policy-engine/src','apps/control-plane/src','scripts'
        ) | ForEach-Object { Join-Path $root $_ } | Join-String -Separator ([IO.Path]::PathSeparator)
        $env:PYTHONHOME = $null; $env:PYTHONNOUSERSITE = '1'; $env:PYTHONDONTWRITEBYTECODE = '1'
        Invoke-Check -Name 'postgresql-validation' -Program $Python -Arguments @(
            (Join-Path $root 'scripts\iam_p01_postgresql_validation.py'), '--owner-run',
            '--attestation', $Attestation, '--secrets', $Secrets,
            '--output', (Join-Path $out 'postgresql-validation.json'),
            '--approved-audit-body-sha256', $ApprovedAuditBodySha256,
            '--approved-max-database-bytes', [string]$ApprovedMaxDatabaseBytes,
            '--approved-authorization-bodies-sha256', $ApprovedAuthorizationBodiesSha256
        )
    } elseif ($Stage -eq 'DurableHTTP') {
        if ([string]::IsNullOrWhiteSpace($Account)) { throw 'Explicit synthetic probe account required.' }
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Existing Owner interpreter required.' }
        $probe = Join-Path $root 'scripts\iam_p01_durable_probe.py'
        $probePassword = Read-OwnerPassword 'P01 probe account password (stdin, never argv)'
        try {
            $probeArgs = @('--owner-run','--base-url',$BaseUrl,'--account',$Account,
                '--output',(Join-Path $out 'durable-http.json'))
            if (-not [string]::IsNullOrWhiteSpace($OrganizationId)) { $probeArgs += @('--organization-id',$OrganizationId) }
            if (-not [string]::IsNullOrWhiteSpace($AdmittedSubject)) { $probeArgs += @('--admitted-subject',$AdmittedSubject) }
            $probePassword | & $Python $probe @probeArgs
            if ($LASTEXITCODE -ne 0) { throw 'Owner durable HTTP probe failed.' }
            $rows.Add([ordered]@{name='durable-http';exitCode=$LASTEXITCODE})
        } finally {
            $probePassword = $null
        }
    } elseif ($Stage -eq 'Browser') {
        if ([string]::IsNullOrWhiteSpace($BrowserExecutable) -or -not (Test-Path -LiteralPath $BrowserExecutable -PathType Leaf) -or
            [string]::IsNullOrWhiteSpace($Account)) {
            throw 'Explicit reviewed browser executable and synthetic account required.'
        }
        $node = Join-Path $root '.tools\node-v26.15.0-verified\node.exe'
        if (-not (Test-Path -LiteralPath $node -PathType Leaf) -or
            (Get-FileHash -LiteralPath $node -Algorithm SHA256).Hash.ToLowerInvariant() -ne
            '833569f1bb586ea2e7547383f02b5f1fc3fb70fd9204399c40625603c3794588') {
            throw 'Reviewed Node executable unavailable or identity mismatch.'
        }
        $manifestCandidate = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ([string]::IsNullOrWhiteSpace($RunId) -or $RunId -cnotmatch '^nexus-val-[a-f0-9]{32}$' -or
            [string]::IsNullOrWhiteSpace($CandidateSha256) -or $CandidateSha256 -cne $manifestCandidate) {
            try {
                $null = Write-SanitizedBrowserFailureDiagnostics -Directory $out `
                    -RunId $RunId -CandidateSha256 $CandidateSha256 `
                    -FailureClassification 'UNEXPECTED_FAILURE' -FailedCheckId 'arguments.binding' `
                    -ValidatorExitCode 1
            } catch {}
            throw 'Current-run Browser candidate/run binding required.'
        }
        try {
            $script:browserPassword = Read-OwnerPassword 'Synthetic account password (stdin, never argv)'
        } catch {
            try {
                $null = Write-SanitizedBrowserFailureDiagnostics -Directory $out `
                    -RunId $RunId -CandidateSha256 $CandidateSha256 `
                    -FailureClassification 'INPUT_UNAVAILABLE' -FailedCheckId 'input.producer' `
                    -ValidatorExitCode 1
            } catch {}
            throw
        }
        try {
            $browserScript = Join-Path $root 'scripts\iam-p01-browser-validation.mjs'
            $browserStdout = Join-Path $out 'browser-journeys.stdout.txt'
            $browserStderr = Join-Path $out 'browser-journeys.stderr.txt'
            $browserArgs = @(
                '--owner-run', '--browser', $BrowserExecutable, '--base-url', $BaseUrl,
                '--account', $Account, '--output', $out, '--run-id', $RunId,
                '--candidate-sha256', $CandidateSha256,
                '--installed-revision', 'acc01_008'
            )
            try {
                $script:browserPassword | & $node $browserScript @browserArgs 1> $browserStdout 2> $browserStderr
                $browserCode = $LASTEXITCODE
            } catch {
                try {
                    $null = Write-SanitizedBrowserFailureDiagnostics -Directory $out `
                        -RunId $RunId -CandidateSha256 $CandidateSha256 `
                        -FailureClassification 'PROCESS_INVOCATION_FAILED' `
                        -FailedCheckId 'process.invoke-node' -ValidatorExitCode 1
                } catch {}
                throw
            }
            $rows.Add([ordered]@{
                name = 'browser-journeys'
                exitCode = $browserCode
                stdoutSha256 = (Get-FileHash -LiteralPath $browserStdout -Algorithm SHA256).Hash.ToLowerInvariant()
                stderrSha256 = (Get-FileHash -LiteralPath $browserStderr -Algorithm SHA256).Hash.ToLowerInvariant()
            })
            if ($browserCode -ne 0) { throw 'Owner browser journey validation failed.' }
        } finally {
            $script:browserPassword = $null
        }
    }
    if ($Stage -in @('Domain','Application','Boundaries','Preservation','Contracts','MemoryHTTP')) {
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
            $diagnostic = 'owner-python-missing-no-install'
            throw 'Existing Owner interpreter required; do not install automatically.'
        }
        $paths = @(
            'packages/domain/src', 'packages/application/src', 'packages/persistence/src',
            'packages/identity-adapters/src', 'packages/policy-engine/src', 'apps/control-plane/src'
        ) | ForEach-Object { Join-Path $root $_ }
        $env:PYTHONPATH = $paths -join [IO.Path]::PathSeparator
        $env:PYTHONHOME = $null
        $env:PYTHONNOUSERSITE = '1'
        $env:PYTHONDONTWRITEBYTECODE = '1'
        switch ($Stage) {
            'Domain' { $folder='tests/identity'; $pattern='test_iam_p01_domain.py' }
            'Application' { $folder='tests/identity'; $pattern='test_iam_p01_directory.py' }
            'Boundaries' { $folder='tests/architecture'; $pattern='test_iam_p01_boundaries.py' }
            'Preservation' { $folder='tests/identity'; $pattern='test_iam_p01_preservation.py' }
            'Contracts' { $folder='tests/identity'; $pattern='test_iam_p01_contracts.py' }
            'MemoryHTTP' { $folder='tests/fp005'; $pattern='test_iam_p01_memory_http.py' }
        }
        Invoke-Check -Name $Stage -Program $Python -Arguments @(
            '-m','unittest','discover','-s',$folder,'-p',$pattern,'-v'
        )
        if ($Stage -eq 'Application') {
            Invoke-Check -Name 'management-command-contracts' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_management.py','-v'
            )
            Invoke-Check -Name 'iam-audit-capacity-contracts' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_audit.py','-v'
            )
            Invoke-Check -Name 'postgresql-root-negative-boundaries' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_postgresql_boundary.py','-v'
            )
            Invoke-Check -Name 'isolated-owner-plan-dispatch' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_isolated_owner.py','-v'
            )
            Invoke-Check -Name 'h06-preparation-and-capability-regressions' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_h06.py','-v'
            )
            Invoke-Check -Name 'h06-sanitized-diagnostic-regressions' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_prepare_diagnostic.py','-v'
            )
            Invoke-Check -Name 'h07-enrollment-permission-and-atomicity' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_h07.py','-v'
            )
            Invoke-Check -Name 'h08-successor-and-policy-contracts' -Program $Python -Arguments @(
                '-m','unittest','discover','-s','tests/identity','-p','test_iam_p01_h08*.py','-v'
            )
        }
    }
    if ($Stage -eq 'Console') {
        $pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
        foreach ($task in @('typecheck','test','build')) {
            Invoke-Check -Name ('frontend-' + $task) -Program $pwsh -Arguments @(
                '-NoProfile','-File',(Join-Path $root 'scripts\fp003-node.ps1'),'-Task',$task
            )
        }
    }
    Assert-Inventory
    $status = 'passed'
    $diagnostic = 'selected-source-stage-only'
} catch {
    if ($diagnostic -eq 'stage-failed') {
        $diagnostic = if ($Stage -eq 'SourceIntegrity') {
            'source-inventory-contract-rejected'
        } else {
            'owner-check-failed'
        }
    }
    throw
} finally {
    $env:PYTHONPATH = $beforePath
    $env:PYTHONDONTWRITEBYTECODE = $beforeBytecode
    $env:PYTHONNOUSERSITE = $beforeUserSite
    $env:PYTHONHOME = $beforeHome
    Set-Location $beforeLocation
    $diagnosticsPath = $null
    $diagnosticsSha256 = $null
    $diagnosticsPresent = $false
    if ($Stage -in @('PostgreSQL', 'Browser')) {
        $runnerDiagnosticsName = if ($Stage -ceq 'PostgreSQL') {
            'postgresql-validation-diagnostics.json'
        } else {
            'browser-validation-diagnostics.json'
        }
        $runnerDiagnosticsPath = Join-Path $out $runnerDiagnosticsName
        if (Test-Path -LiteralPath $runnerDiagnosticsPath -PathType Leaf) {
            $runnerDiagnosticsItem = Get-Item -LiteralPath $runnerDiagnosticsPath -Force
            if (-not $runnerDiagnosticsItem.PSIsContainer -and
                ($runnerDiagnosticsItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) {
                $diagnosticsPath = $runnerDiagnosticsPath
                $diagnosticsSha256 = (Get-FileHash -LiteralPath $runnerDiagnosticsPath -Algorithm SHA256).Hash.ToLowerInvariant()
                $diagnosticsPresent = $true
            }
        }
    }
    $report = [ordered]@{
        schemaVersion='iam-p01-partial-validation-v2'
        stage=$Stage; status=$status; diagnostic=$diagnostic
        evidenceDirectory=$out
        diagnosticsExpected=($Stage -in @('PostgreSQL', 'Browser'))
        diagnosticsPresent=$diagnosticsPresent
        diagnosticsPath=$diagnosticsPath
        diagnosticsSha256=$diagnosticsSha256
        sourceInventorySha256=(Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()
        inventoryContract=[ordered]@{
            expectedStatus=$expectedInventoryStatus
            observedStatus=$observedInventoryStatus
            expectedBaselineCommit=$expectedInventoryBaseline
            observedBaselineCommit=$observedInventoryBaseline
        }
        results=@($rows.ToArray())
        memorySourcePathImplemented=$true; durableSourcePathImplemented=$true
        runtimeAcceptanceGranted=$false
        engineeringAcceptanceGranted=$false; productionAllowed=$false
    }
    $report | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $out 'report.json') -Encoding utf8NoBOM
    Write-Output ('Evidence: ' + $out)
}
