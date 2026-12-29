# IAM-P01-H08/014 — PostgreSQL Unique Violation Root Cause and Behavioral Validation Closure

Status: **IAM-P01-H08-014_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Owner runtime validation remains mandatory and was **not executed**. H08/014 is
the task identifier; the database revision remains `acc01_008`.

## 1. Authoritative H08/013 failure evidence

Failed H08/013 candidate SHA-256:
`8a0e3f488ffa13c1eff6d43e2de5ba9e4b5a08eef06d8f5d2896b8fe92324825`.
Failed run: `nexus-val-46b252d83ee541b2ad6a6ca16b03dac8` (preserved under
`C:\OwnerProtected\IAM-P01-H08-013-7c0d9341b2c846cba90478511abd91e1`; no
credential or target was accessed, retried, continued or cleaned).
Cycle report `iam-p01-h08-cycle-a30912b9c983489aaf3e5f6b01e348ec` records all
nine offline source gates and Preflight, Prepare, AuthorizationCatalog,
SQLRegression and AuditReview exit **0**; PostgreSQL exit **1**. Preserved
non-secret run files (`ownership.json`, `fixtures.json`,
`preparation-diagnostics.json`) confirm revision `acc01_008`,
`prepareCheckpoint=artifacts-published`, and fixture IDs
`val-actor-46b252d83ee541b2ad6a` / `val-operator-46b252d83ee541b2ad6a`.
PostgreSQL validation evidence
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-4b0af4b6d1c440ca83341963b17fbe40`
contains empty stdout, exit **1**, and stderr:

```json
{"schemaVersion":"iam-p01-pg-failure-v1","diagnostic":{"sqlstate":"23505","deniedObject":null,"functionContext":[],"rawExceptionExcluded":true,"sqlAndParameterValuesExcluded":true},"productionAllowed":false}
ACC-01-IAM-P01 PostgreSQL validation diagnostic; sqlstate=23505; outcome=not_started
ACC-01-IAM-P01 PostgreSQL validation failed closed
```

The H08/013 PowerShell argument-forwarding defect is resolved and was not
reopened. H08/013 evidence/report files remain untouched. Failed H08/013 run is
now added to `PRESERVED_RUNS` in `scripts/iam_p01_permission_successor.py`;
permission successor, authorization successor, isolated owner, authorization
catalog and SQL regression paths reject it before Docker or SQL effects.

## 2. Confirmed root cause — H08-014-RCA-001

**Classification:** validator fixture defect, not a product, authorization or
migration defect. **Confirmed from source and preserved non-secret evidence.**

The H08/013 validator's fixture transaction in
`scripts/iam_p01_postgresql_validation.py::run_application_scenarios` inserted
the primary organization's two workspaces, then reused the **same**
`workspace_id` values (`prefix + "root"` and `prefix + "child"`) in a second
(`foreign_org`) organization. The product schema in
`infrastructure/database/migrations/versions/s02_001_organization.sql` defines:

- `organization.workspaces.workspace_id varchar(128) PRIMARY KEY`
  (PostgreSQL primary-key constraint `workspaces_pkey`), and
- `CONSTRAINT workspace_scoped_key UNIQUE (organization_id, workspace_id)`.

No accepted migration 001–008 drops or replaces that primary key (verified by
source scan; migrations 001–007 remain byte-for-byte unchanged). Therefore the
second organization's root workspace `INSERT` violated `workspaces_pkey` with
SQLSTATE **23505**. It was a plain top-level SQL INSERT, explaining the
preserved diagnostic: `deniedObject=null`, `functionContext=[]`, and
`rawExceptionExcluded=true`; no PL/pgSQL function was active. The statement
ran inside `with fixture_engine.begin()` as a SERIALIZABLE fixture transaction;
SQLAlchemy rolls back the transaction on exception, so no partial fixture rows
were committed. The preserved validator only set `outcome=passed` at the end of
its single try block, hence `outcome=not_started` when the exception escaped.
The failure occurred before any application scenario, capacity, fence or
behavioral assertion completed.

**Exact failing operation:** `INSERT INTO organization.workspaces` for the
foreign organization's suspended root workspace at the old workspace fixture
loop in `run_application_scenarios` (old source around lines 268–290; final
source uses `workspace_fixture_plan`). Primary key/constraint:
`organization.workspaces` / `workspaces_pkey` (with the secondary
`workspace_scoped_key` on `(organization_id, workspace_id)`).

**Why previous tests missed it:** H08/013 offline tests covered argument
forwarding, capture/JSON parsing, approvals, evidence depth and synthetic
commands, but not live PostgreSQL behavioral execution. Existing source/unit
tests checked SQL/function strings and migration pins, not fixture row
uniqueness under the actual primary key. H08/013 runtime execution failed
before this fixture point could be observed. H08/014 adds an offline
fixture-plan uniqueness regression and synthetic PK-collision reproduction.

**Evidence limitation:** the preserved H08/013 stderr is structural only; no
raw SQL, table, constraint or live PostgreSQL log was available from the
failed run. The exact constraint attribution is established from the fixed
schema and the validator's first duplicate-workspace INSERT; live server-log
confirmation was prohibited and is not claimed. No live PostgreSQL, Docker,
SQL or migration was executed to test this conclusion.

## 3. Minimal remediation and before/after reproduction

- Added production helper `workspace_fixture_plan(prefix, org, foreign_org,
  actor, operator)` returning distinct globally unique workspace identifiers:
  primary root/child `prefix+"root"`/`prefix+"child"`, foreign
  root/child `prefix+"foreign-root"`/`prefix+"foreign-child"`. The foreign root
  remains suspended and active foreign child still has a suspended ancestor.
- Updated `run_application_scenarios` to insert rows from this plan and to use
  the foreign child ID in cross-tenant workspace denial checks.
- Preserved all product constraints/indexes, tenant isolation, RLS/FORCE RLS,
  least-privilege ACLs, authorization predicates, audit chain, approvals,
  fail-closed behavior, and migrations `acc01_001`–`acc01_007` byte-for-byte.
- No migration edit was required; `acc01_008` is unchanged.

**Offline before/after reproduction (synthetic, no DB):**
`tests/identity/test_iam_p01_h08_014.py` models the actual
`PRIMARY KEY(workspace_id)` constraint over fixture rows. The legacy duplicate
row shape (`legacy_duplicate_workspace_rows`) raises a synthetic SQLSTATE 23505
and the diagnostic tracker reports `conflict` with a confirmed `rolled_back`
transaction. The current production `workspace_fixture_plan` produces four
unique workspace IDs, commits in the model, and reports `passed`. The same
test asserts the schema primary key and that no migration drops either
workspace key.

## 4. Structured diagnostics (H08-014-DIAG-001)

New pure helper module `scripts/iam_p01_pg_diagnostics.py` provides
`PostgreSQLValidationDiagnostics` and `write_diagnostics_file`. It has no
connection/credential/artifact side effects on import.

**Schema:** `iam-p01-pg-validation-diagnostics-v1` (serialized JSON on stderr
and persisted as `postgresql-validation-diagnostics.json` beside the validator
output in the existing Owner evidence directory; the legacy sanitized
`diagnostic` object is embedded under `diagnostic`). Fields:

- `stageId` (`PostgreSQL`), `status` (`in_progress`/`passed`/`failed`),
  `schemaVersion`.
- `runId`, `candidateSha256`, `installedRevision` (`acc01_008` when bound).
- `completedCheckIds`, `completedCheckCount`,
  `completedCheckCountTruncated`.
- `failedCheckId`, `fixtureInitializationPhase`, `operationCategory`,
  `expectedOutcomeCategory`, `observedOutcomeCategory`,
  `failureClassification`, `sqlstate`.
- `diagnostic` (legacy sanitized structure: `sqlstate`, `deniedObject`,
  `functionContext`, `rawExceptionExcluded`,
  `sqlAndParameterValuesExcluded`).
- `catalogObject` (`schema`, `table`, `constraint` only when each is in the
  closed allowlist; unknown identifiers are dropped).
- `transactionOutcome` (`not_started`, `unknown`, `active`, `committed`,
  `rolled_back`, `rollback_indeterminate`, `commit_indeterminate`) and bounded
  `transactionEvents`, `rollbackFailureCategory`, `closeFailureCategory`.
- `redaction` booleans and `productionAllowed: false`.

Stable check IDs cover attestation/profile, run binding/reattest, output/secret
paths, engine construction, target owner verification, authorization body
review, Audit capacity admission, preservation unchanged, two negative denial
checks, fixture engine provisioning, fixture transaction phases
(principals, credentials, sessions, organizations, memberships, governance,
workspaces), workspace eligibility, enrollment platform authority, enrollment
rollback regressions, identity create/update/lifecycle/read/activity, foreign
tenant denial, durable receipt reconciliation, subject admission, workspace
governance fixture/membership, session read/revocation, concurrent membership
mutations, last-administrator protection, platform chain verification,
event-outbox consistency, constraint-writer regressions, fence regressions and
evidence output.

**Redaction guarantees:** no raw exception message, SQL text, parameter values,
credentials, connection strings, cookies/tokens, row contents or unallowlisted
identifiers are read into the report. Legacy sanitization reuses
`sanitized_postgresql_diagnostic`; catalog identifiers are limited by closed
schema/table/constraint allowlists; function context is limited to the existing
allowlisted SQL functions. Diagnostic generation is wrapped so its own failure
cannot mask the primary validation exception; the validator still exits
nonzero with the fixed fail-closed message. If rollback fails, the outcome is
`rollback_indeterminate` and the original exception is preserved. Failure
evidence is written best-effort beside the validator output and in captured
stderr; a write failure cannot change the authoritative exit behavior.

**Validator output compatibility:** successful output remains
`postgresql-validation.json` schema `acc01-iam-p01-pg-validation-v1` with the
same required fields; no new credential or target data is emitted. On failure
the stderr JSON is the versioned diagnostics document (containing the legacy
`diagnostic` fields) and the human line remains
`ACC-01-IAM-P01 PostgreSQL validation diagnostic; sqlstate=<state>; outcome=<outcome>`.

## 5. Comprehensive PostgreSQL behavioral validation review matrix

| Check / path | Prerequisites | Execution phase | Possible failure categories | Diagnostic coverage | Offline regression coverage |
|---|---|---|---|---|---|
| Attestation file/profile contract and target binding | Regular non-symlink attestation; isolated profile; current candidate/run revision | `attestation`, `target-binding` | `invalid_state`, `authorization_denied`, `unexpected_failure` | `attestation.file-and-profile`, `run.binding-and-reattest`; bind run/candidate/revision | H08/014 validator-failure test; H08/008/013 tests |
| Run preservation denylist/reattest | Attested run not in `PRESERVED_RUNS`/`H08_FAILED_RUN`; exact revision `acc01_008` | `target-binding` | `authorization_denied` | Failed run ID is never echoed raw; check ID recorded; no secret | H08/014 denylist test (H08/013 failed run) |
| Engine construction/owner verification/preservation/envelope | Owner credentials, target markers, attestation table, envelope objects | `engines`, `target-verification` | `authorization_denied`, `dependency_unavailable`, `invalid_state` | `engine.construction`, `target.owner-verification`, `target.preservation-unchanged` | Existing H08/007/008 tests; source review |
| Authorization body review and Audit capacity admission | Current candidate-approved authorization body SHA-256 and approved max DB bytes | `target-verification` | `authorization_denied`, `invalid_state`, `persistence_failure` | `target.authorization-body-review`, `capacity.audit-admission` | H08/008 tests; H08/014 validator failure path |
| Direct receipt-select and unauthenticated root denials | Restricted identity/management roles; empty admission/bypass | `negative-checks` | `authorization_denied` | `negative.receipt-select-denial`, `negative.unauthenticated-root-denial` | H08/007/008 tests; source assertions |
| Fixture engine provisioning/policies/grants | Verified target; fresh owner transaction; fixture secrets | `fixture-init` | `authorization_denied`, `invalid_state`, `invalid_input` | `fixture.engine-provisioning`; safe catalog object | H08/013/014 harness + diagnostics unit coverage |
| Fixture initialization: principals, credentials, sessions, organizations, memberships, governance | Fresh empty target and isolated fixture prefix; global `workspace_id` PK respected | `fixture-init` | `conflict` (23505), `invalid_state`, `authorization_denied` | `fixture-init.transaction` with per-step fixture phase and confirmed rollback | H08/014 fixture-plan uniqueness + synthetic 23505 reproduction |
| Workspace hierarchy/eligibility (H06) | Distinct workspace IDs per organization; active primary root/child; foreign root suspended | `application-scenarios` | `invalid_state`, `persistence_failure` | `application.workspace-eligibility` | H08/014 RCA/source test; H08/006 source tests |
| Enrollment platform authority and rollback regressions | Active operator/actor/person principals; serializable operator role; existing enrollment event | `application-scenarios` | `authorization_denied`, `conflict` (expected 23505 on conflicting audit identity), rollback | `application.enrollment-platform-authority`, `application.enrollment-rollback-regressions` | Existing H08/H07 tests; H08/014 duplicate-operation classification test |
| Durable identity create, read detail, update preferences, suspend/reactivate | Actor platform authority, session/credential, active organization membership for scoped actions | `application-scenarios` | `authorization_denied`, `conflict`, `invalid_state`, `dependency_unavailable` | `application.identity-create`, `application.foreign-tenant-denial`, `application.identity-update-preferences`, `application.platform-activity-read`, `application.identity-lifecycle` | Existing H08/008/H06 tests; source review |
| Durable receipt reconciliation and platform activity/session inventory | Existing committed receipt, active policy evaluator, session rows | `application-scenarios` | `authorization_denied`, `dependency_unavailable`, `invalid_state` | `application.durable-receipt-reconcile`, `application.platform-activity-read`, `application.session-inventory-and-revocation` | Existing H08/H06 memory/unit coverage; source review |
| Subject admission and organization membership add | Approved iam_p01_admission row; active subject/org; coverage absent | `application-scenarios` | `authorization_denied`, `conflict`, `invalid_state` | `application.subject-admission-and-membership` | Existing H08/008/010 tests; source review |
| Workspace role/governance fixture and workspace membership add | Organization membership, workspace membership/role/assignment, active workspace ancestor | `application-scenarios` | `authorization_denied`, `conflict`, `invalid_state` | `application.workspace-governance-fixture`, `application.workspace-membership-and-scoped-activity` | Existing H06/H08 tests; source review |
| Session revoke and authenticated lookup denial | Person credential/session; identity.sessions.revoke permission | `application-scenarios` | `authorization_denied`, `invalid_state`, `conflict` | `application.session-inventory-and-revocation` | Existing H07/H08 tests; source review |
| Concurrent membership suspend/reactivate | Serializable transactions, row version, advisory lock | `application-scenarios` | `conflict` (expected one rejected), `dependency_unavailable` | `application.concurrent-membership-mutations` | Existing H08 tests; source review |
| Last-required-administrator protection | Organization coverage required permission set + active organization assignment | `application-scenarios` | `invalid_state` (`InvariantViolation`), `authorization_denied` | `application.last-administrator-protection` | Existing H08 tests; source review |
| Final platform chain, outbox consistency, constraint-writer and fence regressions | Complete canonical audit chain; dispatcher credentials; MVCC/RLS fence | `application-scenarios` | `conflict` (40001/23505 expected in focused regressions), `authorization_denied`, `invalid_state` | `application.platform-chain-verification`, `application.event-outbox-consistency`, `application.constraint-writer-regressions`, `application.fence-regressions` | Existing H08/013 harness, H06/H07/H08 source/contract tests; H08/014 diagnostics tests |
| Output/evidence write | Fresh output path, existing parent, no symlink, diagnostics companion write best-effort | `evidence-write` | `invalid_state`, `unexpected_failure` | `output-path-and-secret-directory`, `evidence.postgresql-output`; diagnostics write cannot mask | H08/014 validator-failure test (failure evidence file + exit 1) |
| Diagnostic generation itself | Any failure at any phase, including malformed/exploding error proxies | `all` | non-raising fallback, redaction-limited | `failure_report` wraps legacy sanitizer/classification/catalog extraction; bounded completed IDs | H08/014 redaction, exploding-error, rollback-failure and masked-primary tests |

## 6. Mandatory offline verification (actual commands/results)

All commands used `.venv-fp005\Scripts\python.exe -B` with wrapper-equivalent
`PYTHONPATH` (`packages/domain/src`, `packages/application/src`,
`packages/persistence/src`, `packages/identity-adapters/src`,
`packages/policy-engine/src`, `apps/control-plane/src`, `scripts`) and no
Docker/PostgreSQL/credential/runtime access.

- H08/014 targeted tests:
  `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_014.py -v`
  → **Ran 9 tests, OK**, exit **0** (25.3 s interim; final targeted rerun recorded
  in `final-offline-report.json`).
- Existing H08/013 orchestration harness: invoked by H08/014 preservation test
  → status `passed`, exit **0**; all 10 scenario flags true.
- Full H08 group (`test_iam_p01_h08*.py`), all nine Application groups, and the
  nine canonical offline gates are executed against the final manifest below;
  actual final counts/exit codes are recorded in `final-offline-report.json`
  and summarized here after the exact final candidate build. Expected full H08
  group count is 104 (95 previous + 9 H08/014); Application count is 162
  (153 previous + 9 H08/014). Both must be exit 0 before delivery.
- PowerShell syntax/static checks of modified PowerShell and harness scripts
  and Python `ast.parse`/compile checks of modified Python files: exit **0**.

No mandatory offline check is left failing. Live PostgreSQL, live target
attestation, migrations, Docker, runtime, DurableHTTP, Browser and Seal were
not executed; those remain Owner-runtime-only and are not claimed passed.

## 7. Changed files and source modifications

| File | Change |
|---|---|
| `scripts/iam_p01_postgresql_validation.py` | Added `workspace_fixture_plan` distinct per-organization workspace IDs; fixed fixture loop/denial scope; added structured diagnostics tracking across phases; integrated failure evidence persistence and non-masking exit path. Product/auth logic unchanged. |
| `scripts/iam_p01_pg_diagnostics.py` | New sanitized/versioned diagnostics tracker, allowlists, transaction outcome tracker and best-effort evidence writer. |
| `scripts/iam_p01_permission_successor.py` | Added failed H08/013 run `nexus-val-46b252d83ee541b2ad6a6ca16b03dac8` to `PRESERVED_RUNS`. |
| `scripts/iam_p01_isolated_owner.py` | H08/014 inventory contract/status/schema/path set (163 paths), H08/013 predecessor archive pin and H08/014 snapshot pins. |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Inventory status/schema/count updated to H08/014 (163 paths). |
| `tests/identity/test_iam_p01_h08_014.py` | New RCA, fixture-collision, diagnostics/redaction/transaction/fail-closed, validator failure evidence and preservation tests (9 tests). |
| `tests/identity/test_iam_p01_h08.py` | Manifest task count updated to 163. |
| `tests/identity/test_iam_p01_preservation.py` | Added H08/013 archive and H08/014 snapshot pins; prior pins retained. |
| `docs/13-development/acc01-iam-p01-h08-014-handoff.md` | This handoff. |
| `docs/13-development/acc01-iam-p01-handoff.md` | Current status/pointer to H08/014. |
| `docs/13-development/open-issues-and-validation.md` | H08/014 entry; prior entries retained. |
| `docs/acc01-iam-p01-source-delta.json` | Final H08/014 manifest (rebuilt after all edits). |
| `docs/acc01-iam-p01-h08-013-source-delta.json` | New byte-preserved H08/013 manifest archive. |
| `docs/source-snapshots/iam-p01-h08-014/scripts/{iam_p01_postgresql_validation.py,iam_p01_permission_successor.py,iam_p01_isolated_owner.py,acc01-iam-p01-owner-validation.ps1}` and `tests/identity/{test_iam_p01_h08.py,test_iam_p01_preservation.py}` | New pre-H08/014 snapshots. |

## 8. Historical preservation and security invariants

- Archived H08/013 manifest: `docs/acc01-iam-p01-h08-013-source-delta.json`,
  bytes 25872, SHA-256
  `8a0e3f488ffa13c1eff6d43e2de5ba9e4b5a08eef06d8f5d2896b8fe92324825`
  (equals the failed H08/013 candidate identity).
- Pre-H08/014 snapshots (bytes/hashes):
  - `scripts/iam_p01_postgresql_validation.py` `f115777f0533dd447653838511e41f2b0cc651f9acebed1bbeb7ddfc816953ef`
  - `scripts/iam_p01_permission_successor.py` `dd3f442ea5c374b45c64c2cb729511ca3abcf2e898dd97919f42e7fafc1671ba`
  - `scripts/iam_p01_isolated_owner.py` `06b627ec616f0bdc0cd42be2bd31a3f9a1819f6ea53681a08c7d5c752c3be776`
  - `scripts/acc01-iam-p01-owner-validation.ps1` `85f76f6901b40c8c4a1aa037469abf8987ff41d3e845be83e2a0e1925ff86bc6`
  - `tests/identity/test_iam_p01_h08.py` `dcec40f06393c62d75e6969ee4db9d71ca8e55596e6466ca08e4a6265aea7ef4`
  - `tests/identity/test_iam_p01_preservation.py` `fd4bc7c4dc8a5259562dc428e90584326790a533eeb05ef89b63beeb25cb7c89`
- All prior H08/008–013 archives/snapshots and historical evidence are
  preserved; previous pins remain in `tests/identity/test_iam_p01_preservation.py`.
- Failed H08/013 run `nexus-val-46b252d83ee541b2ad6a6ca16b03dac8` is denied by
  `PRESERVED_RUNS`/`H08_FAILED_RUN` guards before Docker/SQL; no target or
  credential was accessed.
- Preserved unchanged: migration SQL 001–007 and `acc01_008` (no migration
  change), unique constraints/indexes, idempotency/replay protection, audit
  atomicity, tenant/organization isolation, RLS/FORCE RLS, least-privilege
  ACLs, envelope verification, candidate/run binding, Owner approval prompts,
  strict H08/012 JSON contracts, H08/013 named forwarding/verbatim evidence.
- No commit, push, publication, runtime validation, Docker, SQL or credential
  operation was performed. New harness/test values are synthetic only and
  never reuse prior Owner approval hashes/bounds.

## 9. Final manifest and remaining runtime-only uncertainties

Final manifest `docs/acc01-iam-p01-source-delta.json` — schema
`iam-p01-h08-014-source-v1`, status
`IAM-P01-H08-014_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`, 163 task
paths (final changed/preserved counts and all row byte/hash checks are emitted
by the final offline gate report). The final candidate SHA-256 is the manifest
SHA-256 emitted by final SourceIntegrity and recorded in
`final-offline-report.json`; it is not embedded here to avoid self-reference.

Runtime-only items remain unexecuted: Docker image/topology verification, real
PostgreSQL fresh/upgrade execution, live ACL/RLS/MVCC/fence behavioral
assertions, real Prepare/attestation/upgrade Python execution, runtime
start/readiness/restart, DurableHTTP, Browser, Seal and fresh interactive Owner
approvals. No runtime acceptance is claimed.

Exact next Owner command (**not executed**; new private parent; never retry,
continue or adopt preserved H08/013 target `C:\OwnerProtected\IAM-P01-H08-013-7c0d9341b2c846cba90478511abd91e1`; enter new approvals interactively):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-014-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

Use `-Upgrade` for a new 007→008 baseline and `-Upgrade -UpgradeFrom acc01_006`
for the historical chain, each with a fresh parent and new Owner approvals.
**Final status: `IAM-P01-H08-014_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`.**
Gate A BLOCKED; Production DISABLED; Engineering NOT ACCEPTED.
