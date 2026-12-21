# ACC-01-ORG-UX-R02 — management usability source work

Current status: **ACC-01-ORG-RUNTIME-GUARD-H01-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Use [H01-R01 full-context readiness](acc01-org-runtime-guard-h01-r01.md) for the
bounded readiness correction, read-only validator stage and continuation commands.
See [runtime guard H01](acc01-org-runtime-guard-h01.md) for the orchestration-only
correction and remaining acceptance commands. Owner reports R02 integration,
cleanup, retained 005 migration/verification and runtime deployment passed;
do not repeat those completed operations merely for this hotfix.
Use the [complete R02 installer/diagnostic/cleanup handoff](acc01-org-ux-r02-r05-h02-r02.md).
The Owner's R01-H01 normalization and completed legacy cleanup remain preserved.
See the [H02-R01 connectivity correction](acc01-org-ux-r02-r05-h02-r01.md)
for the corrected non-internal dedicated bridge, diagnostics and bounded legacy
recovery/cleanup commands. No executable validation of this correction is claimed.
See the [H02 isolated validation handoff](acc01-org-ux-r02-r05-h02.md) for
`ORG-R05-H02-OWNER-AUTH-001` and accepted `VAL-AD-001`. Its disposable committed
fixtures supersede H01's single rollback-only transaction requirement.
The [H01 assessment](acc01-org-ux-r02-r05-h01.md) remains historical evidence.
Use H02's source → isolated integration → retained structural → runtime workflow,
not the historical combined migration/parity commands below.
Earlier R03/R02 sections retain their own source/evidence history.
No tests, contract validation, typecheck, builds, lint, dependency installation,
database operations or runtime operations have been executed by the assistant.
Gate A remains BLOCKED; Production remains DISABLED.

## R02-R03 — bounded production response correction

Authorization: **ORG-R03-OWNER-AUTH-001**. Proposed architecture record:
**ORG-AD-008 — Mutation Result and Resource Read Authorization Separation** in
`docs/03-architecture/acc01-org-decisions.md`. ORG-AD-001–007 are unchanged.

Owner reported for preceding candidate
`3f239afedfdc2a001466c511844337f9c71383dce16897f02b4aa4ebbc88084d`:
candidate/source integrity and PowerShell orchestration passed; domain/backend
**72/72** and ACC-01 regression **389/390** (**461 passed, 1 failed** total).
Subsequent stages did not run. Evidence remains untouched:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-f89e039a27dc4339866ae455a0b44c67`.
These are Owner-reported prior-candidate results, not current validation.

### Exact root cause and before/after sequence

Identity registration was **not** missing. `LocalIdentityService.create_local`
commits the active human principal/credential; ManagementStore uses that same
Identity service, and `approve_initial_administrator` independently verifies the
owning Identity record. There is no separate Management principal registry.

Before:

1. Session precheck authenticates the original caller.
2. `ManagementService.create_organization` checks its platform
   `organization.create` authority and the selected active, approved administrator.
3. CreationService and InitialAdministrationCoordinator stage and atomically
   commit Organization, Default Workspace, selected administrator memberships,
   scoped grants and three mandatory canonical Audit events.
4. HTTP `workspace_result(default)` then calls `workspace_view` as the **caller**.
5. That caller is not the selected administrator and has no foreign
   `workspace.read` membership/grant. The read is correctly denied; the HTTP
   wrapper incorrectly reports the already committed mutation as 404.

The unmet precondition was the caller's independent post-commit **workspace
read authority**, not initial-administrator eligibility or approval.
`ReferenceEvaluator.evaluate_initial_administration` intentionally supports a
distinct subject using staged candidate facts, not a fabricated subject session.
The existing successful `tests/fp005/test_memory_integration.py` fixture exercises
this legitimate distinct-creator/administrator service path.

After:

1. All authentication, Policy, eligibility, operator approval, concurrency,
   provisioning and canonical Audit/commit steps remain unchanged.
2. HTTP serializes the authoritative committed results through
   `organization_creation_receipt` with **no resource re-fetch/read**.
3. Successful creation returns **201** with the closed receipt below.
4. Every subsequent GET/discovery still authenticates and authorizes independently;
   the original creator continues to receive exact **404 / `not_found`** for
   unreadable foreign resources. Entry-guard 403 and invalid-session 401 remain.

```json
{
  "organization": {
    "organizationId": "generated-organization-id",
    "name": "Submitted and validated name"
  },
  "defaultWorkspace": {
    "organizationId": "generated-organization-id",
    "workspaceId": "generated-workspace-id"
  }
}
```

### Disclosure, API and frontend compatibility

The receipt reveals only operation-generated identities and the submitted name.
It omits all resource settings, policy references/details, lifecycle/path/
revision snapshots, membership, grants, administrator attributes, credentials and
operational context. It is not a read permit or an idempotency token.
The projection test supplies hidden policy settings and verifies exact receipt
equality for both Memory domain results and PostgreSQL mapping round trips.

The controlled OpenAPI document advances **0.1.0 → 0.2.0**, documenting this
bounded response compatibility adjustment. Route, request body, session, CSRF,
authorization and error contracts are unchanged. The two envelope names remain,
but their children are now minimal receipts, **not Resource snapshots**.
Bundled consumers are updated together:

- Frontend validates exact minimal keys and matching owner IDs, reports success,
  closes the wizard and refreshes the authorized directory. It does **not**
  navigate to or fetch protected details automatically. An explicit details link
  states that read permission is required; denial there never repeats POST.
- Existing HTTP helper tests obtain lifecycle/settings/revision assertions through
  separately authorized GETs rather than treating creation as read authority.
- Owner durable probes validate the receipt, then record separate explicit GET
  steps when their self-administrator journey requires resource snapshots.
  Existing probe checkpoints and historical evidence are not rewritten; new
  executions have additional separately traced read steps.

Any external controlled client assuming full creation Resource snapshots must
adapt to the 0.2 receipt and independently GET details. No retry idempotency is
implemented or claimed; this fixes the known authorization hydration failure,
not every possible transport/process failure after commit.

### Regression and fixture review matrix — authored, not executed

| Requirement | Source coverage |
|---|---|
| Caller is administrator, 201 and one organization | Existing real HTTP create test now asserts exact receipt keys and one committed Organization; detail/settings tests make independent authorized reads. |
| Distinct eligible approved administrator, HTTP regression retained | `test_r02_existing_foreign_org_is_concealed_after_authorized_discovery` still performs the foreign POST over HTTP; requires 201 and exactly one added Organization. A failing `workspace_view` sentinel proves no post-commit read is invoked. |
| Two registered humans and real tenant existence | Assert shared Identity service, both active human Identity records, explicit second-subject approval, two distinct persisted Organizations, second administrator's successful organization/workspace GETs and principal discovery. |
| No creator membership/grant and no enumeration | Assert no creator Organization/Workspace membership or foreign assignments, own discovery 200 → existing foreign discovery 404 → own discovery 200; organization/workspace reads remain exact 404 / `not_found`. Compare foreign and missing safe errors. |
| No unauthorized disclosure | Exact receipt equality; no settings, policy, memberships or authority fields. Parameterized Memory/PostgreSQL mapping projection has hidden-policy sentinels. Frontend and Owner probe reject extra/mismatched receipt fields. |
| Approval/creation reauthorization | Existing discoverable-unapproved-member and actual grant-revocation HTTP tests remain; no synthetic PDP or cached permit is introduced. |
| Ineligible/unapproved Organization administrator; no partial state | New real HTTP missing/unapproved administrator rejection snapshots all Management state and asserts exact 404, unchanged state after each failed request. Existing Memory disabled-principal/operator/Audit atomicity regressions remain intact. |
| Canonical Audit | Foreign HTTP scenario asserts exactly two successful batches of Organization create, Default Workspace create and initial administration, with distinct creation request IDs and complete three-action cohorts. Existing mandatory-Audit-failure rollback tests remain. |
| Memory/PostgreSQL contract parity | One storage-independent HTTP receipt projection; typed Memory results and actual PostgreSQL record/domain mappers yield identical exact output. No live SQL parity claim; durable transaction/executor behavior is unchanged and remains Owner-validated separately. |
| Workspace creation with distinct administrator | New real HTTP regression creates with an approved same-Organization second subject, requires 201 without `workspace_view`, denies creator GET and permits selected administrator GET. No production change to this endpoint. |
| Frontend success without read authority | Tests keep the directory success notice, avoid automatic GET/navigation, retain explicit read-protected navigation and prove its 404 does not trigger another POST. Self-administrator navigation remains tested explicitly. |

Comprehensive static fixture review covered all R02 HTTP additions, the existing
Memory integration/hierarchy/provisioning patterns, four `test_ux_r02_*` modules
and rollback-only PostgreSQL/Memory projection fixtures. Reviewed constructor
types, accepted Evaluation reasons, current Identity registration, approvals
versus membership versus permission, scoped grants, session credentials,
versioned revocation, exact status codes and non-vacuous existence/denial checks.
Earlier valid `isolated-scoped-permit` / `no-scoped-permit` corrections remain.
No additional demonstrable HTTP/Memory fixture constructor/registration defect
was found; the foreign provisioning failure was the production response path.
Fixtures do not grant the creator access merely to make creation succeed.
No second platform creator is invented: the established single-grant creator
legitimately provisions a distinct approved subject through unchanged Policy.

### Related endpoint findings — not silently expanded

- Organization rename/settings/lifecycle directly serialize their mutation result;
  no same post-commit workspace hydration call.
- Workspace creation already uses `create_workspace_view`: its created result and
  pre-authorized parent path form the mutation view without a later workspace GET.
  Its distinct-administrator case is covered, not production-modified.
- **R03-RESP-001:** Workspace rename/settings/lifecycle still call
  `workspace_result` after commit. Revocation/dependency failure can fail that
  separate read after success. This structural risk is documented in the
  validation register and needs separate Owner authorization.
- **R03-CLIENT-001:** Static review also noticed the existing management client
  URL allowlist excludes the R02 timezone-reference path. This unrelated client
  boundary mismatch is registered, not corrected under this authorization.

### Exact R03 changed-file inventory

```text
apps/control-plane/src/eaag_control_plane/organization_runtime.py
apps/web-console/src/features/organizations/api.ts
apps/web-console/src/features/organizations/OrganizationsPage.tsx
apps/web-console/src/features/organizations/management.test.tsx
apps/web-console/src/features/organizations/org-management.test.tsx
packages/contracts/openapi/controlled-organizations.yaml
scripts/acc01_durable_probe.py
scripts/acc01_org_probe.py
scripts/acc01-org-owner-validation.ps1
tests/fp005/test_http_management.py
tests/fp005/test_acc01_org_http.py
tests/fp005/test_ux_r03_creation_response.py
docs/03-architecture/acc01-org-decisions.md
docs/13-development/acc01-org-ux-r02.md
docs/13-development/open-issues-and-validation.md
docs/acc01-org-ux-r02-r02-source-delta.json
docs/acc01-org-source-delta.json
```

The preceding candidate is archived byte-for-byte at the listed R02-R02 archive,
SHA-256 `3f239afedfdc2a001466c511844337f9c71383dce16897f02b4aa4ebbc88084d`.
All prior archives and `acc01_003`/`acc01_004`/`acc01_005` retain their hashes.
No migration change, new migration, migration replay, domain/Policy change,
dependency installation or Git operation is authorized or performed.

### Exact standalone targeted Owner command

The earlier `ModuleNotFoundError` was a collection environment issue: direct
pytest lacked the validator's source `PYTHONPATH`. The following reproduces its
seven import roots, no-user-site/no-bytecode settings and removal of PYTHONHOME,
then restores the original environment. It installs nothing.

```powershell
$root = 'E:\Enterprise AI Gateway'
$python = Join-Path $root '.venv-fp005\Scripts\python.exe'
$names = @('PYTHONPATH','PYTHONHOME','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE')
$before = @{}
foreach ($name in $names) { $before[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
Push-Location $root
try {
    $env:PYTHONNOUSERSITE = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
    $env:PYTHONPATH = (@(
        'packages/domain/src','packages/application/src','packages/persistence/src',
        'packages/identity-adapters/src','packages/policy-engine/src',
        'apps/control-plane/src','scripts'
    ) | ForEach-Object { Join-Path $root $_ }) -join [IO.Path]::PathSeparator
    & $python -B -m pytest -q -p no:cacheprovider `
        tests/fp005/test_http_management.py `
        tests/fp005/test_acc01_org_http.py `
        tests/fp005/test_ux_r03_creation_response.py
    if ($LASTEXITCODE -ne 0) { throw 'Stop: targeted response regressions failed.' }
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $before[$name], 'Process') }
    Pop-Location
}
```

### Full Owner validation, then conditional runtime confirmation

```powershell
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
foreach ($stage in @('SourceContracts','MemoryHTTP','Console')) {
    pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python
    if ($LASTEXITCODE -ne 0) { throw "Stop: $stage failed." }
}
Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256
```

SourceContracts includes the new receipt test module, all prior regression/
architecture checks, R10 orchestration and JSON Schema **and** OpenAPI validation.
Console uses the approved Node wrapper for typecheck/tests/build.

Only after these pass, and only on the already upgraded verified `acc01_005`
task-owned target, Owner may refresh the controlled runtime and record the
manual browser prerequisites:

```powershell
$config = Read-Host 'Existing protected Owner config path'
$task = Read-Host 'Exact existing attested task ID'
foreach ($stage in @('Runtime','R02Parity','Browser')) {
    pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -ConfigFile $config -TaskId $task -Python $python
    if ($LASTEXITCODE -ne 0) { throw "Stop: $stage failed." }
}
```

**No Upgrade, R02Upgrade, Fresh or All is part of this correction.**
The older R02 migration sequence below is historical/original package guidance,
not authorization to replay migrations for R03. Browser writes a pending checklist,
not acceptance. Owner must manually confirm 201 and restricted subsequent reads
for an eligible distinct administrator under the existing issuance rules.

### Remaining limitations

All current tests/typecheck/builds/contract checks, live Memory/PostgreSQL
confirmation and visual/usability acceptance are **NOT_EXECUTED**, pending Owner.
Mapping projection parity is not live PostgreSQL execution evidence.
ORG-AD-008 is proposed documentation for explicitly authorized bounded mechanics,
not formal Owner engineering acceptance. The related open issues above are outside
this correction. No generic retry-idempotency guarantee is made.

## R02-R02 — principal discovery HTTP contract regression correction

**Classification: test-contract mismatch and incomplete cross-tenant fixture,
not a production authorization defect.**

Owner reported revalidation for candidate
`fae2d8a42900abfa87d9334b9a20583586602eb49da7a19d07ed08f6cbdf24cb`:
candidate/source integrity and PowerShell orchestration passed; domain/backend
tests **72/72 passed**; ACC-01 regression tests **386/387 passed**. Total:
**458 passed, 1 failed**. Subsequent stages did not run. Preserved evidence:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-4a53ca3446f343ce88c90491149e61fa`.
These are Owner-reported results for the preceding candidate, not executable
results for this correction.

### Canonical HTTP contract and investigation

- `organization_runtime.py` maps management `AuthorizationDenied` and
  `MissingReference` identically to **404**, error code **`not_found`**.
  Its explicit comment forbids distinguishing forbidden IDs from missing IDs.
- Invalid/missing authentication is **401**. **403** applies to entry guards
  such as Origin/CSRF/Host and forged tenant/identity headers, not resource-ID
  authorization concealment.
- Principal discovery authorizes `workspace.create` for the exact organization
  on every transaction. Creation independently reauthorizes and checks approval.
- `controlled-organizations.yaml` describes candidate concealment and its
  shared Error response explicitly documents "404 missing or unauthorized ID".
  No OpenAPI or protected contract change is needed.
- Established `test_workspace_discovery_parent_filter_concealment_contract`
  in `tests/fp005/test_acc01_org_http.py` asserts exact 404 / `not_found` for
  existing unauthorized, missing and cross-organization references.

The original `other-org` literal was never provisioned. The corrected test now
explicitly asserts that it is absent from the isolated Memory fixture and
expects exactly 404 / `not_found`. The existing unauthenticated, authorized
minimal-field, no-candidate-on-denial and forged-header 403 assertions remain.
No assertion accepts either 403 or 404 interchangeably.

### Independent security coverage added in the same HTTP test module

1. **Existing unauthorized organization:** create two organizations through the
   real HTTP API, each returning 201. Assign the second to a distinct active
   human principal enrolled through the existing synthetic `operator_channel`
   fixture pattern and explicitly approved for initial administration.
   Assert distinct organization IDs, actual stored existence and absence of the
   original caller's second-organization membership. Log in as the other
   administrator and read that organization and its principal discovery with
   exact 200 responses. Then the original caller gets 200 for its own
   organization, exactly 404 / `not_found` for the verified existing foreign
   organization, and 200 again for its own organization. Compare missing and
   unauthorized error bodies and assert no candidate/count enumeration.
2. **Discovery is not approval:** add an active human organization membership
   using the established Memory fixture pattern, without an approval or role.
   Discovery returns that member with only `principalId` / `displayName`.
   Assert discovery leaves business state and approval set unchanged. Workspace
   creation selecting that member returns exact 404 / `not_found` and leaves
   business state/approvals unchanged.
3. **No cached creation authority:** discover successfully, then revoke the
   caller's actual organization-scoped fixture assignments through
   `RoleAssignment.revoke(version)`. Keep its active membership and operator
   approval. Both workspace creation and a fresh discovery request must return
   exact 404 / `not_found`, without publishing business changes.

All tests use the real isolated Memory HTTP/service/Policy path, not a mock
evaluator. Production routes, mappings, application policy checks, contracts,
reason catalogue and migrations are unmodified. No production defect was
identified during this static investigation.

### Exact R02-R02 changed-file inventory and integrity boundary

1. `tests/fp005/test_http_management.py` — missing-reference expectation,
   independent existing-foreign-organization/approval/revocation regressions,
   and optional synthetic-principal login helper argument.
2. `docs/13-development/acc01-org-ux-r02.md` — current correction handoff/status.
3. `docs/acc01-org-ux-r02-r01-source-delta.json` — byte-for-byte archive of the
   preceding candidate, SHA-256
   `fae2d8a42900abfa87d9334b9a20583586602eb49da7a19d07ed08f6cbdf24cb`.
4. `docs/acc01-org-source-delta.json` — refreshed candidate integrity inventory.

All previous archives, historical acceptance evidence and `acc01_003`,
`acc01_004`, `acc01_005` migration sources remain unchanged. Static integrity
means file-byte/hash checks only; it is not test execution. No tests, typecheck,
builds, dependency installation, Docker, database, migrations, runtime validation
or Git commands were executed by the assistant.

### Exact Owner revalidation commands

From `E:\Enterprise AI Gateway`, rerun the complete SourceContracts stage first:

```powershell
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
foreach ($stage in @('SourceContracts','MemoryHTTP','Console')) {
    pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python
    if ($LASTEXITCODE -ne 0) { throw "Stop: $stage failed." }
}
Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256
```

Only after these pass, follow the original conditional protected R02 validation
sequence below. This test-only correction needs no new migration and never
authorizes replaying an applied migration. Historical correction sections below
remain evidence of their own prior candidates, not current validation results.

## R02-R01 — narrowly scoped Evaluation fixture correction

Owner reported SourceContracts failure for candidate
`900a7a8a9939c31a34df5e3cd631e2fbe99e192400579d3d2d4b41e52d42b253`:
candidate/source integrity and PowerShell orchestration regression passed;
domain/backend tests had **69 passed, 3 failed**. Subsequent stages did not run.
Preserved evidence:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-87b3238da69841f9a63afbfdb36093f6`.
These are Owner-reported results for the prior candidate, not execution results
for this correction.

Root cause: four `Evaluation` constructor fixtures across three tests used
unsupported reasons (`synthetic-allow`, `synthetic-denial`, `other-tenant`).
The protected domain contract correctly raised
`InvalidValue("invalid-evaluation-result")` before authorization assertions
could execute.

Correction: both ALLOW fixtures now use `isolated-scoped-permit`; both DENY
fixtures use `no-scoped-permit`, representing absence of a scoped permit
including the other organization's denial. These are existing management
evaluator outcomes. Reviewed the closed reason catalogue in
`eaag_domain.policy.Evaluation`, `eaag_policy_engine.management` and
`ReferenceEvaluator`, and established fixtures in
`tests/fp005/test_management_context_sql.py` and
`tests/policy/test_policy_selection.py`.
Effect values and default empty obligations remain unchanged. No assertion,
authorization ordering, exact organization scope or tenant-isolation check
is removed or weakened; no tests are skipped and no exception is suppressed.

Static inspection of all R02 test modules and R02 scripts found no other
`Evaluation(...)` fixtures. No production defect was identified in this review.
No domain contract, reason catalogue, production authorization code, security
boundary or migration source is changed by this correction.

Exact R02-R01 changed-file inventory:

1. `tests/fp005/test_ux_r02_discovery.py` — four reason-literal replacements only.
2. `docs/13-development/acc01-org-ux-r02.md` — current correction handoff/status.
3. `docs/acc01-org-ux-r02-source-delta.json` — byte-for-byte archive of the
   preceding candidate, SHA-256
   `900a7a8a9939c31a34df5e3cd631e2fbe99e192400579d3d2d4b41e52d42b253`.
4. `docs/acc01-org-source-delta.json` — refreshed candidate integrity inventory.

The older `docs/acc01-org-ux-r01-source-delta.json` archive is unchanged.
`acc01_003`, `acc01_004` and `acc01_005` retain their existing hashes.
No tests, typecheck, builds, dependencies, Docker/database/migration/runtime
operations or Git operations were executed by the assistant.

### Owner validation for this correction

Resume with the complete SourceContracts stage; do not jump directly to
protected operations:

```powershell
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage SourceContracts -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: SourceContracts failed.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage MemoryHTTP -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: MemoryHTTP failed.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Console -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: Console failed.' }
Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256
```

Only after these pass, follow the existing conditional R02 protected validation
sequence below. This fixture-only correction requires no new migration or
protected operation, and does not authorize replaying an applied migration.

## Ownership and contracts

Organization Management owns organization/workspace settings, hierarchy reads
and initial-administrator candidate discovery. Workspace creation continues
through the existing atomic provisioning/approval/Audit path. Identity owns
the minimal active-human summary; Organization consumes it through a narrow
port, not through direct Identity table access. Governance remains authoritative
for grants, and application Policy is mandatory before candidate enumeration.
No general membership/RBAC management, policy engine, operational context
switching, reparenting, deletion or ACC-02 capability is introduced.

Traceability: `R02-01`–`R02-06`, FR-ORG-001/002/003. Existing ORG-AD decisions
are unchanged. The browser is not an enforcement boundary.

### R02-01 / R02-02 — shared timezone reference data

`eaag_application.reference_data` defines a versioned IANA `zone1970.tab`
2025b identifier selection plus UTC. Source:
<https://data.iana.org/time-zones/tzdb-2025b/zone1970.tab> (public domain).
There is no database catalogue. Sorted identifiers are fixed; offsets come
from backend ZoneInfo rules for an aware instant, not fixed UTC labels.
The PostgreSQL adapter additionally verifies identifier support in
`pg_timezone_names`. Unsupported reference rules fail closed.

Authenticated read contract: `GET /api/v1/reference-data/timezones?at=...`.
`at` is optional, timezone-aware, year 1900–2100. Omitting it uses the server
clock. This metadata grants no tenant or operational authority.
The dataset version identifies the identifier selection, not the installed
timezone-rule version. Owner validation must establish supported Python/tzdata
and PostgreSQL rule environments; identical offsets across differing tzdb
versions are not claimed. The guarded PostgreSQL parity probe checks every
catalogue identifier against PostgreSQL and compares offsets at winter and
summer instants. A mismatch fails validation and rolls back an uncommitted
upgrade; it never substitutes a timezone or changes a stored setting.

`TimezoneSelect` is shared by organization settings and the workspace details
view, including the Explorer preview. The frontend cache lasts 60 seconds;
localized names are display-only and authoritative IDs/offsets come from the
backend. Existing IDs outside the catalogue remain displayed unchanged.
Workspace unset stays `null`; selecting a value does not save it.
Current create contracts have no timezone field, so creation has none.

### R02-03 — policy-reference JSON

`PolicyReferencesEditor` adds structural examples, non-mutating Copy Example,
formatting and local schema feedback. `[]` is the copied example; the named
example is explicitly not a real resolvable policy. The backend remains
authoritative for reference validity and settings compatibility.
Formatting preserves array order and string values. The editor remains LTR
inside either interface direction. Save still uses the current revision.

### R02-04 — explicit principal selection

`GET /api/v1/organizations/{organizationId}/principals` requires
organization-scoped `workspace.create`, current Identity and valid membership.
Search is a literal substring with ASCII case-insensitive behavior, max 128
characters; offset 0–10000, limit 1–25, ordering by canonical principal ID.
Output contains only `principalId` and `displayName` for active human members.
Approval records, credentials, email and eligibility promises are excluded.
Memory and PostgreSQL use the same search/order semantics.

The UI requires explicit selection and offers explicit Use my account.
Discovery never grants approval. The existing create path independently
revalidates eligibility, operator approval, delegation, fixed-role/self-scope
requirements, lifecycle, revision and canonical Audit atomically.

### R02-05 — bounded hierarchy loading

`HierarchyLoader` deduplicates parent reads and caches loaded branches per
Organization/search context. At most two requests run concurrently; one context
has a 128-request and 1000-node ceiling. Existing endpoints return at most 100
children per branch. Depth is bounded by the existing eight-level hierarchy.
Truncation is explicitly displayed; Expand All does not claim a complete
unbounded traversal.

Collapse retains loaded data and selection. Cancellation rejects queued work,
aborts active reads and rejects late responses. Context changes invalidate
work. Search results stay a flat authorized list; expansion controls are absent
while filtering, with an explanation to clear search first. Clearing search
restores loaded/expanded branches. A manually toggled branch cancels a bulk
expansion so late responses cannot reverse that explicit interaction.

### R02-06 — inline creation

Creation stays in Explorer. A committed receipt is followed by an authoritative
branch/root refresh and a separate read before preview selection. The receipt
does not grant read authority. An invisible or unreadable created workspace
does not overwrite the previous selection. Mutation success and refresh
failure have separate feedback; retry only repeats refresh.
Existing full-details navigation remains explicit.
Creation cancels outstanding bulk expansion before its mutation. Its single
authoritative refresh is separately cancellable, so exhausting an expansion
budget cannot make refresh-only retry permanently fail. A successful response
with an invalid receipt also closes the creation dialog and offers tree-only
refresh rather than another POST.

## Component adoption / dependencies

Inspected the accepted Component Studio specification, adoption map and
shared-ui README/components. Existing `SpotlightCard`, Card layout, `Button`,
`Input`, semantic tokens and existing Organization dialog are reused.
The 27-component Velora selection has no searchable timezone/principal
combobox or policy-reference editor; installed shared Select is not searchable.

`SearchableSelect` is a source-owned presentational composition of existing
Input/Button, using standard combobox/listbox semantics. It imports no
discovery/session/application code. `PolicyReferencesEditor` composes existing
Button and a native LTR textarea. No registry source is copied for either;
repository licensing applies. No new dependency or installation command is
required or executed. Existing Velora/Radix source and MIT provenance are
unchanged. No visual acceptance or new screenshots are claimed.

Alternatives considered: the installed Velora adoption map has no combobox;
its reviewed registry inventory remains
[the existing adoption record](acc01-org-velora-adoption.md). The official
shadcn combobox recipe is <https://ui.shadcn.com/docs/components/combobox>
(MIT, composed from Command/Popover). Those primitives are not installed.
The informational acquisition command would be
`npx shadcn@latest add command popover`; **it was not run and is not requested
for this package**. It introduces cmdk/Popover dependencies and registry
acquisition solely for a small bounded selection control. The source-owned
Input/Button composition avoids that acquisition and keeps this package within
the approved dependency set. This is a concrete catalogue gap, not replacement
of an accepted Velora component.

## Additive migration and protected execution

New source: `acc01_005_principal_discovery.sql`.
Hash-pinned inventory: `deployments/local/acc01/ux-r02-migration-sources.json`.
Separate Owner-only entry point:
`scripts/acc01_org_ux_r02_upgrade.py`, exposed as `R02Upgrade` by the existing
Owner wrapper. It requires the already attested task-owned target at exactly
`acc01_004`, verifies identity/cluster/task, takes a transaction lock, snapshots
business/Audit data, applies only the new source, verifies restricted function
privileges and preservation, and transitions to `acc01_005` atomically.
It does not replay earlier migrations or adopt/reset a target.
The controlled durable composition now requires the R02 revision.

Before commit the upgrade executes
`scripts/acc01_org_ux_r02_parity.py` inside an unconditionally rolled-back
savepoint. Synthetic principals/memberships/session/grants exist only inside
that savepoint; no fixture credential supports login and no fixture survives.
Actual runtime-role SQL is compared with the Memory projection over the same
fixture facts: active/disabled/revoked/service/foreign principals, literal and
localized search, deterministic ordering, pagination and empty results.
Permission, membership and session revocation, unauthorized organization,
invalid session, bounds, private Organization table access and direct access
to the new Identity summary are denied. Existing Identity repository privileges
are preserved, not reinterpreted as forbidden private Identity access.

`R02Parity` repeats this guarded verification on `acc01_005` with
`--verify-only`: no DDL, no ledger transition, root rollback, fresh evidence.
Business, Governance, Audit and Identity row digests are preserved before/after;
the existing R09 security/Audit snapshot is reused unchanged. Neither parity
mode can open its own connection outside the upgrade guard.

Frozen `acc01_003` and `acc01_004` SQL bodies are not edited.
Historical Upgrade/Fresh/All and retained evidence are not run or replaced.
R01 manifest is archived at `docs/acc01-org-ux-r01-source-delta.json`,
SHA-256 `16460c07b09996de82c4ca25beaca3465d949980db531b34bf323eaea29c33d4`.
The current candidate manifest is refreshed for R02 and retains all baseline
inventory entries plus the new source files. It is not self-hashed; its SHA-256
is supplied in the consolidated report and can be independently read with
`Get-FileHash`. R01 remains byte-for-byte unchanged.

## Authored checks — not executed

- `tests/fp005/test_ux_r02_reference_data.py`: catalogue identity, UTC,
  date-specific DST offsets, bounded aware instants.
- `tests/fp005/test_ux_r02_discovery.py`: explicit exact-scope create Policy,
  denied reads before enumeration, cross-organization reauthorization, bounds.
- `tests/fp005/test_http_management.py`: new real Memory HTTP session,
  forged-header denial, same-organization projection and cross-tenant denial.
- `apps/web-console/src/features/organizations/hierarchy-loader.test.ts`:
  deduplication, cache reuse, concurrency, cancellation and invalidation.
- `apps/web-console/src/features/organizations/PolicyReferencesEditor.test.tsx`:
  schema rejection, non-mutating examples and semantic-preserving formatting.
- Existing management journey tests updated for explicit principal selection
  and staying in Explorer instead of automatic full-details navigation.
- `tests/fp005/test_ux_r02_postgresql.py`: bound adapter arguments, malformed
  projection denial, missing timezone support, capability verification,
  migration hashes and rollback-probe guard coverage.
- `tests/fp005/test_ux_r02_boundaries.py`: application import boundaries,
  presentation-only controls, standard HTTP entry guards, contract presence
  and separation of source checks from protected stages.
- `apps/web-console/src/features/organizations/ux-r02-controls.test.tsx`:
  keyboard/blur/loading/error/disabled selection, explicit current-account
  choice, pagination/retry, Persian/RTL, obsolete reference/search responses,
  aborted work and cross-organization/stale-hierarchy rejection.
- `apps/web-console/src/features/reference-data/timezones.test.ts`: request
  deduplication/retry, explicit instant, malformed catalogue and offset labels.
- Journey coverage now additionally authors Expand/Collapse reuse, cancellation,
  partial failure, search restoration, refresh-only retry, unreadable creation
  receipts, duplicate-submit exclusion, retained form values, preview settings,
  invalid JSON blocking and revision-conflict preservation.

## Acceptance reconciliation and static source review

| Requirement | Source coverage / review result |
|---|---|
| R02-01 | One versioned application catalogue, no database table; aware date-specific ZoneInfo offsets, SQL identifier support, fail-closed missing rules and rollback parity probe. |
| R02-02 | Shared searchable control on organization settings and both workspace details surfaces. Null is explicit, aliases preserved, PATCH remains explicit and revision-bound. Creation contracts unchanged. |
| R02-03 | Examples/copy are non-mutating; formatting preserves parsed JSON values/order. Indexed schema-path or syntax guidance, associated alert, LTR editor, server resolution remains authoritative. |
| R02-04 | Minimal organization-member discovery with exact-scope create Policy and independent SQL session/membership/grant guard. Bounded query, literal ASCII-insensitive search, same-organization active human members only. No approval assertion. Existing atomic create is unchanged. |
| R02-05 | Existing endpoints only; two concurrent reads, deduplication/cache, eight levels, 128 requests/context and 1000 nodes. Cancellation/invalidation precede dispatch and application; explicit truncation/partial errors; filtered-list behavior documented. |
| R02-06 | Explorer retained; authoritative branch/root refresh, independent read before preview, explicit full-details link, selected/expanded/search state retained where relevant. Refresh failure never retries POST; mutation lock prevents duplicates and denied mutation retains valid inputs. |

Static inspection covered TypeScript imports/exports, unknown-response narrowing,
the existing Testing Library role-option API (no unsupported `exact` option),
React state/ref consistency, hook cleanup, request generations, per-parent
versioning and cancellation, standard loopback/session/origin/header/CSRF
guards, no new action or policy bypass, additive SQL ownership/ACLs and
transaction rollback/evidence behavior. It identified and corrected search
state loss, pending-state context handling, stale queued reads, invalid
projection handling and combobox focus/accessibility references.
**Static review is not TypeScript compilation or executable validation.**

R10 stream, shape, recorded-command, JUnit and sanitized diagnostic helpers are
retained. Only the new R02 stages/test list and the current runtime's required
revision are integrated. Legacy Upgrade/Fresh retain their old migration
identities and are **not R02 entry points**. Never run Upgrade, Fresh or All
for this task. Historical evidence is not refreshed or overwritten.

## Changed-file inventory

The candidate manifest contains byte counts and SHA-256 for the complete
baseline plus this R02 delta. R02 paths:

```text
apps/control-plane/src/eaag_control_plane/acc01_postgresql.py
apps/control-plane/src/eaag_control_plane/organization_runtime.py
apps/web-console/src/features/organizations/OrganizationsPage.tsx
apps/web-console/src/features/organizations/WorkspaceExplorer.tsx
apps/web-console/src/features/organizations/PrincipalSelect.tsx
apps/web-console/src/features/organizations/PolicyReferencesEditor.tsx
apps/web-console/src/features/organizations/PolicyReferencesEditor.test.tsx
apps/web-console/src/features/organizations/hierarchy-loader.ts
apps/web-console/src/features/organizations/hierarchy-loader.test.ts
apps/web-console/src/features/organizations/org-management.test.tsx
apps/web-console/src/features/organizations/ux-r02-controls.test.tsx
apps/web-console/src/features/reference-data/TimezoneSelect.tsx
apps/web-console/src/features/reference-data/timezones.ts
apps/web-console/src/features/reference-data/timezones.test.ts
packages/application/src/eaag_application/reference_data.py
packages/application/src/eaag_application/coordination/organization_management.py
packages/contracts/openapi/controlled-organizations.yaml
packages/persistence/src/eaag_persistence/acc01_management.py
packages/persistence/src/eaag_persistence/acc01_target.py
packages/persistence/src/eaag_persistence/memory_management.py
packages/shared-ui/src/components/searchable-select.tsx
packages/shared-ui/src/index.ts
deployments/local/acc01/migrations/acc01_005_principal_discovery.sql
deployments/local/acc01/ux-r02-migration-sources.json
scripts/acc01-org-owner-validation.ps1
scripts/acc01_org_ux_r02_upgrade.py
scripts/acc01_org_ux_r02_parity.py
tests/fp005/acc01-org-orchestration.tests.ps1
tests/fp005/test_http_management.py
tests/fp005/test_ux_r02_reference_data.py
tests/fp005/test_ux_r02_discovery.py
tests/fp005/test_ux_r02_postgresql.py
tests/fp005/test_ux_r02_boundaries.py
docs/acc01-org-ux-r01-source-delta.json
docs/acc01-org-source-delta.json
docs/13-development/acc01-org-ux-r02.md
docs/13-development/acc01-org-handoff.md
docs/13-development/open-issues-and-validation.md
```

## Exact Owner validation sequence

Run from `E:\Enterprise AI Gateway` with the already provisioned approved
Python/Node environment. No dependency installation is needed for R02.
Each wrapper invocation creates a new evidence directory and stops on failure.
First, source/offline validation only:

```powershell
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage SourceContracts -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: SourceContracts failed.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage MemoryHTTP -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: MemoryHTTP failed.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Console -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: Console failed.' }
Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256
```

SourceContracts includes JSON Schema **and** OpenAPI validation, all four new
backend test modules, existing architecture/regression checks and executable
isolated R10 PowerShell regression. Console includes typecheck, frontend tests
and build through the approved Node wrapper.

Only after those pass, use the existing protected config and exact task from
the accepted attestation; do not generate or replace either:

```powershell
$config = Read-Host 'Existing protected ACC-01 Owner config path'
$task = Read-Host 'Exact existing attested acc01 task ID'
# Exactly once, only while the existing ledger is acc01_004:
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage R02Upgrade -ConfigFile $config -TaskId $task -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: inspect fresh R02 upgrade evidence; do not replay.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Runtime -ConfigFile $config -TaskId $task -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: Runtime failed.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage R02Parity -ConfigFile $config -TaskId $task -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: R02Parity failed.' }
pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 -OwnerRun -Stage Browser -ConfigFile $config -TaskId $task -Python $python
if ($LASTEXITCODE -ne 0) { throw 'Stop: Browser prerequisite verification failed.' }
```

Keep application traffic quiescent during upgrade/parity preservation checks.
Do not run R02Upgrade against `acc01_005`; use R02Parity if checking an already
upgraded target. If commit succeeded but evidence writing failed, inspect the
ledger and use verification-only mode, never reset/replay. Do not start or
reconfigure shared infrastructure to bypass a failed preflight.

The Browser stage only records a pending checklist; it is **not** browser
acceptance. Owner must exercise the R02 scenarios below. Existing durable
journey/restart checks remain available only under their original guard and
checkpoint rules; never overwrite/recreate a historical checkpoint merely to
rerun DurableHTTP. The new parity stage does not require that replay.

### Owner manual usability/runtime checks

- Both languages, RTL/LTR, light/dark, keyboard focus and reduced motion:
  search by timezone ID/name/offset, explicit selection and unset, unchanged
  stored alias, no PATCH until Save, correct revision-conflict feedback.
- Organization settings, standalone workspace details and Explorer preview
  all use the shared control; create forms have no unsupported timezone field.
- Policy syntax/schema errors show a safe path and guidance. View/Copy leave
  edits unchanged; Format preserves values and order. The named example is
  clearly structural, not a real resolvable policy.
- Root and child administrator selection is explicit. Check empty, denied,
  paginated and changed-search responses, Use my account, unapproved selection
  rejected independently at create, cross-organization denial and session expiry.
- Expand/Collapse preserves loaded branches, selection and scroll. Cancel and
  context changes ignore late responses; partial errors and truncation remain
  visible. Filtered search explains that tree controls are unavailable.
- Root/child creation stays in Explorer, refreshes the relevant branch, expands
  the parent, and previews only after authorized discovery/read. Explicit
  full-details navigation remains. On refresh failure, only refresh is retried.
  Denied creation retains valid inputs and pending submissions cannot duplicate.
- Review the existing 4096-event Audit budget before manual mutating scenarios;
  never disable or discard mandatory Audit. Parity fixtures consume no committed
  Audit budget. No operational context activation occurs through these controls.

## Limitations and evidence boundary

All executable results, migration application, PostgreSQL version/rule parity,
runtime restart/interoperability and visual/usability acceptance remain
**NOT_EXECUTED / PENDING_OWNER_VALIDATION**, not deferred source requirements.
No test is skipped or weakened, no new dependency is installed, no credential is
regenerated, and no Git operation is performed. Source hashes are integrity
checks only, not behavioral validation. The timezone catalogue is the documented
IANA zone1970 representative selection plus UTC, not an alias-normalization
engine. Older stored identifiers remain untouched.
