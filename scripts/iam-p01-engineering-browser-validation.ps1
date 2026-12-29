# Engineering-only live Targeted Browser validation workflow for IAM P01.
# Clearly separated from the official Owner-only workflow and evidence: it
# creates a new task-owned isolated target under an engineering protected root,
# never reads or reuses preserved targets, and never grants Owner acceptance.
param(
    [switch]$OwnerRun,
    [string]$PrivateParent,
    [string]$EngineRoot = (Join-Path $env:LOCALAPPDATA 'Temp\opencode\iam-p01-engineering-protected'),
    [string]$BrowserExecutable = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    [string]$Image = 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd',
    [string]$EvidenceDirectory
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) {
    [Console]::Error.WriteLine('Engineering validation OwnerRun switch required; no live operation executed.')
    exit 1
}
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$effectiveBrowserExecutable = $BrowserExecutable
$effectiveImage = $Image
. (Join-Path $root 'scripts\iam-p01-h08-browser-targeted-owner.ps1')
$pwsh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
$python = Join-Path $root '.venv-fp005\Scripts\python.exe'
$error.Clear()
$ErrorActionPreference = 'Stop'
$engineRootFull = [IO.Path]::GetFullPath($EngineRoot)
if (-not (Test-Path -LiteralPath $engineRootFull -PathType Container)) {
    $null = [IO.Directory]::CreateDirectory($engineRootFull)
}
$engineRootItem = Get-Item -LiteralPath $engineRootFull -Force
if (-not $engineRootItem.PSIsContainer -or
    ($engineRootItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
    throw 'Engineering validation root must be a regular non-reparse directory.'
}
if ($engineRootFull -ieq 'C:\OwnerProtected' -or
    $engineRootFull.StartsWith('C:\OwnerProtected\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Engineering validation must not use the preserved Owner protected root.'
}
if ([string]::IsNullOrWhiteSpace($PrivateParent)) {
    $privateParent = Join-Path $engineRootFull ('IAM-P01-ENG-BROWSER-' + [Guid]::NewGuid().ToString('N'))
} else {
    $privateParent = [IO.Path]::GetFullPath($PrivateParent)
}
if ([string]::IsNullOrWhiteSpace($EvidenceDirectory)) {
    $evidenceDirectory = Join-Path $env:LOCALAPPDATA (
        'Temp\opencode\iam-p01-eng-browser-evidence-' + [Guid]::NewGuid().ToString('N')
    )
} else {
    $evidenceDirectory = [IO.Path]::GetFullPath($EvidenceDirectory)
}
$browserItem = Get-Item -LiteralPath $effectiveBrowserExecutable -Force -ErrorAction Stop
if ($browserItem.PSIsContainer -or
    ($browserItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
    $browserItem.Length -lt 1) {
    throw 'Regular reviewed Browser executable required.'
}
$script:EngineeringPrivateParent = $privateParent
$approvalReader = {
    param([string]$Prompt)
    $runDirs = @(Get-ChildItem -LiteralPath $script:EngineeringPrivateParent -Directory -Force |
        Where-Object { $_.Name -match '^nexus-val-[a-f0-9]{32}$' })
    if ($runDirs.Count -ne 1) {
        throw 'Engineering approval source run missing or ambiguous.'
    }
    $reviewPath = Join-Path $runDirs[0].FullName 'audit-review.json'
    if (-not (Test-Path -LiteralPath $reviewPath -PathType Leaf)) {
        throw 'Engineering approval audit review missing.'
    }
    $review = Get-Content -LiteralPath $reviewPath -Raw | ConvertFrom-Json
    if ($Prompt -like '*authorization body-set*') {
        return [string]$review.authorizationBodiesSha256
    }
    if ($Prompt -like '*installed Audit body*') {
        return [string]$review.installedAuditFunctionBodySha256
    }
    throw 'Unexpected engineering approval prompt.'
}
[Console]::Error.WriteLine('ENGINEERING-ONLY live validation; evidence is not Owner acceptance.')
$code = Invoke-BrowserTargetedOwnerWorkflow -OwnerRun $true `
    -PrivateParent $privateParent -Image $effectiveImage `
    -BrowserExecutable $effectiveBrowserExecutable -ConsoleDirectory '' `
    -Root $root `
    -ManifestPath (Join-Path $root 'docs\acc01-iam-p01-source-delta.json') `
    -StageRunnerPath (Join-Path $root 'scripts\acc01-iam-p01-owner-validation.ps1') `
    -IsolatedOwnerPath (Join-Path $root 'scripts\iam-p01-isolated-owner.ps1') `
    -Python $python -ProtectedRoot $engineRootFull `
    -PowerShellPath $pwsh -FrontendBuildScript (Join-Path $root 'scripts\fp003-node.ps1') `
    -ReadinessScript (Join-Path $root 'scripts\iam_p01_browser_readiness.py') `
    -DockerCommand 'docker' -DockerArgumentsPrefix @() `
    -ReadHostPrompt $approvalReader -EvidenceDirectory $evidenceDirectory `
    -SyntheticProcessOnly:$false
exit ([int]$code)
