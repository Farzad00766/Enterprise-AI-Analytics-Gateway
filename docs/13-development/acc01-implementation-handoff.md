# ACC-01-R01 implementation handoff — durable runtime and deployment

## Current disposition — 2026-12-19

**ACC-01_ENGINEERING_ACCEPTED; ACC-01_OWNER_RUNTIME_VALIDATED;
ACC-01_MEMBERSHIP_UPGRADE_VALIDATED; ACC-01_PENDING_GIT_PUBLICATION.**
[Bounded acceptance and reconciled evidence](acc01-owner-engineering-acceptance.md)
supersedes pending-source/runtime language below, which remains historical.
Validated candidate `6ac3da9064f4916c73393ba716cf3a85b9b7ca02c4645618e6d044975d25a1d9`
is preserved; publication changes are documentation-only. FP005 overall acceptance
is NOT_GRANTED; Gate A BLOCKED; Production DISABLED; ACC-01-UI_NOT_STARTED.

Status: **ACC-01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Source authoring is complete for the authorized ACC-01-R01 scope; all runtime
validation, dependency installation, builds, tests, Docker, database, migration,
application execution and Git operations remain **NOT_EXECUTED** and Owner-owned.
Gate A BLOCKED; Production DISABLED; FP005 overall acceptance NOT_GRANTED.
FP006–FP008 were not started. Historical migrations, historical evidence,
protected assertions and pre-existing Owner changes are preserved.

## Resolved blockers (source-level)

### ACC01-DB-001 — durable SQL ManagementStore and trusted issuer integration

- Additive runtime read/discovery capabilities are in
  `deployments/local/acc01/migrations/acc01_001_runtime_reads.sql` (outside the
  historical Alembic versions directory; the historical Alembic head remains
  `fp004_002`/`fp005_008`). No historical migration body, target verifier or
  protected assertion was edited.
- New fixed SECURITY DEFINER capabilities are owned by the existing NOLOGIN
  read roles/s02 owner:
  `organization.acc01_membership`, `governance.acc01_roles`,
  `organization.acc01_candidates`, `organization.acc01_organization`,
  `organization.acc01_workspace`, and `organization.acc01_read_lock`.
  All revoke PUBLIC execution; runtime `eaag_s03_identity` receives only the
  required narrow function EXECUTE grants, no table grants, no role membership
  and no private INVOKER primitive grant. Projection functions verify the
  session-bound digest, active membership and exact scoped read permission
  before returning a row. The lock capability checks session user and
  READ COMMITTED and takes identity, organization and governance SHARE locks in
  the fixed existing order.
- `packages/persistence/src/eaag_persistence/acc01_management.py` provides the
  concrete `PostgreSQLManagementStore` and `PostgreSQLManagementTransaction`
  implementing the existing `ManagementStore`/`ManagementTransaction` ports.
  Planning/read/action facts use the single authoritative SQL Identity
  transaction in READ COMMITTED mode; no permit is cached and no Memory state
  or fallback exists. `decide` uses the same captured transaction time as
  candidate assembly.
- Mutations do not use private read primitives as write shortcuts. Planning
  stages one closed business change and one canonical Audit intent; then the
  trusted issuer issues the existing bound approval and the existing
  `FP005ManagementComposition`/`FP005ManagementExecutor` atomic SERIALIZABLE
  execution boundary consumes approval and commits business + canonical Audit.
  `TrustedManagementIssuer` binds the host-configured distinct active human
  operator and initial administrator; no HTTP route, boolean GUC, owner
  credential or operator approval minting was added. The executor retains
  fail-closed rollback, invalidation, no-retry and unknown-commit handling.
- `packages/persistence/src/eaag_persistence/acc01_target.py` adds
  `DemoTargetVerifier` for the explicit task-owned demo profile
  (`127.0.0.1:55489`, `eaag_acc01_demo`, task/cluster attestation, revision
  `acc01_001`). Historical `FP005TargetVerifier` profiles and constants are
  untouched. `apps/control-plane/src/eaag_control_plane/acc01_postgresql.py`
  composes separate Identity, management-execution and operator engines with
  dedicated role endpoints, session advisory lock before the SERIALIZABLE
  snapshot, and fail-closed readiness. `acc01_runtime.py` provides interactive
  `bootstrap` and same-origin loopback `serve` commands using `ProductConsole`.
- `acc01_001` grants no direct tenant/Audit table privilege to runtime roles,
  preserves single Identity service, current session/revocation checks,
  tenant/workspace isolation, approval/actor separation and mandatory atomic
  Audit. It is additive, forward-only and not executed by the agent.

### ACC01-DEPLOY-001 — isolated Linux/Docker durable demo

- `tooling/requirements-acc01-linux.lock` and
  `tooling/requirements-acc01-migrations-linux.lock` pin CPython 3.12 glibc
  Linux x86_64 wheels with hashes, independent of the Windows-specific locks.
  Wheel hashes were read from PyPI release metadata during source authoring;
  installation and provenance remain Owner validation work.
- `deployments/local/acc01/Dockerfile` has explicit `console`, `runtime` and
  `migrator` stages, allowlisted copies (no repository-wide COPY, secrets,
  private fixtures or Studio), nonroot UID, hash-required binary-only Linux
  installs and separate migration dependencies.
- `deployments/local/acc01/compose.yaml` defaults to actual PostgreSQL + the
  durable application (no Memory app + unused database). It uses Linux host
  networking to preserve numeric-loopback Host/peer guards, loopback
  PostgreSQL `127.0.0.1:55489`, persistent `<task>_postgres_data` volume,
  read-only/nonroot/cap-dropped containers, external secret files, no automatic
  migration/bootstrap/reset and explicit `migrate`/`bootstrap` one-shot profiles.
  The app receives only runtime secret files; provisioner credentials are not
  mounted into it.
- `scripts/acc01_attest_target.py` verifies task-owned Compose project/container
  labels, running state, host networking, task volume, image digest reference
  and fresh cluster/database identity without mutating Docker or using provisioner
  credentials on the host. `scripts/acc01_migrate.py` verifies the manifest,
  historical source hashes, attestation and a strictly empty task-owned database,
  runs unchanged base migration wrappers plus unchanged hash-pinned FP005 SQL
  raw bodies through the accepted inventory, applies `acc01_001` and records
  `acc01_001` in the ledger in one transaction; it refuses adoption/reset and
  writes fresh external installation evidence.
- `scripts/acc01_durable_probe.py` exercises the running loopback HTTP runtime:
  product `/login` same-origin headers, login, platform/org/workspace action
  hints, create organization/default workspace, authorized server search,
  rename/stale-revision conflict, workspace rename/suspend/reactivate,
  organization suspend/reactivate/context hiding, owner-pair/foreign/missing
  selector denial, authority-header denial, duplicate-selector denial,
  logout/revoked-cookie denial and non-secret restart checkpoint.
  `resume`/`restart`/`recovered`/`unavailable` modes cover partial journey
  reconciliation, PostgreSQL outage fail-closed and state durability across
  restart. Probe authentication normalizes CRLF interactive input and validates
  the canonical Principal DTO and dual Set-Cookie contract. Every operation
  reports bounded step diagnostics (stable code/category, step/operation, HTTP
  method/static route template, expected/actual status, safe request correlation
  and completed/failed step summaries) plus fresh exclusive sanitized evidence
  JSON; raw bodies, secrets, tokens, cookies, connection strings and raw
  exceptions are never emitted. Valid checkpoints are never overwritten.
- `scripts/acc01-owner-validation.ps1` is the consolidated Owner workflow.
  Stages: `SourceContracts`, `MemoryHTTP`, `Console`, `Fresh`, `DurableHTTP`,
  `Restart`, `Continue`, and `All`. It refuses non-fresh projects/volumes/attestations,
  verifies ports 8765/55489 are free, derives the real cluster ID into an
  external-derived env file after attestation, preserves candidate delta hashes,
  records command identities/exit codes, and never removes resources or writes
  into historical reports. `SourceContracts` parses actual JUnit counts and the
  Foundation report, verifies candidate identity and writes
  `source-validation.json`; failure stops the workflow. `Fresh`/`Restart` are
  interactive where prompted passwords are required; passwords are never
  captured. `Continue` first runs SourceContracts, then verifies the exact
  existing task identity, PostgreSQL container/volume, attestation and guarded
  `install.json`; it verifies the deterministic application runtime fingerprint
  on both the image and running container, rebuilds/recreates only the task app
  when runtime build inputs differ (including old images without a label), skips
  unnecessary rebuild/recreate when the verified runtime matches, and does not
  rerun bootstrap unless the explicit `-RunBootstrap` switch is supplied. It
  runs the resumable DurableHTTP probe then Restart/outage validation, checks
  sanitized probe evidence schema/status/mode, and reports expected/actual
  runtime fingerprints plus image and container identities. Restart restores the
  verified task-owned PostgreSQL container even when a bounded outage assertion
  fails, and each probe invocation retains fresh sanitized evidence in the
  per-run report folder.
- Persistence/coordination failures use the bounded `eaag.acc01.runtime` logger
  through `packages/persistence/src/eaag_persistence/acc01_diagnostics.py`:
  only request correlation ID, stable operation/stage IDs, allowlisted category,
  safe SQLSTATE, transaction outcome and cleanup failure classification. Raw
  exceptions, secrets, SQL parameters, tokens, cookies, connection strings and
  sensitive values are never logged, and public HTTP errors stay canonical.
- `scripts/acc01_runtime_fingerprint.py` hashes only actual runtime/console build
  inputs from `deployments/local/acc01/Dockerfile`; probe scripts, tests, docs,
  evidence and candidate manifests are intentionally excluded so probe-only
  changes do not trigger app rebuilds. Docker builds inject the fingerprint as
  `NEXUS_RUNTIME_FINGERPRINT` and record it in the
  `eaag.acc01.runtime.fingerprint` image label.

### Bootstrap lifecycle and diagnostic correction (source only)

Owner evidence confirmed the principal-ID input correction but reported a
fail-closed failure reported at `application_shutdown` after password
confirmation. Source review confirmed `acc01_runtime.py` passed a bare
`PrincipalReference` to `LocalIdentityService.create_local`, which requires a
typed active `Principal`; after administrator bootstrap committed, the
synthetic issuer principal creation failed with `AttributeError` (unexpected
failure), and the `finally` block overwrote the original stage with
`application_shutdown`. The runtime now constructs the typed `Principal`,
captures primary failure stage/category before cleanup, reports primary and
secondary cleanup failures independently, captures sanitized post-failure
bootstrap state when obtainable, never prints success before cleanup succeeds,
and emits only stable code/stage/category/safe-sqlstate/state/cleanup tokens
(never raw exception messages, credentials, connection strings, secret contents,
configuration values, SQL parameters or tracebacks). Supported partial state
(initialized administrator with missing operator) resumes the missing operator;
inconsistent/unauthorized state remains rejected. No runtime result is claimed
until Owner reruns `SourceContracts` and the bounded `Continue` stage.

### Durable probe and remaining validation journey correction (source only)

Owner evidence confirmed bootstrap completion, application readiness and browser
authentication/UI access, while DurableHTTP failed after the interactive password
prompt with an opaque generic message. Source review of the probe authentication
path confirmed it called `getpass.getpass()` directly; CPython `fallback_getpass`
uses `_raw_input`, which strips only `\n` and can retain `\r` on Windows
redirected/fallback terminals (the same compatibility defect corrected for
bootstrap). Probe input now strips only terminal CR/LF, validates the canonical
login Principal response and HttpOnly/SameSite=Strict/Path=/api/v1 cookie
contract, and records bounded sanitized diagnostics and fresh exclusive evidence
for every step. Partial DurableHTTP continuation reconciles only task-bound
validation-owned resources in recognized states, rejects conflicts/duplicates,
skips completed mutations, preserves valid checkpoints and never deletes or
rewrites unrelated resources. `Continue` resumes DurableHTTP/Restart only after SourceContracts and candidate
identity verification and after verifying the running application runtime
fingerprint/image identity; outage restoration always attempts to restart the
verified task-owned PostgreSQL container on assertion failure. Runtime result
remains pending Owner execution.

### Remaining Owner blocker root-cause corrections (source only)

Owner evidence showed two remaining blockers after bootstrap succeeded:

- The eight `test_acc01_durable_probe.py` SourceContracts failures shared one
  defect: `SAFE_TOKEN` in `scripts/acc01_durable_probe.py` rejected dotted step
  IDs (`organization.rename.a`, `checkpoint.validate`, etc.), turning them into
  `unknown`. Step tokens now permit dots, hyphens and underscores while still
  rejecting unsafe text; assertions were not weakened.
- Durable organization creation returned HTTP 500 before any PostgreSQL SQL
  error. In `apps/control-plane/src/eaag_control_plane/acc01_postgresql.py`,
  `management_connection()` used SQLAlchemy `connection.exec_driver_sql()` for
  the session advisory lock under AUTOCOMMIT; SQLAlchemy autobegan a transaction
  locally, so the subsequent switch to SERIALIZABLE raised
  `InvalidRequestError` before the executor's factory/error boundary. The lock
  is now acquired through the raw DBAPI cursor while the connection is
  AUTOCOMMIT (no SQLAlchemy autobegin), followed by SERIALIZABLE configuration
  before return. Failure diagnostics and cleanup preserve the primary error;
  NullPool still discards the physical connection/session lock on every close
  path. Existing migrations and privileges are unchanged.
- `Continue` now verifies actual SourceContracts report status/candidate identity
  and runtime image/container fingerprints before resuming DurableHTTP, Restart
  and outage recovery; image rebuild/recreate is restricted to the task app and
  occurs only when runtime build inputs change. All checks remain Owner-executed;
  no tests, builds, Docker, database or runtime operations were executed by the
  authoring agent.

## Functional source capabilities

### Confirmed membership ACL correction — acc01_002 (Owner execution pending)

Owner read-only deployed evidence confirmed `eaag_s03_identity` lacks EXECUTE on
`organization.acc01_membership(text,text,text)`, while the Governance reader has
it. This matches the correlated `discovery_membership_projection` failure.
`acc01_002_membership_execute.sql` adds only that exact EXECUTE grant. The
wrapper remains SQL STABLE SECURITY DEFINER, owned by the non-login organization
reader with `search_path=pg_catalog`. Its reviewed invoker dependency validates
the digest shape and current session, active human principal/credential/session,
exact organization membership and independent workspace membership/owner pair.
It returns membership facts, not a Policy permit. Existing owning RLS policies
and subsequent current Policy evaluation remain unchanged.

Bounded adjacent inventory:

| Runtime connection | Capabilities | Existing authority |
|---|---|---|
| Identity `eaag_s03_identity` | `organization.acc01_read_lock()`, `acc01_candidates(text,text)`, `acc01_organization(text,text)`, `acc01_workspace(text,text,text)`, `governance.acc01_roles(text,text,text)` | Explicit acc01_001 grants; no additional grant needed |
| Identity `eaag_s03_identity` | `organization.acc01_membership(text,text,text)` | Confirmed missing; acc01_002 adds exact EXECUTE |
| Management `eaag_fp005_management` | Four `governance.fp005_execute_*` capabilities and session advisory lock | Existing accepted execution profile; atomic bound approval/business/Audit |
| Operator `eaag_fp005_operator` | `governance.fp005_issue_management_approval_bound` | Existing issuance-only grant; never supplied by HTTP |
| Dedicated runtime roles | `acc01_target.attestation()` | Existing explicit attestation grants |

No other source-confirmed missing ACL was found in that journey inventory.
Identity-owned authentication/Audit capabilities remain under their existing
accepted adapter; no new authority is granted to them.

Fresh install executes the preserved history, acc01_001, then acc01_002 and
records revision acc01_002. The existing installation path is explicitly
`Continue -UpgradeMembership`: source gates first, existing Docker/volume/
attestation/install checks, then an in-place atomic grant/ledger transaction.
It verifies numeric loopback, database marker, actual cluster/task, predecessor
or already-current ledger, exact wrapper body/owner/search path, safe runtime
role, no role memberships, no tenant-table grants and no PUBLIC execution.
It uses the installation advisory lock, bounded timeouts and ON_ERROR_STOP.
Repeating at acc01_002 verifies and reapplies the same idempotent grant; no
historical migration or bootstrap runs. Original install.json is preserved.
Post-commit readback writes fresh candidate-bound membership-upgrade.json,
then existing runtime fingerprint/rebuild/resume/restart/outage verification
continues. If post-commit evidence fails, do not infer database rollback.

Readiness now requires revision acc01_002 and the membership EXECUTE privilege.
42501 translation retains only sanitized SQLSTATE evidence. Read authorization
sets allowlisted operation context; read-stage transaction outcome is explicitly
unknown, not a claim that no transaction began. Canonical concealment is intact.

Owner-only existing-target command (no bootstrap switch):

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Continue -UpgradeMembership -TaskId 'acc01-7eab8fbbf0784d6ab757eddeca657a9d' -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
```

New source/fake-port tests cover exact grant, predecessor bytes, SQLSTATE,
upgrade guards/order, fresh-path inclusion and readiness. Existing real Memory
create/discovery and synthetic durable projection/Policy regressions remain.
The above Owner workflow is the actual PostgreSQL ACL/journey validation; no
source test is claimed as live grant, revocation, isolation or durability proof.
No tests/builds/Docker/database/migration/runtime operation was executed by the
agent. ACC-01-UI remains unstarted; production remains disabled.

### Durable discovery investigation — unresolved live failure

Owner evidence for `40e9b5a9441da84e6a72f887a7ca1fd6d2455516d024b5f7115534aa896aa951`
confirmed 352 SourceContracts passes, Foundation zero errors/warnings, matching
291-input runtime fingerprint, and two committed HTTP 201 organization responses.
Subsequent discovery returned 404. This is **not yet a confirmed Policy denial**:
`OrganizationHTTP.identity` maps both AuthorizationDenied and MissingReference
to canonical 404. Probe reconciliation and discovery both call
`discover_organizations` with urlencode(offset=0, limit=25, search=task-bound name),
the same cookie transport and no tenant authority headers. The host dispatches
the collection through per-row authorized discovery before search/pagination.
The SQL creation capability writes the selected subject's organization/default
workspace memberships, exact scoped roles/assignments and mandatory three-event
Audit in its transaction. No missing grant has been proven by the supplied evidence.

Added allowlisted, correlated read-stage failure diagnostics for candidate
projection, role projection/decoding, membership projection/binding, authorization
and hydration. These preserve original exceptions and canonical public errors;
no private values or SQL parameters are logged. A separate confirmed source defect
returned a tuple instead of CandidatePermissions for absent membership; it now
returns an empty typed candidate projection so Policy denies safely. This defect
is not claimed to explain the observed 404.

Evidence delivery is no longer counted as a journey step. `completed` and `passed`
both mean successfully passed journey steps; `attempted = passed + failed`,
and `total = attempted + skipped`. Console completedSteps and JSON completed
refer to the same snapshot. Failed evidence delivery still fails the command.

Owner procedure: retain the existing target, both organizations/workspaces,
credentials, attestation/install/checkpoint and all evidence. Run the existing
Continue command (never Fresh/All). Resume reconciles existing task-named fixtures
and must not duplicate them. This exercises the actual PostgreSQL create/discover,
default-workspace, owner-pair, rename/lifecycle, revocation, restart and outage
boundary, not merely mocked HTTP. If it fails again, preserve its fresh report and
the matching `eaag.acc01.runtime` application log records for the reported request
ID; the stage identifies the next bounded inspection. No database inspection or
additive migration is proposed before that evidence. Adapter/decoder/real-Policy
regressions use synthetic projection rows and are explicitly not PostgreSQL proof;
Memory create-to-discovery uses the real composed application. Owner rerun pending.
The discovery blocker remains OPEN; ACC-01-UI is not started.

### Final SourceContracts reconciliation (Owner rerun pending)

Owner reported candidate `dadb31a1afc7865c5e03d15f3fd499c69ae33ee6f66c4e2c0ee63e0c85f12324`:
348 passed, three failed, zero skipped; Foundation passed with zero errors/warnings
and 363 OpenAPI examples validated. Continue stopped before runtime modification.
The restart test now expects the specific persisted-organization mismatch code,
retaining its validation-assertion category and exact failed step. The commit
test reads SQLSTATE evidence from `ManagementExecutionOutcome.diagnostic`, not
an undeclared attribute on `DependencyUnavailable`, and checks indeterminate,
no-success/no-retry and independent cleanup records.
General diagnostic tokens admit lowercase dotted/hyphenated/underscored IDs and
canonical request UUIDs; actual logged operation/stage fields additionally use
closed allowlists and correlation accepts only canonical UUIDs. SQLSTATE remains
separately validated. Arbitrary syntax-valid strings cannot enter these fields.
No runtime, migration, privilege, fingerprint or Continue ordering changes were
made in this reconciliation; tests and Foundation rerun remain Owner-only.

Organization management through the actual HTTP runtime is wired to durable
PostgreSQL persistence: interactive initial bootstrap, Identity login/logout
and session validation, server-owned action availability, organization/default
workspace creation, bounded authorized discovery/search, resource read, rename
and settings updates, organization/workspace suspend/reactivate, revision
conflict handling, scope/owner-pair and revoked-session denial, canonical Audit
in the same atomic mutation transaction, same-origin built product console and
fail-closed dependency readiness. Existing Identity, Policy, Audit,
Organization ports, frontend components and OpenAPI action contract are reused.
No general membership/role/user administration or FP006 workflow was added.

## Changed files and security contracts

Exact paths, before/after byte counts and SHA-256, reasons, contracts and
`NOT_EXECUTED` declarations are in
[`docs/acc01-source-delta.json`](../acc01-source-delta.json). Key security
contracts affected:

- additive least-privilege SQL read/lock capabilities and demo target attestation;
- concrete SQL ManagementStore using existing bound approval/SERIALIZABLE
  execution and canonical Audit, with no fallback or cached permits;
- trusted issuer-host placement separate from mutation execution;
- Linux dependency locks, nonroot packaging, external secrets, loopback/host
  network topology, guarded fresh migration/install evidence;
- same-origin console serving and closed development management proxy (from the
  H05 source increment); no production activation or migration body rewrite.
- `scripts/check_import_boundaries.py` explicitly lists only the new ACC-01
  explicit composition-host/management-adapter module names while retaining all
  existing layer, foreign-context, dynamic-import and framework prohibitions.
  Host modules keep persistence/identity-adapter/SQLAlchemy imports lazy so
  import-only architecture checks load no database framework.

## Consolidated Owner validation

Single command after preparing fresh external task config/secrets and reviewed
image digests (see `deployments/local/acc01/README.md`):

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage All -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
```

Individual recovery stages:

```powershell
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage SourceContracts
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage MemoryHTTP
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Console
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Fresh -ConfigFile '<external config>'
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage DurableHTTP -ConfigFile '<external config>'
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Restart -ConfigFile '<external config>'
.\scripts\acc01-owner-validation.ps1 -OwnerRun -Stage Continue -TaskId '<existing task id>' -ConfigFile '<external config>' -Python '<Owner interpreter>'
```

`SourceContracts` runs new static/composition/console/deployment guards and
impacted security regressions plus Foundation with both JSON Schema and OpenAPI
requirements. `MemoryHTTP` covers Memory profile compatibility and existing
HTTP/Audit/identity regressions. `Console` runs accepted Node typecheck/test/build.
`Fresh` performs Compose build/start, attestation, guarded migration, interactive
bootstrap and app readiness. `DurableHTTP` runs the actual loopback HTTP journey
with isolation, stale/revoked denial and persisted audit-backed mutations.
`Restart` restarts the app, checks state durability, stops PostgreSQL to verify
fail-closed readiness/no Memory fallback, restarts PostgreSQL and verifies
recovery state. All command evidence is written to a fresh external
`%LOCALAPPDATA%\Temp\opencode\acc01-validation-<id>` folder plus the configured
external evidence directory. No command was executed by the authoring agent.

## A01–A55 traceability (no criterion promoted to PASS)

| Existing criteria | Source / pending Owner proof |
|---|---|
| A01–A02, A53–A55 | Baseline/preserved historical records; exact delta in `acc01-source-delta.json`; Owner Foundation/successor/architecture checks pending |
| A03–A06, A09–A18, A22–A25 | Existing domain/application/Policy behavior reused; SQL adapter and durable probe authored; Owner SQL/HTTP proof pending |
| A07, A19 | Server-authorized search/pagination in console and management service; durable probe checks server search; Owner proof pending |
| A08, A20–A21, A26–A34 | SQL membership/role/owner-pair/action facts, session digest and lock order; denied cross-scope/revoked/stale paths authored; Owner SQL proof pending |
| A35–A43 | Existing canonical Audit/approval/executor unchanged; atomic SQL execution and mandatory Audit rollback regressions included in Owner suites; no PASS inferred |
| A44 | Actual PostgreSQL persistence topology and restart/outage probe authored; Owner execution pending |
| A45 | Memory profile remains explicit compatibility only; Compose default is PostgreSQL; Owner restart evidence pending |
| A46 | Additive action endpoint/OpenAPI and same-origin console assets; Owner JSON Schema/OpenAPI/wire checks pending |
| A47–A51 | Console action visibility/search/states/proxy and product build authored; mocked-network tests are not live UI acceptance; Owner browser/console checks pending |
| A52 | Original independent FP004/capacity/security obligations retained; included regression scripts remain Owner-run, not skipped or accepted |

## Deferred noncritical items / limitations

- General user/membership/role/workspace-membership administration remains
  FP006 scope; creating an extra workspace does not auto-grant a workspace
  membership/role (accepted existing behavior), while the default workspace
  created with an organization is authorized and exercised.
- Reviewed Linux/Node/Python/PostgreSQL image digests are explicit Owner inputs
  in the external config; no unreviewed image tag/digest was invented.
- Lock files were populated from release metadata but not installed/downloaded
  by the authoring agent; Owner must verify provenance and build reproducibility.
- Browser visual/touch/accessibility/responsive acceptance and any production
  readiness remain NOT_EXECUTED/NOT_APPROVED. No operational acceptance is claimed.
- History report preservation, candidate delta hashing and protected-source
  constraints remain enforced; no Git staging/commit/push was performed.
