# Owner-operated live READ-ONLY full validator regression, deliberately not
# included in offline SourceContracts. No mocks or AST-only helper extraction.
param(
    [Parameter(Mandatory=$true)][switch]$OwnerRun,
    [Parameter(Mandatory=$true)][string]$ConfigFile,
    [Parameter(Mandatory=$true)][string]$Python,
    [Parameter(Mandatory=$true)][string]$TaskId
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if (-not $OwnerRun) { throw 'Explicit OwnerRun required.' }
$validator=Join-Path $PSScriptRoot '..\..\scripts\acc01-org-owner-validation.ps1'
# Invoke the entire script in this process and in a new no-profile process.
# Both run its own preferences, actual functions, dispatcher and finally/report.
& $validator -OwnerRun -Stage Readiness -ConfigFile $ConfigFile -Python $Python -TaskId $TaskId
if ($LASTEXITCODE -ne 0) { throw 'STOP: in-process full-context readiness failed.' }
& pwsh -NoProfile -File $validator -OwnerRun -Stage Readiness `
    -ConfigFile $ConfigFile -Python $Python -TaskId $TaskId
if ($LASTEXITCODE -ne 0) { throw 'STOP: independent full-context readiness failed.' }
Write-Output 'Both full-validator readiness contexts passed; journey not executed.'
