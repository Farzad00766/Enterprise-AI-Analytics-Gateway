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
