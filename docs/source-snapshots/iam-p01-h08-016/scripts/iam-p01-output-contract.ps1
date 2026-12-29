# IAM-P01 H08/012 machine-readable output contract helpers.
# Dot-sourced by the Owner workflows; no side effects on import.
# stdout is reserved for exactly one strict JSON document. Human-readable
# diagnostics travel on stderr and are preserved separately by the capture.
function Invoke-IsolatedOwnerCapture {
    param(
        [Parameter(Mandatory = $true)][string]$PowerShellPath,
        [Parameter(Mandatory = $true)][string]$ScriptPath,
        [string[]]$Arguments = @()
    )
    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $PowerShellPath
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.CreateNoWindow = $true
    $startInfo.StandardOutputEncoding = [Text.UTF8Encoding]::new($false)
    $startInfo.StandardErrorEncoding = [Text.UTF8Encoding]::new($false)
    $startInfo.ArgumentList.Add('-NoProfile')
    $startInfo.ArgumentList.Add('-File')
    $startInfo.ArgumentList.Add($ScriptPath)
    foreach ($argument in @($Arguments)) {
        $startInfo.ArgumentList.Add([string]$argument)
    }
    $process = [Diagnostics.Process]::Start($startInfo)
    try {
        $stdoutTask = $process.StandardOutput.ReadToEndAsync()
        $stderrTask = $process.StandardError.ReadToEndAsync()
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
    if ($capture.Code -ne 0) {
        throw ('Owner validation stage failed: ' + $StageName)
    }
    $evidenceLine = @($capture.Output | Select-String -Pattern '^Evidence:\s+(.+)$' | Select-Object -Last 1)
    if ($evidenceLine.Count -ne 1) {
        throw ('Owner validation stage did not report evidence path: ' + $StageName)
    }
    return [pscustomobject]@{
        Code = $capture.Code
        Output = $capture.Output
        StandardOutput = $capture.StandardOutput
        StandardError = $capture.StandardError
        EvidenceDirectory = ([string]$evidenceLine[0].Line -replace '^Evidence:\s+', '').Trim()
    }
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
