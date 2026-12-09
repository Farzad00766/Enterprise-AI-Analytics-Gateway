# Slice05.1 remediation — user-only diagnostic and validation handoff

Current disposition: **PARTIALLY REMEDIATED — ADDITIONAL EVIDENCE REQUIRED.** Begin with
diagnosis, not a corrective migration. The existing database is at applied s051_001; no new
migration or provisioning is justified. Never edit applied sources, reset/delete volumes,
rotate credentials, disable RLS/continuity or broaden grants.

## Stage 1 — read-only preflight, no fixture execution

Use the existing Windows validation interpreter. No dependency/package installation or
editable refresh is required: new modules are scripts, and product packages are unchanged.
The following single invocation reads existing private configuration locally, verifies marker/
roles and reads the migration head in a read-only transaction. It exports no configuration.

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Preflight -EvidenceTag preflight01
```

It writes docs/slice-05-1-remediation-preflight01-preflight.json. Require passed=true and
revision=s051_001. Any error/nonzero exit means stop. No reset/provisioning is the remedy.
Inspect the safe report before Stage2. Every EvidenceTag must be fresh; any existing matching
report prevents the script from running. On retry choose a new tag, preserve the old report.

## Explicit fixture-safety review — stop here until confirmed

The marker is not a substitute for operator verification. Confirm this exact existing
environment is disposable synthetic data and that fixture cleanup is acceptable. Tests
TRUNCATE governance.initial_platform_assignments, assignments, role_permissions, roles,
administrative_coverage; organization.workspace_memberships and organization_memberships;
identity.sessions, credentials, external_bindings, capabilities, throttles, installation and
principals; s03_test.authentication_evidence and initial_grant_evidence;
s041_test.audit_intents. They reinsert the synthetic installation and create retained
organization/workspace fixture rows. Combined runs also execute the original regression
fixtures. They are not suitable for useful retained authorization data. Existing organizations/
workspaces and the legacy context-workspace row are not deleted to conceal the collision.

Only after reviewing this scope supply -ConfirmDisposableFixtureCleanup. It is an explicit,
noninteractive acknowledgement; no Read-Host or pasted expected JSON is involved.

## Stage 2 — four isolated reproductions, stop on first error

Run this **single** controlled invocation, not several pasted command blocks:

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Diagnostic -Scenario WorkspaceSequence -EvidenceTag diagnostic01 -ConfirmDisposableFixtureCleanup
```

It first repeats read-only preflight, then runs the four methods individually in this sequence:

| Scenario/output suffix | Method under ContextPostgresTests |
|---|---|
| WorkspaceRequired | test_workspace_requires_explicit_current_membership |
| ForeignWorkspace | test_foreign_workspace_ownership_and_unknown_workspace_deny |
| OrganizationRevocation | test_revoked_organization_blocks_retained_workspace |
| WorkspaceRevocation | test_workspace_membership_revocation_invalidates_context |

Files are docs/slice-05-1-remediation-diagnostic01-SCENARIO-results.json. Each invocation
uses the real runner --suite postgresql --postgresql --diagnostics --test METHOD flags;
each discovered total is1. For a single retry select the table's scenario instead of
WorkspaceSequence and choose a new EvidenceTag. No dependency exists on method order.

An unsuccessful diagnostic test exits1 and stops every later operation in that script. It
is useful failure evidence, **not** remediation success. Workspace revocation may expose the
currently unmet continuity precondition described in the report. Do not broaden its expected
exception or bypass the guard. If any method fails, preserve its safeDiagnostics and preflight
report and request review; do not proceed automatically to combined or validation stages.

safeDiagnostics identifies actual phase, static stage, allowlisted exception/product category,
observed SQLSTATE and repository source frames where available. It contains no messages,
params, locals, credentials or raw tracebacks. expectedRejectionReached is meaningful only
for the named PostgreSQL method, after its positive/state/rejection assertions succeed; a
unit diagnostic test's synthetic marker is not runtime security evidence. SQLSTATE absence
means unobserved, not proof that storage was healthy. Never export private connection files.

## Stage 3 — controlled combined-only investigation, conditional

Only if all four individual runs pass and their reports have been reviewed, use a separate
invocation to exercise unchanged discovery ordering and prior-suite fixture effects:

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Diagnostic -Scenario Combined -EvidenceTag combined-diagnostic01 -ConfirmDisposableFixtureCleanup
```

This uses --suite all --postgresql --diagnostics; current discovered scope355, not an
artificial target count. If the foreign-workspace case errors only here, compare its actual
phase/stages/source/SQLSTATE with its individual report. Do not call it flaky or reorder tests.
For all19 context methods alone, the same controlled command supports -Scenario ContextSuite
with a fresh tag. It does not automatically proceed to any other stage.

## Stage 4 — corrective validation, NOT the current next action

This stage is provided for after diagnostic/owning-context review resolves remaining failures.
It is not authorized by a successful preflight alone and no migration is included. The script
requires the separate -DiagnosticEvidenceReviewed acknowledgement. Do not paste this together
with diagnostics or use it while the continuity question remains unresolved.

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice051.ps1' -Stage Validation -EvidenceTag validation01 -ConfirmDisposableFixtureCleanup -DiagnosticEvidenceReviewed
```

One script, with checked exit codes and terminating control flow: read-only preflight; four
targeted methods; original3 positive/privilege tests; context PostgreSQL19; full combined355;
Foundation with --require-jsonschema --require-openapi. Any failure exits before later commands.
Outputs use docs/slice-05-1-remediation-validation01- with preflight, targeted-results,
positive-results, postgresql-results, all-results and foundation-results suffixes. Existing
matching artifacts cause refusal; historical reports are never overwritten. Do not add
overlapping totals. Require zero unexpected failures/errors/skips, all original342 IDs and
Foundation passed=true/errors=[]/warnings=[] before seeking acceptance. No Git publication
or Docker actions are part of this script. Closing VAL gates or starting P1-010 is not authorized.
