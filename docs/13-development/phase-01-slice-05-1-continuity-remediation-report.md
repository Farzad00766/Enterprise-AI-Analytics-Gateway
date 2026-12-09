# Slice05.1 — owning-scope administrative continuity remediation

## 1. Actual user diagnostic results

Inspected the actual remediation-preflight01-preflight and diagnostic01-preflight JSON:
both passed, revision=s051_001, disposableMarkerAndRolesVerified=true. Inspected all four
diagnostic01 method reports, not merely the task summary. WorkspaceRequired, ForeignWorkspace
and OrganizationRevocation each ran1/pass1, zero failures/errors/skips, exit0. ForeignWorkspace
first resolved its own context and reached both precise scoped rejection boundaries.
OrganizationRevocation committed revocation, verified retained active workspace membership
and reached the expected revalidation rejection. WorkspaceRequired is a positive resolution,
so expectedRejectionReached=false is not a failure there.

Original reports remain historical: user s051_001 migration/repeat preserved inventoried data;
three positive/privilege tests passed; original PostgreSQL16/19 and combined338/342 had execution
errors; original Foundation passed structurally. Earlier remediation reports/matrices and
Slice04/04.1 implementation/final validation evidence were reviewed and are not rewritten.

## 2–3. Remaining error and exact execution condition

diagnostic01-WorkspaceRevocation ran1/pass0/error1, no assertion failures/skips, exit1.
Observed phase=test, stage=membership-revocation, exceptionClass=InvariantViolation,
product/category=invariant-violation, sqlstates=[], expectedRejectionReached=false.
Actual frames: context test line194; coordinated fixture call line132; AccessService
revoke_membership line210; _continuity line135. Initialization, authentication, workspace
setup, membership creation/state verification and initial context resolution completed;
revocation did not complete and revalidation was not reached. Teardown completed.
Absence of SQLSTATE does not certify all underlying database behavior.

Actor=synthetic ALICE, target=synthetic BOB, mutation scope=the selected workspace. Fixture
setup_coverage enrolled the organization's membership.manage requirement and committed
organization assignments for both principals. Roles.assignments() is bound to the workspace
mutation scope. required_coverage() selected the organization-keyed requirement. _continuity
then compared assignments to that workspace and attempted workspace candidate resolution.
No workspace assignment could supply the organization-only membership.manage permission.
The loop exhausted and raised Last effective administrative coverage cannot be removed.

The tentative membership UPDATE occurs before this check, but audit/commit are afterward.
Borrowed participant failure propagates through the owner and rolls back/closes the same
transaction. This is source-established behavior; historical teardown reset is not an
independent observation of the pre-reset rollback state.

## 4. Existing canonical and isolated continuity requirements

- [Platform contract](../06-contracts/platform-foundation.md): last effective **organization**
  administrator cannot be removed; active independent workspace membership is required;
  role/membership invariants require coordinated atomic mutation/audit.
- [Slice04 mechanics](slice-04-security-mechanics.md), lines14–19: explicit organization
  required-permission set backed by active assignments; organization-scoped mutation lock.
- AccessService.enroll_continuity permits organization scope only and validates permissions
  against that scope. administrative_coverage has organization_id as its sole scope key.
- Applied s041_001 governance.assert_subject_continuity uses organization memberships and
  explicit organization assignments/roles, never workspace assignments, for disablement.
- [Slice04.1 mechanics](slice-04-1-coordination.md), line49 and its final validation report
  explicitly do not generalize workspace coverage. ADR-060 limited Accepted direction remains.

This establishes organization-only coverage in the existing isolated mechanism, not a
universal production administrator bundle. No approved rule requires every workspace to
have an independent administrator or supports workspace coverage enrollment. Product-wide
authority mappings, recovery/lifecycle and production security remain outside this correction.

## 5–7. Mutation, authority and continuity scopes

| Concept | Existing supported scope / correction |
|---|---|
| Mutation | Original workspace for membership UPDATE and expected version; unchanged |
| Authority | Existing exact actor/action/workspace/proposed-permission-set Authority approval, current owning eligibility, mandatory audit; unchanged |
| Continuity | Organization owning the explicitly enrolled requirement; organization membership, eligible principal and exact organization role/assignments |

Successful continuity is never mutation authority. Organization candidates are not unioned
into workspace candidates or returned as Allow. No arbitrary scope conversion/fallback is
introduced. General organization-admin-to-workspace administration authority is not inferred.

## 8–9. Fixture assessment, classification and confirmed root cause

Primary categories **C/D**: a requirement's owning scope was lost at selection/consumption,
then it was evaluated using the mutation scope. This is implementation-related, not a
resolver defect. Organization enrollment itself is valid; adding a fake workspace grant for
membership.manage would contradict the registry. Runtime reached continuity after the
existing isolated mutation authority check, not an observed missing-authority boundary.
There is no evidence for E (missing facts), F (contradictory approved contracts) or a grant
defect. G remains a future limitation for independent workspace coverage, not a prerequisite
to correctly evaluate the existing organization invariant.

Fixture authority remains a deny-default synthetic exact-decision port, as explicitly
documented in Slice04. Production PDP/PEP authority is not claimed. The strengthened affected
method independently authenticates ALICE via existing Identity login/validation, explicitly
adds workspace membership, assigns the existing workspace.manage role, verifies current
owning eligibility/memberships and exact workspace candidates, then separately verifies the
explicit membership.revoke decision. Holding that role is NOT mapped to membership.revoke
or automatically interpreted as permission: the distinct synthetic decision remains necessary.
BOB's own session/context remains independently verified. No owner/admin implicit workspace
membership is introduced. Positive preconditions are stronger, not a new product policy model.

## 10–11. Alternatives and selected narrow correction

Rejected: skip continuity for workspace mutations (could ignore applicable organization
coverage); remove enrollment or accept InvariantViolation in the positive test (conceals
the defect); add membership.manage as a workspace permission (new invalid inheritance);
generalize coverage schema/enrollment (unapproved expansion); read through a second
transaction or arbitrary scope query (non-atomic/widened capability).

Selected: a product-owned, read-only CoverageRoles port with role()/assignments() and the
fixed organization_coverage_roles participant view. required_coverage is explicitly documented
as organization-owned. _continuity resolves current organization candidates using that view;
ordinary mutation repositories and normal candidate queries remain bound to the original
scope. _resolve's internal optional coverage view is used only by continuity. There is no
generic rescoping/write port or cross-context table traversal.

**Existing contracts authorize this bounded correction. No new architecture decision or
architecture-owner approval is required for it.** Any future workspace coverage schema,
authority inheritance or production administration semantics would require separate review/
approval. No new ADR is marked Accepted and ADR-060 is byte-for-byte unchanged.

## 12–13. Invariant preservation and workspace cases

Organization last-admin membership/assignment removal and required-role permission removal
still deny/roll back. Foreign/workspace assignments, inactive principals, revoked memberships/
assignments and unknown required permissions cannot satisfy organization coverage. Missing
authoritative view fails closed; unenrolled scope behavior is unchanged.

Ordinary workspace revocation with explicit authority preserves the existing organization
invariant. Organization administrators gain no workspace data access/membership/candidates.
Explicit workspace roles are supported as existing role facts, not a new independent
continuity requirement. Workspace-specific enrollment remains unsupported and denied.
Retained assignments after membership revocation remain unusable for candidate resolution.
No resource authorization, general delegation, policy evaluator or context cache is added.

## 14. Transaction/concurrency assessment

AccessTransaction's organization view uses the same active connection. AccessParticipant
inherits it and active() dispatches to the coordinator owner. No second transaction, altered
GUC, new lock, retry or commit owner. Existing organization advisory namespace404 and
SERIALIZABLE coordinated transaction remain. Candidate facts are read after the tentative
mutation and before audit/commit, including authoritative principal/organization eligibility.
Principal disablement SQL/lock order remains unchanged. Scope widening is a fixed read within
the same organization, not a runtime-selectable foreign tenant capability.

Original20 coordination race/guard tests and21 Access tests retain their IDs/assertions.
Additional authored workspace races cover organization membership revocation, principal
disablement, assignment revocation and role edit. Each operation first independently reaches
the final commit boundary through the existing rollback probe; then independent connections
use bounded barriers/futures. Both commits can be valid in a serial order; only observed
40001/40P01 qualify as concurrency losses, not unrelated denials/invariants. Final membership/
version/other-operation state and organization coverage are checked. Role race adds a
permission while retaining coverage; original strict role-removal race remains the negative
coverage case. These schedules are authored, not executed or exhaustive interleaving proof.

## 15–16. Actual changes and migration disposition

Changed Governance ports/service and owning persistence role view; no resolver/domain/host
or permission registry changes. Strengthened the original PostgreSQL method, added focused
unit/integration coverage and allowed the static mutation-authority-verification diagnostic
stage/source helper. The prior fixture ID and cleanup improvements remain intact.
The previous scope-mismatch unit fixture now supplies the explicit organization read view;
its original ID and denial assertion remain, with wrong-scope assignments still rejected.
**No migration, schema/grant/RLS/trigger or applied-source change. Head remains s051_001.**
Existing table privileges and organization RLS already support the fixed owning read view.

## 17. Actual offline validation

Starting offline baseline230/230 passed. Current regression247/247 passed; zero failures,
errors or skips. Seventeen new unit/owning-port tests cover scope selection, same physical
connection, denial/rollback, exact authority separation, no workspace inheritance and denied
workspace enrollment. Original355 IDs remain within discovered378:247 offline +131
PostgreSQL (106 historical +25 context). Discovery executes no database fixtures.
Quality, architecture, parity and Foundation execution evidence is written to fresh
slice-05-1-continuity-* artifacts. Ruff check/format, Mypy94 source files and separate2
diagnostic scripts, import boundaries67 modules/no violations, and pip check all pass.
Architecture26/26 and parity71/71 pass. Foundation requiring JSON Schema/OpenAPI passed with
errors=[]/warnings=[]. Targeted suites overlap and are not added to the247-test total.
Actual commands/results: [offline](../slice-05-1-continuity-offline-results.json),
[quality](../slice-05-1-continuity-quality-results.json),
[architecture](../slice-05-1-continuity-architecture-results.json),
[parity](../slice-05-1-continuity-parity-results.json),
[discovery](../slice-05-1-continuity-discovery.json) and
[Foundation](../slice-05-1-continuity-foundation-attempt01-results.json).

## 18. Authored PostgreSQL scenarios and positive target

Original test_workspace_membership_revocation_invalidates_context still requires successful
revocation, never expects the current InvariantViolation. It verifies active org/workspace
membership and valid initial context, independently established actor preconditions/authority,
post-commit workspace revoked/version2, organization active/version1, retained organization
coverage, and revalidation at the precise scoped rejection boundary with no accepted DB error.
Six new PG methods: workspace revoke audit rollback; explicit authority denial even with
roles/coverage; four races above. Positive and negative persisted-state assertions are
authored, not passed PostgreSQL evidence. All original three privilege/positive tests remain.

## 19. Historical integrity

HEAD/local origin tracking remain90f1fdfb699fa1c15c67f8dbbb129ae9fd63339e; no fetch/remote
state claim. Initial tree contained prior Slice05.1/remediation and new user reports. A new
pre-edit SHA256 inventory covers941 comparable non-private files. Final comparison is in
docs/slice-05-1-continuity-integrity.json. It must preserve every original report (including
failed reports/benchmarks), applied migration, ADR-060, lock and resources/images. Private
ignored config has no comparable pre-edit hash; no modifying config/database script was run.
No dependency installation or Git stage/commit/push occurred.

Final comparison found the untracked compose.override.yaml absent despite an initial hash.
The user explicitly confirmed its deletion was intentional independent user work. It is
recorded as a user-owned removal, not silently excluded or restored; the coding agent did
not delete it. Preservation claims exclude that expressly confirmed change.

## 20–21. Exact next action and acceptance limits

Use the [version1 continuity handoff](slice-05-1-continuity-remediation-handoff-v1.md).
First user PostgreSQL execution is the affected WorkspaceRevocation method only, with fresh
tag and explicit cleanup confirmation. Review that evidence before four-method sequence;
review sequence before combined; review combined before final validation. Do not silently
advance these review boundaries. The existing PowerShell script is reused without new flags.

Disposition: **READY FOR USER TARGETED POSTGRESQL VALIDATION**, not Slice05.1 acceptance.
No PostgreSQL/Docker/migration execution by the coding agent. P1-009/prerequisites Partial,
P1-010 Not started; VAL-001/002/006/013/016/017 Open; protected runtime disabled. Actual full
database regression with zero unexpected failures/errors/skips and preserved IDs, positive
privilege controls, exact rejection evidence and Foundation is still required for review.
