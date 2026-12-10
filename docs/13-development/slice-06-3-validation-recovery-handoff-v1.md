# Slice 06.3 validation recovery handoff

Use this handoff for AUD-VALIDATION-003 after the failed Combined stage `all01`. The user-operated
recovery runs complete offline regression, test discovery and mandatory Foundation checks. It
reuses the bound historical test evidence and can run with PostgreSQL offline. Review the
[remediation report](phase-01-slice-06-3-validation-harness-remediation-report.md).

## Preconditions

- Start PowerShell in the repository root with the existing Windows `.venv-validation` and Git
  on PATH. Use a writable local NTFS checkout. Run stages serially and leave the checkout stable
  during validation.
- Review the passed `pg01` stage and its 180/180 raw result, together with the original failed
  `all01` stage, its successful 669/669 test result and its failed Foundation report. Preserve
  their exact bytes along with the other [inventoried artifacts](../slice-06-3-harness-remediation-preservation.json).
- Ensure `rec01` is unused. Check its final JSON, companion names and reservation directories.
  Recovery requires `-Reviewed pg01` and `-AuthorizeEvidenceRecovery`. Fixture and migration
  authorization flags are rejected by this stage.
- For any later database stage the expected revision remains `s063_001`. Preserve the existing
  database and retained fixtures. The pre-regression sequence `[3142, true]` is historical.

## Execute recovery

```powershell
Get-ChildItem -LiteralPath docs -Force -Filter 'slice-06-3-user-rec01*'
Get-FileHash -LiteralPath 'docs/slice-06-3-user-all01.json' -Algorithm SHA256
.\scripts\run_audit_lease_validation.ps1 -Stage Recover-Combined -Tag rec01 -Reviewed pg01 -AuthorizeEvidenceRecovery
```

The first command should return no files or directories. The expected original Combined SHA-256
is `aaba7e938b4407b44978f36516e56bd4751f6a83f057c052e181f7710ff59d99`. The final recovery
summary should be `{"stage":"recover-combined","passed":true,"outcome":"combined-evidence-recovered"}`.
Expected files are:

| File in `docs` | Acceptance check |
|---|---|
| `slice-06-3-user-rec01.json` | Tag `rec01`, reviewed PostgreSQL tag `pg01`, 669 reused historical results, and `postgresqlTestsExecuted=false` |
| `slice-06-3-user-rec01-discovery.json` | 690 unique IDs, 180 PostgreSQL IDs discovered, zero tests executed |
| `slice-06-3-user-rec01-offline.json` | 510/510 newly executed offline tests, including 21 remediation tests, zero failures, errors or skips |
| `slice-06-3-user-rec01-offline-password-benchmark.json` | Local benchmark from the offline password test |
| `slice-06-3-user-rec01-foundation.json` | Mandatory JSON Schema and OpenAPI command, `passed=true`, empty errors and warnings |

```powershell
$Evidence = Get-Content -Raw -LiteralPath 'docs/slice-06-3-user-rec01.json' | ConvertFrom-Json
$Evidence | Select-Object tag,stage,passed,outcome,postgresqlTestsExecuted
$Evidence.historicalExecution.reusedTests
$Evidence.newValidation | Select-Object offlineTestsPassed,newRemediationTestsPassed,discoveredTests,foundationPassed
$Evidence.newValidation.artifactsSha256.PSObject.Properties | ForEach-Object {
    if ((Get-FileHash -LiteralPath $_.Name -Algorithm SHA256).Hash -ine $_.Value) {
        throw "Evidence digest mismatch for $($_.Name)"
    }
}
$Foundation = Get-Content -Raw -LiteralPath 'docs/slice-06-3-user-rec01-foundation.json' | ConvertFrom-Json
$Foundation | Select-Object command,passed,errors,warnings
Get-FileHash -LiteralPath 'docs/slice-06-3-user-all01.json' -Algorithm SHA256
```

Stop on a nonzero exit, a failed or missing record, a stale reservation, a population or digest
mismatch, or any Foundation error or warning. Preserve partial companions and reservation
directories. Diagnose the failure before choosing another fresh tag. If the bound historical
evidence or source differs, a separate reviewed validation plan is required. The original
`all01` report must continue to show `passed=false`.

## After separately reviewing successful recovery

The next user-operated database command is read-only. Execute it as a separate decision and
only after reviewing recovery and confirming `capafter01` is fresh.

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Capture-After -Tag capafter01 -Reviewed rec01
```

Capture-After rechecks the recovered stage and all required evidence before any database
connection. Review `docs/slice-06-3-user-capafter01.json` for current post-test preservation
baseline. Review the final Repeat and Verify instructions in the
[original PostgreSQL handoff](slice-06-3-postgresql-handoff-v1.md) separately, with the
successful Capture-After tag as Repeat's prerequisite. Return the sanitized evidence for
closeout review. VAL-017 remains Open and Slice 06.3 acceptance is pending.
