# Slice05.2.1 user PostgreSQL validation — version 1

User-operated only. No new migration/provisioning/package installation is required. Existing
last-confirmed revision s051_001 must remain unchanged. No Docker start/reset, volume deletion,
grant expansion, credential rotation or downgrade is authorized. Use existing Python validation
environment and editable sources from this working tree, including packages/policy-engine/src.

## Safety and preflight

Review the actual disposable loopback target and existing private .slice02-test/connections.json
locally without printing/exporting it. Required existing roles/marker are verified by the reused
read-only diagnose_slice051.py: context/migrator identities, safe role properties, disposable
marker and revision s051_001. A marker is not evidence that useful data can be destroyed.

Fixtures TRUNCATE governance.initial_platform_assignments, assignments, role_permissions, roles,
administrative_coverage; organization.workspace_memberships and organization_memberships;
identity.sessions, credentials, external_bindings, capabilities, throttles, installation and
principals; s03_test.authentication_evidence/initial_grant_evidence; s041_test.audit_intents.
Combined historical suites also execute their existing documented fixture resets. Organization
and workspace rows are retained; they are not cleaned to conceal identifier conflicts. Never
use useful identity/authorization data. The run-counter advances for fresh synthetic identifiers.

Run only one stage, inspect its reports, then separately authorize the next stage:

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice0521.ps1' -Stage Preflight -EvidenceTag preflight01
```

Require passed=true, revision=s051_001, disposableMarkerAndRolesVerified=true. Stop on any
error; do not provision as an automatic remedy. After safe review and explicit cleanup consent:

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice0521.ps1' -Stage Integration -EvidenceTag integration01 -ConfirmDisposableFixtureCleanup -PreviousEvidenceReviewed
```

Expected **2** focused tests, zero failures/errors/skips, exit0: real-resolver composed synthetic
Allow and membership revocation between decision and enforcement. They mutate synthetic
membership fixtures, not production operations. Review positive/state/rejection evidence before:

```powershell
& 'E:\Enterprise AI Gateway\scripts\reproduce_slice0521.ps1' -Stage Regression -EvidenceTag regression01 -ConfirmDisposableFixtureCleanup -PreviousEvidenceReviewed
```

Current discovery: **133 PostgreSQL** (131 historical +2 new), **509 combined** (376 offline
+133 PostgreSQL). Require all378 published and472 prior discovery IDs retained, zero unexpected
failures/errors/skips and Foundation passed with no errors/warnings. These are overlapping
executions, not additive unique totals. Compare actual fresh discovery if any source changes.

Reports use docs/slice-05-2-1-user-TAG- prefixes, with preflight.json, integration-results.json,
postgresql-results.json, all-results.json and foundation-results.json as applicable. Existing
tags/results/benchmark names cause refusal. Every nonzero exit stops later steps; preserve
failed reports and use fresh tags for retries. No automatic transition between review stages.
Reports reuse bounded allowlisted diagnostics and withhold raw tracebacks, driver parameters,
session bindings and credentials. Do not export connection files or arbitrary local exceptions.

These commands have **not** been run by the coding agent. Historical DB regression, new
real-resolver integration and offline semantics are separate evidence. Submit actual reports
for review; passing does not close VAL issues, activate production or authorize Git publication.
