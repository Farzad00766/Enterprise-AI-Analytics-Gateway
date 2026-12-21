# Owner-only VAL-AD-001 wrapper. Never loads retained configuration.
param(
    [Parameter(Mandatory=$true)][switch]$OwnerRun,
    [Parameter(Mandatory=$true)][ValidateSet(
        'Plan','Run','Recover','Cleanup','Legacy-Recover','Legacy-Cleanup','Diagnose')][string]$Stage,
    [string]$Python = (Join-Path $PSScriptRoot '..\.venv-fp005\Scripts\python.exe'),
    [string]$Directory,
    [string]$Image,
    [switch]$KeepEnvironment
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { throw 'Explicit OwnerRun required.' }
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$oldPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = @(
        (Join-Path $root 'packages\domain\src'),
        (Join-Path $root 'packages\application\src'),
        (Join-Path $root 'packages\persistence\src'),
        (Join-Path $root 'apps\control-plane\src'),
        (Join-Path $root 'scripts')
    ) -join [IO.Path]::PathSeparator
    $scriptPath = Join-Path $root 'scripts\isolated_r02_validation.py'
    if ($Stage -eq 'Plan') {
        if ($Image -cnotmatch '^postgres@sha256:[a-f0-9]{64}$') { throw 'Reviewed pinned PostgreSQL image required.' }
        $parent = Join-Path $env:LOCALAPPDATA ('Temp\opencode\nexus-validation-owner-' + [Guid]::NewGuid().ToString('N'))
        if (Test-Path -LiteralPath $parent) { throw 'Fresh private parent required.' }
        $null = [IO.Directory]::CreateDirectory($parent)
        # Windows-only Owner environment: protect all credential/evidence children.
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $acl = [Security.AccessControl.DirectorySecurity]::new()
        $acl.SetAccessRuleProtection($true, $false)
        foreach ($principal in @($sid,'S-1-5-18')) {
            $rule = [Security.AccessControl.FileSystemAccessRule]::new(
                [Security.Principal.SecurityIdentifier]::new($principal),
                [Security.AccessControl.FileSystemRights]::FullControl,
                [Security.AccessControl.InheritanceFlags]'ContainerInherit,ObjectInherit',
                [Security.AccessControl.PropagationFlags]::None,
                [Security.AccessControl.AccessControlType]::Allow)
            $acl.AddAccessRule($rule)
        }
        Set-Acl -LiteralPath $parent -AclObject $acl
        & $Python $scriptPath --owner-run --action plan --directory $parent --image $Image
    } else {
        if ([string]::IsNullOrWhiteSpace($Directory)) { throw 'Exact validation directory required.' }
        $arguments = @('--owner-run','--action',$Stage.ToLowerInvariant(),'--directory',$Directory)
        if ($KeepEnvironment) { $arguments += '--keep-environment' }
        & $Python $scriptPath @arguments
    }
    if ($LASTEXITCODE -ne 0) { throw 'Isolated validation stopped; preserve the evidence directory.' }
} finally {
    $env:PYTHONPATH = $oldPythonPath
}
