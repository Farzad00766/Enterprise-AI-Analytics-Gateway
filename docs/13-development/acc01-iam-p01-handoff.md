# ACC-01-IAM-P01 — source handoff

Status: **IAM-P01-H08-015_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Offline unit/source validation was executed under explicit H08/015 Owner
authorization; no Docker, live PostgreSQL, SQL, migration, runtime, browser,
recovery or cleanup operation was executed. Owner runtime validation remains
mandatory before acceptance. Gate A BLOCKED; Production DISABLED; retained
database untouched at `acc01_005`.

## Current H08/015 PostgreSQL preferences precedence defect - database revision remains 008

The [H08/015 handoff](acc01-iam-p01-h08-015-handoff.md) resolves the H08/014
PostgreSQL failure at `application.identity-update-preferences`. Confirmed root
cause `H08-015-RCA-001`: the frozen `acc01_006` function
`governance.iam_p01_execute` omitted parentheses around
`p_command->'preferences' - ARRAY['locale','timezone']`. PostgreSQL binds binary
`-` tighter than `->`, parsing an array subtraction on the unknown literal
`'preferences'` (SQLSTATE `22P02`/`42883`), while `database_call` translated the
raw `DBAPIError` to `DependencyUnavailable` and discarded SQLSTATE/cause facts.
The unaccepted `acc01_008` successor now carries a narrow
`CREATE OR REPLACE FUNCTION governance.iam_p01_execute` with only that one
expression parenthesized and postcondition-checked; frozen `acc01_001`-`acc01_007`
remain byte-for-byte unchanged. `database_call` now preserves bounded safe
metadata and the diagnostics report adds compatible dependency/component,
application operation, origin layer, exception/translation categories, bounded
cause chain, recovered SQLSTATE and confirmed-vs-indeterminate transaction
fields without leaking raw messages/SQL/parameters/credentials/rows. All nine
downstream behavioral validation paths received source review with no further
confirmed defect; the offline contract-faithful production adapter harness,
precedence reproduction and redaction tests are in
`tests/identity/test_iam_p01_h08_015.py`. Failed H08/014 run
`nexus-val-74e789dd49884f4e964a03cb81fe2ac6` is denylisted; exact H08/014
manifest and pre-H08/015 snapshots are archived and pinned. Offline gates and
counts are recorded in the handoff and final report. No Docker, PostgreSQL, SQL,
runtime or preserved target was executed. Gate A BLOCKED; Production DISABLED;
Engineering NOT ACCEPTED.

## Historical H08/014 PostgreSQL unique-violation RCA - superseded by H08/015

The [H08/014 handoff](acc01-iam-p01-h08-014-handoff.md) resolves the H08/013
PostgreSQL validator SQLSTATE 23505. Confirmed root cause is a validator
fixture defect: `run_application_scenarios` reused the same `workspace_id`
values in a second organization, violating `organization.workspaces`
`workspace_id PRIMARY KEY` (`workspaces_pkey`; the schema also has
`workspace_scoped_key UNIQUE (organization_id, workspace_id)`). Fixtures now
use distinct organization-owned workspace IDs through the production
`workspace_fixture_plan` helper; product constraints and migrations 001–007
remain unchanged. New versioned sanitized diagnostics
(`iam-p01-pg-validation-diagnostics-v1`) cover checks/phases, allowlisted
catalog identifiers, SQLSTATE/classification, completed/failed check IDs,
rollback-confirmed vs unknown transaction outcome, candidate/run/revision and
redaction, persisted on failure beside validator output and in captured
stderr without masking primary failure. Failed H08/013 run
`nexus-val-46b252d83ee541b2ad6a6ca16b03dac8` is denylisted; H08/013 manifest
and pre-H08/014 snapshots are archived and pinned. See handoff for RCA
evidence/limits, behavioral review matrix, diagnostics schema, commands,
counts and exact new-owner command.

## Historical H08/013 orchestration invocation closure — superseded by H08/014

The [H08/013 handoff](acc01-iam-p01-h08-013-handoff.md) supersedes the H08/012
validation direction below. Owner's H08/012 cycle passed all prior stages,
including AuthorizationCatalog and SQLRegression/AuditReview, then the
PostgreSQL stage failed because `Invoke-RunnerStage` invoked the validation
runner with PowerShell array splatting (`& $runner @Arguments`), binding the
literal `-OwnerRun` token to the runner's first positional parameter `Stage` and
failing its ValidateSet before any behavioral check ran. The invocation now uses
the shared ProcessStartInfo capture helper with a command-line argument vector so
`pwsh -File` performs explicit named binding; stage arguments are built by a
shared production builder. The same review confirmed the observed PowerShell
depth warning truncated nested arrays in `authorization-contracts.json`
(`"System.Object[]"` at depth 12); orchestrator JSON evidence is now written
verbatim from the already strict-validated machine stdout, and all remaining
serialization depths were reviewed. Failed H08/012 run is denylisted; historical
evidence and prior repairs remain intact. See handoff for offline reproduction,
full orchestration review table, harness results and gates.

## Historical H08/012 output-contract remediation — database revision remains 008

The [H08/012 output-contract handoff](acc01-iam-p01-h08-012-handoff.md)
resolves the H08/011 AuthorizationCatalog JSON capture failure. The failed
H08/011 isolated run was preserved and its evidence was retained.

## Historical H08/010 source remediation — database revision remains 008

The [H08/010 RCA, pipeline review and Owner handoff](acc01-iam-p01-h08-010-handoff.md)
resolves the H08/009 AuthorizationCatalog failure. Owner's H08/009 cycle passed
all eight source gates, AuthorizationContracts, Preflight and Prepare (all three
transactions committed), then failed AuthorizationCatalog with
`ValidationRejected` before any success-document parsing. The confirmed origin is
a real missing-permission defect in the pinned migration chain, not a validator
false positive: `eaag_s02_owner` never received EXECUTE on
`identity.context_session(text)` or `identity.iam_p01_authenticate(text)` in any
migration 001–008, while six root-owned SECURITY DEFINER participants call them
transitively. The unaccepted 008 successor is amended with the two exact grants
plus postconditions; the AuthorizationCatalog validator now emits structured
sanitized per-check diagnostics persisted in the run directory, adds the missing
root→authenticate edge, and both PowerShell wrappers capture the diagnostics
evidence hash before terminating. The failed H08/009 candidate
(`3549a886...`) is archived with source snapshots and the failed run is
denylisted. No test, SQL, Docker, runtime or cleanup was executed.
Gate A BLOCKED; Production DISABLED; Engineering NOT ACCEPTED.

## Historical H08/009 catalog-representation correction

The [H08/009 RCA and Owner handoff](acc01-iam-p01-h08-009-handoff.md) resolved
the NULLIF deparsed-representation mismatch; that fix is preserved unchanged in
the current candidate. H08/009 is a task identifier, not a migration revision.

The [008 validation handoff](acc01-iam-p01-h08-008-handoff.md) is authoritative
for the current source candidate, 123-path inventory and canonical Owner workflow.
It covers fresh 008, real 007→008 and historical 006→007→008 validation on new
isolated targets, the four accepted source defects, Audit MVCC fence,
authorization contracts and selected runtime/restart/Browser/sealing stages.
No such validation has been executed by the assistant. Earlier sections below
retain their historical context; their 007 readiness and old commands do not
supersede the current handoff. No historical failure attribution or acceptance is
claimed. Gate A BLOCKED; Production DISABLED.

## Historical IAM-P01-H08 007 permission successor

[H08 correction, complete permission matrix, tests and ONE guarded Owner
validation command](acc01-iam-p01-h08-handoff.md). Owner catalog evidence
confirmed platform writer INSERT policy incompatibility and the reachable
activity EXECUTE gap. New pinned acc01_007 follows unchanged 006; runtime
readiness requires 007. All three failed deployments and H05/H06/H07 archives
remain preserved. No new diagnostic cycle or in-place retry is requested.

## IAM-P01-H07 enrollment / Audit namespace correction

[H07 source cause, transitive capability review, rollback/cross-tenant regression
coverage and consolidated Owner procedure](acc01-iam-p01-h07-handoff.md).
H06 Owner source checks and schema/fixtures commits passed; enrollment rolled
back. Corrected missing Audit schema USAGE for the existing NOLOGIN root and
the subsequent SQLRegression Audit-RLS assertion. Preserve both failed targets.
H05/H06 manifests are archived byte-for-byte; no existing database is patched.

## IAM-P01-H06 comprehensive corrective successor

[H06 source changes, capability/transaction review, regressions and guarded Owner
procedure](acc01-iam-p01-h06-handoff.md).
Confirmed parser/capability/executor/checkpoint defects corrected in the unaccepted
successor candidate; historical statement correlation remains unresolved and no
runtime acceptance is claimed. Preserve the existing H05 failed environment and
evidence. H05 manifest archived byte-for-byte; current source inventory rebound.
Historical sections below are checkpoints, not instructions to retry H05 Prepare.

## IAM-P01-H05 candidate compatibility and Preflight

Exact H05 root cause: `scripts/isolated_validation.py::candidate_identity` uses
the superseded `docs/acc01-org-source-delta.json` and guards every row with
`path.stat().st_size == row["afterBytes"]` (exact byte equality, unit bytes;
there is no configured global size limit). `iam_p01_isolated_owner.py` called
that legacy validator after validating the IAM manifest. Ten IAM-required source
changes legitimately have new byte sizes, so the first comparison failed:
`organization_runtime.py` expected 25,159 bytes vs actual 26,345 bytes. The
H04 isolated candidate manifest identity observed before this correction was
`6efec27f86d060ac6b05a30a505451f3924d5d3b2c3e61a16c6699cc40a2de89`.
The other stale bytes were `organizations/api.ts`, `migration-sources.json`,
`governance/__init__.py`, `acc01_target.py`, `memory_management.py`,
`platform_audit.py`, `acc01_migrate.py`, `acc01_postgresql.py` and
`console_runtime.py`; these are required IAM changes, not unrelated assets,
dependencies or historical evidence. The legacy guard was not removed or
loosened; it remains intact for its historical ORG fixture/candidate.

Correction: `p01_candidate_identity` now validates the authoritative
`docs/acc01-iam-p01-source-delta.json` only: path containment/symlinks,
changed/preserved byte hashes, frozen 003/004/005 migrations, 006 manifest/
inventory hash and source-manifest entries. It never calls legacy ORG
`candidate_identity`. H04 tests missed this because both isolated tests mocked
`p01_candidate_identity` (success as patched return, failure as patched
`RuntimeError`); neither executed the real repository candidate path.

Added `Preflight` read-only action/stage: validates real candidate inventory,
source manifest, repository containment, migration inventory through 006,
pinned image/target plan format, private empty parent, Python module/helper/CLI
compatibility and required runtime/compose/console artifact availability without
creating files/directories/credentials, Docker resources or touching PostgreSQL.
Diagnostics are sanitized and report static checks separately from runtime-only
checks. Added real-repository candidate, boundary size/hash and preflight tests
in `tests/identity/test_iam_p01_isolated_owner.py`.

### Minimal Owner commands

```powershell
Set-Location 'E:\Enterprise AI Gateway'
pwsh -NoProfile -File .\scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun -Stage Application
pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage Preflight `
  -Directory '<empty-private-parent>' -Image '<postgres@sha256:...>'
```

Recovery: the failed H04 plan did not create a valid run directory; inspect the
private parent for any partial artifacts before reuse. If `ownership.json`
exists for a prior run, preserve it and run `Cleanup` with that exact directory;
never bypass target ownership or delete unknown artifacts. Previous successful
Owner validation evidence remains preserved.

## IAM-P01-H04 isolated Python orchestration correction

Root cause: `scripts/iam_p01_isolated_owner.py::main` defined argparse options
but never called `parser.parse_args()`, so `args` was undefined at the `plan`
dispatch (`args.action` line ~330). Fixed by explicit `args = parser.parse_args()`
before the guarded action dispatch; CLI contract and all security checks preserved.

Concrete review corrections in newly introduced isolated modules:
- `iam_p01_isolated_owner.py`: safe failure diagnostic now reports only action,
  exception class/category and source file:line for unexpected errors (no raw
  exception/connection text); removed stale unused `advance` import; cleanup
  accepts partially prepared run directories (missing fixtures.json) and
  verifies target/cluster/marker/installation ownership independently.
- `iam_p01_isolated_runtime.py`: Windows subprocess inspection timeout/OS errors
  are handled fail-closed, and force-stop uses portable SIGKILL fallback
  (`getattr(signal, "SIGKILL", signal.SIGTERM)`).
- Reviewed `iam_p01_isolated_runtime_app.py`, `iam_p01_restart_validation.py`,
  `iam_p01_postgresql_validation.py`, `iam_isolated_target.py` for argument
  scope, imports, Windows paths/subprocesses, attestation/fixture compatibility,
  migration installer dispatch, evidence registration and secret exclusion; no
  speculative product changes made.
- Added `tests/identity/test_iam_p01_isolated_owner.py` regression coverage for
  plan action dispatch/private directory/credentials manifest, safe action/source
  diagnostic without raw exception leakage, and rejection of demo/retained
  attestation by IsolatedTargetVerifier. Tests require no Docker resources and
  are included in the Application validation source stage.
- Updated `scripts/acc01-iam-p01-owner-validation.ps1` status/diagnostic and
  native exit handling. No Audit hash/capacity auto-approval or target check was
  weakened.

Recovery for the failed plan directory: inspect the printed/known run directory
under the Owner private parent. If it contains `ownership.json` but no
`fixtures.json`, run `Cleanup` with that exact run directory; cleanup verifies
ownership/target identity and removes only the exact labeled resources and
credentials. If only an empty private parent exists, remove/reuse it only after
confirming no `ownership.json`/Docker resources were created; do not delete
unrelated artifacts.

## IAM-P01-H03 isolated workflow hardening

Resolved validation-infrastructure defects only (no product/runtime/authorization
or migration changes):
- `Prepare` empty-directory guard now wraps collection with `@(...)` under
  StrictMode; preserved the empty-directory security check.
- VAL-006: runner stage wrappers capture the exact external evidence directory,
  verify repository-approved temporary-root ownership/no reparse points and file
  hashes, record `external-evidence.json`, and `Seal` verifies and hashes external
  PostgreSQL/HTTP/Browser evidence. Credentials directory and secret/cookie/token
  material are explicitly excluded; sealing refuses missing evidence registry.
- VAL-007: Cleanup is permitted without `fixtures.json`; isolated owner cleanup
  independently observes target identity/cluster/marker and handles partial
  preparation/installation states while preserving exact VAL-AD-001 resource
  ownership checks and evidence. Cleanup still stops a verified live process
  before resource disposal.
- VAL-008: `Restart` is now pre-restart readiness verification only; the single
  intentional stop/start restart is performed by `RestartValidation` between
  its pre-restart mutations and post-restart persistence/receipt/revocation/Audit
  verification (no double restart or post-restart mutation ordering error).
- StrictMode/native review: added `$PSNativeCommandUseErrorActionPreference=$false`
  in both PowerShell runners, checked native `$LASTEXITCODE` after every
  invocation, hardened runtime-state/attestation binding in workflow readiness,
  and verified runtime `ready` before durable HTTP/Browser stages.
- AuditReview remains explicit-only; Owner must provide both reviewed Audit body
  hash and database bound to PostgreSQL; no automatic approval exists.
- `Prepare` prints the run directory before prepare so partial preparation
  failure is discoverable and cleanup-safe.

Manual Owner browser acceptance remains distinct from automated Chromium/CDP
checks. Previous Owner evidence remains preserved; no prior stage was rerun by
the assistant.

## IAM-P01 complete isolated durable application lifecycle

- `packages/persistence/src/eaag_persistence/iam_isolated_target.py` provides an
  explicit strict VAL-AD-001 target verifier bound to attested task/cluster/
  database/marker/port/revision 006 and role capability envelopes; demo verifier
  and accepted restrictions are preserved.
- `acc01_postgresql.py` now shares the durable composition implementation and
  adds `create_isolated_postgresql_app`: explicit isolated profile, credential
  files, verified role endpoints, same Identity/Policy/PostgreSQL IAM store,
  central Audit and HTTP boundaries with no Memory fallback.
- `scripts/iam_p01_isolated_runtime_app.py` is the worker entry point;
  `scripts/iam_p01_isolated_runtime.py` manages actual OS process start, bounded
  readiness, ownership/command-line verification, stop, restart (new PID), and
  sanitized captured logs/state. No secret is printed.
- `scripts/iam_p01_isolated_owner.py` now seeds synthetic Owner-owned isolated
  fixture operator/actor with a real Argon2 credential and explicit operator
  enrollment; generates non-secret fixtures metadata; includes deterministic
  Audit capacity review/approval fields and evidence-preserving cleanup.
- `scripts/iam_p01_restart_validation.py` performs durable HTTP before an actual
  process restart (create/update/receipt/session inventory/revoke and denied old
  session) then terminates/starts a new process and verifies persisted identity,
  receipt reconciliation, revoked-session denial, canonical Audit continuity.
- `scripts/iam_p01_postgresql_validation.py` supports both demo and VAL-AD-001
  isolated attestations and runs durable application scenarios plus negative
  capability/access checks, concurrency, coverage, rollback and capacity.
- `scripts/iam-p01-isolated-owner.ps1` exposes stages Prepare, AuditReview,
  PostgreSQL, Start, DurableHTTP, Restart, RestartValidation, Browser, Seal,
  Cleanup; Start/restart/Browser use verified isolated endpoint/fixtures and
  `acc01-iam-p01-owner-validation.ps1` accepts a protected PasswordFile to avoid
  putting credentials in arguments/output.

### Consolidated Owner execution order

1. Create an empty private parent directory with Owner-only ACL.
2. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage Prepare -Directory <private-parent> -Image <postgres@sha256:...>`; retain the printed run directory.
3. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage AuditReview -Directory <run-dir>`; review `audit-review.json`, then explicitly supply `-ApprovedAuditBodySha256 <reviewed-hash> -ApprovedMaxDatabaseBytes <owner-bound>`.
4. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage PostgreSQL -Directory <run-dir> -ApprovedAuditBodySha256 <hash> -ApprovedMaxDatabaseBytes <bound>`.
5. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage Start -Directory <run-dir> -ConsoleDirectory <built-product-console>`.
6. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage DurableHTTP -Directory <run-dir>`.
7. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage Restart -Directory <run-dir> -ConsoleDirectory <built-product-console>`.
8. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage RestartValidation -Directory <run-dir>`.
9. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage Browser -Directory <run-dir> -BrowserExecutable <reviewed-browser>`.
10. `pwsh -NoProfile -File .\scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage Seal -Directory <run-dir>`, preserve evidence, then `-Stage Cleanup -Directory <run-dir>`.

Cleanup stops the verified process first and uses VAL-AD-001 cleanup guards after fresh target attestation; stop on every failure preserving the isolated directory. Manual browser acceptance remains an Owner decision; automated Chromium/CDP checks are executable evidence, not acceptance.

## IAM-P01 isolated runtime validation preparation checkpoint

Authored:
- `scripts/iam_p01_isolated_owner.py`: VAL-AD-001 plan/prepare/audit-review/cleanup
  using accepted isolated ownership/docker adapters, unique run/db/network/volume/
  loopback port and synthetic credentials, complete hash-verified 006 install,
  attestation generation for isolated profile, preservation/revision check, and
  Owner-only Audit review report (installed body hash/owner/search_path, chain,
  pending outbox, DB bytes, explicit null proposed bounds requiring Owner review).
- `scripts/iam_p01_postgresql_validation.py` now accepts both existing demo
  attestation and VAL-AD-001 isolated attestation, using the correct owner/role
  credentials and verifier without changing retained-target guards.
- `scripts/iam-p01-isolated-owner.ps1`: explicit Owner stage workflow for
  Prepare, AuditReview, PostgreSQL, DurableHTTP, Browser, Seal and Cleanup with
  retained isolated resources between stages and no credential output.

**Genuine remaining engineering gap:** the workflow does not yet provide an
actual isolated durable *application process* start/stop/restart adapter. The
existing demo composition only accepts the demo profile/port/database and cannot
be silently reused against VAL-AD-001 `nexus_val_*` targets. Therefore actual
service restart verification, restart-bound durable HTTP and Browser execution
against the isolated runtime remain unimplemented; new SQL connections/receipt
reconciliation in `iam_p01_postgresql_validation.py` are not a service restart.
This is an engineering gap, not an Owner decision. Do not mark isolated runtime
validation ready or claim runtime/browser acceptance until that adapter and
restart-bound scenario are completed and Owner-executed.

## IAM-P01-H02 frontend typecheck correction

Owner Console failure evidence (`b96d8e49...`) remains preserved. Both
Testing Library calls in `apps/web-console/src/features/iam/UsersPage.test.tsx`
used unsupported `ByRoleOptions.exact`; they now use anchored regular expressions
`/^Groups$/` and `/^Reconcile$/`, preserving exact accessible-name matching and
the same click/reconciliation assertions. A focused source search found no other
`exact:` role-query option under IAM frontend tests. No casts, suppressions,
dependency changes, runtime changes or weakened assertions were introduced.

## IAM-P01-H01 OpenAPI local reference correction

Owner Contracts failure evidence remains preserved (`45b5401f...` inventory
identity); this correction is separate and pending Owner rerun. The failure was
caused by `validate_spec(..., spec_url=...)` being a deprecated shortcut that
discarded the local base URI when no validator object was supplied. The tests
now use the supported `OpenAPIV31SpecValidator(SchemaPath.from_dict(...))` API
with a deterministic offline file-only handler: Windows `file:` URIs are
normalized with `url2pathname`, repository-relative references and fragments
(`$defs`) resolve locally, nested references use the same handler, remote schemes
and repository escapes are rejected, and missing files/fragments raise errors.
Added regression assertions for valid local references, missing files, missing
`$defs` fragments and remote references. No external references were removed,
validation was not skipped, and IAM/runtime/migration source was not changed.

## Latest validation coverage

- `scripts/iam_p01_postgresql_validation.py` executable durable scenarios:
  enrollment/admission, create/update/lifecycle, session inventory/revoke and
  revoked-session denial, concurrent revision conflict serialization, required
  last-administrator coverage rejection with rollback/unchanged Audit, receipt
  reconciliation through a new connection/root, membership independent of roles,
  preservation snapshot, capability envelope, actual queue/database capacity.
- `tests/fp005/test_iam_p01_memory_http.py` covers Memory HTTP authorization,
  independent provisioning receipts, profile/preferences, memberships, selector,
  session metadata/revoke, foreign denial, last-admin/self-lockout concurrency and
  Audit rollback.
- `scripts/iam_p01_durable_probe.py` is the Owner-operated durable HTTP probe
  (loopback only, stdin password, no secret evidence) covering directory,
  creation/reconciliation, detail, sessions, preferences, lifecycle, denied
  foreign/asserted-header requests and optional admitted membership selector.
- `scripts/iam-p01-browser-validation.mjs` is a real Chromium/CDP Owner stage
  (not checklist generation) covering login, seven sections, creation dialog and
  receipt, stable reload, shell navigation and credential-marker absence.
These executable scenarios are authored but unexecuted; no acceptance is claimed.

## Earlier source checkpoint — durable transaction coverage extended

`scripts/iam_p01_postgresql_validation.py` now additionally exercises durable
session inventory/revocation and revoked-session denial, concurrent membership
mutations with a single commit/conflict, and real required-coverage
last-administrator rejection with rollback and unchanged Audit count. This is
authored source only; Owner execution is still required and full Browser/HTTP
coverage is not claimed complete.

## Previous source checkpoint — executable durable scenario seed

Current checkpoint remains `PARTIAL_IAM_OPERATOR_UPGRADE_CAPACITY_VALIDATION_PENDING`.
`scripts/iam_p01_postgresql_validation.py` now executes, against an attested
disposable 006 target, operator-bound platform enrollment and subject admission,
creates/updates/suspends/reactivates a principal through the actual durable
`IdentityManagement` root, reconciles a durable receipt through a fresh
store/connection, and adds an independent Organization membership. It still does
not execute Owner tests and does not cover full concurrency/restart/HTTP/browser
journeys; those remain required before source completion. No retained database
is selected.

## Previous source checkpoint — PostgreSQL/Browser stage entry points authored

Current checkpoint remains `PARTIAL_IAM_OPERATOR_UPGRADE_CAPACITY_VALIDATION_PENDING`.
Authored this continuation (none executed):
- `scripts/iam_p01_postgresql_validation.py`: Owner-only isolated 006 smoke/
  negative validation for target/revision, preservation snapshot, capability
  envelope, actual Audit queue/database-size admission, direct receipt-table
  denial and unauthenticated root denial. It is not full parity/restart coverage.
- `scripts/iam-p01-browser-validation.mjs`: real Chromium/CDP headless driver
  using explicit reviewed browser executable and stdin password, actual login,
  /users shell checks, Wait/route/network outcomes; not a checklist generator.
- `scripts/acc01-iam-p01-owner-validation.ps1` now dispatches PostgreSQL and
  Browser stages with explicit Owner inputs; Browser verifies reviewed Node hash.
Remaining before source completion: durable HTTP/restart/revocation/concurrency/
receipts/Audit-atomicity tests are not yet all executable in the runner; the new
browser driver covers only the initial shell/directory smoke and does not yet
exercise every P01 create/membership/session journey. Do not claim source
completion, runtime validation or browser acceptance.

## Previous source checkpoint — operator CLI and fresh-installer registration

Current checkpoint remains `PARTIAL_IAM_OPERATOR_UPGRADE_CAPACITY_VALIDATION_PENDING`.
New source (not executed):
- `scripts/acc01_iam_p01_operator.py`: Owner-only CLI for durable operator
  enrollment/admission, using provisioner target/revision verification, Audit
  capacity admission with explicit reviewed function pin/database bound, distinct
  operator DB role, and canonical audited runtime wrapper.
- `scripts/acc01_migrate.py` fresh path now applies hash-verified `005` and `006`
  after `004` and records `acc01_006` only on success; source manifest updated.
- `deployments/local/acc01/migration-sources.json` pins 005/006.
Still not source-complete: actual isolated PostgreSQL and Browser validation
stages, full parity/restart/revocation/atomicity suites, fresh-install end-to-end
verification and Owner execution remain missing. Do not claim acceptance.

## Previous source checkpoint — operator/runtime admission and upgrade guard

Current checkpoint: `PARTIAL_IAM_OPERATOR_UPGRADE_CAPACITY_VALIDATION_PENDING`.
**ACC-01-IAM-P01_PARTIALLY_IMPLEMENTED_WITH_EXPLICIT_BLOCKERS** remains; no
new Owner decision is requested. Newly authored source (not executed):
- `apps/control-plane/src/eaag_control_plane/iam_operator.py`: operator-only
  PostgreSQL enrollment/admission runtime wrapper using the existing operator
  connection role, canonical Audit digest computation, distinct operator/actor/
  subject checks and no HTTP/directory/bootstrap authority. Wired into the
  durable demo startup result as `host.iam_operator`.
- `governance.iam_p01_admit_subject` now appends a canonical scoped Audit event
  in the same operator transaction; enrollment already used canonical platform
  Audit. Admission remains single-use and Audit failure rolls back.
- `iam_capacity.py` adds `admit_iam_workload` with actual pending-outbox bound
  and explicit Owner-approved database-size bound in addition to installed
  Audit writer/chain verification; it never invents host filesystem headroom.
- Additive hash-pinned upgrade guard `scripts/acc01_iam_p01_upgrade.py` and
  `deployments/local/acc01/iam-p01-migration-sources.json` for exact
  `acc01_005 -> acc01_006`, with preservation snapshot and least-privilege
  envelope checks. It is not registered into the fresh historical installer,
  has not been applied and has no runtime acceptance.
Still required before source completion: fresh-installer/registration wiring,
durable admission/enrollment callers in operational CLI/startup UX, real
PostgreSQL/restart/revocation/parity/Audit capacity/browser stages and a full
source review/test execution by Owner. No tests or protected operations ran.

## Previous source checkpoint — SQL executor/projection and startup seam

**ACC-01-IAM-P01_PARTIALLY_IMPLEMENTED_WITH_EXPLICIT_BLOCKERS** remains.
Current checkpoint: `PARTIAL_SQL_EXECUTOR_ROOT_STARTUP_INTEGRATED_VALIDATION_PENDING`.
No additional Owner decision is required; this is incomplete engineering.
The following source was authored in this continuation (not executed):
- added closed `governance.iam_p01_execute` with permission re-check, revision
  binding, identity create/update/suspend/reactivate, session revoke, membership
  add/suspend/reactivate/revoke, admission consumption, receipt insertion and
  scoped/platform canonical Audit/outbox in one SERIALIZABLE root;
- added owning SQL projections for directory, detail, sessions, activity,
  membership read, eligible workspace scopes, current-session authentication,
  effective workspace lifecycle and no-bootstrap operator enrollment/admission;
- added Memory subject-admission enforcement without platform-wide directory
  read authority, plus explicit operator admission method; added updated tests;
- updated PostgreSQL root to authenticate through the closed Identity capability
  instead of direct Identity table reads; added successor verifier source and
  wired the durable demo startup path with the IAM factory.
Still incomplete/unverified: migration 006 registration and installer, capability
grant/verifier review, durable admission/enrollment runtime callers, complete
parity scenarios, actual Audit queue/storage admission and Owner-run
PostgreSQL/Browser stages. Do not apply/register the draft or claim runtime
acceptance. Tests remain unexecuted. Historical 003/004/005 preserved.

## Previous critical-path checkpoint — PostgreSQL root authored, executor incomplete

Current status remains
**ACC-01-IAM-P01_PARTIALLY_IMPLEMENTED_WITH_EXPLICIT_BLOCKERS**.
Checkpoint: **PARTIAL_POSTGRESQL_ROOT_SCOPED_AUDIT_EXECUTOR_INCOMPLETE**.
No new Owner decision blocker. This is unfinished engineering, not source
completion, a new acceptance milestone or a request for intermediate validation.

New work in this continuation:

- Removed direct Identity/runtime/operator receipt-table privileges; enabled
  FORCE RLS and added a capability-only actor/scope/permission-bound receipt
  insertion participant. Ordinary Identity queries cannot inspect other actors'
  ledger entries.
- Added SQL current-session IAM facts as **input to**, not replacement for, the
  central Policy evaluator. Added exact-authority receipt lookup and an empty
  Organization/actor/subject/operator admission relation; no automatic grants.
- Added required-permission-set continuity assertion preserving a complete
  enrolled administrative set on one active human, with Organization advisory
  lock and scoped RLS configuration restoration, not administrator counts.
- Added a SERIALIZABLE Identity-owned suspension/reactivation participant using
  existing Identity-cap owner, live session/explicit permission checks, no self
  lockout, expected revision, subject/Organization locks and existing canonical
  subject-continuity checks. Suspension revokes sessions; reactivation restores
  none. Runtime Identity receives no coordinate/owner membership or execute grant.
- Added closed scoped canonical Audit append: exact Organization/Workspace,
  timestamp/type/resource/action validation, scope lock, partition integrity,
  duplicate-event identity, 1024 undelivered-queue guard, stale-chain-head check,
  immutable event plus outbox in one transaction. Historical writers unchanged.
- Created `packages/persistence/src/eaag_persistence/iam_postgresql.py`: explicit
  SERIALIZABLE root, current-session owning Identity participant, closed SQL
  projection/executor calls, central Policy evaluation, staged command/receipt/
  canonical Audit, one physical commit owner, rollback/cleanup and no fallback.
- Added explicit **optional** IAM store factory to durable management composition.
  A supplied factory must return the PostgreSQL store sharing the existing
  Identity/evaluator. Startup/readiness requires its successor checks. Existing
  005 composition without that factory remains unchanged and IAM unavailable.
- Authored negative PostgreSQL root tests for missing verifier/capabilities,
  wrong endpoint, no Memory fallback and prohibited participant commit.
  Added them to the Application source stage; none were executed.

**Important incomplete integration:** the PostgreSQL root is source, not a
functional durable journey. In particular its borrowed Identity authentication
currently needs closed management-role Identity/session projections; existing
low-level Identity methods cannot be used by granting that role broad access.
The SQL `governance.iam_p01_execute`, directory/read/eligible-scope projections,
enrollment/admission root, canonical Audit linkage and complete successor
verifier do not yet exist. Supplying this draft store must fail closed, not
be considered a completed runtime.

### Exact next operation

Implement `governance.iam_p01_execute` and its owning Organization mutation
participant in the existing 006 draft. Bind the current session, exact action/
scope/target/revision, operator admissions, receipt and canonical Audit to the
same SERIALIZABLE root; never expose the low-level participants to runtime roles.
Then implement the closed Identity/session read capability used by the borrowed
participant (no password-verifier disclosure or broad table grants), followed by
directory/detail/session/member-scope reads, authority enrollment and real
successor verification. The existing Python root and explicit composition seam
are the integration targets, not a reason to create a parallel IAM service.

Remaining required engineering: full coordinated SQL mutation/receipt/Audit
root; safe scoped member admission without global directory authority; auditable
durable entitlement enrollment; authoritative continuity parity; all missing
projections; complete installer/006 registration and target verifier; actual
queue **and storage** capacity admission; isolated PostgreSQL parity/HTTP/restart/
revocation fixtures; operational PostgreSQL/Browser validation stages.
No migration registration or application is authorized by this partial source.

### Current exact inventory: 47 task paths

The preceding 43-path checkpoint's union is extended with:

```text
packages/persistence/src/eaag_persistence/iam_postgresql.py
apps/control-plane/src/eaag_control_plane/management_composition.py
tests/identity/test_iam_p01_postgresql_boundary.py
```

Inventory correction: the previous claimed 43 omitted
`packages/persistence/src/eaag_persistence/platform_audit.py`, already changed in
that earlier continuation for IAM canonical history recognition. Include that
existing modification as a fourth additional path: **47 total task paths**;
**46 non-self entries**. This explicit correction prevents hiding prior
work. The machine-readable manifest is the current exact union.

The prepared source commands remain as documented below; Application additionally
contains the new negative PostgreSQL-root tests. PostgreSQL/Browser still reject
execution as unimplemented; no fake PASS/checklist or protected operation is
provided. Do not request intermediate Owner validation of this incomplete slice.
No tests, validators, builds, Docker/runtime, SQL/migrations or Git writes ran.
Read-only source hashes are not validation evidence. Gate A BLOCKED; Production
DISABLED. Retained database untouched; historical 003/004/005 byte identities
remain pinned.

---

## Earlier 43-path continuation — superseded by latest section above

Current source checkpoint:
**PARTIAL_IAM_ENROLLMENT_PROFILE_RECOVERY_SQL_CAPS**.
Delivery status remains
**ACC-01-IAM-P01_PARTIALLY_IMPLEMENTED_WITH_EXPLICIT_BLOCKERS**.
This is new implementation progress, **not source completion**, an acceptable
P01 milestone, an Owner validation request or engineering acceptance.
The remaining blockers are unfinished engineering; no additional Owner decision
is requested by this checkpoint. IAM-P01-OWNER-AUTH-001 remains valid.

## Newly completed source since the 34-path checkpoint

- Fixed management-only P01 profiles in the existing Governance application
  context; explicit local operator-channel enrollment in the existing Memory
  management transaction. A distinct authenticated human operator, active human
  subject and independently eligible tenant membership are required. No bootstrap
  expansion, wildcard, implicit membership or data-content access.
- Memory platform fact construction now includes those actual enrolled Role/
  RoleAssignment records alongside, not instead of, the historical bootstrap
  grant. A new authored HTTP test removes the test-only permission callback,
  observes denial before enrollment and exercises actual enrollment afterward.
- Versioned `IdentityPreferences` (existing supported en/fa and IANA timezone),
  profile updates and human creation through the shared password mechanism.
  Memory and owning Identity SQL record methods carry real preferences; legacy
  five-column inserts were changed to explicit columns. Legacy profiles have
  explicit en/UTC defaults; preferences do not become authorization facts.
- Shared `TimezoneSelect` and searchable preferred-language selection in Users
  dialogs. Scope/detail results stay actor-bound through asynchronous refresh.
- Safe pending-operation recovery across navigation/reload using sessionStorage
  **only** for `{operationId, action, scope}`, under an actor-specific EAAG key.
  No subject ID, command, name, password, verifier, token or session material is
  stored. The marker is written before submission; storage failure submits
  nothing. Malformed successful responses remain ambiguous; definitive HTTP
  rejections are distinguished from transport/receipt parsing failure.
- Independent successful operation receipts remain visible after subsequent
  operation failure. Conflict closes the stale mutation form and refreshes the
  authoritative revision; no automatic replay.
- Actual canonical Memory Audit activity projection under explicit new platform/
  Organization activity disclosure permissions, strict field allowlists and
  exact scope filtering. It is not synthesized from receipts. Identity activity
  SQL capability and owning Identity SQL adapter method are authored as well.
- Authorized searchable Workspace membership selector: Organization membership
  authority and current per-Workspace membership authority/effective eligibility
  precede search/count/page. Workspace name requires independent workspace.read;
  otherwise only the necessary scope identifier is labelled. Submission
  reauthorizes; the selector never grants roles.
- Closed IAM Audit action/type/resource registry and canonical platform history
  recognition, without relabelling legacy controlled-identity events. Directory
  reads are directory facts, replay is an operation-read, and denials have no target.
- Credential-bearing creation replay now reads an authorized existing receipt
  **before** password policy/hashing; changed non-secret command conflicts.
  Passwords/verifiers are never receipt fingerprints or equality oracles and
  replay cannot reset an already-created credential.
- Read-only Audit preflight helper checks a positively verified target, an exact
  reviewed installed-function body pin/owner/search_path, and the authoritative
  paged chain. It does NOT claim outbox/storage capacity or admit protected work.
  Accepted fp005_008/Option D removed the permanent 4096-event lifetime ceiling;
  this does not remove Memory bounds, mandatory Audit or future workload review.

## New SQL source, still deliberately unapplied/unregistered

`acc01_006_iam_p01_primitives.sql` now additionally contains:

1. Regional-default columns and constraints.
2. Empty fixed P01 platform-authority records owned by Governance, with NO runtime
   write privileges or seeded bootstrap entitlements.
3. Catalogue references (not permission grants), current-session fixed-profile
   projection and a closed IAM permission projection.
4. Organization-owned membership read capability that authorizes before looking
   up the target, including independent suspended/revoked target state.
5. Minimal exact-scope canonical activity read capability with RLS scope restored
   on success and exception.
6. Closed SERIALIZABLE platform IAM Audit writer for the existing offline
   execution owner only. No direct runtime/operator append privilege, historical
   writer replacement, lifetime ceiling reintroduction or dropped outbox intent.

These are real source definitions, but **not a complete migration**. Do not apply
the draft, register it in the historical installer or manually populate its
authority table. Its operator enrollment executor, lifecycle/membership writers,
scoped canonical Audit, successor verifier and installer remain unfinished.
The retained database was not contacted and remains at Owner-attested 005.
Historical 003/004/005 and accepted evidence were not modified.

## Exact next implementation operation

Continue in
`deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql`:
implement closed operator-bound authority enrollment and the coordinated P01
membership/lifecycle executors, including scoped Audit and actor/scope-bound
receipt writes in their SERIALIZABLE root. Then create
`packages/persistence/src/eaag_persistence/iam_postgresql.py` and explicitly wire
that owning root/participants into `management_composition.py`.

Do **not** make the existing Identity role a coordination role. The real current
boundary is `s041_001_coordination.sql`: `identity.disable_coordinated` is granted
to the coordinator, not Identity, and coordinated-writer/managed-lifecycle guards
reject other roots. The original `coordination.py` also stages historical test
Audit, not canonical production-capable P01 Audit. Reuse its ownership/isolation
pattern, not its synthetic audit table or historical target verifier.

Remaining engineering, in order:

- Finish those executors and the actual PostgreSQL P01 transaction/Identity
  participants/Policy/receipt/Audit integration for **every** existing Memory
  operation. Current public Identity SQL profile/activity methods alone do not
  provide a durable IAM runtime.
- Finish auditable durable entitlement enrollment using the fixed profiles,
  existing distinct operator boundary and owning Governance capabilities; no raw
  table provisioning as a substitute.
- Replace the overly restrictive platform-read prerequisite for Organization
  member admission with an explicitly bound eligible-subject approval/admission
  path using the accepted approval pattern. Until that is implemented, the old
  prerequisite remains fail-closed. No global user search is granted to ordinary
  Organization administrators. This is unfinished integration, not permission
  to weaken IAM-AD-011 or a reason to block unrelated work.
- Enforce existing authoritative required-coverage semantics, locking and
  revocation in SQL; retain conservative Memory protection until shared parity is
  established. Never substitute administrator counts. Existing concurrency tests
  are authored, not executed or evidence of durable continuity.
- Complete successor target verification, installer/source registration,
  isolated committed fixtures and durable parity/HTTP/restart/revocation tests.
- Complete PostgreSQL/Browser runner stages and actual Owner target-bound Audit
  capacity preflight (including queue/storage admission). The helper returning
  `protectedWorkloadAdmitted=false` is not a completed protected preflight.
- Finish all source reviews and full browser coverage, then refresh candidate
  inventory. No tests/builds/validators/Docker/SQL/migrations/Git writes have run.

## Exact current inventory — 43 paths

The previous 34-path inventory below is preserved as history. The current task
adds these nine paths to it:

```text
packages/application/src/eaag_application/governance/iam_authority.py
packages/application/src/eaag_application/testing/audit.py
packages/domain/src/eaag_domain/audit/iam.py
packages/persistence/src/eaag_persistence/iam_capacity.py
apps/web-console/src/features/iam/recovery.ts
apps/web-console/src/features/iam/recovery.test.ts
apps/web-console/src/features/iam/MembershipScopeSelect.tsx
apps/web-console/src/features/iam/UsersPage.test.tsx
tests/identity/test_iam_p01_audit.py
```

`docs/acc01-iam-p01-source-delta.json` carries all **42 non-self file byte/hash
identities** plus frozen predecessors. It is the exact current inventory, not an
accepted/validated candidate. Source-integrity hashing is not test execution.

The prepared Owner runner remains independently selectable:
SourceIntegrity / Domain / Application / Boundaries / Preservation / Contracts /
MemoryHTTP / Console. Application now also includes IAM Audit/capacity contract
tests; Console includes the new recovery, projection and Users journey tests.
The previous commands remain correct for future cohesive validation, **not a
request for an intermediate run**. PostgreSQL and Browser still fail explicitly
without touching infrastructure or claiming acceptance. No checklist is a PASS.

Gate A BLOCKED; Production DISABLED. P02/P03 implementation has not started.

---

## Previous 34-path checkpoint — superseded by the current section above

**ACC-01-IAM-P01_PARTIALLY_IMPLEMENTED_WITH_EXPLICIT_BLOCKERS**.
The “blockers” here are **unfinished engineering**, not missing Owner approval.
No new Owner decision has been identified that prevents continuation.
IAM-P01-OWNER-AUTH-001 remains valid. This checkpoint is required because the
complete engineering package was not finished in this execution; it is **not**
an acceptable integrated P01 delivery milestone or a request for intermediate
Owner validation.

## Current source-level execution paths

`UsersPage.tsx` → existing same-origin/CSRF client → `OrganizationHTTP` boundary →
`iam_runtime.dispatch` → `IdentityManagement` / `IdentityDirectory` →
existing `MemoryManagementTransaction` with its P01 participant →
owning Identity transaction ports + existing Organization state →
central `ReferenceEvaluator.evaluate_management` → canonical Memory Audit
and atomic copy-on-write publication.

| Journey / capability | Current source disposition (not executed) |
|---|---|
| UJ001 create human user | Frontend → HTTP → secure existing password policy/Argon2 → Memory create + actor-bound receipt/Audit; no implicit membership or role |
| UJ002 Organization membership | Complete Memory source path; requires scoped membership authority **and** platform identity-read authority before global subject lookup |
| UJ003 Workspace membership | Complete Memory source path; requires Workspace and Organization membership administration, active org subject and effective hierarchy; no role grant |
| UJ010 identity lifecycle | Memory source path; stored active/disabled reused; reactivation retains independent memberships/assignments; old revoked sessions never restored |
| UJ010 scoped membership lifecycle | Domain + Memory + UI suspend/reactivate; suspended is distinct from revoked, with expected version; no ancestor/sibling/descendant grants |
| UJ011 membership revocation | Memory source path; scoped membership only, preserves identity/other records; revoked memberships cannot silently reactivate |
| UJ015 sessions | Platform-authorized metadata/revoke path; no digests/tokens; liveness uses authoritative Session.require_live and current credential version |
| Directories/profile | Authorized-before-query Memory search/filter/count/sort/page; display-name update only, independent identity/member status, direct Users detail routes |
| Receipts/reconciliation | Actor+operation key, exact non-secret command fingerprint, minimal receipt built before commit; current original action authority required for readback |
| PostgreSQL parity | **NOT COMPLETE**; owning Identity methods and additive primitive DDL authored, but no composed P01 PostgreSQL transaction/executor/Audit path |

These are complete **Memory source paths**, not proof of working runtime behavior.
No tests, builds, validators or browser checks have been executed.
The ordinary bootstrap role is NOT expanded. Only an explicit trusted Governance
permission projection can supply new platform IAM permissions; the test fixture
supplies one deliberately. Existing tenant roles likewise gain nothing
automatically. The new UI can legitimately return forbidden/unavailable.

## Current security behavior and limitations

- One existing Identity service and Memory management transaction, no second
  identity store and no consumer access to ControlledStore internals.
- Application/adapter PEPs use the current central evaluator. Unknown decisions,
  obligations or unsupported composed limits deny; UI controls are not enforcement.
- Current sessions are authenticated under the same root as management reads and
  mutations. Scoped membership suspension denies subsequent scoped operations;
  global identity suspension revokes sessions.
- Mutation + receipt + canonical Memory Audit publish together. Authorization
  failures roll back the mutation root before an independent sanitized denial.
  Replay/reconciliation audits are receipt reads, not invented second mutations.
- Last-admin protection preserves each preexisting effective administrative
  permission **bundle on one eligible human**, not a union split across people.
  This is conservative and may deny removal of a unique administrative bundle.
  Platform bootstrap lifecycle changes and self-lockout are denied.
- Receipt fingerprints exclude password/verifier; replay never reapplies a
  password. A missing receipt is not evidence of rollback. Memory receipts are
  process-local: restart loses them and remains an explicit unknown outcome.
- Frontend keeps result receipts separate from following protected read failures,
  rejects credential-bearing projections, handles stale/revision/unknown outcomes,
  and blocks submission while a displayed operation is unresolved. Pending
  reconciliation context is currently component-local; record operationId before
  navigating/reloading. Durable receipt retention and recovery remain unfinished.
- Regional identity preferences are not implemented; profile editing supports the
  existing authoritative display-name field only. Activity feed is explicitly
  unavailable; Authentication describes product-local capability, not a fabricated
  account activation or provider result. P02/P03 sections remain unavailable.
- Audit capacity is still fail-closed. Actual platform headroom and the approved
  durable successor Audit taxonomy/chain reconstruction need engineering/preflight
  completion before any protected IAM operations.

## API / migration source inventory

New source contracts: `controlled-iam.yaml` and `iam-p01.schema.json`.
Routes: GET `/api/v1/iam/users`, GET `/users/{principalId}` and
`/{memberships|sessions}` beneath that API prefix; POST
`/api/v1/iam/operations`; GET `/api/v1/iam/operations/{operationId}`.
Exact route methods, bounded query/JSON, numeric loopback, Host, Origin, cookie,
CSRF, duplicate/header and no asserted-identity boundaries remain server-enforced.
Error mapping reuses sanitized 400/401/403/404/409/503 behavior.

Candidate `acc01_006_iam_p01_primitives.sql` is **unapplied and deliberately NOT
registered in the historical installer**. It checks predecessor 005, adds
suspended membership constraints without rewriting rows, and introduces an
Identity-owned minimal receipt table. It is not a complete P01 migration:
owning Organization/Governance capabilities, durable Audit and successor target/
installer verification remain missing. **Do not run it against the retained DB.**
Historical 003/004/005 bytes and accepted ORG manifest are pinned unchanged.

Frontend reuse: installed Velora DataGrid/SpotlightCard, shared Input/Button/Badge/
SearchableSelect, existing Organization Dialog and existing CSRF transport.
Semantic product tokens and English/Persian strings are used; no dependency or
global theme changes. Six sidebar groups/23 primary entries remain; `/users`
replaces its placeholder, seven internal sections remain, Providers is not a new
sidebar entry. ProductConsole serves `/users/{id}` and only its closed
Organization-scope query, without widening API/asset fallback.

## Exact current task inventory — 34 paths

The original nine files are retained and extended. The complete task set is:

```text
packages/domain/src/eaag_domain/identity/__init__.py
packages/domain/src/eaag_domain/organizations/membership.py
packages/domain/src/eaag_domain/governance/__init__.py
packages/application/src/eaag_application/identity/directory.py
packages/application/src/eaag_application/identity/management.py
packages/application/src/eaag_application/identity/ports.py
packages/identity-adapters/src/eaag_identity_adapters/controlled.py
packages/persistence/src/eaag_persistence/identity.py
packages/persistence/src/eaag_persistence/iam_memory.py
packages/persistence/src/eaag_persistence/memory_management.py
apps/control-plane/src/eaag_control_plane/iam_runtime.py
apps/control-plane/src/eaag_control_plane/organization_runtime.py
apps/control-plane/src/eaag_control_plane/console_runtime.py
apps/web-console/src/App.tsx
apps/web-console/src/app/navigation.ts
apps/web-console/src/app/navigation.test.tsx
apps/web-console/src/features/organizations/api.ts
apps/web-console/src/features/iam/api.ts
apps/web-console/src/features/iam/api.test.ts
apps/web-console/src/features/iam/UsersPage.tsx
tests/identity/test_iam_p01_domain.py
tests/identity/test_iam_p01_directory.py
tests/identity/test_iam_p01_management.py
tests/identity/test_iam_p01_contracts.py
tests/identity/test_iam_p01_preservation.py
tests/architecture/test_iam_p01_boundaries.py
tests/fp005/test_iam_p01_memory_http.py
deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql
schemas/platform/iam-p01.schema.json
packages/contracts/openapi/controlled-iam.yaml
docs/03-architecture/acc01-iam-decisions.md
scripts/acc01-iam-p01-owner-validation.ps1
docs/13-development/acc01-iam-p01-handoff.md
docs/acc01-iam-p01-source-delta.json
```

The refreshed manifest pins the 33 non-self files and four frozen predecessors.
It is a partial source inventory, not validated evidence or publication authority.
Unrelated working-tree content is excluded and preserved.

## Exact continuation work — no rediscovery/reapproval

1. Implement owning PostgreSQL directory/member projections, revisioned membership
   commands and actual P01 management transaction/executor. Reuse shared Identity
   service, owning capabilities and Policy; no direct foreign-table queries,
   broad runtime grants or SERIALIZABLE/lock-order shortcuts.
2. Extend canonical durable Audit action taxonomy, bounded chain reconstruction/
   append contract and continuity guards for the new operations. Finish actor/
   scope-bound durable receipt and denial integration. Do not route new events
   through the existing closed legacy Identity allowlist.
3. Finish additive migration content/role grants, source inventory, successor
   verifier and installer branch after 005. Register the new candidate only when
   complete; preserve old files and require a verified isolated target.
4. Compose PostgreSQL IAM explicitly in durable host readiness/lifecycle, without
   Memory fallback. Supply reviewed explicit IAM entitlement projections; never
   silently expand existing bootstrap/tenant roles.
5. Add durable parity, migration/catalog/grant, last-admin concurrency and Audit
   failure/uncertain-commit tests; complete PostgreSQL/browser stages with
   VAL-AD-001 task-owned committed fixtures. Current PostgreSQL/Browser selections
   refuse to report PASS.
6. Finish supported regional-preference contracts/reference-data reuse, improve
   eligible membership selectors, pending-operation recovery across navigation
   and full Users view/browser tests. Maintain existing safe unsupported-state
   presentation until each backend contract is real.
7. Review all source authored here, resolve ordinary type/test/build failures via
   Owner execution only when the cohesive source package is ready, then refresh
   this inventory/handoff. Do not reclassify this checkpoint as source-complete.

## Prepared Owner entry point — not a request for an intermediate run

After cohesive completion/review, selectable existing source stages are:
`SourceIntegrity`, `Domain`, `Application`, `Boundaries`, `Preservation`,
`Contracts` (both JSON Schema/OpenAPI), `MemoryHTTP`, `Console`.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$runner = '.\scripts\acc01-iam-p01-owner-validation.ps1'
pwsh -NoProfile -File $runner -OwnerRun -Stage SourceIntegrity
pwsh -NoProfile -File $runner -OwnerRun -Stage Domain
pwsh -NoProfile -File $runner -OwnerRun -Stage Application
pwsh -NoProfile -File $runner -OwnerRun -Stage Boundaries
pwsh -NoProfile -File $runner -OwnerRun -Stage Preservation
pwsh -NoProfile -File $runner -OwnerRun -Stage Contracts
pwsh -NoProfile -File $runner -OwnerRun -Stage MemoryHTTP
pwsh -NoProfile -File $runner -OwnerRun -Stage Console
```

No commands above were executed. PostgreSQL/Browser currently fail explicitly as
unimplemented; they do not touch retained infrastructure or fabricate acceptance.
The suite includes authored Memory HTTP creation/profile/reconciliation,
membership/lifecycle/session, foreign enumeration, boundary, stale revision,
Audit rollback and competing last-administrator-disable scenarios.

Gate A remains BLOCKED; Production DISABLED. No P02/P03 implementation started.

---

## Historical initial nine-file checkpoint (superseded by current section above)

**ACC-01-IAM-P01_PARTIALLY_IMPLEMENTED_WITH_EXPLICIT_BLOCKERS**.
Authorization: IAM-P01-OWNER-AUTH-001, recorded in
`../03-architecture/acc01-iam-decisions.md`.
No engineering/runtime/browser acceptance is claimed.
Gate A BLOCKED; Production DISABLED.

## What actually changed

This delivery is **not the requested integrated vertical slice**. It adds pure
Principal profile/reactivation transitions, a fail-closed directory application
query seam, negative/boundary tests and an Owner-operated partial-source runner.
It does not expose a P01 endpoint or operational UI, does not supply Memory/
PostgreSQL directory implementations, and does not complete any end-to-end
journey. Existing runtime behavior and historical migrations are unchanged.
Do not deploy or describe this candidate as Users & Roles implemented.

| Capability | Actual source disposition |
|---|---|
| Authorization and scope before directory projection | Application orchestration authored; owning authenticated Policy/projection adapters pending |
| Bounded search/filter/sort/page and minimal summary contract | Typed internal query/page contracts authored; actual query execution/count filtering pending |
| Independent identity/membership status | Separate fields/versions in internal summary; uses only existing active/disabled and active/revoked enums |
| Profile editing | Pure revision-aware `Principal.rename` authored; display_name only; no HTTP/persistence mutation path |
| Reactivation | Pure revision-aware `Principal.reactivate` authored; not exposed; session/continuity coordination still required |
| Creation/local provisioning/duplicates/receipts/reconciliation | Existing local mechanisms preserved; new P01 management workflow NOT_IMPLEMENTED |
| Organization/Workspace membership suspension/restore/revoke management | Existing foundation preserved; P01 coordinated lifecycle and API NOT_IMPLEMENTED |
| Session list/revoke, Authentication/Activity tabs | Existing login/me/logout preserved; new management projections/UI NOT_IMPLEMENTED |
| Last-admin and mandatory Audit | Existing enforcement untouched; new P01 entry points not enabled because integration is incomplete |
| Seven-section frontend | Existing `/users` shell preserved unchanged; no synthetic operational result introduced |

`IdentityDirectory` takes opaque authentication, requested Scope and a bounded
query. Its transaction must authenticate and evaluate explicit current directory
authority before `visible_page` is called. Non-Allow, invalid decisions, mandatory
obligations and composed limits unsupported by this seam deny. Scope/page mismatch
fails closed. The port documentation requires visibility before search/count,
stable principal-ID tie-breaking, owning current facts and canonical read Audit.
**A Protocol is not enforcement evidence for an unimplemented adapter.**

The summary excludes email, credentials, session material and external subject.
Platform summaries cannot pretend to have Organization membership; Organization
summaries must carry independent membership status/version. Page cardinality,
unique principal IDs and query bounds are checked. Spy tests verify call order/
foreign-scope denial, not actual database isolation or policy integration.

Pure Principal transitions do not themselves authorize, audit, revoke sessions,
protect administrator coverage or restore memberships/assignments. Do not call
them from a new management handler without those coordinated guards.

## Journey and decision traceability

Original UJ001–015 and UX001–008 are restored in the architecture record, replacing
the earlier analysis's missing-input finding. UJ001/002/003/015 and identity/
membership parts of UJ010/011 are **not end-to-end delivered**.
Domain rename/reactivation and directory contracts are building blocks only.
UJ004–009 and role-assignment part of UJ011 remain P02; UJ012–014 remain P03.
No approved P0 requirement is removed or silently postponed beyond its package.

IAM-AD-011 is reflected in the authorize-before-query seam but needs concrete
Policy and SQL implementations. IAM-AD-012 is recorded, not implemented as
receipts. AD013 and accepted workspace inheritance are untouched; AD014–016
recorded without premature implementation. IAM-AD-001–010/ORG-AD-001–007 preserved.
AC-IDENT-002/003 and FR-IDENT-003 motivate denied/current-state tests.

UX004 register restoration is addressed at documentation level. UX003 is honored
by not presenting incomplete source as operational. UX001/005/008 need completed
backend contracts; UX002/006/007 need actual UI implementation and Owner checks.
Do not mark all design corrections closed.

## Exact source inventory

Only these nine paths were authored/modified for this implementation task:

1. `packages/domain/src/eaag_domain/identity/__init__.py`
2. `packages/application/src/eaag_application/identity/directory.py`
3. `tests/identity/test_iam_p01_domain.py`
4. `tests/identity/test_iam_p01_directory.py`
5. `tests/architecture/test_iam_p01_boundaries.py`
6. `docs/03-architecture/acc01-iam-decisions.md`
7. `scripts/acc01-iam-p01-owner-validation.ps1`
8. `docs/13-development/acc01-iam-p01-handoff.md`
9. `docs/acc01-iam-p01-source-delta.json`

The source inventory pins the eight non-self files; its own self-hash is
deliberately excluded. It additionally pins existing accepted migration/source
identities for preservation. It is a new **partial** P01 inventory, not a
regenerated ORG/UI manifest, tested candidate or publication authorization.
The earlier two gap-analysis/plan documents are preserved planning inputs, not
silently treated as changed product source.

## API, migration and frontend inventory

No new HTTP routes, OpenAPI schemas, JSON Schemas, examples, database capabilities,
configuration, dependencies or migrations were authored. Existing contracts
cannot truthfully be updated to claim an uncomposed endpoint. No retained upgrade
is requested. Future integration requires additive migration/grant review after
the verified `acc01_005` lineage; historical files must not be replayed/edited.

| Existing presentation reuse | Disposition |
|---|---|
| `/users`, six groups/23 primary entries and seven planned sections | No shell/navigation changes |
| DataGrid, shared dialogs/side sheets/searchable selectors | Reuse required in remaining UI work; none instantiated by this partial delivery |
| Shared semantic tokens/Brand, RTL/dark/responsive controls | No global token/brand changes |
| Timezone reference data, silent session refresh, stable initialization | Existing accepted behavior untouched |
| Pencil design | Reference remains synthetic; no file changes/screenshots or new visual validation |

## Explicit blockers and remaining work

These are **unfinished integration items**, not a demand to repeat comprehensive
analysis or reapprove the already approved package.

1. Concrete directory authority/actions, owning current-state projections and
   platform/scoped SQL capabilities must be implemented and reviewed; using
   `workspace.create`, tenant admin status or a blanket Allow would be unsafe.
2. Memory/PostgreSQL adapters, real scoped query/filter/count/sort/page behavior,
   session/Activity projections and authenticated HTTP composition remain missing.
3. Existing membership enum/DDL has active/revoked, not suspended. Additive
   suspended-state semantics and continuity/eligibility guards must be integrated
   across owning application/SQL/Memory paths before offering UI suspension.
4. Profile/reactivation persistence, global-vs-scoped authority, session effects,
   administrator continuity and canonical Audit in one transaction remain missing.
5. Safe per-operation creation/management receipts, durable authorized
   reconciliation and retry/dedup behavior remain missing. Do not copy deferred
   ORG R03-RESP-001 hydration behavior. No new successful mutation is exposed here.
6. Actual frontend/detail tabs, contracts/examples/schemas, durable parity/
   concurrent denial tests, browser journeys and protected runner stages remain
   missing. P02/P03 remain unstarted.

Security-sensitive review must preserve independent resource-read authority,
no automatic content grants, no role assignment from membership, no cross-tenant
enumeration and no credential disclosure. Exact suspension/revocation mechanics
must preserve last-admin guarantees; no arbitrary credential expiry/rotation/
OIDC values were chosen.

## Consolidated Owner commands

These commands have **not been executed**. Use an existing Owner-provisioned
PowerShell 7/Python environment; no automatic installation.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$runner = '.\scripts\acc01-iam-p01-owner-validation.ps1'
pwsh -NoProfile -File $runner -OwnerRun -Stage SourceIntegrity
pwsh -NoProfile -File $runner -OwnerRun -Stage Domain
pwsh -NoProfile -File $runner -OwnerRun -Stage Application
pwsh -NoProfile -File $runner -OwnerRun -Stage Boundaries
# Optional existing frontend baseline regression; not IAM UI acceptance:
pwsh -NoProfile -File $runner -OwnerRun -Stage Console
```

Each invocation creates fresh external evidence under
`$env:LOCALAPPDATA\Temp\opencode`, with stage, source-inventory hash, actual exits
and captured-output hashes. SourceIntegrity checks bytes only; it is not test,
contract or runtime validation. Console uses the installed reviewed wrapper and
does not install dependencies.

Contracts/MemoryHTTP/PostgreSQL/Browser selections deliberately fail as
`not-implemented-no-runtime-evidence` without executing protected operations.
They must not emit a pending checklist labelled PASS. Complete corresponding
implementations before supplying actual operational commands. No `All` stage
silently skips them.

The remaining consolidated validation must cover real authenticated Memory HTTP,
PostgreSQL parity on a newly verified isolated task-owned target, source/contract
checks (both JSON Schema/OpenAPI), foreign enumeration/counts, escalation,
last-admin concurrency, identity/membership/session lifecycle, stale writes,
partial outcomes/receipts/reconciliation and Audit rollback/commit. Audit
capacity/headroom must be verified before protected effects. Never inject
fixtures into the retained Owner database. Browser acceptance must use restored
original journeys and exact UX corrections, not synthetic Pencil results.

No tests, validators, builds, Docker/runtime, SQL/migrations, dependency install,
staging, commit or push were executed by the assistant. Source hashing for this
inventory is not runtime validation. Unrelated work and accepted evidence remain
untouched.
