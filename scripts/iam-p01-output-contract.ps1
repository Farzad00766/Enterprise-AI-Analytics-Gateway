# IAM-P01 H08/012 machine-readable output contract helpers.
# Dot-sourced by the Owner workflows; no side effects on import.
# stdout is reserved for exactly one strict JSON document. Human-readable
# diagnostics travel on stderr and are preserved separately by the capture.
function Invoke-IsolatedProcessCapture {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [string]$WorkingDirectory,
        [hashtable]$Environment,
        [AllowNull()][AllowEmptyString()][string]$StandardInputText
    )
    $redirectInput = $PSBoundParameters.ContainsKey('StandardInputText')
    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $FilePath
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.RedirectStandardInput = $redirectInput
    $startInfo.CreateNoWindow = $true
    if (-not [string]::IsNullOrWhiteSpace($WorkingDirectory)) {
        $startInfo.WorkingDirectory = $WorkingDirectory
    }
    if ($null -ne $Environment) {
        foreach ($key in @($Environment.Keys)) {
            $startInfo.Environment[[string]$key] = [string]$Environment[$key]
        }
    }
    $startInfo.StandardOutputEncoding = [Text.UTF8Encoding]::new($false)
    $startInfo.StandardErrorEncoding = [Text.UTF8Encoding]::new($false)
    if ($redirectInput) {
        $startInfo.StandardInputEncoding = [Text.UTF8Encoding]::new($false)
    }
    foreach ($argument in @($Arguments)) {
        $startInfo.ArgumentList.Add([string]$argument)
    }
    $process = [Diagnostics.Process]::Start($startInfo)
    try {
        $stdoutTask = $process.StandardOutput.ReadToEndAsync()
        $stderrTask = $process.StandardError.ReadToEndAsync()
        if ($redirectInput) {
            try {
                if (-not [string]::IsNullOrEmpty($StandardInputText)) {
                    $process.StandardInput.Write($StandardInputText)
                }
                $process.StandardInput.Close()
            } catch {
                try { $process.StandardInput.Close() } catch {}
            }
        }
        $process.WaitForExit()
        $stdout = [string]$stdoutTask.GetAwaiter().GetResult()
        $stderr = [string]$stderrTask.GetAwaiter().GetResult()
        $lines = if ([string]::IsNullOrEmpty($stdout)) { @() } else { @($stdout -split "\r?\n") }
        return [pscustomobject]@{
            Code = [int]$process.ExitCode
            StandardOutput = $stdout
            StandardError = $stderr
            Output = $lines
        }
    } finally {
        $process.Dispose()
    }
}

function Invoke-IsolatedOwnerCapture {
    param(
        [Parameter(Mandatory = $true)][string]$PowerShellPath,
        [Parameter(Mandatory = $true)][string]$ScriptPath,
        [string[]]$Arguments = @()
    )
    $effectiveArguments = @('-NoProfile', '-File', $ScriptPath)
    foreach ($argument in @($Arguments)) {
        $effectiveArguments += [string]$argument
    }
    return Invoke-IsolatedProcessCapture -FilePath $PowerShellPath -Arguments $effectiveArguments
}

function Invoke-IsolatedRunnerStageProcess {
    param(
        [Parameter(Mandatory = $true)][string]$PowerShellPath,
        [Parameter(Mandatory = $true)][string]$RunnerPath,
        [Parameter(Mandatory = $true)][string]$StageName,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )
    $capture = Invoke-IsolatedOwnerCapture -PowerShellPath $PowerShellPath -ScriptPath $RunnerPath -Arguments $Arguments
    if (-not [string]::IsNullOrEmpty($capture.StandardError)) {
        foreach ($line in @($capture.StandardError -split "\r?\n")) {
            if ($line -ne '') { [Console]::Error.WriteLine($line) }
        }
    }
    $evidenceLine = @($capture.Output | Select-String -Pattern '^Evidence:\s+(.+)$' | Select-Object -Last 1)
    $evidenceReported = $evidenceLine.Count -eq 1
    $evidenceDirectory = if ($evidenceReported) {
        ([string]$evidenceLine[0].Line -replace '^Evidence:\s+', '').Trim()
    } else {
        $null
    }
    if ($capture.Code -ne 0) {
        $record = Get-IsolatedStageEvidenceRecord -StageName $StageName `
            -Directory $evidenceDirectory -ExitCode $capture.Code `
            -EvidenceReported $evidenceReported
        if (-not $evidenceReported) { $record.evidenceMissing = $true }
        throw (New-IsolatedStageFailureException `
            -Message ('Owner validation stage failed: ' + $StageName) -Evidence $record)
    }
    if (-not $evidenceReported) {
        $record = Get-IsolatedStageEvidenceRecord -StageName $StageName `
            -Directory '' -ExitCode 0 -EvidenceReported $false
        $record.evidenceMissing = $true
        throw (New-IsolatedStageFailureException `
            -Message ('Owner validation stage did not report evidence path: ' + $StageName) `
            -Evidence $record)
    }
    $record = Get-IsolatedStageEvidenceRecord -StageName $StageName `
        -Directory $evidenceDirectory -ExitCode $capture.Code -EvidenceReported $true
    return [pscustomobject]@{
        Code = $capture.Code
        Output = $capture.Output
        StandardOutput = $capture.StandardOutput
        StandardError = $capture.StandardError
        EvidenceDirectory = $evidenceDirectory
        EvidenceRecord = $record
    }
}

function Resolve-ApprovedEvidenceDirectory {
    param([AllowNull()][AllowEmptyString()][string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path) -or
        [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        return $null
    }
    try {
        $approvedRoot = [IO.Path]::GetFullPath(
            (Join-Path $env:LOCALAPPDATA 'Temp\opencode')).TrimEnd('\', '/')
        $resolved = [IO.Path]::GetFullPath($Path.Trim()).TrimEnd('\', '/')
        $separator = [IO.Path]::DirectorySeparatorChar
        if (-not ($resolved -ieq $approvedRoot -or
            $resolved.StartsWith($approvedRoot + $separator, [StringComparison]::OrdinalIgnoreCase))) {
            return $null
        }
        $item = Get-Item -LiteralPath $resolved -Force -ErrorAction Stop
        if (-not $item.PSIsContainer -or
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            return $null
        }
        $node = $item
        while ($null -ne $node) {
            if (($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                return $null
            }
            if ($node.FullName.TrimEnd('\', '/') -ieq $approvedRoot) { break }
            if ($null -eq $node.Parent -or $node.FullName -eq $node.Parent.FullName) {
                return $null
            }
            $node = $node.Parent
        }
        return $resolved
    } catch {
        return $null
    }
}

function Get-ApprovedEvidenceFileRecord {
    param(
        [AllowNull()][AllowEmptyString()][string]$Directory,
        [Parameter(Mandatory = $true)][string]$Name
    )
    $missing = [ordered]@{
        name = $Name; present = $false; path = $null; bytes = $null; sha256 = $null
    }
    if ([string]::IsNullOrWhiteSpace($Directory) -or
        $Name -notmatch '^[A-Za-z0-9._-]+$') {
        return $missing
    }
    try {
        $path = Join-Path $Directory $Name
        $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
        if ($item.PSIsContainer -or
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            return $missing
        }
        return [ordered]@{
            name = $Name; present = $true; path = $item.FullName
            bytes = [long]$item.Length
            sha256 = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    } catch {
        return $missing
    }
}

function Get-IsolatedStageEvidenceRecord {
    param(
        [Parameter(Mandatory = $true)][string]$StageName,
        [AllowNull()][AllowEmptyString()][string]$Directory,
        [int]$ExitCode = 1,
        [bool]$EvidenceReported = $true,
        [string]$ReportFileName = 'report.json',
        [AllowNull()][AllowEmptyString()][string]$DiagnosticsFileName
    )
    $approved = Resolve-ApprovedEvidenceDirectory -Path $Directory
    $report = Get-ApprovedEvidenceFileRecord -Directory $approved -Name $ReportFileName
    $diagnosticsName = if ($PSBoundParameters.ContainsKey('DiagnosticsFileName')) {
        if ([string]::IsNullOrWhiteSpace($DiagnosticsFileName)) { $null } else { $DiagnosticsFileName }
    } elseif ($StageName -ceq 'PostgreSQL') {
        'postgresql-validation-diagnostics.json'
    } elseif ($StageName -ceq 'Browser') {
        'browser-validation-diagnostics.json'
    } else {
        $null
    }
    $diagnostics = if ($null -ne $diagnosticsName) {
        Get-ApprovedEvidenceFileRecord -Directory $approved -Name $diagnosticsName
    } else {
        [ordered]@{
            name = $null; present = $false; path = $null; bytes = $null; sha256 = $null
        }
    }
    $missing = (-not $EvidenceReported) -or ($null -eq $approved) -or (-not [bool]$report.present)
    return [ordered]@{
        stage = $StageName
        exitCode = $ExitCode
        evidenceDirectory = $approved
        reportSha256 = if ($report.present) { [string]$report.sha256 } else { $null }
        reportPresent = [bool]$report.present
        reportBytes = if ($report.present) { [long]$report.bytes } else { $null }
        reportName = $ReportFileName
        diagnosticsPath = if ($diagnostics.present) { [string]$diagnostics.path } else { $null }
        diagnosticsSha256 = if ($diagnostics.present) { [string]$diagnostics.sha256 } else { $null }
        diagnosticsPresent = [bool]$diagnostics.present
        diagnosticsExpected = [bool]($null -ne $diagnosticsName)
        evidenceMissing = [bool]$missing
    }
}

function Write-SanitizedBrowserFailureDiagnostics {
    param(
        [Parameter(Mandatory = $true)][string]$Directory,
        [AllowNull()][AllowEmptyString()][string]$RunId,
        [AllowNull()][AllowEmptyString()][string]$CandidateSha256,
        [Parameter(Mandatory = $true)][string]$FailureClassification,
        [Parameter(Mandatory = $true)][string]$FailedCheckId,
        [int]$ValidatorExitCode = 1
    )
    $approved = Resolve-ApprovedEvidenceDirectory -Path $Directory
    if ($null -eq $approved) {
        throw 'Approved evidence directory required for Browser diagnostics.'
    }
    $allowed = @(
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
    if ($FailureClassification -cnotin $allowed) {
        throw 'Unsupported Browser failure classification.'
    }
    if ($FailedCheckId -cnotmatch '^[a-z][a-z0-9.-]{0,127}$') {
        throw 'Invalid Browser failed check identifier.'
    }
    $safeRunId = if ($null -ne $RunId -and $RunId -cmatch '^nexus-val-[a-f0-9]{32}$') {
        $RunId
    } else {
        $null
    }
    $safeCandidate = if ($null -ne $CandidateSha256 -and $CandidateSha256 -cmatch '^[a-f0-9]{64}$') {
        $CandidateSha256
    } else {
        $null
    }
    $exitCode = if ($ValidatorExitCode -ge 1) { $ValidatorExitCode } else { 1 }
    $path = Join-Path $approved 'browser-validation-diagnostics.json'
    if (Test-Path -LiteralPath $path) {
        $item = Get-Item -LiteralPath $path -Force
        if ($item.PSIsContainer -or
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Unsafe existing Browser diagnostics path.'
        }
        return $path
    }
    $document = [ordered]@{
        schemaVersion = 'iam-p01-browser-validation-diagnostics-v1'
        stage = 'Browser'
        status = 'failed'
        runId = $safeRunId
        candidateSha256 = $safeCandidate
        failureClassification = $FailureClassification
        failedCheckId = $FailedCheckId
        browserExecutableSupplied = $true
        browserExecutableName = 'unavailable'
        checksCompleted = 0
        safeProcessExit = [ordered]@{
            validatorExitCode = $exitCode
            browserProcessExited = $false
            browserProcessExitCode = $null
        }
        redaction = [ordered]@{
            credentialValuesIncluded = $false
            rawBrowserSessionTokensExcluded = $true
            cookiesExcluded = $true
            connectionStringsExcluded = $true
            rawExceptionExcluded = $true
            bounded = $true
        }
        productionAllowed = $false
        acceptanceGranted = $false
    }
    [IO.File]::WriteAllText(
        $path,
        ($document | ConvertTo-Json -Depth 8) + "`n",
        [Text.UTF8Encoding]::new($false)
    )
    return $path
}

function New-IsolatedStageFailureException {
    param(
        [Parameter(Mandatory = $true)][string]$Message,
        [Parameter(Mandatory = $true)]$Evidence
    )
    $exception = [System.InvalidOperationException]::new($Message)
    foreach ($key in @($Evidence.Keys)) {
        $exception.Data[[string]$key] = $Evidence[$key]
    }
    return $exception
}

function Get-StageFailureEvidenceFromStderr {
    param(
        [AllowNull()][AllowEmptyString()][string]$Text,
        [string]$ExpectedStage
    )
    if ([string]::IsNullOrEmpty($Text)) { return $null }
    $marker = 'Stage failure evidence: '
    $found = $null
    foreach ($line in @($Text -split "\r?\n")) {
        if (-not $line.StartsWith($marker, [StringComparison]::Ordinal)) { continue }
        try {
            $parsed = $line.Substring($marker.Length).Trim() |
                ConvertFrom-Json -ErrorAction Stop
            if ($parsed.schemaVersion -ceq 'iam-p01-h08-failed-stage-evidence-v1' -and
                ([string]::IsNullOrWhiteSpace($ExpectedStage) -or
                 $parsed.stage -ceq $ExpectedStage)) {
                $found = $parsed
            }
        } catch {
            continue
        }
    }
    return $found
}

function Get-StageSuccessEvidenceDirectoryFromStdout {
    param(
        [AllowNull()][AllowEmptyString()][string]$Text,
        [string]$ExpectedStage
    )
    if ([string]::IsNullOrEmpty($Text)) { return $null }
    $pattern = if ([string]::IsNullOrWhiteSpace($ExpectedStage)) {
        '^Stage passed: ([A-Za-z0-9]+); external evidence:\s+(.+)$'
    } else {
        '^Stage passed: ' + [Regex]::Escape($ExpectedStage) +
            '; external evidence:\s+(.+)$'
    }
    $line = @($Text -split "\r?\n" | Select-String -Pattern $pattern |
        Select-Object -Last 1)
    if ($line.Count -ne 1) { return $null }
    return [string]$line[0].Matches[0].Groups[$line[0].Matches[0].Groups.Count - 1].Value.Trim()
}

function New-IsolatedOwnerInvocationArguments {
    param(
        [Parameter(Mandatory = $true)][string]$Stage,
        [string]$Directory,
        [string]$Image,
        [string]$UpgradeFrom,
        [string]$ApprovedAuditBodySha256,
        [string]$ApprovedAuthorizationBodiesSha256,
        [long]$ApprovedMaxDatabaseBytes = 0,
        [string]$BrowserExecutable,
        [string]$ConsoleDirectory
    )
    $arguments = @('-OwnerRun', '-Stage', $Stage)
    switch ($Stage) {
        'Preflight' {
            $arguments += @('-Directory', $Directory, '-Image', $Image)
        }
        'Prepare' {
            $arguments += @('-Directory', $Directory, '-Image', $Image)
        }
        'Upgrade' {
            $arguments += @('-Directory', $Directory, '-Image', $Image)
            if (-not [string]::IsNullOrWhiteSpace($UpgradeFrom)) {
                $arguments += @('-UpgradeFrom', $UpgradeFrom)
            }
        }
        'AuthorizationCatalog' {
            $arguments += @('-Directory', $Directory)
        }
        'SQLRegression' {
            $arguments += @('-Directory', $Directory)
        }
        'AuditReview' {
            $arguments += @('-Directory', $Directory)
        }
        'PostgreSQL' {
            $arguments += @('-Directory', $Directory,
                '-ApprovedAuditBodySha256', $ApprovedAuditBodySha256,
                '-ApprovedAuthorizationBodiesSha256', $ApprovedAuthorizationBodiesSha256,
                '-ApprovedMaxDatabaseBytes', [string]$ApprovedMaxDatabaseBytes)
        }
        'Start' {
            $arguments += @('-Directory', $Directory)
            if (-not [string]::IsNullOrWhiteSpace($ConsoleDirectory)) {
                $arguments += @('-ConsoleDirectory', $ConsoleDirectory)
            }
        }
        'DurableHTTP' {
            $arguments += @('-Directory', $Directory)
        }
        'Restart' {
            $arguments += @('-Directory', $Directory)
        }
        'RestartValidation' {
            $arguments += @('-Directory', $Directory)
        }
        'Browser' {
            $arguments += @('-Directory', $Directory)
            if (-not [string]::IsNullOrWhiteSpace($BrowserExecutable)) {
                $arguments += @('-BrowserExecutable', $BrowserExecutable)
            }
        }
        'Seal' {
            $arguments += @('-Directory', $Directory)
        }
        default {
            throw ('Unsupported H08 isolated owner invocation stage: ' + $Stage)
        }
    }
    return $arguments
}

function Write-VerbatimJsonEvidence {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Text
    )
    if ([string]::IsNullOrWhiteSpace($Text)) {
        throw 'Machine-readable evidence text is empty.'
    }
    [IO.File]::WriteAllText($Path, $Text, [Text.UTF8Encoding]::new($false))
}

function Assert-OwnerHashApproval {
    param(
        [AllowNull()][AllowEmptyString()][string]$Value,
        [Parameter(Mandatory = $true)][string]$Expected,
        [Parameter(Mandatory = $true)][string]$Message
    )
    if ([string]::IsNullOrWhiteSpace($Value) -or $Value.Trim() -cne $Expected) {
        throw $Message
    }
    return $Value.Trim()
}

function ConvertTo-ApprovedDatabaseBound {
    param(
        [AllowNull()][AllowEmptyString()][string]$Value,
        [Parameter(Mandatory = $true)][long]$CurrentDatabaseBytes
    )
    if ([string]::IsNullOrWhiteSpace($Value)) {
        throw 'Explicit Owner database-size bound is required.'
    }
    $parsed = [long]0
    if (-not [long]::TryParse($Value.Trim(), [ref]$parsed) -or
        $parsed -lt 1 -or $parsed -lt $CurrentDatabaseBytes) {
        throw 'Owner database-size bound must be a positive integer at least the current database size.'
    }
    return $parsed
}

function ConvertFrom-SingleJsonDocument {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Text,
        [Parameter(Mandatory = $true)][string]$StageName
    )
    if ([string]::IsNullOrWhiteSpace($Text)) {
        throw ($StageName + ' machine-readable output is empty.')
    }
    try {
        $options = [System.Text.Json.JsonDocumentOptions]::new()
        $options.CommentHandling = [System.Text.Json.JsonCommentHandling]::Disallow
        $options.AllowTrailingCommas = $false
        $document = [System.Text.Json.JsonDocument]::Parse($Text, $options)
        try {
            if ($document.RootElement.ValueKind -ne [System.Text.Json.JsonValueKind]::Object) {
                throw 'Root JSON value must be an object.'
            }
        } finally {
            $document.Dispose()
        }
        return ($Text | ConvertFrom-Json -ErrorAction Stop)
    } catch {
        throw ($StageName + ' machine-readable output is not a single strict JSON document: ' + $_.Exception.Message)
    }
}

function Assert-AuthorizationCatalogSuccessDocument {
    param(
        [Parameter(Mandatory = $true)]$Document,
        [Parameter(Mandatory = $true)]$Owned
    )
    if ($Document.schemaVersion -cne 'iam-p01-authorization-contracts-v1' -or
        $Document.passed -ne $true -or
        $Document.readOnly -ne $true -or
        $Document.productionAllowed -ne $false -or
        $Document.revision -cne 'acc01_008' -or
        $Document.catalogEnvelopeVerified -ne $true -or
        $Document.installedBodiesMatchPinnedSource -ne $true -or
        $Document.diagnosticsFile -cne 'authorization-catalog-diagnostics.json' -or
        [string]$Document.authorizationBodiesSha256 -notmatch '^[a-f0-9]{64}$' -or
        $Document.runId -cne [string]$Owned.runId -or
        $Document.candidateSha256 -cne [string]$Owned.candidateSha256) {
        throw 'Authorization catalog evidence has incorrect binding.'
    }
}
