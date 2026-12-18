# FP005-S06-H03 consolidated Owner-controlled validation orchestration.
# Every phase is explicit; no phase automatically continues into destructive work.
param(
  [Parameter(Mandatory=$true)]
  [ValidateSet('ResumePreflight','RetainedQuality','FullFallback','Fp005Preflight',
               'Fp005Provision','Fp005Validate','Fp004','Capacity','Aggregate',
               'Fp005Destroy')]
  [string]$Phase,
  [string[]]$PriorEvidence = @(),
  [string]$PlanFile = '',
  [string]$ApprovePlanSha256 = '',
  [string]$ConfirmFp005Create = '',
  [string]$ConfirmFp005Initialize = '',
  [string]$ConfirmFp005Advance = '',
  [string]$ConfirmFp005RunTests = '',
  [string]$ConfirmCapacity = '',
  [int]$MaxOperations = 4096,
  [int]$TimeoutSeconds = 900,
  [string]$ConfirmFp005Destroy = ''
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv-fp005\Scripts\python.exe'
$priorManifest = Join-Path $root 'docs\fp005-s06-final-validation-starting-candidate.json'
$priorSha = '5a10fc9f02955eca2dbb07ff691b7754e04172b33c381c455a59692c2a85e41f'
$currentManifest = Join-Path $root 'docs\fp005-publication-candidate.json'
$resumeOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-resume-evidence'
$finalOut = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-final-evidence'
$h03Out = Join-Path $env:LOCALAPPDATA 'Temp\opencode\fp005-h03-evidence'
$env:PYTHONDONTWRITEBYTECODE = '1'

function Invoke-Python {
  param([Parameter(Mandatory=$true)][string[]]$Arguments)
  & $python -B @Arguments
  $code = $LASTEXITCODE
  if ($code -ne 0) {
    throw "Owner phase $Phase stopped with native exit $code; return sanitized evidence."
  }
}

if ($Phase -eq 'ResumePreflight') {
  if ($PriorEvidence.Count -eq 0) { throw 'PriorEvidence paths are required for ResumePreflight.' }
  $argsList = @('scripts/fp005_validation_resume.py','--stage','PLAN',
                '--prior-manifest',$priorManifest,'--prior-sha256',$priorSha,
                '--current-manifest',$currentManifest,'--output-dir',$resumeOut)
  foreach ($item in $PriorEvidence) { $argsList += @('--prior-evidence',$item) }
  Invoke-Python $argsList
} elseif ($Phase -eq 'RetainedQuality') {
  if (-not $PlanFile -or -not $ApprovePlanSha256) {
    throw 'Explicit PlanFile and ApprovePlanSha256 required; otherwise use FullFallback.'
  }
  $argsList = @('scripts/fp005_validation_resume.py','--stage','RESUME',
                '--prior-manifest',$priorManifest,'--prior-sha256',$priorSha,
                '--current-manifest',$currentManifest,'--plan-file',$PlanFile,
                '--approve-plan-sha256',$ApprovePlanSha256,
                '--expected-ledger','fp005_007','--output-dir',$resumeOut)
  foreach ($item in $PriorEvidence) { $argsList += @('--prior-evidence',$item) }
  Invoke-Python $argsList
} elseif ($Phase -eq 'FullFallback') {
  Invoke-Python @('scripts/fp005_owner_validation.py','--stage','SECURITY',
                  '--expected-ledger','fp005_007')
  Invoke-Python @('scripts/fp005_owner_validation.py','--stage','A',
                  '--expected-ledger','fp005_007')
  Invoke-Python @('scripts/fp005_owner_validation.py','--stage','C')
} elseif ($Phase -eq 'Fp005Preflight') {
  Invoke-Python @('scripts/fp005_final_lab.py','preflight')
} elseif ($Phase -eq 'Fp005Provision') {
  if ($ConfirmFp005Create -ne 'CREATE-FINAL-FP005-LAB-001' -or
      $ConfirmFp005Initialize -ne 'INITIALIZE-FINAL-FP005-LAB-001' -or
      $ConfirmFp005Advance -ne 'ADVANCE-FINAL-FP005-LAB-001') {
    throw 'Explicit final FP005 create/initialize/advance confirmation tokens required.'
  }
  Invoke-Python @('scripts/fp005_final_lab.py','create','--confirm',$ConfirmFp005Create)
  Invoke-Python @('scripts/fp005_final_lab.py','initialize','--confirm',$ConfirmFp005Initialize)
  Invoke-Python @('scripts/fp005_final_lab.py','advance','--confirm',$ConfirmFp005Advance)
  Invoke-Python @('scripts/fp005_final_lab.py','verify')
} elseif ($Phase -eq 'Fp005Validate') {
  if ($ConfirmFp005RunTests -ne 'RUN-FINAL-FP005-LAB-TESTS-001') {
    throw 'Explicit final FP005 test-run confirmation token required.'
  }
  Invoke-Python @('scripts/fp005_final_lab.py','verify')
  Invoke-Python @('scripts/fp005_final_lab.py','run-tests','--confirm',$ConfirmFp005RunTests)
} elseif ($Phase -eq 'Fp004') {
  throw 'FP004_FINAL_TARGET_HARNESS_REQUIRES_OWNER_AUTHORIZATION_AND_TARGET_DECISION'
} elseif ($Phase -eq 'Capacity') {
  if ($ConfirmCapacity -ne 'CAP19-FINAL-LAB-EXHAUSTION-001') {
    throw 'Explicit CAP-19 final-lab destructive confirmation required.'
  }
  Invoke-Python @('scripts/fp005_final_capacity.py','--confirm',$ConfirmCapacity,
                  '--max-operations',[string]$MaxOperations,
                  '--timeout-seconds',[string]$TimeoutSeconds)
} elseif ($Phase -eq 'Aggregate') {
  Invoke-Python @('scripts/fp005_h03_evidence.py','--output-dir',$h03Out,
                  '--resume-evidence-dir',$resumeOut,'--final-evidence-dir',$finalOut)
} elseif ($Phase -eq 'Fp005Destroy') {
  if ($ConfirmFp005Destroy -ne 'DESTROY-FINAL-FP005-LAB-001') {
    throw 'Explicit final FP005 cleanup confirmation required; retained lab is never touched.'
  }
  Invoke-Python @('scripts/fp005_final_lab.py','destroy','--confirm',$ConfirmFp005Destroy)
}
