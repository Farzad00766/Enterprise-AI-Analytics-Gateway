# IAM-P01-H08/015 - PostgreSQL `identity.update` Preferences Precedence Defect, Diagnostics and Downstream Review

Status: **IAM-P01-H08-015_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Owner runtime validation remains mandatory and was **not executed**. H08/015 is
the task identifier; the database revision remains `acc01_008`.

## 1. Authoritative H08/014 failure evidence

Failed H08/014 candidate SHA-256:
`86fe0bad6a18e2756d4125712fd556a27ef92d5aae02d9ade419e25000f090d2`.
Failed run: `nexus-val-74e789dd49884f4e964a03cb81fe2ac6`, preserved under
`C:\OwnerProtected\IAM-P01-H08-014-64a85f0ff03f40c88f0fafbd15709e5d`; no
credential or target was accessed, retried, continued or cleaned.

Cycle report `iam-p01-h08-cycle-9bc8efd7a3324259bca1de2ea4278f3a` records all
nine offline source gates and Preflight, Prepare, AuthorizationCatalog,
SQLRegression and AuditReview exit **0**; PostgreSQL exit **1**.
PostgreSQL validation evidence
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-a0be75658c1d40fe9436686516b42fff`
contains empty stdout, exit **1**, fail-closed stderr and the H08/014
`postgresql-validation-diagnostics.json` report:

- `schemaVersion=iam-p01-pg-validation-diagnostics-v1`, `stageId=PostgreSQL`,
  `status=failed`, `runId=nexus-val-74e789dd49884f4e964a03cb81fe2ac6`,
  `candidateSha256=86fe0bad...`, `installedRevision=acc01_008`.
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
  `observedOutcomeCategory=exception`,
  `failureClassification=dependency_unavailable`, `sqlstate=null`,
  `catalogObject=null`, `diagnostic.deniedObject=null`,
  `diagnostic.functionContext=[]`, `diagnostic.sqlstate=null`,
  `transactionOutcome=unknown`; `transactionEvents` confirm the earlier
  fixture-init transaction was `active` then `committed`.

H08/014 preserved evidence proves all earlier checks through durable receipt
reconciliation completed and the fixture init committed. It did not retain the
SQL error or exact server message (only `dependency_unavailable` with null
SQLSTATE), so the exact backend cause is established from source plus the
preserved structural outcome, not from a live server log.

## 2. Confirmed root cause - H08-015-RCA-001

**Classification:** unaccepted migration `acc01_008` function-body defect
inherited from the frozen predecessor `acc01_006`, combined with lossy
exception translation that hid the original SQLSTATE. Not a database outage,
credential failure, timezone dependency failure, authorization failure or
fixture defect.

In frozen `deployments/local/acc01/migrations/acc01_006_iam_p01_primitives.sql`
line 1054, `governance.iam_p01_execute` validates regional preferences with:

```sql
OR p_command->'preferences' - ARRAY['locale','timezone'] <> '{}'::jsonb
```

PostgreSQL binds binary `-` tighter than the generic `->` operator, so the
expression parses as:

```sql
p_command -> ('preferences' - ARRAY['locale','timezone'])
```

The unknown literal `'preferences'` is resolved through array subtraction, which
fails while parsing as a PostgreSQL array/text[] value (`22P02` invalid text
representation; depending on parse/operator resolution stage also `42883`), not
as a JSONB existence comparison. The branch executes only when
`p_command ? 'preferences'` is true. `identity.create` omitted `preferences` and
passed, while the validator's first `identity.update` command supplied
`IdentityPreferences("fa", BusinessTimezone("Asia/Tehran"))`, hitting the
defective expression.

`database_call` caught this non-Integrity `DBAPIError` and translated it to
`DependencyUnavailable("Persistence operation failed")` while discarding the
driver SQLSTATE and structure (`raise ... from None`). That exactly explains the
preserved report: `failureClassification=dependency_unavailable`,
`sqlstate=null`, `observedOutcomeCategory=exception`, and
`transactionOutcome=unknown` (the application scenario runs outside the
diagnostic transaction wrapper, so its rollback cannot be confirmed from the
report). Offline Python/domain/timezone checks confirmed the venv timezone data
and the Python command path are healthy, isolating the failure to the SQL
expression.

## 3. Minimal remediation

`deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql`
now contains a narrow H08/015 successor correction:

- `CREATE OR REPLACE FUNCTION governance.iam_p01_execute(...)` with the exact
  `acc01_006` body/owner/`search_path=pg_catalog`/ACL except one line:
  `OR (p_command->'preferences') - ARRAY['locale','timezone'] <> '{}'::jsonb`.
- Explicit owner `eaag_s02_owner`, `REVOKE ALL ... FROM PUBLIC`, and the same
  `GRANT EXECUTE ... TO eaag_fp005_management,eaag_s02_owner`.
- A postcondition verifies the installed function owner, `SECURITY DEFINER`,
  fixed `search_path`, corrected body fragment and absence of the defective
  unparenthesized expression.
- `acc01_008` hash pins were updated in
  `deployments/local/acc01/iam-p01-authorization-sources.json` and
  `deployments/local/acc01/migration-sources.json`.
- `acc01_001`-`acc01_007` remain byte-for-byte unchanged (particularly
  `acc01_006` `62eb5dc2...`). No RLS, ACL, role, tenant, Audit, atomicity,
  idempotency, receipt, authorization predicate or validator orchestration is
  changed.
- `scripts/iam_p01_authorization_contracts.py` source validation now requires
  the corrected expression and exact postcondition fragments and rejects the
  defective expression.

**Before/after reproduction (offline):** The
`test_offline_before_after_precedence_reproduction` test models the PostgreSQL
precedence and shows the old grouping fails with SQLSTATE `22P02`, while the
parenthesized expression computes the whitelist diff (`False` for valid
`fa`/`Asia/Tehran`, `True` for an extra preference key). The production adapter
harness executes `identity.create` and `identity.update` with
`IdentityPreferences("fa", BusinessTimezone("Asia/Tehran"))` against a
synthetic contract-faithful SQL boundary and confirms version 2 persisted
preferences.

## 4. Diagnostics improvement - H08-015-DIAG-001

`packages/persistence/src/eaag_persistence/repositories.py::database_call`
preserves exact public exception types/messages and `from None` (`__cause__` is
still `None`) while attaching bounded sanitized metadata under
`exception.diagnostic`:

- `sqlstate`: recovered original valid five-character SQLSTATE from the driver
  error or wrapped cause chain (`None` when absent/non-DB).
- `exceptionCategory`: closed category (`integrity_error`, `dbapi_error`,
  `sqlalchemy_error`, ...).
- `translationCategory`: closed category (`conflict`, `missing_reference`,
  `invalid_state`, `authorization_denied`, `dependency_unavailable`).
- `contractId`: sanitized caller capability/contract token
  (`owned-persistence` default).
- `dependencyComponentId`: `eaag_persistence.repositories`.
- `causeChain`: bounded (max 8) deduplicated exception/sqlstate categories;
  never exception messages, SQL, bind parameters or row values.

`scripts/iam_p01_pg_diagnostics.py` keeps `SCHEMA_VERSION =
iam-p01-pg-validation-diagnostics-v1` and every H08/014 field, adding
compatible failure-report fields:

- `dependencyComponentId`, `contractId`, `applicationOperationId` (failed
  check ID), `failureOriginLayer` (`persistence-translation`,
  `database-driver`, `validation-harness`, `application`, `unknown`).
- `exceptionCategory`, `translationCategory`, `causeChain`,
  `recoveredSqlstate`.
- `transactionPhase`, `transactionOutcomeConfirmed` and
  `transactionOutcomeCertainty` (`confirmed` only for
  `not_started`/`committed`/`rolled_back`; indeterminate for `unknown`,
  `active`, `rollback_indeterminate`, `commit_indeterminate`).

Attached metadata is re-read through closed allowlists; untrusted/raw metadata
is dropped. No raw exception message, SQL text/statement, parameters,
credentials, connection string, row payload or unallowlisted identifier is
emitted. The sanitizer remains fail-safe and cannot mask the primary failure.
A translated H08/015-style failure now reports
`recoveredSqlstate=22P02`, `exceptionCategory=dbapi_error`,
`translationCategory=dependency_unavailable`,
`failureOriginLayer=persistence-translation`,
`dependencyComponentId=eaag_persistence.repositories`, and a bounded cause chain
while retaining fail-closed classification and redaction flags.

## 5. Downstream behavioral validation review matrix

Every scenario after `application.identity-update-preferences` was reviewed
line-by-line against the migration chain, grants/RLS policies, production
application/persistence adapters and validator SQL. No additional confirmed
defect was found; no speculative change was made.

| Downstream check/path | Reviewed dependencies/invariants | Finding and offline coverage |
|---|---|---|
| `application.platform-activity-read` | `identity.iam_p01_read` -> `audit.iam_p01_activity`, `scope=platform`, `audit_writer_read`/`fp004_platform_writer_read` RLS, `action` allowlist, `identity.create` resource | No defect: platform events are visible through `fp004_platform_writer_read`; `s06_audit_writer` has execute on `iam_p01_activity` (007) and `has_permission`/`iam_p01_member` (006). Harness read/activity tests cover create/update event projection. |
| `application.identity-lifecycle` | `identity.iam_p01_lifecycle` owner `eaag_s041_identity_cap`; column grants `SELECT(status,version)`, `UPDATE(status,version)` on principals and `SELECT(principal_id),UPDATE(revoked)` on sessions; `valid_timezone` 008 grant; `coordinated_writer_guard` only on membership/governance tables; self-lockout/self-admin coverage | No defect: PostgreSQL `SELECT ... FOR UPDATE` only selects granted columns and the role holds required column privileges; status guard allows the owning capability. Harness suspend/reactivate confirms version progression, session revocation and `Asia/Tehran` preservation. |
| `application.subject-admission-and-membership` | Operator `governance.iam_p01_admit_subject`, `iam_p01_scoped_head`/`append_scoped` (008 status serializable), admission consumption, organization membership insert, scoped Audit/outbox | No defect: operator session role/isolation/scope and 008 fence path align; harness admission/membership tests and static source/grant review cover atomicity/rollback. |
| `application.workspace-governance-fixture` and `application.workspace-membership-and-scoped-activity` | Fixture `s041_coordination` grants/policies for prefix; workspace membership/role/assignment triggers (`coordinated_writer_guard` fp005_006 allows `eaag_fp005_management` serializable); `iam_p01_execute` workspace scope permission; scoped activity `workspace_id IS NULL` filter | No defect: fixture grants cover all inserted tables; workspace membership add requires org + workspace authority and persists via owner with scoped RLS; harness membership tests cover org flow and cross-tenant workspace denial. |
| `application.session-inventory-and-revocation` | Fixture coordination INSERT on `identity.sessions`; `identity.iam_p01_read` sessions branch; `identity.sessions.revoke` revision/idempotency; `iam_p01_authenticate` joins credentials and live session | No defect: fixture grant exists; session revoke SQL updates as owner and revision 1->2; harness verifies live/revoked read and revocation. |
| `application.concurrent-membership-mutations` | Python SERIALIZABLE transaction, advisory lock 310016, `SELECT ... FOR UPDATE`, version compare, psycopg `40001`/`23505` -> translated conflict | No defect: one writer wins and stale/conflicting writer receives conflict; no duplicate receipt. Harness conflict/rollback translation tests and source review confirm fail-closed mapping. |
| `application.last-administrator-protection` | `administrative_coverage` trigger sets `coordinated` from coordination session; `iam_p01_assert_coverage` owner `eaag_s041_governance_cap`, `identity.principal_eligibility`, coverage joins, 23514 -> `InvariantViolation`, rollback | No defect: coverage fixture row is coordinated; revoke updates then audits coverage before receipt/audit, raises 23514 and rolls back leaving status/version/audit unchanged. Harness audit rollback and conflict paths cover translation/rollback; source review covers coverage SQL. |
| `application.platform-chain-verification` | `audit.iam_p01_append_platform`/`append_scoped` head, platform chain state advance; `s03_identity` history bound/page capabilities; digest field equivalence with `reconstruct_platform_history` | No defect: platform IAM events use the canonical v1alpha1 fields and existing chain state; H08/014 AuditReview already verified the chain through enrollment; H08/015 preserves audit append/fence code except execute preferences line. |
| `application.event-outbox-consistency` | Every append inserts `audit.outbox` in same transaction; platform/outbox RLS and capacity 1024/4096 unchanged | No defect: both platform and scoped append paths insert outbox atomically; harness checks receipt/audit/outbox atomic rollback model. |
| `application.constraint-writer-regressions` | `eaag_s03_identity` table grants + `valid_identifier`/`valid_timezone` execute grants (008); CHECK evaluation on unchanged timezone; invalid identifier/timezone 23514 | No defect: 008 grants both helper functions to `eaag_s03_identity`; checks remain invoker predicates. Offline source tests and diagnostics metadata preserve 23514 classification. |
| `application.fence-regressions` | 008 fence table/trigger/status serializable functions; `eaag_s06_dispatch` integrity_lock/block ownership; stale serializable snapshot yields `40001`; fresh snapshot sees block `42501`; direct capabilities denied | No defect: 008 functions owned by `eaag_s06_audit_delivery` with granted writer execute; trigger/RLS and session-role checks align; existing H08/014 diagnostics tests and source/contract tests exercise classification, rollback and denial paths. |

Runtime-only behavior (actual MVCC lock waits, RLS execution, server errors)
remains unexecuted and is not claimed verified; offline tests model the
contract-faithful boundaries only.

## 6. Mandatory offline verification

All commands use `.venv-fp005\Scripts\python.exe -B` with wrapper-equivalent
`PYTHONPATH` (`packages/domain/src`, `packages/application/src`,
`packages/persistence/src`, `packages/identity-adapters/src`,
`packages/policy-engine/src`, `apps/control-plane/src`, `scripts`) and no
Docker, live PostgreSQL, credentials or preserved target access.

- Targeted H08/015 tests:
  `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_015.py -v`
  — **Ran 25 tests, OK**, exit **0** (23.1 s test run; final rerun recorded
  in `final-offline-report.json`).
- Targeted H08/014 regression tests:
  `python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_014.py -v`
  — **Ran 9 tests, OK**, exit **0** (23.6 s test run; final rerun recorded in
  `final-offline-report.json`).
- Existing H08/013 orchestration harness:
  `pwsh -NoProfile -File tests/identity/iam_p01_h08_013_orchestration_harness.ps1`
  — status `passed`, exit **0** (also invoked by H08/014 and H08/015
  preservation tests; final run recorded in `final-offline-report.json`).
- Full H08 group (`test_iam_p01_h08*.py`): **Ran 129 tests, OK**, exit **0**
  (including 25 new H08/015 tests and 9 H08/014 tests). All nine Application
  groups: **187 tests**, exit **0** (Application 10, management 4, audit
  capacity 4, PostgreSQL boundaries 4, isolated owner 7, H06 preparation 14,
  diagnostics 9, H07 6, H08 group 129). All nine canonical offline gates
  (`SourceIntegrity`, `Preservation`, `Application`, `Boundaries`, `Contracts`,
  `MemoryHTTP`, `Domain`, `Console`, `AuthorizationContracts`) exit **0**
  against the final manifest; final reruns are recorded in
  `final-offline-report.json` with evidence directories.
- Python syntax parse check of the 8 modified/new Python files, PowerShell
  parser syntax check of all five IAM PowerShell/harness files, and actual Ruff
  `0.12.0` lint from `.venv-fp005\Scripts\ruff.exe` on all 8 modified/new
  Python files: **All checks passed!** exit **0** (raw outputs and version are
  recorded in the final report; syntax/AST was not treated as Ruff lint).

No mandatory offline gate is left unexecuted or failing before delivery. Live
PostgreSQL, live target attestation, migrations, Docker, runtime, DurableHTTP,
Browser and Seal remain Owner-runtime-only and are not claimed passed.

## 7. Changed files and source modifications

| File | Change |
|---|---|
| `deployments/local/acc01/migrations/acc01_008_iam_p01_authorization_closure.sql` | Narrow `CREATE OR REPLACE FUNCTION governance.iam_p01_execute` correcting the preferences whitelist parentheses; owner/ACL/postcondition preserved; no other function body or behavior changed. |
| `deployments/local/acc01/iam-p01-authorization-sources.json` | Updated 008 SHA-256 pin. |
| `deployments/local/acc01/migration-sources.json` | Updated 008 SHA-256 pin. |
| `packages/persistence/src/eaag_persistence/repositories.py` | `database_call` safe diagnostic metadata (SQLSTATE recovery, exception/translation categories, contract/component ID, bounded cause chain) while preserving types/messages/`from None`. |
| `scripts/iam_p01_pg_diagnostics.py` | Compatible extended sanitized report fields and closed metadata allowlists; existing schema/keys/redaction retained. |
| `scripts/iam_p01_authorization_contracts.py` | Source contract requires corrected execute expression/postcondition and rejects old precedence text. |
| `scripts/iam_p01_permission_successor.py` | Added failed H08/014 run `nexus-val-74e789dd49884f4e964a03cb81fe2ac6` to `PRESERVED_RUNS`. |
| `scripts/iam_p01_isolated_owner.py` | H08/015 inventory contract (schema/status/178 paths), H08/014 predecessor archive and pre-H08/015 snapshot pins, additional source paths. |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Inventory status/schema/count updated to H08/015 and 178 paths. |
| `tests/identity/test_iam_p01_h08_015.py` | New precedence before/after, source contract, diagnostics metadata/redaction/cause-chain/transaction tests, synthetic contract-faithful production adapter behavior harness, failed H08/014 denylist/archive and H08/013 harness regressions. |
| `tests/identity/test_iam_p01_h08.py` | Manifest task path count updated to 178. |
| `tests/identity/test_iam_p01_preservation.py` | Added H08/014 manifest archive and H08/015 snapshot pins; updated current 008 pin. |
| `docs/13-development/acc01-iam-p01-h08-015-handoff.md` | This handoff. |
| `docs/13-development/acc01-iam-p01-handoff.md` | Current status/superseding pointer to H08/015. |
| `docs/13-development/open-issues-and-validation.md` | H08/015 entry; prior H08/014 entry preserved/superseded marker. |
| `docs/acc01-iam-p01-source-delta.json` | Final H08/015 manifest (built after all edits). |
| `docs/acc01-iam-p01-h08-014-source-delta.json` | Exact byte-preserved H08/014 manifest archive. |
| `docs/source-snapshots/iam-p01-h08-015/...` (11 pre-H08/015 source snapshots) | Snapshots of `acc01_008`, both migration/source manifests, `repositories.py`, authorization contracts, permission successor, pg diagnostics, isolated owner, PowerShell validator, `test_iam_p01_h08.py`, `test_iam_p01_preservation.py`. |

## 8. Historical preservation and security invariants

- Exact H08/014 archive: `docs/acc01-iam-p01-h08-014-source-delta.json`,
  SHA-256 `86fe0bad6a18e2756d4125712fd556a27ef92d5aae02d9ade419e25000f090d2`,
  27,469 bytes, schema `iam-p01-h08-014-source-v1`, 163 paths; byte-identical
  to the failed H08/014 candidate identity.
- Pre-H08/015 snapshots preserved under
  `docs/source-snapshots/iam-p01-h08-015/` with pinned hashes equal to the
  H08/014 baseline rows for every existing baseline source (and the recorded
  pre-edit `repositories.py` hash `4d8e5df0...`).
- Failed H08/014 run `nexus-val-74e789dd49884f4e964a03cb81fe2ac6` is denied by
  `PRESERVED_RUNS`/`H08_FAILED_RUN` guards and validator binding before
  Docker/SQL effects; no target/credential was accessed, retried, continued or
  cleaned.
- Frozen migrations `acc01_001`-`acc01_007` are byte-for-byte preserved
  (`acc01_006` `62eb5dc2be0b02fa2c17438c54625f7004de94814e56d451774934afb38407f1`);
  no historical manifest/snapshot/evidence was rewritten.
- All authorization/RLS/ACL/least-privilege/tenant-isolation, canonical Audit
  chain/outbox atomicity, receipt/idempotency, transaction fail-closed,
  sanitized diagnostics, approval-pin and preservation guards are preserved.
- No commit, push, staging, runtime validation, Docker, live SQL, credential or
  preserved-target operation was performed. Harness values are synthetic.

## 9. Final manifest and remaining runtime-only uncertainties

Final manifest `docs/acc01-iam-p01-source-delta.json` — schema
`iam-p01-h08-015-source-v1`, status
`IAM-P01-H08-015_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`, 178 task
paths (15 changed rows, 163 preserved rows; every row byte/hash validated by
SourceIntegrity and final offline gate report). The final candidate SHA-256 is
the manifest SHA-256 emitted by SourceIntegrity and recorded in
`final-offline-report.json`; it is not embedded here to avoid self-reference.

Runtime-only items remain unexecuted: Docker image/topology verification, real
PostgreSQL fresh/upgrade execution, live ACL/RLS/MVCC/fence behavior, real
Prepare/attestation/upgrade execution, runtime start/readiness/restart,
DurableHTTP, Browser, Seal and fresh interactive Owner approvals. No runtime
acceptance is claimed.

Exact next Owner command (**not executed**; new private parent; never retry,
continue or adopt preserved H08/014 target
`C:\OwnerProtected\IAM-P01-H08-014-64a85f0ff03f40c88f0fafbd15709e5d`; enter new
approvals interactively):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-015-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

Use `-Upgrade` for a new 007->008 baseline and `-Upgrade -UpgradeFrom acc01_006`
for the historical chain, each with a fresh parent and new Owner approvals.
**Final status: `IAM-P01-H08-015_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`.**
Gate A BLOCKED; Production DISABLED; Engineering NOT ACCEPTED.
