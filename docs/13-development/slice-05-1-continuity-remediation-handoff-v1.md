# Slice05.1 continuity remediation handoff — version 1

No migration/provisioning or package refresh is needed. Product packages remain editable;
no new dependency/package was added. Existing applied head must remain s051_001. Reuse
scripts/reproduce_slice051.ps1 unchanged; it verifies marker/roles/head in read-only preflight,
refuses any reused evidence tag, checks each exit and terminates on first failure.

## Safety prerequisite

Verify the existing disposable synthetic environment and review the exact fixture cleanup
list in the [previous handoff](slice-05-1-remediation-handoff.md#explicit-fixture-safety-review--stop-here-until-confirmed).
Tests TRUNCATE named Identity, Membership, Governance and test-audit tables; they are not safe
for useful retained authorization data. Existing organization/workspace rows are retained;
do not delete them or reset volumes. -ConfirmDisposableFixtureCleanup is explicit noninteractive
operator confirmation, not evidence that the marker alone proves safety. Keep private connection
configuration private. All reports/benchmarks, including failures, must be preserved.

## Step 1 — affected method first; stop for evidence review

Run only this single invocation after verifying disposable cleanup safety:

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Diagnostic -Scenario WorkspaceRevocation -EvidenceTag continuity-workspace01 -ConfirmDisposableFixtureCleanup
```

Actual supported runner: --suite postgresql --postgresql --diagnostics --test
test_workspace_membership_revocation_invalidates_context. Reports:
docs/slice-05-1-remediation-continuity-workspace01-preflight.json and
docs/slice-05-1-remediation-continuity-workspace01-results.json. Require1 run/pass1, zero
failure/error/skip, exit0. Verify mutation-authority-verification and membership-revocation
completed; state verification completed; context-revalidation reached the precise intended
scoped rejection, expectedRejectionReached=true; fixture teardown completed. A missing grant,
unexpected InvariantViolation or dependency failure is NOT a successful rejection.

**Stop here and submit sanitized evidence for review.** On any error, do not advance or
broaden assertions/grants. Use a fresh tag for an approved retry. No raw traceback, passwords,
session material, driver params or configuration contents should be exported.

## Step 2 — only after targeted pass and review

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Diagnostic -Scenario WorkspaceSequence -EvidenceTag continuity-sequence01 -ConfirmDisposableFixtureCleanup
```

Four separately reported original methods (1 each): WorkspaceRequired, ForeignWorkspace,
OrganizationRevocation, WorkspaceRevocation. Files share docs/slice-05-1-remediation-continuity-sequence01-
and the scenario suffix. Script stops at the first nonzero result and never runs combined
automatically. Require all four pass and review precise positive/state/rejection evidence
before Step3. Do not interpret absence of SQLSTATE as comprehensive database health proof.

## Step 3 — only after four-method pass and review

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Diagnostic -Scenario Combined -EvidenceTag continuity-combined01 -ConfirmDisposableFixtureCleanup
```

Runs all378 discovered tests:247 offline +131 PostgreSQL, including25 context tests and
the original106 PostgreSQL tests. Discovery totals may change only through reviewed test
additions, not deletion/reordering. Verify all original355 IDs, no unexplained combined-only
error and zero unexpected failures/errors/skips. Review evidence before Step4.

## Step 4 — final validation only after combined pass and review

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Validation -EvidenceTag continuity-final01 -ConfirmDisposableFixtureCleanup -DiagnosticEvidenceReviewed
```

The separately supplied review acknowledgement is required. This one fail-stop script runs
read-only preflight, four original workspace methods, original3 positive/privilege controls,
all25 context PostgreSQL methods, full378 regression, then Foundation with JSON Schema and
OpenAPI required. Output prefix docs/slice-05-1-remediation-continuity-final01-; suffixes are
preflight.json, targeted-results.json, positive-results.json, postgresql-results.json,
all-results.json and foundation-results.json. Fresh benchmark names follow the report names.
Every nonzero command terminates before later commands. Do not paste different steps together
or treat a diagnostic failure as permission to run validation.

These are overlapping scopes, not additive totals. Final Foundation must have passed=true,
errors=[] and warnings=[]. Passing still requires explicit isolated evidence review; it does
not close VAL gates, grant production approval or start P1-010. No Docker/migration/Git
publication commands are supplied or authorized by this handoff.
