# FP005-S06-H04 consolidated Owner-controlled validation orchestration.
# Phases are explicit and never auto-advance into provisioning, destructive
# capacity work, migration of the retained lab, aggregation or cleanup.
param(
  [Parameter(Mandatory=$true)]
  [ValidateSet(
    'CandidatePreflight','RetainedMigrationPreflight','RetainedAdvance',
    'RetainedValidation','IndependentFp005Preflight','IndependentFp005Provision',
    'IndependentFp005Validate','IndependentFp004Preflight',
    'IndependentFp004Provision','IndependentFp004Validate','CapacityPreflight',
    'CapacityProvision','HistoricalCapacityCharacterization',
    'CapacityMigrationValidation','OrganizationCapacityValidation','Aggregate',
    'CleanupFp005','CleanupFp004','CleanupCapacity')]
  [string]$Phase,
  [string]$ConfirmRetainedAdvance = '',
  [string]$ConfirmFp005Create = '',
  [string]$ConfirmFp005Initialize = '',
  [string]$ConfirmFp005Migrate = '',
  [string]$ConfirmFp005Preserve = '',
  [string]$ConfirmFp005RunTests = '',
  [string]$ConfirmFp004Create = '',
  [string]$ConfirmFp004Initialize = '',
  [string]$ConfirmFp004Migrate = '',
  [string]$ConfirmFp004Preserve = '',
  [string]$ConfirmFp004RunTests = '',
  [string]$ConfirmCapacityCreate = '',
  [string]$ConfirmCapacityInitialize = '',
  [string]$ConfirmCapacityMigrate007 = '',
  [string]$ConfirmHistoricalCapacity = '',
  [string]$ConfirmCapacityMigrate008 = '',
  [string]$ConfirmCapacityPost = '',
  [string]$ConfirmOrganizationCapacity = '',
  [string]$ConfirmFp005Destroy = '',
  [string]$ConfirmFp004Destroy = '',
  [string]$ConfirmCapacityDestroy = ''
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$root = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$scripts = Join-Path $root 'scripts'
$python = Join-Path $root '.venv-fp005\Scripts\python.exe'
$currentManifest = Join-Path $root 'docs\fp005-publication-candidate.json'
$h04Out = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-h04-evidence'
$resumeOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-resume-evidence'
$finalOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-final-evidence'
$capacityOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-capacity-evidence'
$retainedOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-retained-migration-evidence'
$ownerOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-owner-repair-evidence'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONNOUSERSITE = '1'
foreach ($name in @('PYTHONHOME','PYTHONPATH','PYTHONSTARTUP','PYTHONINSPECT',
                    'VIRTUAL_ENV','VIRTUAL_ENV_PROMPT')) {
  Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}

function Stop-Orchestrator {
  param(
    [Parameter(Mandatory=$true)][string]$Reason,
    [int]$ExitCode = 1,
    [string]$Classification = 'ORCHESTRATOR_STOPPED'
  )
  $payload = [ordered]@{
    status = 'OWNER_ORCHESTRATOR_STOPPED'
    phase = $Phase
    classification = $Classification
    reason = $Reason
    nativeExitCode = $ExitCode
    productionAllowed = $false
  }
  Write-Output ($payload | ConvertTo-Json -Compress)
  exit $ExitCode
}

if (-not (Test-Path -LiteralPath $root -PathType Container)) {
  Stop-Orchestrator -Reason 'REPOSITORY_ROOT_MISSING' -ExitCode 2 `
    -Classification 'INTERPRETER_OR_ROOT_FAILURE'
}
foreach ($marker in @('pyproject.toml','scripts\fp005_bootstrap.py',
                      'scripts\fp005_h04_bootstrap_preflight.py',
                      'docs\fp005-publication-candidate.json')) {
  if (-not (Test-Path -LiteralPath (Join-Path $root $marker) -PathType Leaf)) {
    Stop-Orchestrator -Reason ("REQUIRED_REPOSITORY_FILE_MISSING:" + $marker) `
      -ExitCode 2 -Classification 'INTERPRETER_OR_ROOT_FAILURE'
  }
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
  Stop-Orchestrator -Reason 'PINNED_FP005_INTERPRETER_MISSING' -ExitCode 4 `
    -Classification 'INTERPRETER_MISSING'
}
$interpreterProbe = 'import pathlib,sys; root=pathlib.Path(sys.argv[1]).resolve(); ok=pathlib.Path(sys.executable).resolve()==(root/".venv-fp005/Scripts/python.exe").resolve() and pathlib.Path(sys.prefix).resolve()==(root/".venv-fp005").resolve() and sys.version_info[:2]==(3,12); sys.exit(0 if ok else 4)'
$null = & $python -I -B -c $interpreterProbe $root 2>&1
$probeCode = $LASTEXITCODE
if ($probeCode -ne 0) {
  Stop-Orchestrator -Reason 'PINNED_FP005_INTERPRETER_CHECK_FAILED' -ExitCode 4 `
    -Classification 'INTERPRETER_MISMATCH'
}

function Invoke-Python {
  param([Parameter(Mandatory=$true)][string[]]$Arguments)
  if (-not $Arguments -or $Arguments.Count -lt 1) {
    Stop-Orchestrator -Reason 'PYTHON_ARGUMENTS_MISSING' -ExitCode 2
  }
  $resolved = @()
  $first = $Arguments[0]
  if (-not [System.IO.Path]::IsPathRooted($first)) {
    $first = Join-Path $root $first
  }
  $resolved += $first
  if ($Arguments.Count -gt 1) {
    $resolved += $Arguments[1..($Arguments.Count - 1)]
  }
  & $python -B @resolved
  $code = $LASTEXITCODE
  if ($code -ne 0) {
    $payload = [ordered]@{
      status = 'OWNER_PHASE_FAILED'
      phase = $Phase
      nativeExitCode = $code
      diagnostic = 'Sanitized bootstrap/phase failure; preserve evidence and stop.'
      productionAllowed = $false
    }
    Write-Output ($payload | ConvertTo-Json -Compress)
    exit $code
  }
}

function Invoke-BootstrapPreflight {
  $preflight = Join-Path $scripts 'fp005_h04_bootstrap_preflight.py'
  if (-not (Test-Path -LiteralPath $preflight -PathType Leaf)) {
    Stop-Orchestrator -Reason 'BOOTSTRAP_PREFLIGHT_SCRIPT_MISSING' -ExitCode 2 `
      -Classification 'INTERPRETER_OR_ROOT_FAILURE'
  }
  $raw = & $python -B $preflight --candidate-manifest $currentManifest `
    --output-dir $h04Out --expected-interpreter $python 2>$null
  $code = $LASTEXITCODE
  $text = ($raw | Out-String).Trim()
  if ($text.Length -gt 0) {
    Write-Output $text
  }
  if ($code -ne 0) {
    $classification = 'BOOTSTRAP_PREFLIGHT_FAILED'
    $failedModule = ''
    $missing = @()
    if ($text.Length -gt 0) {
      try {
        $parsed = $text | ConvertFrom-Json -ErrorAction Stop
        if ($parsed.classification) { $classification = [string]$parsed.classification }
        if ($parsed.failedModule) { $failedModule = [string]$parsed.failedModule }
        if ($parsed.missingExternalDependencies) {
          $missing = @($parsed.missingExternalDependencies |
            ForEach-Object { [string]$_ })
        }
      } catch { }
    }
    $payload = [ordered]@{
      status = 'OWNER_BOOTSTRAP_PREFLIGHT_FAILED'
      phase = $Phase
      nativeExitCode = $code
      classification = $classification
      failedModule = $failedModule
      missingExternalDependencies = $missing
      diagnostic = 'Sanitized bootstrap diagnostics; no database, Docker or migration operation executed.'
      productionAllowed = $false
    }
    Write-Output ($payload | ConvertTo-Json -Compress -Depth 4)
    exit $code
  }
}

function Assert-Candidate {
  Invoke-Python @('scripts/fp005_h04_evidence.py', '--verify-candidate',
                  '--candidate-manifest', $currentManifest)
}

Assert-Candidate
Invoke-BootstrapPreflight

if ($Phase -eq 'CandidatePreflight') {
  Write-Output 'CANDIDATE_PREFLIGHT_PASS'
} elseif ($Phase -eq 'RetainedMigrationPreflight') {
  Invoke-Python @('scripts/fp005_retained_migration.py', 'preflight')
} elseif ($Phase -eq 'RetainedAdvance') {
  if ($ConfirmRetainedAdvance -ne 'ADVANCE-RETAINED-FP005-007-TO-008-001') {
    Stop-Orchestrator -Reason 'Explicit retained migration confirmation required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_retained_migration.py', 'advance',
                  '--confirm', $ConfirmRetainedAdvance)
  Invoke-Python @('scripts/fp005_retained_migration.py', 'verify')
} elseif ($Phase -eq 'RetainedValidation') {
  Invoke-Python @('scripts/fp005_owner_validation.py', '--stage', 'SECURITY',
                  '--expected-ledger', 'fp005_008')
  Invoke-Python @('scripts/fp005_owner_validation.py', '--stage', 'A',
                  '--expected-ledger', 'fp005_008')
  Invoke-Python @('scripts/fp005_owner_validation.py', '--stage', 'C',
                  '--expected-ledger', 'fp005_008')
} elseif ($Phase -eq 'IndependentFp005Preflight') {
  Invoke-Python @('scripts/fp005_final_lab.py', 'preflight')
} elseif ($Phase -eq 'IndependentFp005Provision') {
  if ($ConfirmFp005Create -ne 'CREATE-FINAL-FP005-LAB-001' -or
      $ConfirmFp005Initialize -ne 'INITIALIZE-FINAL-FP005-LAB-001' -or
      $ConfirmFp005Migrate -ne 'MIGRATE-FINAL-FP005-LAB-001') {
    Stop-Orchestrator -Reason 'Explicit final FP005 create/initialize/migrate tokens required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_final_lab.py', 'create', '--confirm', $ConfirmFp005Create)
  Invoke-Python @('scripts/fp005_final_lab.py', 'initialize', '--confirm', $ConfirmFp005Initialize)
  Invoke-Python @('scripts/fp005_final_lab.py', 'migrate', '--confirm', $ConfirmFp005Migrate)
  Invoke-Python @('scripts/fp005_final_lab.py', 'verify')
} elseif ($Phase -eq 'IndependentFp005Validate') {
  if ($ConfirmFp005RunTests -ne 'RUN-FINAL-FP005-LAB-TESTS-001' -or
      $ConfirmFp005Preserve -ne 'PRESERVE-FINAL-FP005-EVIDENCE-001') {
    Stop-Orchestrator -Reason 'Explicit final FP005 preserve/test tokens required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_final_lab.py', 'verify')
  Invoke-Python @('scripts/fp005_final_lab.py', 'preserve', '--confirm', $ConfirmFp005Preserve)
  Invoke-Python @('scripts/fp005_final_lab.py', 'run-tests', '--confirm', $ConfirmFp005RunTests)
} elseif ($Phase -eq 'IndependentFp004Preflight') {
  Invoke-Python @('scripts/fp004_final_lab.py', 'preflight')
} elseif ($Phase -eq 'IndependentFp004Provision') {
  if ($ConfirmFp004Create -ne 'CREATE-FINAL-FP004-LAB-001' -or
      $ConfirmFp004Initialize -ne 'INITIALIZE-FINAL-FP004-LAB-001' -or
      $ConfirmFp004Migrate -ne 'MIGRATE-FINAL-FP004-LAB-001' -or
      $ConfirmFp004Preserve -ne 'PRESERVE-FINAL-FP004-EVIDENCE-001') {
    Stop-Orchestrator -Reason 'Explicit final FP004 create/initialize/migrate/preserve tokens required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp004_final_lab.py', 'create', '--confirm', $ConfirmFp004Create)
  Invoke-Python @('scripts/fp004_final_lab.py', 'initialize', '--confirm', $ConfirmFp004Initialize)
  Invoke-Python @('scripts/fp004_final_lab.py', 'migrate', '--confirm', $ConfirmFp004Migrate)
  Invoke-Python @('scripts/fp004_final_lab.py', 'verify')
  Invoke-Python @('scripts/fp004_final_lab.py', 'preserve', '--confirm', $ConfirmFp004Preserve)
} elseif ($Phase -eq 'IndependentFp004Validate') {
  if ($ConfirmFp004RunTests -ne 'RUN-FINAL-FP004-PRESERVATION-001') {
    Stop-Orchestrator -Reason 'Explicit final FP004 19-test preservation token required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp004_final_lab.py', 'run-tests', '--confirm', $ConfirmFp004RunTests)
} elseif ($Phase -eq 'CapacityPreflight') {
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'preflight')
} elseif ($Phase -eq 'CapacityProvision') {
  if ($ConfirmCapacityCreate -ne 'CREATE-CAPACITY-FP005-LAB-001' -or
      $ConfirmCapacityInitialize -ne 'INITIALIZE-CAPACITY-FP005-LAB-001' -or
      $ConfirmCapacityMigrate007 -ne 'MIGRATE-CAPACITY-FP005-TO-007-001') {
    Stop-Orchestrator -Reason 'Explicit capacity create/initialize/migrate-to-007 tokens required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'create', '--confirm', $ConfirmCapacityCreate)
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'initialize', '--confirm', $ConfirmCapacityInitialize)
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'migrate007', '--confirm', $ConfirmCapacityMigrate007)
} elseif ($Phase -eq 'HistoricalCapacityCharacterization') {
  if ($ConfirmHistoricalCapacity -ne 'HISTORICAL-CAPACITY-CHARACTERIZATION-001') {
    Stop-Orchestrator -Reason 'Explicit destructive historical capacity token required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'historical',
                  '--confirm', $ConfirmHistoricalCapacity)
} elseif ($Phase -eq 'CapacityMigrationValidation') {
  if ($ConfirmCapacityMigrate008 -ne 'MIGRATE-CAPACITY-FP005-TO-008-001' -or
      $ConfirmCapacityPost -ne 'CAPACITY-MIGRATION-VALIDATION-001') {
    Stop-Orchestrator -Reason 'Explicit capacity migration/post-validation tokens required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'migrate008',
                  '--confirm', $ConfirmCapacityMigrate008)
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'post',
                  '--confirm', $ConfirmCapacityPost)
} elseif ($Phase -eq 'OrganizationCapacityValidation') {
  if ($ConfirmOrganizationCapacity -ne 'ORGANIZATION-CAPACITY-VALIDATION-001') {
    Stop-Orchestrator -Reason 'Explicit organization capacity token required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'organization',
                  '--confirm', $ConfirmOrganizationCapacity)
} elseif ($Phase -eq 'Aggregate') {
  Invoke-Python @('scripts/fp005_h04_evidence.py',
                  '--candidate-manifest', $currentManifest,
                  '--output-dir', $h04Out,
                  '--resume-evidence-dir', $resumeOut,
                  '--final-evidence-dir', $finalOut,
                  '--capacity-evidence-dir', $capacityOut,
                  '--fp004-evidence-dir', $finalOut,
                  '--retained-evidence-dir', $retainedOut,
                  '--owner-evidence-dir', $ownerOut)
} elseif ($Phase -eq 'CleanupFp005') {
  if ($ConfirmFp005Destroy -ne 'DESTROY-FINAL-FP005-LAB-001') {
    Stop-Orchestrator -Reason 'Explicit final FP005 cleanup token required; retained lab is never touched.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_final_lab.py', 'destroy', '--confirm', $ConfirmFp005Destroy)
} elseif ($Phase -eq 'CleanupFp004') {
  if ($ConfirmFp004Destroy -ne 'DESTROY-FINAL-FP004-LAB-001') {
    Stop-Orchestrator -Reason 'Explicit final FP004 cleanup token required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp004_final_lab.py', 'destroy', '--confirm', $ConfirmFp004Destroy)
} elseif ($Phase -eq 'CleanupCapacity') {
  if ($ConfirmCapacityDestroy -ne 'DESTROY-CAPACITY-FP005-LAB-001') {
    Stop-Orchestrator -Reason 'Explicit capacity target cleanup token required.' -ExitCode 1
  }
  Invoke-Python @('scripts/fp005_capacity_validation.py', 'destroy',
                  '--confirm', $ConfirmCapacityDestroy)
}
