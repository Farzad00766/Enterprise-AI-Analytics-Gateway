# IAM-P01-H08/016 - PostgreSQL `subject_is_managed` Authorization Defect, Diagnostics and Failed-Stage Evidence

Status: **IAM-P01-H08-016_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Owner runtime validation remains mandatory and was **not executed**. H08/016 is
the task identifier; the database revision remains `acc01_008`.

## 1. Authoritative H08/015 failure evidence and limits

Failed H08/015 candidate SHA-256:
`f39cd291318d6214317d698a96b8ea9132cb3557764acae66f3cf4ce5d8cfa4b`.
Failed run: `nexus-val-16756fc1113e4ac29e41eb43fcb8fe90`, preserved under
`C:\OwnerProtected\IAM-P01-H08-015-e7c35e449b834a8caeceec6429cb63fd`; no
credential or target was accessed, retried, continued, adopted or cleaned.

Cycle report `iam-p01-h08-cycle-38390bba9c28472a9b4e3445034b6dfd` records all
nine offline source gates and Preflight, Prepare, AuthorizationCatalog,
SQLRegression and AuditReview exit **0**; PostgreSQL exit **1**. The PostgreSQL
stage entry recorded only `exitCode: 1`, demonstrating the separate failed-stage
evidence-tracking defect. PostgreSQL validation evidence
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-21f6f26cc9f2456ca2a24e04da85a8d3`
contains `postgresql-validation-diagnostics.json`, the runner `report.json`
(`status=failed`, `diagnostic=owner-check-failed`), exit **1**, fail-closed
stderr and the legacy misleading `outcome=not_started` summary line.

Preserved diagnostics report (`schemaVersion=iam-p01-pg-validation-diagnostics-v1`,
`stageId=PostgreSQL`, `installedRevision=acc01_008`):

- 19 completed checks: `attestation.file-and-profile`,
  `run.binding-and-reattest`, `output-path-and-secret-directory`,
  `engine.construction`, `target.owner-verification`,
  `target.authorization-body-review`, `capacity.audit-admission`,
  `target.preservation-unchanged`, `negative.receipt-select-denial`,
  `negative.unauthenticated-root-denial`, `fixture.engine-provisioning`,
  `application.bootstrap`, `fixture-init.transaction`,
  `application.workspace-eligibility`, `application.enrollment-platform-authority`,
  `application.enrollment-rollback-regressions`, `application.identity-create`,
  `application.foreign-tenant-denial`, `application.durable-receipt-reconcile`.
- Failed check: `application.identity-update-preferences`,
  `operationCategory=identity-mutation`, `expectedOutcomeCategory=accepted`,
  `observedOutcomeCategory=database-rejected`, `failureClassification=authorization_denied`,
  `sqlstate=42501`, `recoveredSqlstate=42501`, `catalogObject=null`,
  `diagnostic.sqlstate=42501`, `diagnostic.deniedObject=null`,
  `diagnostic.functionContext=[]`, `dependencyComponentId=eaag_persistence.repositories`,
  `contractId=owned-persistence`, `failureOriginLayer=persistence-translation`,
  `exceptionCategory=dbapi_error`, `translationCategory=authorization_denied`,
  `causeChain=[dbapi_error,driver_error,insufficient_privilege]`.
- `transactionEvents`: fixture-init transaction `active` then `committed`;
  `transactionOutcome=unknown` / `transactionOutcomeCertainty=indeterminate`
  describes the failed application check outside the fixture transaction
  wrapper. The legacy report did not split fixture and application outcomes.

Limits: the preserved report did not retain the raw server message or backend
stack; `deniedObject`/`functionContext` were empty because the legacy sanitizer
received the translated `AuthorizationDenied` instead of the raw `DBAPIError`.
The exact backend cause is established from the installed source/privilege
graph plus the preserved structural outcome, not from a live server log. No
live PostgreSQL plan, ACL/RLS execution, runtime, Docker or preserved target was
touched.

## 2. Confirmed root cause - H08-016-RCA-001

Execution graph for the failed scenario:

1. `IdentityManagement.execute` (`application.identity.management`) dispatches
   `identity.update` through `PostgreSQLIdentityManagementStore`.
2. The store calls `SELECT governance.iam_p01_execute(...)` through
   `database_call`; `governance.iam_p01_execute` is `SECURITY DEFINER`,
   `search_path=pg_catalog`, owner `eaag_s02_owner`.
3. The command path executes `UPDATE identity.principals SET display_name,
   locale, business_timezone, version ...` as `eaag_s02_owner`.
4. `identity.principals` has a `BEFORE UPDATE` trigger `managed_principal_guard`
   calling `identity.managed_disable_guard()`; that function is
   `SECURITY INVOKER` and evaluates
   `IF NEW.status IS DISTINCT FROM OLD.status AND current_user<>'eaag_s041_identity_cap'
   AND governance.subject_is_managed(OLD.principal_id) THEN RAISE ... 42501`.
5. `governance.subject_is_managed(text)` is owned by
   `eaag_s041_governance_cap` (`SECURITY DEFINER`, `STABLE`,
   `search_path=pg_catalog`). Its EXECUTE ACL granted only
   `eaag_s03_identity` and `eaag_s041_identity_cap`; `eaag_s02_owner` lacked
   EXECUTE.
6. PostgreSQL can evaluate the function expression in the trigger/PLpgSQL
   condition without guaranteeing the assumed left-to-right short-circuit when
   `NEW.status` is unchanged. The profile update therefore raised
   `SQLSTATE 42501` (`permission denied for function subject_is_managed`).
7. `database_call` translated the raw `DBAPIError` with `raise ... from None`,
   preserving only old generic metadata; the legacy sanitizer saw the
   translated `AuthorizationDenied` (no `.orig`/`.diag`), losing the raw denied
   object and function context.
8. `AuthorizationCatalog`/the old H08 construction did not model this implicit
   trigger-expression EXECUTE dependency. Historical
   `docs/acc01-iam-p01-h08-constraint-closure-matrix.json` row
   `H08-IMPLICIT-014` assumed root profile update short-circuits the guard; that
   assumption is incorrect and is preserved as historical evidence rather than
   rewritten. No other update-specific ungranted function was found in the
   source graph; successful create/reconcile and catalog evidence ruled out the
   other `42501` branches (validators, session projections, RLS, Audit/receipts).

### Privilege and predicate matrix

| Object / path | Owner / security | Predicate / requirement | Before H08/016 | H08/016 result |
|---|---|---|---|---|
| `governance.subject_is_managed(text)` | `eaag_s041_governance_cap`, `SECURITY DEFINER`, `STABLE`, `search_path=pg_catalog`; PUBLIC revoked | Data-free coverage projection; callable by invoking role of `identity.managed_disable_guard()` | EXECUTE only `eaag_s03_identity`, `eaag_s041_identity_cap` | Adds exact EXECUTE to `eaag_s02_owner`; no PUBLIC/runtime/table grant |
| `identity.managed_disable_guard()` | `SECURITY INVOKER`, BEFORE UPDATE trigger on `identity.principals`; PUBLIC revoked | Status change to managed subject requires capability; profile-only update can still evaluate projection due planner/PLpgSQL expression order | Guard itself intact; nested projection failed as root | Predicate, owner, trigger and `42501` guard unchanged; profile update can evaluate projection as root |
| `identity.principals` | `eaag_s02_owner`; existing RLS enabled/forced; existing table/column grants | `UPDATE` display name/locale/timezone/version/status; CHECKs invoke `valid_identifier`/`valid_timezone` | Existing root UPDATE; no new table grant | No new table/column/RLS change; unchanged identity/tenant predicates |
| `governance.iam_p01_execute(text,jsonb,jsonb,jsonb,text)` | `eaag_s02_owner`, `SECURITY DEFINER`, `search_path=pg_catalog`; PUBLIC revoked | Command/scope/receipt/Audit binding; H08/015 corrected preferences expression | H08/015 parenthesized expression retained | Unchanged from H08/015; only independent `subject_is_managed` dependency repaired |
| `organization.valid_identifier(text)`, `organization.valid_timezone(text)` | Existing invoker helper owners; data-free strict predicates | Root/capability/identity CHECK evaluation | Existing 008 grants | Unchanged; no widening |
| `identity.context_session(text)`, `identity.iam_p01_authenticate(text)` | `eaag_s02_owner`, `eaag_s051_identity_read` owners | Session/scope projections consumed by root-owned participants | Existing 008 grants to root | Unchanged |
| Direct root lifecycle for managed subject | Same invoker trigger and capability role | `status` change by non-capability with managed subject must raise `42501`; capability path retains `current_user='eaag_s041_identity_cap'` semantics | Guard denied root/other direct managed status mutation | Still denied; existing capability grant/lifecycle behavior unchanged |
| `PUBLIC` / runtime logins (`eaag_s03_identity`, `eaag_fp005_management`, `eaag_fp005_operator`, audit roles) | Least privilege | Must not gain `subject_is_managed` EXECUTE, table grants, BYPASSRLS or broad grant | No runtime grant | Still no runtime/PUBLIC/table grant; exact only to `eaag_s02_owner` |

### Authorization regressions (offline)

Before/after synthetic model in `test_iam_p01_h08_016.py`:

- Without the root grant, planner-evaluated invoker guard fails the managed
  subject profile update with `42501` and version remains 1 (reproduces the
  H08/015 structural failure).
- With the exact grant, the profile update succeeds (version 2, `fa` /
  `Asia/Tehran`) despite evaluating the managed projection.
- Direct root managed status change still fails with `42501`; capability role
  retains its existing allowed transition; `eaag_fp005_management` and PUBLIC
  do not gain EXECUTE. Existing `eaag_s03_identity`/`eaag_s041_identity_cap`
  grants remain unchanged.
- H08/015 behavior harness remains passing (synthetic contract-faithful
  boundary, 25 tests), including create/update/lifecycle/session/receipt and
  redaction cases.

## 3. Minimal remediation and preservation

`deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql`
(current SHA-256 `75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f`):

- Adds exactly:
  `GRANT EXECUTE ON FUNCTION governance.subject_is_managed(text) TO eaag_s02_owner;`
  with explanatory comment only; no `GRANT ALL`, no PUBLIC, no runtime login,
  no table/schema broadening, no `ALTER FUNCTION`/owner change.
- Adds postconditions requiring
  `has_function_privilege('eaag_s02_owner','governance.subject_is_managed(text)','EXECUTE')`
  and no PUBLIC EXECUTE on that function via `aclexplode`.
- Keeps the H08/015 `CREATE OR REPLACE FUNCTION governance.iam_p01_execute`
  parenthesized preferences expression, owner, ACL, `search_path` and all other
  bodies intact.
- Updates the 008 SHA-256 pins in
  `deployments/local/acc01/iam-p01-authorization-sources.json` and
  `deployments/local/acc01/migration-sources.json`.
- `scripts/iam_p01_authorization_contracts.py` source validation requires the
  exact root grant and postcondition and rejects PUBLIC/`GRANT ALL`/schema-wide
  broadening. `scripts/iam_p01_isolated_owner.py` and
  `scripts/acc01-iam-p01-owner-validation.ps1` bind the new 016 manifest
  schema/status/count (202 paths) and predecessor archive.
- `acc01_001`-`acc01_007` remain byte-for-byte unchanged; in particular
  `acc01_006` remains
  `62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1`.
  No RLS/FORCE RLS, tenant predicate, Audit/outbox atomicity, receipt/idempotency,
  credential/secret handling or authorization-denial outcome was relaxed.

## 4. Diagnostics and failed-stage evidence fixes

- `packages/persistence/src/eaag_persistence/acc01_diagnostics.py` now owns
  shared closed allowlists/helpers for allowlisted denied objects, function
  contexts, authorization boundary IDs, rejection categories, origin
  certainty/evidence source, effective role category (only when a closed
  allowlisted value is supplied) and transaction outcome safety. Raw messages,
  SQL text, bind parameters, rows, credentials and connection strings are never
  emitted.
- `packages/persistence/src/eaag_persistence/repositories.py::database_call`
  attaches `exception.authorization_diagnostic` from the raw driver error before
  translation while preserving the exact legacy `exception.diagnostic` shape,
  public exception type/message, `from None` and fail-closed behavior.
- `scripts/iam_p01_preparation.py::sanitized_postgresql_diagnostic` delegates to
  the shared sanitizer so translated errors recover raw-derived denied object
  and function context (including `governance.subject_is_managed` and
  `identity.managed_disable_guard`) through closed allowlists.
- `scripts/iam_p01_pg_diagnostics.py` keeps schema
  `iam-p01-pg-validation-diagnostics-v1` and compatible H08/014/015 fields,
  adding top-level `deniedObject`, `functionContext`, `authorizationBoundaryId`,
  `rejectionCategory`, `failureOriginCertainty`, `failureOriginEvidence`,
  `effectiveRoleCategory`, and split
  `fixtureTransactionOutcome`/`fixtureTransactionOutcomeConfirmed` vs
  `applicationTransactionOutcome`/`applicationTransactionOutcomeConfirmed`,
  `transactionOutcomeScope` and scoped `transactionEvents`. Legacy
  `transactionOutcome` remains for compatibility. `failure_report` fail-safely
  re-validates untrusted metadata and cannot mask primary failures.
- `scripts/iam_p01_postgresql_validation.py` failure stderr now reports
  `outcome=failed` instead of stale `not_started` (legacy long SQL lines retain
  readable single-line strings under a file-level `E501` noqa; behavior/SQL
  strings unchanged).
- PowerShell evidence tracking:
  - `scripts/iam-p01-output-contract.ps1` validates approved temp evidence
    roots, computes report/diagnostic SHA-256 and presence, attaches safe
    evidence fields to failure exceptions while preserving exact error messages.
  - `scripts/iam-p01-isolated-owner.ps1` catches failed runner stages, writes
    `stage-failure-evidence.json` journal entries (closed schema
    `iam-p01-h08-failed-stage-evidence-journal-v1`) and emits one structured
    human-readable `Stage failure evidence: {...}` stderr marker; stdout stays
    reserved for the strict single JSON document/evidence contract and the
    process remains nonzero.
  - `scripts/iam-p01-h08-owner.ps1` records `evidenceDirectory`,
    `reportSha256`, `reportPresent`, `diagnosticsPath`, `diagnosticsSha256`,
    `diagnosticsPresent`, `diagnosticsExpected`, `evidenceMissing` and exit code
    on cycle stage entries for success and failure, including source gates and
    failed runner stages; failed authorization catalog diagnostics are captured
    before throw. `scripts/acc01-iam-p01-owner-validation.ps1` records
    `evidenceDirectory` and PostgreSQL diagnostic metadata in its fail-closed
    report.
  - Synthetic subprocess tests verify failure evidence hashes/path propagation,
    explicit missing evidence, isolated-owner journal/marker, nonzero exit, no
    stdout contamination, and unchanged existing H08/013 harness behavior.

## 5. Downstream behavioral review matrix

The H08/015 downstream review covered every check after
`application.identity-update-preferences`; H08/016 adds the confirmed
authorization root cause and rechecks that the narrow grant touches no RLS,
policy, table grant, lifecycle, Audit, receipt or transaction rule. No
additional confirmed defect was found; no speculative change was made.

| Check/path | Reviewed dependencies/invariants | H08/016 finding / offline coverage |
|---|---|---|
| `application.identity-update-preferences` | `iam_p01_execute` root SQL -> principal UPDATE -> invoker trigger -> `subject_is_managed` EXECUTE; H08/015 preferences expression; receipt/Audit atomicity | Confirmed RCA fixed by exact root grant + postcondition; synthetic regression before fails `42501`, after succeeds version 2 and preserves guard denial; H08/015 behavior tests remain passing |
| `application.platform-activity-read` | `identity.iam_p01_read` -> `audit.iam_p01_activity`, scoped RLS/allowlist, event visibility | No additional defect; H08/015 tests and source review remain passing; live RLS visibility still runtime-only |
| `application.identity-lifecycle` | `identity.iam_p01_lifecycle` capability, column grants, `coordinated_writer_guard`, self-lockout | No additional defect; narrow grant does not alter capability lifecycle; synthetic guard model confirms capability path and root denial |
| `application.subject-admission-and-membership` | `governance.iam_p01_admit_subject`, scoped head/append, admission consume, org membership/Audit/outbox | No additional defect; unchanged SQL/ACL paths |
| `application.workspace-governance-fixture` / `workspace-membership-and-scoped-activity` | Fixture grants, workspace/role/assignment triggers, serialized readiness, cross-tenant denial | No additional defect; no schema/grant change outside exact subject function |
| `application.session-inventory-and-revocation` | Session INSERT fixture, `identity.iam_p01_read`, session revoke revision/idempotency | No additional defect; fixtures/grants unchanged |
| `application.concurrent-membership-mutations` | SERIALIZABLE transaction, advisory lock, version compare, `40001`/`23505` translation | No additional defect; conflict/rollback translation unchanged |
| `application.last-administrator-protection` | Coverage trigger/`iam_p01_assert_coverage`, `23514` rollback | No additional defect; audit failure/rollback tests preserve |
| `application.platform-chain-verification` | `iam_p01_append_platform`/`append_scoped`, chain state, digest equivalence | No additional defect; H08/014 AuditReview evidence and source unchanged |
| `application.event-outbox-consistency` | Atomic Audit event/outbox append, RLS/capacity | No additional defect |
| `application.constraint-writer-regressions` | `eaag_s03_identity` grants, `valid_identifier`/`valid_timezone`, unchanged timezone CHECK | No additional defect; 008 helper grants preserved |
| `application.fence-regressions` | 008 fence table/trigger/status serializable functions, ownership, `40001`/`42501` | No additional defect; source/policy/contract tests pass |

Runtime-only behavior (actual PostgreSQL planner/evaluation, ACL/RLS
enforcement, MVCC locks, server error text, Audit chain/outbox atomicity,
durable receipt reconciliation, process restart) remains unexecuted and is not
claimed verified; offline models prove only the synthetic contract boundaries.

## 6. Owner-operated targeted PostgreSQL integration harness (implemented, not live-executed here)

`scripts/iam_p01_h08_live_harness.py` is genuinely live-executable in
Owner-run mode; it is not only a static design or compatibility checker. It
has three modes:

- `--static-only`: offline compatibility/pin/denylist check only
  (`liveExecuted=false`, no driver import on static path).
- `--owner-run --scenario-set targeted` (default): executes the focused live
  PostgreSQL integration journey against an already prepared **fresh**
  `acc01_008` isolated target, without HTTP, Browser, runtime startup/restart or
  Docker mutation. It requires explicit fresh Owner approvals and delegates no
  judgment to static models.
- `--owner-run --scenario-set full`: delegates to the existing full audited
  `scripts/iam_p01_postgresql_validation.py` on a fresh isolated target.

Targeted live execution uses `nexus_validation_owner`,
`eaag_fp005_management`, `eaag_s03_identity`, `eaag_fp005_operator` credentials
(reading secrets only in memory; never printing or passing them as arguments),
provisions validation-only coordination fixtures through the existing audited
`fixture_engines`, and exercises actual production services
(`IdentityManagement`, `PostgreSQLIdentityManagementStore`,
`ReferenceEvaluator`, `Argon2Passwords`, `OpaqueTokens`) and live SQL
functions/triggers/RLS/ACL. It explicitly covers:

1. Identity creation (`identity.create`) through the production management
   service and durable receipt/Audit/outbox consistency.
2. Identity preferences update (`identity.update` with `fa` /
   `Asia/Tehran`) through the production service.
3. Actual `identity.managed_principal_guard` trigger on
   `identity.principals`: catalog checks prove enabled BEFORE UPDATE trigger,
   `SECURITY INVOKER`, `search_path=pg_catalog` and preserved predicate
   referencing `governance.subject_is_managed(OLD.principal_id)`; the fixture
   makes the subject managed (active organization membership plus coordinated
   coverage), verifies `governance.subject_is_managed` returns true, and the
   real profile UPDATE succeeds.
4. `governance.subject_is_managed` execution under the intended effective role:
   verifies `governance.iam_p01_execute` is `SECURITY DEFINER` owner
   `eaag_s02_owner`; `governance.subject_is_managed` owner/SECURITY/runtime
   flags; root EXECUTE granted; `eaag_s03_identity` and
   `eaag_s041_identity_cap` existing grants; management/operator/PUBLIC no
   EXECUTE; actual product update traverses the invoker trigger and projection.
5. Positive authorization: platform authority enrollment plus authorized
   create/update and org-scoped manage permission.
6. Negative authorization: low-privilege person session `identity.update`
   denied with no mutation/receipt and one denied Audit/outbox event; direct
   `eaag_s03_identity` managed status update raises actual trigger `42501`
   (`coordinated Identity path required`) inside a rolled-back transaction
   with unchanged state/Audit/receipts.
7. Cross-tenant denial: foreign organization, foreign workspace and ungranted
   same-org workspace `membership.add` attempts denied; authority/membership/
   assignment counts unchanged; three denied Audit/outbox events recorded; no
   receipts.
8. Audit and receipt consistency: durable receipt rows match action/scope/
   principal/version/fingerprint; create/update Audit events each have an
   outbox row; durable create/update reconciliation works; no orphan events.
9. Transaction atomicity: a real last-required-administrator
   `membership.revoke` updates membership then fails coverage with
   `InvariantViolation`; transaction rollback preserves original membership
   status/version, Audit/outbox counts and receipts (no partial mutation or
   receipt).
10. Final canonical platform Audit chain verification and event/outbox
    completeness check.

The targeted target is refused if it is a preserved/failed run, not the current
candidate manifest, wrong revision/image, not prepared, already has a
`targeted-integration-attempt.json` marker, or has stale output/diagnostics
paths. The marker is created before fixture mutations; a failed run is
preserved and cannot be silently retried/adopted on the same target. The
harness writes no real credentials or raw SQL/messages into evidence.

### Exact Owner-operated reusable runner commands (not executed by this offline task)

The Owner execution procedure is the reusable PowerShell runner
`scripts/iam-p01-h08-targeted-owner.ps1`; do not replace it with manual stage
orchestration. It reuses the existing output-contract helpers and production
orchestration stages, verifies the exact candidate manifest (strict JSON and
source-integrity helper) before Docker/PostgreSQL effects, runs all mandatory
source gates, validates the pinned local image, creates a fresh isolated parent,
prepares a fresh `acc01_008` target through the actual migration chain, preserves
AuthorizationCatalog/SQLRegression predicates with verbatim evidence writing,
requires fresh interactive Owner approvals, runs the targeted PostgreSQL
harness, validates the exact nine scenario identifiers/diagnostics invariants,
registers evidence on success and failure, preserves authoritative nonzero exit
codes and never retries, adopts, cleans or reuses the targeted target.

One exact Owner-operated targeted validation command (new fresh parent path;
interactive fresh approval prompts; no HTTP, Browser, runtime start or Seal):

```powershell
pwsh -NoProfile -File .\scripts\iam-p01-h08-targeted-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-016-targeted-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
```

The runner prints `Evidence: <temporary-approved-evidence-directory>` and
returns nonzero on failure. It prompts for the exact independently reviewed
authorization body-set SHA-256, installed Audit body SHA-256 and explicit
database-size bound after AuditReview; blank or mismatched approvals fail
closed without invoking the targeted harness. The fresh private parent must be
a new direct child of `C:\OwnerProtected`; the runner creates it and refuses
reuse. On failure or success the target, run directory and evidence directory
are preserved; do not retry, adopt, continue or clean a failed target.

One exact subsequent full Owner validation command (must use a **separate fresh
parent/target** and new approvals; never reuse the targeted target):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-016-full-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

For historical upgrade validation use a new fresh parent with `-Upgrade` and
`-UpgradeFrom acc01_006|acc01_007`; never reuse any parent, target or prior
approval. The optional offline source-only diagnostic remains:

```powershell
pwsh -NoProfile -File .\scripts\iam-p01-h08-owner.ps1 -OwnerRun -SourceGatesOnly
```

The targeted runner itself validates the candidate manifest before any Docker
or PostgreSQL effect and executes the mandatory source gates, so the offline
source-only command is optional when using the targeted runner command above.
The harness can execute these targeted PostgreSQL checks independently of HTTP,
Browser, runtime startup/restart and Seal. A subsequent full Owner validation
requires a **separate fresh target** (new `PrivateParent` and new interactive
approvals), because targeted execution intentionally mutates the disposable
target with synthetic fixtures/grants/Audit events and records a non-retryable
attempt marker; targeted evidence is not sealed external full-cycle evidence.

### Expected evidence, predicates, failures and preservation rules

- On success, `$evidenceDirectory` contains:
  - `targeted-postgresql-integration.json` with schema
    `iam-p01-h08-targeted-postgresql-integration-v1`, `status=passed`,
    `liveExecuted=true`, `productionAllowed=false`,
    `engineeringAcceptanceGranted=false`, `runtimeAcceptanceGranted=false`,
    `httpOrBrowserRequired=false`, `fullRuntimeStarted=false`,
    `fullOwnerValidationSubstituted=false`, all nine `targetedScenarios`
    booleans true, `catalogFacts`, `capacityAdmission`, completed scenario IDs
    and run/candidate/revision binding.
  - `postgresql-validation-diagnostics.json` with schema
    `iam-p01-pg-validation-diagnostics-v1`, `status=passed`,
    `completedCheckCount=20`, all targeted check IDs, split fixture/
    application transaction outcomes, and redaction flags true.
- The run directory contains the standard prepared artifacts
  (`ownership.json`, `attestation.json`, `fixtures.json`,
  `preparation-diagnostics.json`, `authorization-catalog-diagnostics.json`,
  `authorization-contracts.json`, `permission-validation.json`,
  `audit-review.json`) plus `targeted-integration-attempt.json` written before
  mutations. Credentials under `credentials/` are never copied into evidence.
- Success predicates: exit code 0; both evidence files present and regular;
  report schema/status/live flag/candidate/run/revision match; every targeted
  scenario boolean true; diagnostics status passed with all checks; no raw
  secrets/SQL/parameters. The command block checks these and throws otherwise.
- Failure diagnostics: nonzero exit; primary evidence JSON is not written (same
  fail-closed output rule as the full validator); sibling sanitized
  `postgresql-validation-diagnostics.json` records `status=failed`, stable
  failed check ID/scenario, SQLSTATE/category, authority metadata and redaction
  flags; stderr receives one sanitized diagnostic JSON document and the
  fail-closed message. No raw exception/SQL/secret is emitted.
- Preservation rules on success or failure: preserve the isolated target
  resources, run directory, `targeted-integration-attempt.json`,
  `evidenceDirectory` and diagnostics; never retry, adopt, continue, or clean
  a failed target; never reuse the targeted target for full validation; never
  use a preserved/previous-owner target or Production port/database. Cleanup
  is a separate deliberate Owner action only after evidence preservation (see
  existing `iam-p01-isolated-owner.ps1 -Stage Cleanup`); it is not automatic.
- Scenario registry distinguishes `live-required` checks from
  `offline-modeled-contract-plus-live-required` scenarios. Offline models cover
  source/contract state-machine, authorization fixtures, diagnostics/redaction
  and PowerShell evidence propagation; actual PostgreSQL planner/trigger
  evaluation, ACL/RLS enforcement, MVCC/locks, Audit/outbox chain atomicity,
  durable receipt reconciliation and restart behavior require live execution.
- H08/016 live execution status: **not executed** (Docker/SQL/credentials are
  prohibited in this task); source implementation and offline static tests are
  complete pending Owner execution.

## 7. Offline verification (executed commands and results)

Commands use `.venv-fp005\Scripts\python.exe -B` with `PYTHONPATH` containing
`packages/domain/src`, `packages/application/src`, `packages/persistence/src`,
`packages/identity-adapters/src`, `packages/policy-engine/src`,
`apps/control-plane/src`, `scripts`; no Docker, live SQL, runtime, browser,
credentials or preserved targets were used.

- Targeted H08/016 tests:
  `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_016.py -v`
  - **Ran 17 tests, OK**, exit **0** (including the actual
  `scripts/iam-p01-h08-targeted-owner.ps1` synthetic subprocess harness).
- Targeted H08/015 regression:
  `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_015.py -v`
  - **Ran 25 tests, OK**, exit **0**.
- Targeted H08/014 regression:
  `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_014.py -v`
  - **Ran 9 tests, OK**, exit **0**.
- Existing H08/013 orchestration harness:
  `pwsh -NoProfile -File tests/identity/iam_p01_h08_013_orchestration_harness.ps1`
  - status `passed`, exit **0**.
- Full H08 group (`test_iam_p01_h08*.py`): **Ran 146 tests, OK**, exit **0**
  (including 25 H08/015, 9 H08/014 and 17 new H08/016 tests).
- All nine Application groups (`test_iam_p01_directory.py`,
  `test_iam_p01_management.py`, `test_iam_p01_audit.py`,
  `test_iam_p01_postgresql_boundary.py`, `test_iam_p01_isolated_owner.py`,
  `test_iam_p01_h06.py`, `test_iam_p01_prepare_diagnostic.py`,
  `test_iam_p01_h07.py`, `test_iam_p01_h08*.py`): **204 tests**, exit **0**
  (H08 group 146; remaining eight groups 58).
- All nine canonical offline gates (`SourceIntegrity`, `Preservation`,
  `Application`, `Boundaries`, `Contracts`, `MemoryHTTP`, `Domain`, `Console`,
  `AuthorizationContracts`) exit **0** against the final manifest; evidence
  directories and hashes are recorded in
  `final-offline-report.json` in the final evidence directory.
- Python syntax AST parse check of the 12 modified/new Python files and
  PowerShell parser syntax check of the modified IAM PowerShell files plus
  H08/013 harness: exit **0**. Actual Ruff `0.12.0` from
  `.venv-fp005\Scripts\ruff.exe` check on all 12 modified/new Python files:
  **All checks passed!**, exit **0** (final report records command/output;
  legacy long SQL lines in `iam_p01_postgresql_validation.py` retain a
  file-level `E501` noqa).
- Preservation/denylist verification: failed H08/015 run
  `nexus-val-16756fc1113e4ac29e41eb43fcb8fe90` is in `PRESERVED_RUNS` and is
  rejected before Docker/SQL by permission/authorization successor, isolated
  owner, catalog and validator guards (tested with synthetic mocks; no live
  call). Exact H08/015 archive `docs/acc01-iam-p01-h08-015-source-delta.json`
  has SHA-256 `f39cd291318d6214317d698a96b8ea9132cb3557764acae66f3cf4ce5d8cfa4b`
  (178 paths). Pre-H08/016 snapshots are preserved/pinned under
  `docs/source-snapshots/iam-p01-h08-016/` (19 files).
- No mandatory offline gate remains unexecuted/failing before delivery. Live
  PostgreSQL, Docker, migrations, runtime, DurableHTTP, Browser and Seal remain
  Owner-runtime-only and unexecuted.

## 8. Final manifest, changed paths and invariant record

Final manifest: `docs/acc01-iam-p01-source-delta.json`, schema
`iam-p01-h08-016-source-v1`, status
`IAM-P01-H08-016_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`, **204**
task paths (**23 changed rows**, **181 preserved rows**; manifest self-excluded
from rows, hash emitted by SourceIntegrity and recorded in the final report).
Predecessor archive: `docs/acc01-iam-p01-h08-015-source-delta.json`
(`f39cd291...`, 178 paths). Every row's bytes/SHA-256 is validated by
SourceIntegrity and Preservation; historical manifests/snapshots/evidence were
not rewritten.

Changed/new source and artifacts (row set):
`deployments/local/acc01/iam-p01-authorization-sources.json`,
`deployments/local/acc01/migration-sources.json`,
`deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql`,
`docs/13-development/acc01-iam-p01-h08-016-handoff.md`,
`docs/13-development/open-issues-and-validation.md`,
`packages/persistence/src/eaag_persistence/acc01_diagnostics.py`,
`packages/persistence/src/eaag_persistence/repositories.py`,
`scripts/acc01-iam-p01-owner-validation.ps1`,
`scripts/iam_p01_authorization_contracts.py`,
`scripts/iam_p01_isolated_owner.py`,
`scripts/iam_p01_h08_live_harness.py`,
`scripts/iam-p01-h08-targeted-owner.ps1`,
`scripts/iam_p01_permission_successor.py`,
`scripts/iam_p01_pg_diagnostics.py`,
`scripts/iam_p01_postgresql_validation.py`,
`scripts/iam_p01_preparation.py`,
`scripts/iam-p01-h08-owner.ps1`,
`scripts/iam-p01-isolated-owner.ps1`,
`scripts/iam-p01-output-contract.ps1`,
`tests/identity/test_iam_p01_h08.py`,
`tests/identity/test_iam_p01_h08_016.py`,
`tests/identity/iam_p01_h08_016_targeted_owner_harness.ps1`,
`tests/identity/test_iam_p01_preservation.py` (plus manifest itself excluded
from rows). Preserved new artifacts include the H08/015 manifest archive and
19 pre-H08/016 snapshots.

Security invariants preserved: no raw secrets/SQL/parameters/rows in
diagnostics or logs; credentials never passed as argv or exported; tenant and
workspace isolation, RLS/FORCE RLS, least-privilege ACLs, SECURITY DEFINER
ownership boundaries, restricted `search_path`, session binding,
Audit/outbox atomicity, receipt/idempotency and fail-closed behavior are
unchanged; no PUBLIC/wide grant, BYPASSRLS, disabled RLS, removed predicate,
suppressed authorization exception or Memory fallback was introduced. No
runtime acceptance, engineering acceptance or production enablement is
claimed. No git commit, push or staging was performed.

## 9. Remaining uncertainties and Owner commands

Remaining runtime-only uncertainties: actual PostgreSQL evaluation plan/error
message for the trigger expression, live ACL/RLS/session-role enforcement,
MVCC/lock serialization, Audit chain/outbox atomicity, durable receipt
reconciliation, runtime process start/restart and browser/seal stages; these
have not been executed. The corrected grant is source- and offline-model
validated only.

**Next Owner-operated targeted integration command** (reusable runner; creates
a fresh target, runs mandatory source gates, requires fresh interactive Owner
approvals, no HTTP/Browser/runtime; never retry, adopt or clean a failed target;
never execute Docker/live PostgreSQL/SQL in this offline task):

```powershell
pwsh -NoProfile -File .\scripts\iam-p01-h08-targeted-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-016-targeted-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd'
```

Optional offline source/compatibility diagnostic:
`pwsh -NoProfile -File .\scripts\iam-p01-h08-owner.ps1 -OwnerRun -SourceGatesOnly`.
Optional static harness check: `& .venv-fp005\Scripts\python.exe -B .\scripts\iam_p01_h08_live_harness.py --static-only`.

**Subsequent full Owner runtime command** (requires a SEPARATE fresh private
parent and fresh interactive Owner approvals; never reuse the targeted target,
retry, continue, adopt or clean preserved target
`C:\OwnerProtected\IAM-P01-H08-015-e7c35e449b834a8caeceec6429cb63fd` or any
earlier preserved target):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-016-full-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

Use `-Upgrade` with a fresh parent and `-UpgradeFrom acc01_006|acc01_007` for a
separate historical-chain upgrade; never reuse the same parent/target or prior
Owner approval values.

**Final status: `IAM-P01-H08-016_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`.**
Gate A BLOCKED; Production DISABLED; Engineering NOT ACCEPTED.
