# FP005 S06 / H04 — bounded Owner engineering acceptance

## Explicit Owner decisions

The Owner explicitly granted the following bounded classifications for validated
candidate `15bbf0f0cc680dfd32ca4c82cac998d7a5c3ae822e0d52e845c94b0de490e57f`:

| Decision record | Classification |
|---|---|
| S06-H04-R05-OWNER-ACCEPT-001 | FP005-S06-H04-R05_OWNER_VALIDATION_ACCEPTED |
| S06-H04-OWNER-ACCEPT-001 | FP005-S06-H04_BOUNDED_ENGINEERING_ACCEPTED |
| S06-OWNER-ACCEPT-001 | FP005-S06_BOUNDED_ENGINEERING_ACCEPTED |

These record the supplied Owner decision, not acceptance inferred by the agent.
Publication: **PENDING_OWNER_PUBLICATION**. Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED. FP005 as a whole remains IN_PROGRESS.

## Scope and traceability

Bounded acceptance covers S06/H04 engineering and the Owner's full
SECURITY → A → C repair-validation execution on the identified candidate.
Organization/Workspace Management owns the organization/workspace aggregates;
Identity, Policy, canonical Audit and approved application/persistence ports
retain their boundaries. Relevant requirements are A26–A42 and A52–A55 in
[the authoritative criteria](fp-005-acceptance-criteria.md). This is scope
traceability, not a new all-A01–A55 PASS declaration.

H04 Option D, S06-AD-001..065, `fp005_008`, historical `fp005_007` bytes and
R05-OWNER-AUTH-001/002 remain unchanged. No `fp005_009`, architecture change,
new capability, operational authority or protected-baseline edit is introduced.
Earlier acceptance decisions and failed evidence remain historical and unchanged.

## Actual Owner evidence inspected

[Evidence bindings](../fp005-s06-h04-r05-accepted-evidence.json) record actual
file SHA256 values independently calculated during this documentation task.
All three stage reports and bootstrap identify the validated candidate and exit 0.
No tests or validators were run by the agent.

| Owner execution | Successful test executions |
|---|---:|
| SECURITY: focused security / lab repeat 1 / lab repeat 2 | 20 / 42 / 42 |
| A: source-contract / PostgreSQL capability / lab controls | 252 / 22 / 42 |
| C: offline preservation / live baseline | 1066 / 42 |
| Total, not unique tests | 1528 |

Zero failed tests; 19 skips and two existing `TestDatabase` collection warnings.
Architecture: 136 modules, zero violations. Foundation requires JSON Schema and
OpenAPI and reports PASS; its actual hash matches Stage C's recorded hash.
Dependency consistency reports no broken requirements. Owner reports expected
migration graph PASS; inspected stage source heads are `fp004_002`, `fp005_008`.

Retained cluster `7720300443366457382`, ledger `fp005_008`, snapshot semantics 2.
Read-only comparisons of report objects confirm SECURITY exit `fullCurrent`
equals A `auditBeforeFull`, and A exit `fullCurrent` equals C `auditBeforeFull`.
All three `historicalPrefixPreserved` flags are true. Event counts progress
1170 → 1272 → 1374 → 1425; maximum sequences 1255 → 1369 → 1475 → 1530.
Full-current snapshots are not confused with bounded historical prefixes.

Actual raw Ruff stdout/stderr hashes match Stage C. Ruff native exit is 1:
exactly five raw B017 findings, five authorized historical exceptions, zero
unexpected findings, **rawRuffClean=false**. The qualified verifier exits 0.
This is not a clean raw Ruff claim.

## Historical debt and remaining limitations

The candidate-bound ledger `docs/fp005-historical-b017-ledger.json` remains
byte-for-byte unchanged, including its prevalidation status text. This acceptance
record supersedes that pending-evidence classification without rewriting the
validated artifact. All five debts remain OPEN, accepted historical exceptions:

| Debt | Historical assertion |
|---|---|
| R05-B017-01 | Direct-table denial |
| R05-B017-02 | Login Audit-failure rollback |
| R05-B017-03 | Logout Audit-failure rollback |
| R05-B017-04 | Forbidden append |
| R05-B017-05 | Session-write rollback |

No blanket ignore, exclusion or weakened assertion is authorized. Future repair
requires separately scoped source/candidate review; acceptance does not erase debt.

- The 19 opt-in skips are not passes; independent FP004 19-test execution,
  independent final FP005 lab, capacity validation and other final obligations
  remain separate unless supported by separately accepted evidence.
- Fresh reconstruction was not executed (`freshReconstructionExecuted=false`).
- No separate current-candidate reconciliation report was located in the inspected
  evidence directories. Owner-reported reconciliation is distinguished from the
  independently inspected stage snapshot continuity above.
- The raw evidence lives outside Git in Owner temporary storage. Hash binding is
  not durable archival; preserve those exact files before cleanup or transfer.
- Stage C's native status remains
  `OWNER_STAGE_C_REPAIR_REGRESSION_PASSED_NOT_S06_ACCEPTANCE`. The explicit Owner
  decision above supplies bounded acceptance; it does not relabel the raw report.
- This documentation/publication overlay has not been validated. Earlier
  Foundation PASS applies to validated candidate bytes, not these later documents.

## Publication identity and commands

The validated manifest and detached hash remain immutable, including their
historical provisional labels. All 253 direct bindings matched before these
documentation edits. Its 1891 protected-preservation rows are an inherited row
count, not a claim that the authorized FP004 formatting never occurred.

[Publication overlay](../fp005-s06-h04-publication-overlay.json) defines the exact
staging scope: validated manifest `proposedPublication` plus its two self-binding
files and the explicit documentation overlay paths. Only the four documented
status documents may differ from their validated hashes. No other path is added.
Do not run the old candidate validator against the overlay and describe that as
validation of new candidate bytes.

Owner-only commands (not executed by the agent), from repository root:

```powershell
$expected = '15bbf0f0cc680dfd32ca4c82cac998d7a5c3ae822e0d52e845c94b0de490e57f'
if ((Get-FileHash docs/fp005-publication-candidate.json).Hash.ToLower() -ne $expected) { throw 'Candidate changed' }
$m = Get-Content docs/fp005-publication-candidate.json -Raw | ConvertFrom-Json
$o = Get-Content docs/fp005-s06-h04-publication-overlay.json -Raw | ConvertFrom-Json
if (@(git diff --cached --name-only).Count -ne 0) { throw 'Review existing index first' }
foreach ($r in $m.proposedPublication) {
    if ($r.sha256 -and $r.path -notin $o.documentationReplacements) {
        if ((Get-FileHash -LiteralPath $r.path).Hash.ToLower() -ne $r.sha256) { throw "Changed candidate path: $($r.path)" }
    }
}
$paths = @(@($m.proposedPublication | ForEach-Object { $_.path }) + @($m.selfBindingExceptions) + @($o.additionalPaths) | Sort-Object -Unique)
# Review all overlay documents and exact paths before staging.
$paths
git add -- $paths
if ($LASTEXITCODE -ne 0) { throw 'Staging failed; inspect index' }
$actual = @(git diff --cached --name-only | Sort-Object -Unique)
if (Compare-Object $paths $actual) { throw 'Staged scope mismatch; inspect without resetting' }
git diff --cached --stat
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Resolve publication diff checks before commit' }
# After Owner review and preservation of the hash-bound external evidence:
git commit -m "Record FP005 S06 H04 bounded engineering acceptance"
# Only after reviewing the resulting commit and destination:
git push
```

No `git add .`, stage, commit or push was executed. Publication remains pending.
