# Slice05.1 workspace PostgreSQL remediation report

## 1. Executive outcome

**PARTIALLY REMEDIATED — ADDITIONAL EVIDENCE REQUIRED.** A source-confirmed fixture identity
collision is corrected and safe opt-in diagnostics are implemented. No PostgreSQL execution
was performed by the coding agent. Do not interpret this report as successful runtime
remediation or acceptance. No product authorization rules, grants or applied migrations changed.

## 2–4. Actual user evidence

The six actual user JSON reports were inspected, not reconstructed from the task summary:

| Preserved report under docs/ | Actual result |
|---|---|
| slice-05-1-user-migration-results.json | s041_003 to s051_001; existingDataPreserved=true |
| slice-05-1-user-repeat-migration-results.json | s051_001 to itself; existingDataPreserved=true |
| slice-05-1-user-targeted-results.json |3/3 passed; zero failures/errors/skips; exit0 |
| slice-05-1-user-postgresql-results.json |19 run,16 passed,0 failures,3 errors,0 skips; exit1 |
| slice-05-1-user-all-results.json |342 run,338 passed,0 failures,4 errors,0 skips; exit1 |
| slice-05-1-user-foundation-results.json |passed=true; errors/warnings empty; structural checks only |

Migration inventories retained404 organizations,159 workspaces and1 installation; other
inventoried security tables were empty. This is bounded inventory evidence, not proof about
arbitrary data. The three passing targeted methods were authoritative_positive_and_read_only_snapshot,
runtime_cannot_read_credentials_or_mutate_or_assume_owner and
capability_acl_schema_and_nested_dependencies (all with the test_ prefix).

Dedicated errors: test_revoked_organization_blocks_retained_workspace,
test_workspace_membership_revocation_invalidates_context and
test_workspace_requires_explicit_current_membership. Combined adds
test_foreign_workspace_ownership_and_unknown_workspace_deny, which passed in the dedicated run.
All belong to test_context_postgresql.ContextPostgresTests. The exported historical errors
contain no underlying exception/SQLSTATE/stage, only Execution error; inspect locally.

## 5–7. Common path, confirmed defect and attribution limits

All four methods call ContextPostgresTests.workspace(). Before remediation it always inserted
WorkspaceId("context-workspace"). Applied s02_001_organization.sql declares workspace_id as
a global PRIMARY KEY (line61), not merely a tenant composite key. The borrowed reset in
test_coordinated_postgresql.py truncates security/membership tables, not workspaces or
organizations. workspace() commits the workspace before returning. Reusing the constant
therefore conflicts with retained fixture records, including records from other organizations.

This is an unambiguous source defect. The dedicated discovered order runs the foreign/unknown
case first among these four; its successful completion proves its workspace helper returned
after committing. Later helpers attempt the same global key. The next combined run retains
that row unless something outside the inspected workflow removes it. Historical persistence
tests' DELETE/TRUNCATE attempts are negative privilege tests, not reset operations.
This provides a deterministic source-backed explanation for the dedicated/combined difference;
it is not evidence of flakiness, and test order is not changed to conceal it.

| Unsuccessful method | Source finding | Historical runtime attribution / remaining requirement |
|---|---|---|
| workspace_requires_explicit_current_membership | shared global-ID collision | underlying historical SQLSTATE was not exported; validate positive context after correction |
| revoked_organization_blocks_retained_workspace | same collision before intended revoke/revalidate | validate actual committed org revocation and retained active workspace membership |
| workspace_membership_revocation_invalidates_context | same collision; additional unmet workspace continuity precondition below | obtain fresh stage evidence before any owning-rule correction |
| foreign_workspace_ownership_and_unknown_workspace_deny | same retained-key collision explains combined-only error | validate valid own context first, then precise foreign/unknown rejection |

No historical exception class or SQLSTATE is invented. Source diagnosis is not a recorded
database traceback. Other earlier setup/provider failures cannot be excluded from anonymized
reports alone. Actual post-correction PostgreSQL reproduction remains necessary for every case.

## 8. Safe diagnostic design

scripts/run_slice051_tests.py now supports the actual --diagnostics flag. Default behavior
still withholds raw tracebacks. scripts/slice051_diagnostics.py uses per-test ContextVars and
unittest result callbacks. Allowlisted output: discovered test ID (never subtest parameters),
actual setup/test/teardown/cleanup phase, known exception/product category, known SQLSTATE
observed in a bounded exception chain, static stages, and allowlisted repository module/
function/line frames. It does not inspect frame locals or export source lines/messages/repr,
driver params, SQL/detail/context, secrets or connection configuration. Unknown class names,
SQLSTATEs and stage labels are suppressed. Legacy safe database capture is reused unchanged.
Capability labels are static associations with observed adapter frames, not proof SQL ran.
Unobserved facts remain absent/unclassified. Stages are fixture-initialization, workspace-setup,
workspace-membership-creation, session-authentication, context-resolution, membership-revocation,
context-revalidation, membership-state-verification and fixture-teardown. Inner projection
failures retain the actual owning adapter function and line rather than a guessed stage.
Expected rejection is marked only after the test checks the known scoped rejection message,
absence of observed database SQLSTATE and the membership_projection traceback boundary.

## 9–10. Fixture and mutation assessment

Workspace IDs now reuse the existing per-run/per-method organization ID as a distinct typed
WorkspaceId. Both share canonical grammar; there is no trimming or new identifier format.
Run-counter advancement distinguishes retries; method names distinguish tests, independent
of order. No retained rows are deleted or reused silently. The helper now reads the actual
owning organization, verifies persisted workspace reconstitution and both active membership
versions. Tests require successful own workspace context before negative/revocation paths.
After successful revocation they independently inspect authoritative status/version pairs,
including retained active workspace membership after organization revocation.

**Remaining source-established precondition conflict:** setup_coverage enrolls organization
membership.manage coverage. AccessParticipant.required_coverage reads this organization-level
requirement even for workspace scope. AccessService._continuity only accepts assignments
whose scope exactly equals the workspace mutation scope. The fixture has no workspace role
assignments; membership.manage is an organization permission, not an invented workspace grant.
Thus the workspace revocation path has no demonstrated legitimate coverage under the current
guard. An offline test confirms that this exact empty/mismatched candidate precondition denies.
Its role in the historical failures is not runtime-confirmed because the collision occurs earlier.
No coverage enrollment, coordinated mutation, audit or continuity guard is removed or bypassed.
The affected mutation path stops pending safe runtime evidence and owning-context review;
no fabricated administrator role or generalized scope inheritance is introduced.

The borrowed helper TestCase.doCleanups could swallow cleanup errors in an unrun TestCase
without an attached result. Cleanup callbacks now execute under the actual context test's
cleanup outcome; failures propagate with a fixture-teardown stage. This is a separate
source-confirmed test-observability defect, not an asserted historical database root cause.

## 11–13. Capabilities, transactions and combined execution

Inspected s051_001 Python/SQL and all context read adapters, owning eligibility/membership
participants, Governance assembly and coordinator mutation rules. Positive user tests already
prove the named organization read/privilege paths; they do not prove every workspace path.
No missing EXECUTE/SELECT grant is confirmed. Static result shapes and session-to-principal,
organization/workspace and active membership joins were reviewed without altering them.
Context reads remain REPEATABLE READ READ ONLY with the existing statement timeout, no idle
activity writes, tenant-GUC authority or mutation connection reuse. Fixture writes continue
on existing owning boundaries; coordinated security mutations keep audit and continuity.
Connection completion/rollback behavior is unchanged.

Discovery order, reset scopes, global IDs and run counter were reviewed. SessionInputs,
resolver, clock and stores are per test; context engine lifetime is per class and disposed by
class cleanup. No evidence currently identifies a process-global auth/registry/pool defect.
The global retained workspace key is enough to explain order/state dependence at source
level. Diagnostics can now locate any independent setup, read, mutation or cleanup error.
No arbitrary AuthorizationDenied or infrastructure failure counts as the intended rejection.

## 14–16. Changes, migration disposition and tests

Changed existing runner and context PostgreSQL test helper/assertions only, plus current
backlog/register notes. Added safe diagnostics, user-only read-only preflight and controlled
PowerShell script. No application/domain/persistence implementation or grants changed.
**No new migration justified. s051_001 and every earlier applied source remain byte-for-byte.**
Thirteen new offline tests exercise hostile/nested exception confidentiality, real unittest
phase callbacks, static stages, import-without-connect, actual workspace helper with explicit
fake global-key storage (including reverse order/new run/retained legacy row), duplicate
failure, preserved coverage denial and cleanup propagation. They are not PostgreSQL proof.
All original342 IDs remain; new expected discovered scope355 (230 offline +125 PostgreSQL,
including the unchanged19 context methods). No historical test is removed or reordered.

## 17–18. Executed validation and integrity

Offline regression230/230 passed, zero failures/errors/skips. Final diagnostic/context50/50,
architecture26/26 and parity54/54 also pass; these overlap and are not added to the230 total.
The first development diagnostic run had2 errors in new unit-test result ID handling;
it is preserved, not hidden. Safe result ID handling now unwraps only actual TestCase objects.
Ruff check/format, Mypy (94 source files plus the2 explicitly checked diagnostic scripts),
import boundaries (67 modules, no violations) and pip check pass. PowerShell was parsed only,
not executed. Fresh artifacts: [offline](../slice-05-1-remediation-offline-results.json),
[diagnostics](../slice-05-1-remediation-diagnostics-results.json),
[quality/actual commands](../slice-05-1-remediation-quality-results.json),
[architecture](../slice-05-1-remediation-architecture-results.json),
[parity](../slice-05-1-remediation-parity-results.json) and
[PowerShell parsing](../slice-05-1-remediation-powershell-parse.json).
Foundation execution is recorded separately as docs/slice-05-1-remediation-foundation-results.json;
it must have passed=true/errors=[]/warnings=[] and does not establish runtime security.

Starting HEAD/local origin tracking remain90f1fdfb699fa1c15c67f8dbbb129ae9fd63339e; the
working tree already contained uncommitted Slice05.1 and new user reports. A new pre-edit
SHA256 inventory covers914 comparable files. Final comparison is in
docs/slice-05-1-remediation-integrity.json, including protected file hashes and original342-ID
parity. Private ignored configuration is outside that baseline; no comparable pre-edit
private-config hash is claimed. No code path that writes it was run. Existing original
implementation inventory and baseline-ID parity were inspected and remain preserved.

## 19–21. Limitations, exact next action and remaining validation

Use the [remediation handoff](slice-05-1-remediation-handoff.md): first read-only preflight,
then explicitly confirmed disposable fixture diagnostics. Fresh runtime observations are
required, especially before changing workspace continuity semantics. Correction of the ID
collision is not proof the four methods now pass. No database/Docker execution, migrations,
dependency installation, Git staging/publication or protected runtime activation occurred.

P1-009 Partial; Slice05.1 not accepted; P1-010 Not started; ADR-060 limited Accepted direction
unchanged. VAL-001/002/006/013/016/017 remain Open. Final acceptance still requires all original
IDs, all applicable PostgreSQL scenarios and positive privilege controls passing without
unexpected failures/errors/skips, Foundation passing and an explicit subsequent review.
