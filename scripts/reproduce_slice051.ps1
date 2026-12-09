# User-operated only. No Docker, migrations, grants or automatic diagnostic-to-validation transition.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Preflight', 'Diagnostic', 'Validation')]
    [string]$Stage,
    [ValidateSet('WorkspaceRequired', 'WorkspaceRevocation', 'OrganizationRevocation', 'ForeignWorkspace', 'WorkspaceSequence', 'ContextSuite', 'Combined')]
    [string]$Scenario = 'WorkspaceRequired',
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z][a-z0-9-]{0,40}$')]
    [string]$EvidenceTag,
    [switch]$ConfirmDisposableFixtureCleanup,
    [switch]$DiagnosticEvidenceReviewed
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv-validation\Scripts\python.exe'
$prefix = "docs/slice-05-1-remediation-$EvidenceTag"

function Invoke-Checked([string[]]$Arguments) {
    & $python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw 'Command failed; execution is stopped. Preserve the fresh evidence.'
    }
}

try {
    Set-Location $root
    if (-not (Test-Path $python)) { throw 'Existing validation interpreter required' }
    if (Test-Path "$prefix-*.json") { throw 'Evidence tag already used; choose a fresh tag' }
    if ($Stage -ne 'Preflight' -and -not $ConfirmDisposableFixtureCleanup) {
        throw 'Explicit review/confirmation of named synthetic fixture TRUNCATE effects required'
    }
    if ($Stage -eq 'Validation' -and -not $DiagnosticEvidenceReviewed) {
        throw 'Stop: diagnostic evidence must first be reviewed; no automatic continuation'
    }
    # Verify the existing marker, roles and applied head; never provision or migrate.
    Invoke-Checked -Arguments @('scripts/diagnose_slice051.py', '--output', "$prefix-preflight.json")
    if ($Stage -eq 'Preflight') { exit 0 }

    $methods = @{
        WorkspaceRequired = 'test_workspace_requires_explicit_current_membership'
        WorkspaceRevocation = 'test_workspace_membership_revocation_invalidates_context'
        OrganizationRevocation = 'test_revoked_organization_blocks_retained_workspace'
        ForeignWorkspace = 'test_foreign_workspace_ownership_and_unknown_workspace_deny'
    }
    if ($Stage -eq 'Diagnostic') {
        if ($Scenario -eq 'WorkspaceSequence') {
            foreach ($name in @('WorkspaceRequired', 'ForeignWorkspace', 'OrganizationRevocation', 'WorkspaceRevocation')) {
                Invoke-Checked -Arguments @('scripts/run_slice051_tests.py', '--suite', 'postgresql', '--postgresql', '--diagnostics', '--test', $methods[$name], '--output', "$prefix-$name-results.json")
            }
            exit 0
        }
        $suite = if ($Scenario -eq 'Combined') { 'all' } else { 'postgresql' }
        $arguments = @('scripts/run_slice051_tests.py', '--suite', $suite, '--postgresql', '--diagnostics', '--output', "$prefix-results.json")
        if ($methods.ContainsKey($Scenario)) { $arguments += @('--test', $methods[$Scenario]) }
        Invoke-Checked -Arguments $arguments
        exit 0
    }

    $targeted = @('scripts/run_slice051_tests.py', '--suite', 'postgresql', '--postgresql', '--diagnostics', '--output', "$prefix-targeted-results.json")
    foreach ($name in @('WorkspaceRequired', 'WorkspaceRevocation', 'OrganizationRevocation', 'ForeignWorkspace')) {
        $targeted += @('--test', $methods[$name])
    }
    Invoke-Checked -Arguments $targeted
    Invoke-Checked -Arguments @('scripts/run_slice051_tests.py', '--suite', 'postgresql', '--postgresql', '--diagnostics', '--test', 'test_authoritative_positive_and_read_only_snapshot', '--test', 'test_runtime_cannot_read_credentials_or_mutate_or_assume_owner', '--test', 'test_capability_acl_schema_and_nested_dependencies', '--output', "$prefix-positive-results.json")
    Invoke-Checked -Arguments @('scripts/run_slice051_tests.py', '--suite', 'postgresql', '--postgresql', '--diagnostics', '--output', "$prefix-postgresql-results.json")
    Invoke-Checked -Arguments @('scripts/run_slice051_tests.py', '--suite', 'all', '--postgresql', '--diagnostics', '--output', "$prefix-all-results.json")
    Invoke-Checked -Arguments @('scripts/validate_foundation.py', '--require-jsonschema', '--require-openapi', '--output', "$prefix-foundation-results.json")
    exit 0
}
catch {
    # Deliberately do not print arbitrary exception text or captured Python/driver details.
    [Console]::Error.WriteLine('Stopped. Review preconditions and any fresh sanitized report; no later step ran.')
    exit 1
}
