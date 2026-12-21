# ACC-01-ORG — Engineering handoff and Owner validation

## Current R02 source handoff

`ACC-01-ORG-UX-R02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION`.
The [R02 consolidated handoff](acc01-org-ux-r02.md) supersedes the older run
sequence below **for this task only**. Use SourceContracts, MemoryHTTP and
Console first; then the separately guarded R02Upgrade (`acc01_004` to
`acc01_005`), Runtime, verification-only R02Parity and Owner manual acceptance.
Do not run historical Upgrade, Fresh or All for R02. R10 helper behavior and
historical evidence remain preserved. No new executable validation is claimed.

Status: **ACC-01-ORG-H01-R10_SOURCE_COMPLETE_PENDING_OWNER_RUNTIME_VALIDATION**

## R10 confirmed tooling correction — resume Runtime only

Owner validation of R09 candidate
`35974dc6167a480d58c847763e6926c5429886ce9ebb7888dc99f76fd2b190e0`
passed SourceContracts (49 domain/backend, 385 ACC-01 regression, contract
validation), live PostgreSQL before/after checks and guarded Upgrade to
`acc01_004`. Successful evidence remains untouched:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-29fece3545b647499512c1738969efff`.
It confirms both corrected migrations, task/cluster identity and original
row/security preservation. The migration datatype defect is resolved and is not
reopened. The R09 manifest was additionally archived, unchanged, at
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-r10-r09-candidate-manifest.json`.

Runtime failure evidence:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-c24e88fc414d442287533a5510d5b36e`.
The complete report records successful `Runtime/runtime-fingerprint` (exit 0,
307 inputs); its valid stdout and empty stderr contradict the assumption that
no Runtime substage ran. No compose environment or deployment result followed.

Owner's isolated, read-only reproduction conclusively identified success-stream
contamination: cold helper path raised `PropertyNotFoundStrict` at helper line
6 before entering the compose writer; cached path passed, entered writer and
installer, bound the valid fingerprint and returned five arguments. This
confirms the helper defect and strongly explains the original failure; the
original exception was not retained as a traceback.

### Exact correction and preserved contracts

`Invoke-Recorded` progress, totals and diagnostic display now use the Information
stream with explicit `-InformationAction Continue`, never the success stream.
Native stdout/stderr capture, native exit-code handling and result records stay
intact. `Get-RuntimeFingerprint` validates cold and cached object schemas/types:
exactly three expected fields, correct schema, lowercase SHA-256 and positive
integer input count. Its single return remains a fingerprint dictionary.
`Use-OwnerEnvironment` checks fingerprint cardinality/type, rejects unexpected
success output from its void writer/installer, and returns exactly the five
nonempty string Compose arguments.

Value-returning paths were reviewed: `Get-RuntimeFingerprint` and `Ensure-Runtime`
both call `Invoke-Recorded` under captured invocations; the central stream fix
also prevents build progress from contaminating the latter's integrity result.
`Use-OwnerEnvironment` and `Assert-RunningApplication` transitively use the
fingerprint helper. Other value helpers capture native stdout deliberately or
return fixed data; no independently confirmed separate logger defect was found.
Interactive/top-level stage output was not refactored. StrictMode remains on.

Runtime now checks the existing `acc01_004` ledger read-only before application
build/recreation, as well as after deployment. Existing target/task, volume,
fingerprint, readiness and PostgreSQL preservation guards remain fail-closed.
No migration SQL/identity, domain/backend/frontend, API, dependency, security
architecture or approved ORG-AD decision changed.

### Structured pre-native diagnostics

Source-owned operation markers cover Runtime config/task validation, cluster
resolution, fingerprint generation/read/validation, compose environment writing,
environment installation, container/image/volume checks, ledger verification,
deployment, health and evidence writing. Read-only Docker/ledger native failures
also retain their exit code when applicable.

The outer catch captures sanitized context immediately. `report.json` now
includes `failureContext`, also attached under `failedDiagnostics.failure`,
containing stage, operation, fixed category, allowlisted error identifier,
fixed actionable message, native exit code or null, and evidence directory.
The same bounded object is displayed on the Information stream on failure.
Existing native stdout/stderr diagnostics remain available. No raw exception,
invocation text, config/environment values, credentials or connection strings
are serialized. Unknown identifiers/operations are replaced, not echoed.
`PropertyNotFoundStrict` is retained as a safe identifier; non-native failures
are not assigned a fabricated native exit code.

### Executable regression coverage (authored; not executed by agent)

`tests/fp005/acc01-org-orchestration.tests.ps1` loads only named function ASTs,
never the validator dispatcher. It uses isolated fixtures/stubs and the actual
recording, return-shape and diagnostic helpers. SourceContracts runs it through
`Invoke-Recorded` as `powershell-orchestration-regression`; no new top-level
stage or dependency is added.

Coverage includes cold/cached single-object returns, exact five-argument
environment returns, Information-stream visibility without success leakage,
writer/installer invocation, malformed fingerprints/cached arrays, unexpected
writer output, sanitized pre-native diagnostics and unknown operations, safe
PowerShell error IDs, and a real isolated child process exiting 23 to check
native failure capture. A stubbed build/recreate path also exercises the actual
`Ensure-Runtime` helper and verifies its single integrity-object return despite
captured progress. Existing deployment guard assertions supplement these
executable checks; static assertions alone are not stream correctness evidence.
Fixtures do not connect to Docker, databases or services. Owner execution
creates new external test evidence; it does not overwrite historical evidence.

### R10 changed-file inventory

- `scripts/acc01-org-owner-validation.ps1`
- `tests/fp005/acc01-org-orchestration.tests.ps1`
- `docs/13-development/acc01-org-handoff.md`
- `docs/13-development/open-issues-and-validation.md`
- `docs/acc01-org-source-delta.json`

### Exact next Owner command (from repository root)

The candidate manifest binds current source hashes, frozen migration inventory
and preserved accepted artifacts; Runtime runs that integrity check and
SourceContracts (including executable PowerShell regression) before deployment.
Runtime additionally requires the existing upgraded target state before effects.
**Do not run Upgrade, Fresh or All.**

```powershell
$ErrorActionPreference = 'Stop'
foreach ($stage in @('Runtime','DurableHTTP','Restart')) {
  & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage $stage `
    -ConfigFile 'C:\OwnerProtected\acc01-demo.env' `
    -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' `
    -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
  if ($LASTEXITCODE -ne 0) { throw "Stopped at $stage; inspect its report and failureContext." }
}
```

Frozen migration SHA-256 values remain:
`acc01_003` `d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067`;
`acc01_004` `4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0`.
No test/build/lint/Docker/SQL/migration/runtime/Git operation was executed by
the agent. Source inspection, editing, archival and hashing only were performed.
Executable regression and Runtime/DurableHTTP/Restart remain pending Owner
execution; no runtime validation, engineering acceptance or production readiness
is claimed. Gate A BLOCKED; Production DISABLED; ACC-02 NOT_STARTED.

## Historical R09 handoff (successful Upgrade supersedes pending instructions)

## R09 authorized correction (supersedes R08 pending diagnosis)

Authority: **ORG-R09-OWNER-AUTH-001**. Owner confirms `acc01_003` and
`acc01_004` are unpublished/unapplied candidates: both untracked, no history in
inspected refs, absent from main/cached origin/main; HEAD and remote main are
`204aecbc3e456e1549783e45c66d5458bd257ba1`. These are Owner-reported Git
findings, not agent-executed Git inspection.

Owner independently verified the same healthy task/cluster after rollback:
`eaag_acc01_demo`, cluster `7720967072081985574`, task
`acc01-7eab8fbbf0784d6ab757eddeca657a9d`, ledger exactly `acc01_002`,
no additive columns/functions, counts `2/2/2/2/4/4`. No reset/recreation,
volume replacement, credential regeneration or ledger repair is authorized.

R08 failure evidence is preserved at
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-9810a698c7f647899cb1b9eec80a67f7`;
manifest SHA-256
`082793dd9bbe26f643409770fb28625e7288df893345e2efd6f2bf790999d793`.
Pre-correction source, including that manifest and both original SQL bodies,
was copied without alteration to
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-r09-source-before`.
Owner should durably archive both external directories.

### Exact defect and authorized scope

The historical `workspace_id varchar(128)` is defined in
`infrastructure/database/migrations/versions/s02_001_organization.sql:61`.
The recursive path anchor retains `varchar(128)[]`; concatenation yields
unconstrained `varchar[]`. Recursive output typmods must agree. The first
statically identified eagerly checked SQL body is
`organization.scope_eligibility` (`acc01_003:115–147`, anchor 120, recursion
124). Existing evidence records SQLSTATE `42804` during `apply_acc01_003`,
not a server statement/context traceback.

Exactly eight anchors now explicitly use `::varchar[]`: `acc01_003` lines
82/120/161/200/334/467/581 and `acc01_004` line 217. No other SQL bytes changed.
The latter prevents the identical deferred child-initial-administrator failure.
Reversing those casts reproduces the original migration bytes/hashes.
Stored identifiers, predicates, limits, signatures, privileges, owners,
authorization, lifecycle and all seven ORG-AD decisions remain unchanged.

| Migration | Original SHA-256 | Corrected SHA-256 |
|---|---|---|
| acc01_003 | `6bd0c8ca2377351e0b7071c6365527b3527627d8af8bd564c1049df0a5d0366d` | `d8c806ecb421fe877709e242ed689cb86efbab91e1e71a9a4d19ebe2afc44067` |
| acc01_004 | `8ed0ce35c6ec8999bfe34a17a225a0813032b04f8ce060a4a302bbed0bb5f85b` | `4afb9f94420222ef43a3ffbb463119f0905f5707416b785d54809c98672325e0` |

Exact diff: [authorized-sql.diff](../migration-repairs/acc01-org-r09/authorized-sql.diff).
Authority, publication findings and rollback state:
[authorization.json](../migration-repairs/acc01-org-r09/authorization.json).
Only these two rows change in the 27-entry migration-source inventory; all
accepted SQL through `acc01_002`, historical accepted evidence and R08 diagnostic
code remain untouched. No successor migration or architecture amendment is needed.

### Owner validation integration (authored, not executed)

No new top-level stage. Existing `Upgrade` runs SourceContracts first, then:

1. Revalidates actual Docker container/image/volume against existing attestation.
2. Runs `acc01_org_pg_regression.py` in a READ ONLY, repeatable-read transaction:
   exact target identity/predecessor/count guards; original recursive expression
   must raise `42804` inside a rolled-back savepoint; corrected expression must
   traverse leaf/middle/root. Absence of PostgreSQL fails, never skips.
3. Hashes canonical original row values (including revisions) locally, emitting
   only counts/digests. Covers six baseline tables, role permissions, permission
   registry, Audit events/outbox/chain state, role flags/memberships, existing
   table/column grants, RLS policies and the Audit function identity/ACL envelope.
4. Calls the unchanged normal guarded additive upgrade, requiring both migrations
   in order from `acc01_002` to `acc01_004`.
5. Repeats actual PostgreSQL typing checks, verifies exact row/security digest
   preservation and requires all baseline workspaces root/all assignments `self`.

The separate before/after readers perform no DDL, DML, ledger write or runtime
role impersonation. The unchanged upgrader retains one-transaction atomicity
and R08 structured diagnostics. An after-reader failure is **post-commit** and
must not be described as a rolled-back upgrade; stop and inspect, never reset
or rerun Upgrade blindly. Concurrent writes between snapshots intentionally
fail preservation verification; avoid concurrent management activity.

DurableHTTP extends the existing authenticated journey with a third hierarchy
level, exact three-node lineage, child blocking under suspended ancestry,
ineligible initial-administrator denial and cross-tenant-parent denial. Existing
root/child provisioning, contexts/ancestor projections, recovery, concealed reads
and unsupported reparenting checks remain. Read-only durable checks require
membership + fixed self role/assignment, exact four permissions, paired successful
create/initial-admin Audit events with matching request/correlation and outbox
rows, and no rejected-provisioning workspace. Restart repeats persisted checks.
The accepted `fp005_008` capacity evolution removes the old lifetime Audit ceiling;
its chain-state and Audit contents are included in preservation checks.

Offline tests prove exact authorized SQL delta, manifest identities, required
workflow ordering, read-only/sanitized reader contracts and foreign-baseline
rejection. They are **not PostgreSQL execution evidence**. Existing Memory
Audit-failure rollback tests remain; no live Audit-outage injection or exhaustive
security/concurrency proof is claimed.

### Exact next Owner command (from repository root)

Do not use `All` or `Fresh`: they are not this existing-target sequence.

```powershell
$ErrorActionPreference = 'Stop'
foreach ($stage in @('Upgrade','Runtime','DurableHTTP','Restart')) {
  & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage $stage `
    -ConfigFile 'C:\OwnerProtected\acc01-demo.env' `
    -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' `
    -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
  if ($LASTEXITCODE -ne 0) { throw "Stopped at $stage; inspect its evidence before continuing." }
}
```

Upgrade includes source validation, targeted PostgreSQL regression, guarded
upgrade and preservation verification; Runtime retains its existing source
recheck. DurableHTTP/Restart remain interactive where credentials are required.
All checks/builds/lint/Docker/SQL/migration/runtime/Git operations remain
unexecuted by the agent. Source byte comparison/hashing only was performed.
One initial source-hash PowerShell invocation had a parser error and was
corrected; it performed no runtime/test operation.
No engineering acceptance or runtime validation is claimed. Gate A BLOCKED;
Production DISABLED; ACC-02 NOT_STARTED.

## Historical R08 handoff (preserved context, superseded instructions)

R08 investigates the Owner `Upgrade/acc01-org-additive-upgrade` failure from
evidence `acc01-org-validation-813359920e4a4646b233fbe0e02cb1a9` against the
validated R07 baseline `f9b7622068ab268a4bf16bc658da72c385c09f87f3bb0a7ee407a4090b3e8253`.
The preceding SourceContracts substages passed (42/42 domain/backend, 385/385
ACC-01 regression, OpenAPI/JSON Schema foundation). The upgrade substage exited
1 after ~1.2s with empty stdout and only
`ACC-01-ORG upgrade failed closed; retained targets untouched` on stderr; no
`acc01-org-upgrade.json`, `upgrade-verification.json` or structured diagnostic
evidence was produced.

**Root cause remains UNCONFIRMED.** `scripts/acc01_org_upgrade.py` previously
caught every `Exception` and discarded it (`from None`) before emitting the
generic fail-closed message. The evidence therefore cannot establish whether
failure occurred at attestation/configuration validation, credential/engine
resolution, connection/transaction establishment, preconditions, `acc01_003` or
`acc01_004` SQL application, ledger transition, postconditions, commit or
evidence write, and no SQLSTATE/exception class is available. Target transaction
outcome and current database revision are likewise unverified by existing
evidence; no migration/reset/repair was performed.

R08 narrows the diagnostics gap in non-protected upgrade tooling only:
`scripts/acc01_org_upgrade.py` now emits one bounded, allowlisted stderr line
(`ACC-01-ORG upgrade diagnostic; operation=<id>; category=<category>;
sqlstate=<state|none>; transaction=<outcome>`) using `safe_sqlstate` and fixed
category/operation/transaction allowlists, with per-operation progress and
explicit transaction outcome tracking, while preserving the generic fail-closed
exit-1 message, single-transaction behavior and all migration guards. Raw
exceptions, error messages, SQL parameters, credentials, connection strings and
sensitive values are never emitted. `tests/fp005/test_acc01_org_sql.py` adds
bounded sanitized-diagnostic regression coverage. No migration SQL, protected
historical source, authorization contract, backend/frontend production source
or architecture decision changed (`acc01_003`
`6bd0c8ca2377351e0b7071c6365527b3527627d8af8bd564c1049df0a5d0366d`;
`acc01_004` `8ed0ce35c6ec8999bfe34a17a225a0813032b04f8ce060a4a302bbed0bb5f85b`).

Next required Owner action is the consolidated read-only diagnostic command
below (no migrations, no writes, no secret output) to capture target/host
preconditions, current revision/object state and exact sanitized failure origin.

R07 historical summary: removed the stale R06 source-contract `-TestJsonReport`
wrapper-invocation expectation by distinguishing `[string]$TestJsonReport`
declaration, caller invocation, Vitest JSON forwarding, native exit-code
preservation and fail-closed assertions. R06 focused Console validation had
passed manifest integrity, TypeScript typecheck, tests and production build;
R07 final source validation passed SourceContracts, 42 domain/backend tests,
385 regression tests, 60 MemoryHTTP tests, API/OpenAPI/JSON Schema validation
and Console typecheck/tests/build.

No tests, type checking, lint, build, Docker, PostgreSQL, migration, runtime
execution or Git staging/commit/push were executed by the authoring agent. All
validation and deployment stages are Owner-owned. Gate A remains BLOCKED;
Production remains DISABLED. ACC-02 is not started.

H01 is the bounded functional-completeness correction for Workspace creation:
an explicitly authorized request may provision an initial Workspace administrator
atomically so a newly created Workspace is immediately discoverable and
manageable by that administrator. The seven approved ORG-AD decisions are not
reopened.

## Baseline and preserved work

- Published ACC-01 baseline:
  `204aecbc3e456e1549783e45c66d5458bd257ba1` (`feat(acc01): publish
  Owner-validated durable management integration`).
- Existing unpublished ACC-01-UI/H01/H02/H02-R01/H02-R02/H03/H03-R01 changes
  and unrelated Owner working-tree files are preserved.
- Historical accepted migration bodies, target verifiers, manifests and evidence
  were not edited. ACC-01-ORG adds `acc01_003`; H01 preserves its exact bytes
  (SHA-256 `6bd0c8ca2377351e0b7071c6365527b3527627d8af8bd564c1049df0a5d0366d`)
  because its publication/application state could not be established, and adds
  the additive successor `acc01_004`.
- Existing `docs/acc01-source-delta.json` is preserved unchanged; H01 refreshes
  only the successor `docs/acc01-org-source-delta.json`.

## Implemented source scope

### Architecture decisions

ORG-AD-001 through ORG-AD-007 are recorded in
[ACC-01-ORG architecture decisions](../03-architecture/acc01-org-decisions.md).
Explicitly recorded: Automatic Resource Inheritance supersedes Explicit Resource
Grants as the default resource-sharing model. Policy resolution and resource
inheritance engines are documented integration contracts, not claimed as
implemented.

### Domain and application

- Pure `Workspace` parent link, immutable parent identity, same-Organization
  semantics, bounded eight-level cycle-safe hierarchy resolver, effective
  lifecycle derivation and safe blocking reasons
  (`packages/domain/src/eaag_domain/organizations/hierarchy.py`,
  `model.py`).
- Explicit assignment inheritance scope `self` / `descendants` /
  `self_and_descendants` with `self` default and workspace-only descendant
  semantics (`packages/domain/src/eaag_domain/governance/__init__.py`).
- Hierarchy-aware candidate assembly with explicit ancestor IDs, no upward or
  sibling expansion, and revocation preserving independent assignments
  (`packages/application/src/eaag_application/governance/candidates.py`).
- Organization/Workspace management service supports child-workspace creation
  with parent authorization and effective-active/depth validation, status/search
  filters, workspace views with authorized path/projection, and effective
  lifecycle gating for rename/settings/lifecycle (`organization_management.py`).
- Creation orchestration supports validated parent/child creation and optional
  explicit `initial_administrator`; approval payload binding includes the
  immutable parent link. H01 adds
  `workspace_create_initial_admin_payload`, which binds parent, initial
  administrator, fixed role ID, assignment ID and both Audit event IDs.
- H01 keeps Workspace ownership with the creating actor while separately
  provisioning the explicitly named initial administrator (who may be the
  creator or another eligible active Organization member). Omitting the initial
  administrator preserves legacy unprovisioned creation; creation never infers
  an administrator from the creator or grants one unconditionally.

### Persistence and migration

- Additive migration
  `deployments/local/acc01/migrations/acc01_003_organization_hierarchy.sql`
  adds `organization.workspaces.parent_workspace_id`, same-Organization composite
  FK, no-self check, index, immutable-hierarchy trigger, depth/cycle trigger,
  `governance.assignments.inheritance_scope` default `self`, effective
  lifecycle/context projections, hierarchy-aware management role projection,
  suspended-workspace management recovery projection, hierarchy-aware workspace
  create execution and effective-lifecycle workspace update enforcement.
- No historical migration body was edited. No runtime table privilege, role
  membership, BYPASSRLS, PUBLIC execution or automatic Memory fallback was added.
- Memory management store implements matching parent/hierarchy, effective
  lifecycle, inherited candidates and recovery views.
- H01 additive migration
  `deployments/local/acc01/migrations/acc01_004_workspace_initial_administration.sql`
  has an exact `acc01_003` predecessor guard, adds
  `organization.acc01_active_organization_member(text,text)`, extends the closed
  Audit allowlist with `workspace.initial-administration` while preserving the
  fp005_008 chain-state/capacity behavior, and adds
  `governance.acc01_execute_workspace_create_initial_admin(...)`. That executor
  enforces operator-bound approval subject = initial administrator, active
  Organization membership, effective-active parent validation, atomic workspace
  + Workspace membership + fixed `Initial workspace administrator` role with
  `workspace.read`, `workspace.update`, `workspace.suspend`,
  `workspace.reactivate` + `inheritance_scope='self'` assignment and two
  mandatory Audit appends (`workspace.create`, `workspace.initial-administration`).
  It adds no general role/permission input, no Organization role, no implicit
  inheritance, no runtime table grant, no role membership and no PUBLIC execute.
- Memory management store validates the same active human Organization member
  and explicit operator approval (`approved_administrators` under
  `operator_channel`) and commits the same state/Audit atomically in isolated
  Memory transactions; failure rolls back both business state and Audit.
- R01 correction: Memory membership state keys are consistently
  `(OrganizationId/WorkspaceId, principal_id: str)` across initial
  Organization creation staging, authoritative fact/candidate lookup and H01
  initial-administrator provisioning. This fixes the shared root cause behind
  the H01 initial-administrator rejection, the effective Workspace
  authorization denial, the inherited-role Memory tests and the rollback tests
  failing before their intended failure injection. No authorization check was
  weakened; unknown, inactive, non-member or unapproved principals remain
  denied.
- `scripts/acc01_migrate.py` fresh path now applies `acc01_003` then `acc01_004`
  and records revision `acc01_004`; `scripts/acc01_org_upgrade.py` is the guarded
  additive upgrade from an existing `acc01_002` or `acc01_003` task target with
  source hash, attestation, predecessor ledger, advisory lock, preservation
  counts and postconditions.
- Runtime revision verifier now requires `acc01_004` and the H01 capability
  grants while rejecting operator execution.

### API and OpenAPI

- `GET /api/v1/organizations` supports optional stored `status` filter.
- `GET /api/v1/organizations/{organizationId}/workspaces` supports optional
  `status`, search/pagination and `parentId=root|<id>` lazy hierarchy filtering.
- `POST /api/v1/organizations/{organizationId}/workspaces` accepts optional
  `parentId` and optional `administratorId` and returns the created workspace
  representation including parent, authorized path, stored status and effective
  lifecycle. When `administratorId` is supplied it is the explicit active human
  Organization-member initial administrator; unknown/malformed/non-member/
  unapproved principals and caller-chosen role/permission fields are rejected.
  Audit contract: `workspace.create` and `workspace.initial-administration`.
- Workspace responses include `parentId`, `path`, `pathRestricted`,
  `effectiveStatus` and safe `blockingReason`; unauthorized ancestor names/IDs
  are omitted. Existing API/static 404, host/origin/CSRF/authority-header and
  no-store boundaries are preserved.
- `packages/contracts/openapi/controlled-organizations.yaml` updated with
  additive contracts.

### Frontend

- Organizations list: Velora `DataGrid` with search, stored-status `Select`,
  server pagination, loading/empty/error/unavailable states, and a three-step
  accessible Create Organization dialog.
- Organization details: tabs for Overview, Workspaces, Settings and Lifecycle;
  rename/general settings separated from lifecycle confirmation; technical
  identifiers isolated in a technical-information disclosure; no fabricated
  counts or unsupported member/activity tabs.
- Workspace Explorer: lazy authorized tree expand/collapse, flat authorized
  search results, root/child creation dialogs requiring an explicit initial
  Workspace administrator ID (no simulated principal discovery), honest
  no-child/restricted state, and no drag-and-drop reparenting. On successful
  creation the UI navigates to the new Workspace details only when the current
  session principal is that initial administrator; otherwise it shows a safe
  notice and does not claim Workspace access.
- Workspace details: visible breadcrumb/path, parent, stored/effective badges,
  safe blocking reason, settings/rename, lifecycle confirmation, technical info,
  and explicit statement that management selection is not operational context
  activation.
- Header `GlobalContextSwitcher`: searches authorized active contexts mapped to
  human-readable names, navigates only management inspection routes, and never
  persists authoritative context or claims operational activation.
- Existing 23-entry navigation and H03 silent revalidation behavior preserved.
- Velora-first reuse/gaps and consolidated (unexecuted) Owner installation
  request: [ACC-01-ORG Velora adoption](acc01-org-velora-adoption.md).

## Exact changed-file inventory

The machine-readable, path-by-path ACC-01-ORG/H01 changed-file inventory with
SHA-256 identities is `docs/acc01-org-source-delta.json`. It also records the
preserved historical manifest/acceptance/handoff hashes. The historical
`docs/acc01-source-delta.json` remains byte-for-byte preserved.

## Tests authored/updated (not executed)

- Domain hierarchy/lifecycle/inheritance tests: `tests/fp005/test_acc01_org_domain.py`.
- Memory hierarchy/service/HTTP tests:
  `tests/fp005/test_acc01_org_memory.py`,
  `tests/fp005/test_acc01_org_http.py`.
- SQL source/upgrade/security-boundary tests: `tests/fp005/test_acc01_org_sql.py`.
- H01 provisioning, authorization, rollback, fixed-role/self-inheritance,
  payload-binding and SQL-planning parity tests:
  `tests/fp005/test_acc01_org_h01.py`, plus H01 HTTP journeys in
  `tests/fp005/test_acc01_org_http.py` and updated probe assertions in
  `tests/fp005/test_acc01_org_probe.py`.
- Frontend regression tests:
  `apps/web-console/src/features/organizations/org-management.test.tsx` plus
  updated existing management fixture tests, including explicit initial
  administrator submission, navigation to authorized Workspace details, and
  safe rejection without navigation.
- Existing ACC-01 regression tests updated only where contracts intentionally
  evolved (revised runtime revision, manifest entry count, new private resource
  primitive names and creation dialog journey); denied/cross-tenant assertions
  are preserved and extended. The opt-in integration access SQL fixture was also
  updated for the explicit `inheritance_scope` column; it was not executed.
- R01 test corrections (all preserve the original security intent):
  - `tests/fp005/test_acc01_org_domain.py` now passes the child-scoped role to
    the candidate helper when asserting a direct SELF child assignment; the
    product candidate assembler correctly rejected an unavailable role mapping.
  - `tests/fp005/test_acc01_org_http.py` asserts the actual camelCase
    `workspaceId` response field in lifecycle recovery output.
  - `tests/fp005/test_acc01_org_sql.py` checks forbidden executable SQL clauses
    (`BYPASSRLS`, `SET ROLE`, `GRANT ALL`, `DELETE FROM`, `TRUNCATE`) after
    stripping SQL line comments so the historical preservation narrative in
    `acc01_003` is not mistaken for executable SQL.
  - `tests/fp005/test_acc01_org_h01.py` asserts canonical string-principal
    membership keys and adds diagnostics/source-contract coverage.

## Owner validation workflow

One consolidated Owner workflow is
`scripts/acc01-org-owner-validation.ps1` with stages:

1. `SourceContracts` — source integrity, domain/backend/API/frontend tests,
   OpenAPI/JSON Schema foundation validation and source-integrity report.
2. `Upgrade` — explicit guarded additive database upgrade from `acc01_002` or
   `acc01_003` to `acc01_004` on the task-owned demo target (or use `Fresh` for
   a new target).
3. `Fresh` — fresh task-owned Docker/PostgreSQL path (optional; never rerun on
   an existing volume).
4. `Runtime` — rebuild/recreate only the task app when runtime fingerprint
   changes; preserve PostgreSQL/volume/attestation/install marker.
5. `MemoryHTTP` — Memory composition compatibility checks.
6. `Console` — frontend typecheck, tests and build.
7. `DurableHTTP` — hierarchical durable journey with sanitized evidence.
8. `Restart` — restart persistence and PostgreSQL outage fail-closed recovery.
9. `Browser` — explicit Owner browser acceptance checklist; never automated by
   the agent and never claims acceptance.

R01 validator diagnostics: `scripts/acc01-org-owner-validation.ps1` prints
substage START/PASSED/FAILED messages, records native exit codes and full
stdout/stderr paths, emits pytest JUnit XML evidence for the Python test
substages, parses totals/passed/failed/errors/skipped and failed test
identifiers, and reports a bounded sanitized failure excerpt and structured
`failedDiagnostics`/`failedSubstage` fields in `report.json`. Parsing is
diagnostic only and never converts a nonzero process exit into a passing stage.
No credentials, tokens, cookies or protected config contents are printed.

R08 read-only upgrade diagnostic (exact next Owner command; no migrations,
writes, reset, credential output or secret values):

```powershell
$ErrorActionPreference = 'Stop'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'
$configFile = 'C:\OwnerProtected\acc01-demo.env'
$cfg = @{}
foreach ($line in [IO.File]::ReadAllLines($configFile)) {
  $t = $line.Trim()
  if (-not $t -or $t.StartsWith('#')) { continue }
  $i = $t.IndexOf('=')
  if ($i -lt 1) { throw 'Invalid Owner config line' }
  $cfg[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim()
}
$configDir = if ($cfg.ContainsKey('NEXUS_ACC01_CONFIG_DIR')) { [IO.Path]::GetFullPath([string]$cfg['NEXUS_ACC01_CONFIG_DIR']) } else { $null }
$evidenceDir = if ($cfg.ContainsKey('NEXUS_ACC01_EVIDENCE_DIR')) { [IO.Path]::GetFullPath([string]$cfg['NEXUS_ACC01_EVIDENCE_DIR']) } else { $null }
$secretDir = if ($cfg.ContainsKey('NEXUS_ACC01_SECRETS_DIR')) { [IO.Path]::GetFullPath([string]$cfg['NEXUS_ACC01_SECRETS_DIR']) } else { $null }
$attPath = if ($configDir) { Join-Path $configDir 'attestation.json' } else { $null }
$installPath = if ($evidenceDir) { Join-Path $evidenceDir 'install.json' } else { $null }
$checks = [ordered]@{}
$checks['configTaskMatches'] = ($cfg['NEXUS_DEMO_TASK_ID'] -ceq $task)
$secretFilesPresent = $false
if ($null -ne $secretDir -and (Test-Path -LiteralPath $secretDir -PathType Container)) {
  $secretFilesPresent = $true
  foreach ($name in @('provisioner_password','identity_password','management_password','operator_password')) {
    if (-not (Test-Path -LiteralPath (Join-Path $secretDir $name) -PathType Leaf)) { $secretFilesPresent = $false }
  }
}
$checks['secretFilesPresent'] = $secretFilesPresent
$attExists = ($null -ne $attPath -and (Test-Path -LiteralPath $attPath -PathType Leaf))
$installExists = ($null -ne $installPath -and (Test-Path -LiteralPath $installPath -PathType Leaf))
$checks['attestationExists'] = $attExists
$checks['installExists'] = $installExists
$att = if ($attExists) { Get-Content -LiteralPath $attPath -Raw | ConvertFrom-Json } else { $null }
$install = if ($installExists) { Get-Content -LiteralPath $installPath -Raw | ConvertFrom-Json } else { $null }
$checks['attestationProfileTaskPortDatabase'] = ($null -ne $att -and $att.profile -ceq 'acc01-demo-v1' -and $att.productionAllowed -eq $false -and $att.taskId -ceq $task -and $att.host -ceq '127.0.0.1' -and $att.port -eq 55489 -and $att.database -ceq 'eaag_acc01_demo')
$checks['attestationClusterNonRetained'] = ($null -ne $att -and [string]$att.clusterId -cmatch '^[0-9]+$' -and [string]$att.clusterId -cne '7720300443366457382')
$checks['attestationOwnershipFlags'] = ($null -ne $att -and $att.dockerOwnershipVerified -eq $true -and $att.volumeOwnershipVerified -eq $true)
$checks['attestationContainerIdFormat'] = ($null -ne $att -and [string]$att.postgresContainerId -cmatch '^[a-f0-9]{64}$')
$checks['attestationVolumeName'] = ($null -ne $att -and [string]$att.volumeName -ceq ($task + '_postgres_data'))
$checks['attestationImageIdFormat'] = ($null -ne $att -and [string]$att.postgresImageId -cmatch '^sha256:[a-f0-9]{64}$')
$checks['attestationImageRefFormat'] = ($null -ne $att -and [string]$att.postgresImageReference -cmatch '^(?:docker\.io/library/)?postgres(?::[A-Za-z0-9._-]+)?@sha256:[a-f0-9]{64}$')
$checks['installProfileTaskAndHistory'] = ($null -ne $install -and $install.profile -ceq 'acc01-demo-v1' -and $install.taskId -ceq $task -and $install.productionAllowed -eq $false -and (@($install.historicalSourceRevisions) -contains 'fp005_008'))
$ids = @(& docker ps --no-trunc --filter ("label=com.docker.compose.project=" + $task) --filter 'label=com.docker.compose.service=postgres' --filter 'status=running' -q 2>$null | Where-Object { $_ })
$single = (@($ids).Count -eq 1 -and ([string]$ids[0]).Trim() -cmatch '^[a-f0-9]{64}$')
$checks['singleRunningTaskPostgres'] = $single
$postgresId = if ($single) { ([string]$ids[0]).Trim() } else { $null }
$checks['attestationMatchesContainer'] = ($null -ne $postgresId -and $null -ne $att -and [string]$att.postgresContainerId -ceq $postgresId)
if ($postgresId) {
  $facts = @(& docker inspect --format '{{.State.Running}}|{{.State.Health.Status}}|{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}|{{index .Config.Labels "eaag.scope"}}|{{.Image}}|{{.Config.Image}}' $postgresId 2>$null)
  $inspectOk = ($LASTEXITCODE -eq 0 -and @($facts).Count -ge 1)
  $checks['dockerInspectOk'] = $inspectOk
  if ($inspectOk) {
    $p = ([string]$facts[0]).Trim() -split '\|', 7
    $checks['containerIdentityAndHealth'] = (@($p).Count -eq 7 -and $p[0] -ceq 'true' -and $p[1] -ceq 'healthy' -and $p[2] -ceq $task -and $p[3] -ceq 'postgres' -and $p[4] -ceq 'acc01-durable-postgresql')
    $checks['containerImageMatchesAttestation'] = ($null -ne $att -and @($p).Count -eq 7 -and $p[5] -ceq [string]$att.postgresImageId -and $p[6] -ceq [string]$att.postgresImageReference)
  }
}
'--- HOST/PREFLIGHT CHECKS ---'
$checks | ConvertTo-Json -Compress
if (-not $postgresId) { throw 'Cannot run read-only database diagnostic: single running task postgres container not found.' }
$runner = @'
export PGPASSWORD="$(cat /run/secrets/provisioner_password)"
export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=5000 -c lock_timeout=1500"
exec psql -X -q -A -t -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 55489 -U acc01_provisioner -d eaag_acc01_demo
'@
$sql = @'
SELECT json_build_object(
 'database', current_database(),
 'sessionUser', session_user,
 'currentUser', current_user,
 'serverVersionNum', current_setting('server_version_num'),
 'port', current_setting('port'),
 'listenAddresses', current_setting('listen_addresses'),
 'databaseMarker', (SELECT shobj_description(oid,'pg_database') FROM pg_database WHERE datname=current_database()),
 'clusterId', (SELECT system_identifier::text FROM pg_control_system()),
 'installationTaskId', (SELECT task_id FROM acc01_target.installation),
 'ledger', (SELECT version_num FROM s02_migrations.alembic_version),
 'hasParentWorkspaceId', EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema='organization' AND table_name='workspaces' AND column_name='parent_workspace_id'),
 'hasInheritanceScope', EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema='governance' AND table_name='assignments' AND column_name='inheritance_scope'),
 'hasWorkspaceLineage', to_regprocedure('organization.acc01_workspace_lineage(text,text,text)') IS NOT NULL,
 'hasWorkspaceRoles', to_regprocedure('governance.acc01_workspace_roles(text,text,text)') IS NOT NULL,
 'hasActiveOrgMember', to_regprocedure('organization.acc01_active_organization_member(text,text)') IS NOT NULL,
 'hasInitialAdminFn', to_regprocedure('governance.acc01_execute_workspace_create_initial_admin(text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,text,text,text,text,text)') IS NOT NULL,
 'activeOrgMemberIdentityExec', CASE WHEN to_regprocedure('organization.acc01_active_organization_member(text,text)') IS NULL THEN NULL ELSE has_function_privilege('eaag_s03_identity','organization.acc01_active_organization_member(text,text)','EXECUTE') END,
 'initialAdminManagementExec', CASE WHEN to_regprocedure('governance.acc01_execute_workspace_create_initial_admin(text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,text,text,text,text,text)') IS NULL THEN NULL ELSE has_function_privilege('eaag_fp005_management','governance.acc01_execute_workspace_create_initial_admin(text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,text,text,text,text,text)','EXECUTE') END,
 'initialAdminOperatorExec', CASE WHEN to_regprocedure('governance.acc01_execute_workspace_create_initial_admin(text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,text,text,text,text,text)') IS NULL THEN NULL ELSE has_function_privilege('eaag_fp005_operator','governance.acc01_execute_workspace_create_initial_admin(text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,text,timestamptz,text,text,text,text,text)','EXECUTE') END,
 'appendManagementExecOwner', has_function_privilege('eaag_fp005_execution_owner','audit.fp005_append_management(text,text,timestamptz,text,text,text,text,text,text,text,text,text,text,text,text,text,text)','EXECUTE'),
 'organizationCount', (SELECT count(*) FROM organization.organizations),
 'workspaceCount', (SELECT count(*) FROM organization.workspaces),
 'organizationMembershipCount', (SELECT count(*) FROM organization.organization_memberships),
 'workspaceMembershipCount', (SELECT count(*) FROM organization.workspace_memberships),
 'roleCount', (SELECT count(*) FROM governance.roles),
 'assignmentCount', (SELECT count(*) FROM governance.assignments)
);
'@
'--- READ-ONLY DATABASE STATE ---'
$sql | & docker exec -i $postgresId sh -c $runner
if ($LASTEXITCODE -ne 0) { throw 'Read-only database diagnostic failed.' }
```

Do not retry Upgrade until these read-only results are reviewed. After a narrow
correction is justified by the observed operation/SQLSTATE/state, rerun through
the normal guarded Owner workflow.

Run after Owner review (exact commands, not executed):

```powershell
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage SourceContracts -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage MemoryHTTP -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Console -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Upgrade -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Fresh -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Runtime -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage DurableHTTP -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Restart -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'

pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Browser -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
```

For a new task-owned target, replace `Upgrade` with `Fresh` (fresh install now
ends at `acc01_004`); never rerun Fresh/Bootstrap on an existing volume. The
workflow fails closed on any mandatory source/test/migration/runtime failure and
does not remove volumes, containers or unrelated services.

## Browser acceptance checklist (Owner)

1. Sign in at `http://localhost:8765/login`; open `/organizations`.
2. Verify search/status filter and server pagination; create an organization via
   the three-step dialog using the operator-approved initial administrator ID;
   confirm navigation to Organization details.
3. Hard reload (`Ctrl+Shift+R`) on `/overview`, `/organizations`,
   `/organizations/<id>?tab=settings`, `/organizations/<id>/workspaces` and a
   workspace detail; confirm stable branded loading, no black flash, no premature
   Not Found and no protected content before session verification.
4. Switch English LTR / Persian RTL and light/dark themes; verify layout/controls
   and no duplicate breadcrumbs/pagination.
5. In Workspace Explorer create root/child workspaces where authorized using the
   explicit initial Workspace administrator ID; verify no principal discovery is
   simulated, the current user reaches authorized Workspace details when they
   are that administrator, and rejected/non-member/unapproved principals fail
   safely without navigation. Also verify only authorized nodes appear,
   expand/collapse and search show honest results, and restricted
   ancestry/effective blocking is displayed safely.
6. Suspend/reactivate Organization and Workspace from Lifecycle; verify descendant
   stored states remain independent, ancestor suspension blocks operationally,
   reactivation does not revive suspended descendants, and management recovery
   remains available when authorized.
7. Confirm header switcher offers only authorized human-readable contexts and
   never implies operational context activation.
8. Confirm unknown SPA routes show Not Found, API unknown paths remain JSON 404,
   and missing static assets remain HTTP 404.

## Remaining limitations and unresolved questions

- Historical `scripts/acc01-owner-validation.ps1` and
  `scripts/acc01-ui-runtime-deploy.ps1` still target older retained revisions and
  must not be used for `acc01_004`; the consolidated H01 workflow is
  `scripts/acc01-org-owner-validation.ps1`.
- Actual PostgreSQL DDL/trigger, approval payload execution, durable journey,
  restart and browser evidence remain pending Owner execution.
- H01 provisions only a single initial Workspace administrator for a Workspace
  creation request; it does not add a general membership/role administration
  API/UI. Legacy creation without `administratorId` remains unprovisioned, and a
  creator who names another principal as initial administrator has no Workspace
  access unless separately authorized.
- The initial administrator must be identified by exact principal ID and be an
  active human Organization member with explicit operator-bound approval; the UI
  does not simulate principal discovery or expose an operator bypass.
- Hierarchical Policy Resolution Engine and resource-inheritance engine are
  documented contracts only.
- Advanced role-assignment UI/Effective Permission Inspector are deferred.
- Per-resource inheritance opt-out remains an open product decision.
- Velora/shared-ui Dialog/Tree/Combobox/Tabs/Breadcrumb/AlertDialog/Toast
  components are not currently installed in shared-ui; the updated
  [ACC-01-ORG Velora adoption](acc01-org-velora-adoption.md) records the verified
  Velora/shadcn registry inventory, licensing/dependencies and exact Owner-only
  commands pending approval. Source-owned accessible shells remain in use.
- Operational context activation remains per-request authoritative selection; no
  server-global mutable context endpoint is introduced.

See `docs/13-development/open-issues-and-validation.md` for the validation
register entries.
