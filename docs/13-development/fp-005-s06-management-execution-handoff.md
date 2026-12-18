# FP005-S06 capability integration repair and execution completion handoff

## Current bounded acceptance / publication handoff

**FP005-S06-H04-R05_OWNER_VALIDATION_ACCEPTED**;
**FP005-S06-H04_BOUNDED_ENGINEERING_ACCEPTED**;
**FP005-S06_BOUNDED_ENGINEERING_ACCEPTED**.
See [Owner acceptance, evidence, limitations and exact Git scope](fp-005-s06-h04-owner-engineering-acceptance.md).
Candidate `15bbf0f0cc680dfd32ca4c82cac998d7a5c3ae822e0d52e845c94b0de490e57f`
remains immutable; a separate documentation publication overlay records this
decision. PENDING_OWNER_PUBLICATION. Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED. Independent final/FP004/capacity obligations are not
silently closed. All prior handoffs below are historical, including pending and
blocked labels; earlier failed evidence is not relabeled.

## Historical source-preparation status

Status: **FP005-S06-H04-R05_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**
(source prepared; not executed by agent). Gate A BLOCKED, Production DISABLED,
S07/S08/FP006 NOT_STARTED. No new engineering acceptance is claimed.

## H04-R05 current authorized handoff

R05-OWNER-AUTH-001/002 close the prior source/policy authorization blockers.
Only proposed protected formatting applied; five historical B017 assertions
unchanged and bound to candidate/file/AST in the explicit debt ledger.
Stage C preserves raw Ruff and verifies exact five exceptions before continuing.
All runtime validation remains Owner-only and pending; full SECURITY→A→C,
no reuse/skips. Commands/details:
`fp-005-s06-h04-r05-static-quality-closure.md`.
R03/R04 failures and successful child evidence remain historical, unmodified.

## H04-R04 current blocked handoff

Actual R03 functional validation passed; Stage C failed Ruff with 29 findings,
not a completed successful Stage C. Evidence:
`docs/fp005-s06-h04-r04-owner-evidence.json`.
13 unprotected findings have source repairs; 16 protected FP004 findings are
unchanged and blocked on explicit Owner formatting/lint-policy decisions.
Review-only diff: `docs/proposals/fp005-h04-r04-protected-formatting.patch.txt`.
No exception, exclusion or suppression has been enabled. Existing resume policy
requires full SECURITY→A→C for the product-source delta; do not skip gates.
Current prerequisite-only command and post-decision full validation commands:
`fp-005-s06-h04-r04-static-quality-closure.md`. No migration/reset is needed.

## H04-R03 current handoff (applied fp005_008)

Owner evidence on `63a273d8...` is preserved in
`docs/fp005-s06-h04-r03-owner-evidence.json`: migration/preservation/chain-state
PASS, SECURITY 20 + Lab 42/42 passed; Stage A source 210 passed / 3 failed,
remaining A/C NOT_EXECUTED. Three source-test defects repaired; snapshot
full/prefix semantics corrected. Exact added-event attribution remains
unverified; narrow read-only reconciliation is prepared.
Use `& 'E:\Enterprise AI Gateway\scripts\fp005_h04_r03_validation.ps1'`.
This runs candidate/bootstrap, reconciliation and full SECURITY→A→C, never
migration/pre-migration preflight/reset. Prior sections are historical only.
SECURITY reuse is not eligible after snapshot interpretation changes.
See `fp-005-s06-h04-r03-validation-reconciliation.md`.

## H04-R02 current handoff

R01 Owner attempt on `3772c73b...`: integrity/interpreter PASS, bootstrap FAIL
TypeError/native exit 1, retained preflight/migration NOT_EXECUTED. Exact static
cause: bootstrap's report dict was passed to authorized_paths as a Path.
Contract/diagnostic/per-step repair and tests prepared, not executed.
See `fp-005-s06-h04-r02-bootstrap-closure.md` and preserved Owner evidence
`docs/fp005-s06-h04-r01-failed-owner-evidence.json`.
Use only the consolidated Owner command:
`& 'E:\Enterprise AI Gateway\scripts\fp005_h04_preflights.ps1'`.
No RetainedAdvance; `FULL_SECURITY_A_C_REQUIRED` remains mandatory.

## H04-R01 validation-harness bootstrap hardening

Original Owner attempt on candidate
`57c1092ae32b9286fab9ac1bcfeb38a93dc49a97cc748c725feaac13a9ffb2af` is
preserved as failed prerequisite evidence, never relabeled PASS:
`CandidatePreflight`/candidate integrity PASS; `RetainedMigrationPreflight`
FAILED native exit `1` with `ModuleNotFoundError: No module named 'eaag_domain'`
after `fp005_h04_owner_validation.ps1 -> fp005_retained_migration.py ->
fp005_capacity_support.py -> eaag_domain.audit`; `fp005_008` was not reached.
Pre-R01 manifest snapshot: `docs/fp005-s06-h04-r01-starting-candidate.json`
(SHA256 `57c1092a...`).

R01 source-only validation tooling hardening (S06-AD-058..065 preserved; no
`fp005_009`; no product/migration/privilege/RLS/Audit-guard change):

- `scripts/fp005_bootstrap.py`: centralized inert bootstrap from `__file__`;
  deterministic authorized roots; missing-directory/entry and shadow-source/
  loaded-origin rejection; idempotent; sanitized child environment and pinned
  subprocess helper; authorized dynamic module loader.
- H04 entry scripts invoke the bootstrap before internal imports; capability
  loader uses the centralized dynamic loader; `fp005_h04_evidence.py` remains
  stdlib-only so candidate integrity validation stays independent and runs
  first.
- `scripts/fp005_h04_owner_validation.ps1`: explicit
  `.venv-fp005\Scripts\python.exe`, root/marker/interpreter probe checks,
  active-venv/PYTHONPATH/PYTHONHOME sanitization, cwd-independent script path
  resolution, sanitized failure JSON, native exit-code preservation, and
  `Invoke-BootstrapPreflight` after `Assert-Candidate` before every phase.
- `scripts/fp005_h04_bootstrap_preflight.py`: non-operational sanitized
  candidate-bound evidence (interpreter, roots/origins, external dependencies,
  entry points, dynamic capability; no DB/Docker/migration), with distinct
  classifications/exit codes for internal resolution failure vs missing external
  dependency. Aggregator includes it as prerequisite evidence only.
- Tests authored (not executed by agent):
  `tests/fp005/test_fp005_h04_bootstrap.py`; included in focused source tests
  and tooling allowlists. `FULL_SECURITY_A_C_REQUIRED` remains mandatory; no
  evidence-bound resume skip is authorized. Details:
  `docs/13-development/fp-005-s06-h04-r01-bootstrap-hardening.md`.

Owner commands: run `scripts/fp005_h04_owner_validation.ps1 -Phase
CandidatePreflight` (candidate integrity + bootstrap preflight), then
`-Phase RetainedMigrationPreflight`, stopping on nonzero native exit and
returning sanitized evidence. Expected status remains
`FP005-S06-H04-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION`; Gate A BLOCKED,
Production DISABLED, S07/S08/FP006 NOT_STARTED.

## H04 scalable Audit and independent migration execution

Decisions S06-AD-058 through S06-AD-065 are registered in
`docs/13-development/fp-005-s06-audit-decisions.md`; prior decisions preserved.
Source-level closure includes:

- `fp005_008_platform_audit_capacity.sql`/wrapper: Option D removes platform
  4096 lifetime count checks, adds authoritative chain state/coordination and
  bounded 64-row keyset history + incremental verification contract, retires the
  legacy unbounded FP005 history API, preserves historical FP004 branch/schema,
  historical rows/digests/outbox and `fp005_007` exact hashes
  (`2f24940b...`/`7daa017e...`).
- Python runtime consumers updated: `platform_audit.py`, `platform_history.py`,
  `fp004_identity.py` (explicit FP004 legacy vs FP005 bounded contract),
  `fp005_identity.py`, `fp005_audit.py`, `fp005_target.py` (revision fp005_008
  and final/capacity port profiles), readiness/target verifiers.
- Verified target adapters: `scripts/fp005_migration_adapter.py` (wrapper/SQL
  hash-pinned equivalence, target/Docker/cluster/ledger/schema checks, original
  SQL bytes executed transactionally; resume support for `fp005_007 -> 008`),
  `scripts/fp004_migration_adapter.py`; equivalence matrix
  `docs/13-development/fp-005-s06-migration-adapter-equivalence.md`.
- Independent final FP005 harness `scripts/fp005_final_lab.py` with preflight/
  create/initialize/migrate/verify/preserve/run-tests/separately tokenized
  destroy; independent FP004 harness `scripts/fp004_final_lab.py` and
  `fp004_final_target.py`/configuration preserving all 19 original tests with
  only explicit profile-injection changes under S06-AD-059.
- Isolated capacity profile `fp005-capacity-lab.json` and orchestration
  `scripts/fp005_capacity_validation.py` separating historical fp005_007
  exhaustion characterization from post-migration fp005_008 validation, chain
  prefix preservation, bounded verification beyond 4096 and organization 1024
  boundary/recovery validation (fixing H03 test off-by-one).
- Retained migration tooling `scripts/fp005_retained_migration.py` with token
  `ADVANCE-RETAINED-FP005-007-TO-008-001`, snapshot/prefix preservation and no
  reset; `scripts/fp005_h04_owner_validation.ps1` consolidated explicit phases.
- Acceptance aggregator `scripts/fp005_h04_evidence.py` and matrices
  `fp-005-s06-aud-cap-matrix.md`/existing CAP matrix; all unexecuted outcomes
  classified `NOT_EXECUTED`; no formal acceptance issued.
- Source tests authored (not executed by agent): H04 capacity architecture/
  evidence tests, updated interop/audit mock tests, final/capacity/FP004 target
  contracts and updated graph-head expectations.

Retained validation starts at cluster `7720300443366457382` ledger `fp005_007`;
only explicitly authorized Owner advance reaches `fp005_008`. Historical Owner
evidence remains immutable; product/migration changes trigger full
SECURITY -> A -> C for the new candidate. Archival/retention is deferred
(S06-AD-063); no `fp005_009`; Gate A BLOCKED; Production DISABLED; S07/S08/FP006
NOT_STARTED.

## H03 final validation closure and audit capacity architecture

Owner decisions S06-AD-053 through S06-AD-057 are registered in
`docs/13-development/fp-005-s06-audit-decisions.md`; prior decisions preserved.
Starting candidate snapshot:
`docs/fp005-s06-h03-starting-candidate.json` (f459643b...).

Prepared source/tooling:

- `scripts/fp005_validation_resume.py`: complete PLAN/RESUME Owner-controlled
  evidence-bound resume with manifest/evidence hash checks, stage/exit/lab/
  ledger/Audit/outbox/gate/fixture/protected/self-binding verification, exact
  delta categories/gate dependencies, explicit `planSha256` approval,
  source-integrity before/after, separate reused vs new evidence and fail-closed
  full SECURITY -> A -> C fallback. Active execution still requires Owner plan
  approval; Foundation integration remains guarded temp output/copy/cleanup.
- `infrastructure/database/development/fp005-final-lab.json`,
  `scripts/fp005_final_profile.py`/`fp005_final_profile_plugin.py` explicit
  profile abstraction (base retained default unchanged),
  `scripts/fp005_final_lab.py` guarded independent target harness,
  `tests/fp005/test_fp005_final_lab_harness.py`. Clean-install
  migration execution fails closed pending Owner decision because historical
  `fp005_000`..`fp005_007` wrappers pin retained endpoint/database/provisioner/
  marker while preserving `fp005_007` hash is mandatory.
- `tests/final_lab/test_fp005_capacity.py`,
  `scripts/fp005_final_capacity.py`: isolated CAP-19 organization backlog
  boundary/recovery and platform 4096 characterization with explicit token,
  bounded operations/timeout, sanitized before/after evidence, no platform
  recovery claim.
- `docs/13-development/fp-005-s06-platform-audit-capacity-architecture.md`:
  root-cause inventory, option comparison, recommended incremental architecture
  and required forward-migration design (analysis only; no `fp005_008`).
- FP004 preservation plan updated: all 19 skipped tests are required evidence;
  protected tests/wrappers hardwire historical port/database/marker/target state,
  so separate target requires explicit Owner authorization/decision before
  protected adaptation or additive adapter execution.
- `scripts/fp005_h03_evidence.py`, `scripts/fp005_h03_owner_validation.ps1`:
  phase-separated Owner orchestration (resume preflight/remaining gates/final
  lab/FP004/capacity/aggregation) and sanitized acceptance matrix without formal
  acceptance issuance.
- New source contract tests cover resume, final lab profile, CAP-19 contract and
  H03 evidence aggregation; not executed by agent.

## Owner-reported final validation evidence, Foundation harness repair and resume proposal

Candidate `5a10fc9f02955eca2dbb07ff691b7754e04172b33c381c455a59692c2a85e41f`,
cluster `7720300443366457382`, ledger `fp005_007` is preserved as historical
Owner evidence: SECURITY focused security `20 passed`, full lab repeats `42
passed / 42 passed`, status `OWNER_SECURITY_AND_RETAINED_LAB_REPEATABILITY_PASSED`;
Stage A focused source `137 passed`, PostgreSQL capability `22 passed`, full lab
`42 passed`, status `OWNER_STAGE_A_PASSED`; Stage C offline `950 passed / 19
skipped / 2 warnings`, actual PostgreSQL lab `42 passed`, Ruff all checks passed,
architecture `132 modules / zero violations`, then Foundation exited `2` because
the caller passed the external evidence directory as repository-local
`--output`; subsequent gates were not executed. Audit/outbox baselines were
preserved and fixture manifests absent. Raw Owner evidence copy:
`docs/fp005-s06-final-validation-owner-evidence.json`.

Foundation integration repair in `scripts/fp005_owner_validation.py`:
Foundation now runs with a unique, authorized, non-historical repository-local
temporary path under `.tools/fp005-owner-validation/foundation-<uuid>/`, validates
historical/traversal/symlink escape boundaries, rejects overwrite, verifies the
generated JSON and exact exit-code relationship, copies exact bytes to the
external Owner evidence directory (archiving prior `foundation-results.json`),
removes only its own temporary artifact, and repeats candidate source integrity
before/after. Prepared source tests:
`tests/fp005/test_owner_validation_foundation.py` and
`tests/fp005/test_owner_validation_resume.py` (not executed by agent). Expected
focused source count becomes `160` (137 + 23 new) and offline count becomes `973
passed / 19 skipped / 2 warnings`; full-lab/security counts remain `42` each.

Proposal-only resume planner `scripts/fp005_validation_resume.py` and contract
`docs/13-development/fp-005-s06-evidence-bound-resume-contract.md` bind prior
evidence to candidate `5a10fc9f...`, preserve the exact prior snapshot
`docs/fp005-s06-final-validation-starting-candidate.json`, verify manifest delta
and fail closed to full `SECURITY -> A -> C` for product/migration/security/
runtime/dependency/validator changes. Active stage skipping is **not enabled**
pending explicit Owner approval; reused evidence is never relabeled as new
execution. Independent clean-install/CAP-19/FP004-Final work package plan:
`docs/13-development/fp-005-s06-independent-final-lab-plan.md`.

## Owner-reported Stage C quality-gate evidence and source lint repair

Candidate `cb6423d0959042650ce8cb987fb2f040c5b0bb3ea9d36744a2b9579a8832b22e`,
cluster `7720300443366457382`, ledger `fp005_007`: Stage C offline regression
`950 passed / 19 skipped / 2 warnings`; actual PostgreSQL Engineering Lab `42
passed`; canonical Audit and Outbox baselines preserved exactly (`507` events,
`507` outbox rows); fixture manifest absent before/after; Ruff reported 3 errors
and Stage C stopped at Ruff, so subsequent validators were not executed. Raw
Owner evidence copy:
`docs/fp005-s06-stage-c-quality-gate-owner-evidence.json`.

Source repairs (no runtime behavior, privilege, migration or validation
semantics changed):

- Ruff I001: inserted the required section blank line before first-party
  `eaag_persistence` imports in
  `packages/persistence/src/eaag_persistence/fp005_management_composition.py`
  and `fp005_management_runtime.py`; import order only.
- Ruff B017: `tests/fp005/test_s06_management_runtime.py` now expects exact
  `InvariantViolation` with `Clean dedicated management connection required`
  for an already-active connection. The test additionally asserts the operation
  callback was never called, connection close count is one, and the connection
  was not invalidated; production code is unchanged.
- Source-level review of all 90 candidate Python files found no line-length
  violations, no remaining broad `pytest.raises(Exception/BaseException)`, no
  `noqa`/`type: ignore` suppressions; Ruff was not executed.
- Existing warning/skip classification: `PytestCollectionWarning` for
  `TestDatabase` (`configuration.py:28`) occurs in
  `tests/audit/test_audit_capabilities.py` and
  `tests/architecture/test_coordination_boundaries.py` because the imported
  configuration dataclass starts with `Test` and has `__init__`; it is not a
  test case. The 19 skips are `PostgreSQLContracts` in
  `tests/fp004/test_persistence_contract.py` (10 inherited `Contract` tests + 9
  PostgreSQL-specific tests), guarded by `EAAG_FP004_RUN_POSTGRESQL=1`; they
  target dedicated FP004 PostgreSQL configuration validation, not the owned
  FP005 Engineering Lab (`42 passed` separately). `MemoryContracts` covers the
  10 shared contract cases in memory. No skip condition or class name changed.

## Owner-reported LAB-05 privilege-boundary evidence and repair

Candidate `d7e77e8d44ec8f9e235a68e24365cbdd4f5f69251ae5eb7cecc9aeef721339e5`,
cluster `7720300443366457382`, ledger `fp005_007` is preserved as historical
Owner evidence: security preflight PASS; focused security suite `19 passed / 1
failed`; LAB-11 and all three R02 branches PASS; cluster/ledger unchanged;
fixture manifest absent before/after; canonical Audit and outbox baseline
preserved (`303` events, `303` outbox rows). Full-lab repeatability, Stage A and
Stage C were not executed for that candidate. Raw copy:
`docs/fp005-s06-lab05-privilege-boundary-owner-evidence.json`.

Confirmed failure: `LAB-05` attempted a direct
`SELECT delivery_state,attempts FROM audit.outbox` on the `eaag_s03_identity`
connection; PostgreSQL correctly rejected it with `42501`
(InsufficientPrivilege). All preceding actual Identity history, append,
chain-linkage, sequence and exact event-field assertions passed.

Repair: removed direct outbox SELECT from the positive Identity transaction;
the authorized `audit.fp004_platform_history()` capability already fail-closed
validates every platform event's mandatory outbox row (present, `pending`,
`attempts=0`, no claim) in the same transaction. Expected direct Events and
Outbox access denials are now explicit savepoint-scoped negative assertions
inside an active outer transaction, each followed by a usable `SELECT 1`, with
outer rollback; no aborted transaction remains active. No Identity privilege,
SECURITY DEFINER helper, RLS, trigger, constraint, audit guard or migration was
changed. Direct row-level observation of Identity's uncommitted outbox remains
unavailable: Identity lacks table privilege and an independent READ COMMITTED
observer cannot see uncommitted rows; committing test history is prohibited by
the rollback-only/exact-baseline contract. LAB-05 therefore claims authorized
outbox-integrity validation, not direct pending/attempts row observation.

## Owner-reported retained-lab compatibility evidence and security repair

Candidate `61f499528f7e0c4a69c3f6d303b8cb67c90240a7afb0f56aa2fe8e5b334db39c`,
cluster `7720300443366457382`, ledger `fp005_007` is preserved as successful for
constraint catalog, transactional manifest recovery (32 approvals, 32 intents,
14 organizations, 2 principals; rows absent, manifest removed), CAP
repeatability run 1/2 (`22 passed` each, no teardown errors or remaining
manifests), Stage A focused source (`137 passed`) and focused PostgreSQL
capability (`22 passed`). Stage A full Engineering Lab had `36 passed`, `5
failed`; Stage C was not executed for that candidate. Raw Owner evidence copy:
`docs/fp005-s06-retained-lab-owner-evidence.json`.

Confirmed test-infrastructure failures (not product/migration defects):

- LAB-05 assumed empty canonical platform history (`audit.fp004_platform_history()`),
  but the retained lab has 303 historical platform records.
- LAB-11 assumed empty `organization` membership tables, but the retained union
  contains 28 historical rows; the actual unaliased UNION alias error (SQLSTATE
  `42703`) must still be reproduced independently.
- R02 assumed genesis audit head (`previous_digest=None`) and fixed identifiers;
  with canonical history present `audit.fp005_append_management` correctly
  rejected the stale head with SQLSTATE `40001` (`stale platform audit head`).
  All three parameterized branches (success, denied, unresolved) failed.

Security-suite repairs are rollback-only and baseline-relative: LAB-05 reads
the authoritative platform head, appends a unique controlled Identity event via
the actual SECURITY DEFINER function, verifies exact canonical fields/linkage and
rolls back; LAB-11 reproduces `42703` and validates the corrected query on
controlled membership fixtures with expected columns/order/semantics, without
requiring empty global tables; R02 reads the locked authoritative head, builds
unique canonical events/digests, verifies exact canonical Audit/outbox/chain
behavior and rollback, retains invalid-predicate rejections, and explicitly
proves stale/incorrect heads fail with `40001`. No Audit-chain guard, trigger,
constraint, RLS, product privilege or migration is changed. Capability suite
fixed CAP session-owner validation and baseline-relative platform-history check;
`fp005_007` SQL/wrapper hashes remain unchanged.

### Retained-lab assumption inventory

| Area | Assumption reviewed | Result |
|---|---|---|
| LAB-05 | Empty canonical platform history | Confirmed defect; now compares full canonical projection and appends via actual SECURITY DEFINER using authoritative head/exact fields, authorized outbox-integrity validation and rollback; direct Audit read/write denied via savepoint-scoped negative assertions |
| LAB-11 | Empty global membership tables | Confirmed defect; reproduces SQLSTATE 42703 unchanged, then validates corrected alias/columns/order/result semantics on unique controlled membership fixtures in rollback-only transaction |
| R02 branches | Genesis head `NULL` and fixed IDs | Confirmed defect; locks canonical writer lock, reads authoritative head, uses unique event/actor/request IDs, exact digest/fields/outbox/chain reconstruction and rollback |
| R02 predicates | Fixed IDs / implicit empty history | Hardened to actual current head and unique IDs; invalid success/denied bindings still reject SQLSTATE 23514; stale/incorrect head explicitly rejects 40001 |
| LAB-09 | Fixed subject/org IDs | Replaced with unique IDs plus post-rollback absence checks |
| LAB-10 | Fixed unknown-session digest | Uses random digest; starts/returns empty only for that unknown session; shape/owner/SECURITY INVOKER/grant and direct denial preserved |
| LAB-01..04,06..08 | Ledger/session/catalog/direct-denial checks | Explicit expected ledger/catalog or non-data denial checks; no retained row-count dependency (LAB-08 argument unique) |
| CAP fixed bootstrap | Fixed actor/operator/session/installation/assignment | Intentionally persistent idempotent CAP bootstrap; fail-closed principal type/status and session digest/session-id ownership checks; excluded from manifest cleanup update |
| CAP fixtures | Global counts/order/empty tables | Unique IDs and exact-ID assertions; schema-qualified constraint preflight, dependency-aware transactional cleanup, exact absence verification, verified manifest recovery; audit history never deleted |
| CAP-14/19/20 | Global history/count assertions | CAP-14 set inclusion of created events; CAP-19 exact created IDs; CAP-20 compares Identity visible platform sequences with admin canonical baseline instead of trivial non-negative count |
| Owner harness | Shared-lab assumptions | Candidate/cluster/ledger/catalog checks; manifest absent/recovery prerequisite; SECURITY stage runs focused security and full lab twice in independent processes; A/C verify manifest absence and canonical Audit/outbox prefix preservation |
| Transactions/order | Prior state or cross-suite residue | Security fixtures rollback-only; CAP per-test exact cleanup plus module manifest; no trigger/constraint/RLS disabling, cascade/prefix deletion, audit truncation or sequence reset |

## Owner-reported final fixture validation evidence and constraint repair

Candidate `43550137122702a17a95fd95fd56a2b03f22f047f72b4fff14fe6ae216fcd211`,
cluster `7720300443366457382`, ledger `fp005_007` before/after: CAP
repeatability run 1 had 20 passed, 0 test-body failures, 15 teardown errors,
exit 1, duration 16.17s; fixture manifest absent before and present after;
CAP-02 and CAP-11b test-body failures resolved. Raw copy:
`docs/fp005-s06-final-fixture-owner-evidence.json`.

Teardown root cause: `SET CONSTRAINTS` used unqualified constraint names while
the cleanup connection search_path does not include `governance`. Actual FKs
are schema `governance`: `fp005_approval_intent_fk` on
`governance.fp005_management_approvals(intent_id)` referencing
`governance.fp005_management_intents(intent_id)`, and
`fp005_intent_approval_fk` on `governance.fp005_management_intents(approval_id)`
referencing `governance.fp005_management_approvals(approval_id)`; both
DEFERRABLE INITIALLY DEFERRED. Cleanup now runs a read-only pg_constraint /
pg_namespace / pg_class preflight and uses schema-qualified constraint names
(`governance.fp005_approval_intent_fk`, `governance.fp005_intent_approval_fk`).
No migration change is required; applied fp005_007 SQL/wrapper hashes remain
unchanged.

## Owner-reported AD-048 live validation evidence and remediation

Candidate `9af559e44254b2e8f81b3ae8cb7c159cb8d294001f08cc65fce3317f5c28d0ee`,
cluster `7720300443366457382`, ledger `fp005_007`, heads `fp004_002` and
`fp005_007`: focused source/contract tests 116 PASS; PostgreSQL capability
tests 18 PASS / 2 FAIL / 14 teardown errors; Stage A
`OWNER_EXECUTION_FAILED_STOP`; Stage C skipped. Raw copy:
`docs/fp005-s06-ad048-live-owner-evidence.json`.

- Teardown: circular approval/intent cleanup treated intent IDs as approval IDs
  and deferred-only deletion left dependent intents. Fixed with exact-ID,
  dependency-aware cleanup (`scripts/fp005_capability_fixture.py`): intents are
  deleted before approvals, circular DEFERRABLE constraints are explicitly
  deferred (never disabled), org graph is removed in FK-safe order, and audit
  history is untouched. Cleanup manifest under the private lab state records
  exact IDs and verifies lab cluster/database/marker before recovery; no prefix
  deletion is used as ownership proof. Legacy untracked residue is not deleted;
  unique IDs prevent contamination.
- CAP-02: ledger privilege probe resolved a schema-qualified name without
  operator schema USAGE. It now resolves `pg_namespace`/`pg_class` OIDs,
  independently checks schema USAGE and table privileges, preserves management
  read-only ledger access, and asserts operator denied SELECT SQLSTATE 42501.
- CAP-11b: fixture tried `workspace.update` on a newly created workspace with
  no workspace membership/assignment. FP005-D02 and existing creation contracts
  explicitly prohibit implicit organization-to-workspace authority inheritance.
  Fixture now asserts that denial and exercises positive workspace
  rename/suspend/reactivate on the SEC-01 Default Workspace with explicit
  independent workspace grant. No product or migration change is required.

No forward migration is required; applied `fp005_007` SQL/wrapper are unchanged.

## Owner-reported fp005_006 evidence (preserved, not reclassified)

Candidate `432eb32d32c6a1ff6e0d1aaa50125e8eb2ca6f66b640f4604c3f6fbd01505a38`,
cluster `7720300443366457382`: migration `fp005_006` **PASS**, ledger
`fp005_005 -> fp005_006`; source/wrapper tests 67 PASS; actual PostgreSQL
integration 22 PASS / 7 FAIL; Stage A `OWNER_EXECUTION_FAILED_STOP`; Stage C
NOT_EXECUTED; production disabled. This was NOT a migration creation failure.
Raw copy: `docs/fp005-s06-capability-owner-evidence.json`.

### Root causes and source repairs

1. **CAP-01/02/03 profile verifier**: management lacked USAGE/SELECT on
   `s02_migrations` so the migration-ledger step failed inside
   `FP005TargetVerifier.verify_management_profile` and was wrapped as the
   unhelpful `DependencyUnavailable`. Fixed by bounded ledger SELECT in
   `fp005_007`; verifier now reports sanitized failed step and SQLSTATE
   (`error.diagnostic`), remaining fail-closed. Exact failed step will be
   confirmed in the next Owner run; no assumption of confirmed root cause.
2. **Issuer privilege**: approval-owner function called
   `identity.principal_eligibility` without schema USAGE/grant chain. Forward
   `fp005_007` grants the minimum schema/function visibility to the NOLOGIN
   approval owner (not to operator/management runtime roles) and binds genuine
   active session/actor/operator/subject authority plus Governance permission
   projections.
3. **Fixture isolation**: fixed principal IDs (`subject-cap`) caused repeated
   duplicate inserts. Live CAP tests now use unique identifiers per test,
   explicit test-owned cleanup, immutable audit history preservation, and
   repeatability checks on the retained lab.

## Owner-reported fp005_007 evidence and AD-048 source repair

Candidate `a00e2b55f92413b2e0d9953d8cd055a2a5d4faaf6faae05b1c397dcbd9c0787a`,
cluster `7720300443366457382`: migration `fp005_007` **PASS**, ledger
`fp005_006 -> fp005_007`; focused source tests 89 PASS / 1 FAIL
(`test_AD048_no_runtime_table_grants_to_management_or_operator`); CAP
PostgreSQL tests NOT_RUN; Stage C NOT_RUN; production disabled. Raw copy:
`docs/fp005-s06-ad048-owner-evidence.json`.

The single failure was a source-test false positive: the old regex treated the
authorized `GRANT USAGE ON SCHEMA s02_migrations TO eaag_fp005_management` as a
table grant. The validator now lexes top-level GRANT statements outside SQL
comments/strings/function bodies, parses privilege/object/grantee/object-kind
exactly, rejects role membership, PUBLIC, ALL/ALL PRIVILEGES, broad object sets,
column grants and WITH GRANT/ADMIN OPTION, and checks an explicit allowlist
derived from AD-046..049. No fp005_007 SQL/wrapper bytes were changed. Live
effective-privilege CAP tests remain in place and now also assert schema USAGE
and ledger SELECT-only effective privileges. Runtime-role allowlist: management
gets only `USAGE` on schema `s02_migrations`, `SELECT` on
`s02_migrations.alembic_version`, and `EXECUTE` on the four closed execution
functions; operator gets only `EXECUTE` on the bound issuer; neither gets table
DML, approvals/intents, Audit tables, role membership, ALL/broad grants, PUBLIC,
or grant-option escalation. Capability-owner grants are also exact-allowlisted.

## Registered decisions S06-AD-046..052

Recorded in `docs/13-development/fp-005-s06-audit-decisions.md`, preserving all
previous decisions: bounded SECURITY DEFINER execution entrypoints (046),
dedicated NOLOGIN execution owner with minimum privileges (047), no runtime
protected-table direct access/role switching (048), atomic approval
consumption + business mutation + Durable Intent + Audit (049), sanitized
fail-closed verifier diagnostics (050), isolated repeatable PG tests (051),
preserve applied fp005_006 and use forward migration fp005_007 (052).

## Forward migration fp005_007_management_execution

- Revision `fp005_007`, predecessor `fp005_006`; wrapper hash guard updated;
  `fp005_006` and all earlier bytes preserved. Graph head `fp005_007`.
- Repairs grant gaps, retires standalone issue/consume paths, adds protected
  `governance.fp005_management_intents`, exact approval/intent/session/payload
  digests, actor authority helper (including suspended resource reactivation
  evidence), bound issuer, atomic consumption/verification, NOLOGIN
  `eaag_fp005_execution_owner`, four closed execution entrypoints
  (organization create/initial-administration, organization update/lifecycle,
  workspace create, workspace update/lifecycle), canonical Audit/outbox atomic
  append, bounded RLS/DML policies, and real readiness predicate.
- No dynamic SQL, no runtime protected-table grants, no role membership,
  no PUBLIC execution, no historical migration rewrite. Scope GUC is only an
  RLS row selector inside a verified definer function, never authorization.
- Managed lifecycle: authoritative suspend/reactivate only; coordinated
  unresolved transitions remain denied. Ordinary Identity remains READ
  COMMITTED.

## Runtime / SEC-01 integration

`FP005ManagementExecutionBinding` marshals only closed SQL entrypoints;
`FP005ManagementExecutor` owns a single injected SERIALIZABLE connection root,
verifies profile, closes all paths, discards unknown commits and never retries;
`FP005ManagementComposition` is explicit DI with `production_allowed=False`,
`s07_activated=False`. `FP005ApprovalIssuer` uses the bound issuer. Standalone
`FP005ApprovalConsumer` is intentionally disabled.

## Validation prepared (NOT executed by agent)

CAP-01..20 matrix: `docs/13-development/fp-005-s06-cap-validation-matrix.md`.
Focused Stage A runs source/contract and `tests/eng_lab/test_fp005_lab_capability.py`
before full lab suite; Stage C runs full offline/live regression, Ruff,
architecture, Foundation JSON Schema/OpenAPI, pip, graph and integrity.
Source tests: `tests/fp005/test_s06_capability_contract.py`,
`test_s06_management_execution_source.py`, `test_s06_management_runtime.py`,
`test_s06_management_composition.py`; live CAP suite in
`tests/eng_lab/test_fp005_lab_capability.py`.

## Owner PowerShell - retained-lab security/full-lab repeatability, Stage A/C

Run from repository with pinned venv; none of the steps resets/destroys the lab
or reapplies fp005_007. The new SECURITY stage performs candidate/cluster/ledger/
constraint-catalog verification, runs the focused repaired security suite once,
then runs the full Engineering Lab twice in independent processes on the same
retained lab. Each child preserves separate machine-readable evidence; the
fixture manifest must be absent before/after every run, focused security must
leave canonical Audit/outbox byte-for-byte unchanged, and each full-lab run must
preserve the complete pre-existing canonical Audit/outbox prefix. If an existing
fixture manifest is present, fail-closed requires PREFLIGHT first:

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$env:PYTHONDONTWRITEBYTECODE='1'

# Only if the fixture manifest exists: verified transactional recovery first.
# & .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage PREFLIGHT --expected-ledger fp005_007

& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage SECURITY --expected-ledger fp005_007
if ($LASTEXITCODE -ne 0) { throw 'Security/full-lab repeatability failed: return evidence; do not reset or continue.' }

& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage A --expected-ledger fp005_007
if ($LASTEXITCODE -ne 0) { throw 'Stage A failed: return evidence; do not reset or continue.' }

& .\.venv-fp005\Scripts\python.exe -B .\scripts\fp005_owner_validation.py --stage C
if ($LASTEXITCODE -ne 0) { throw 'Stage C failed: return evidence; no acceptance.' }
```

Existing ledger `fp005_007` is accepted explicitly and SECURITY and Stage A skip
migration application. Other ledgers require explicit `--expected-ledger <rev>`;
unexpected states stop. SECURITY status is
`OWNER_SECURITY_AND_RETAINED_LAB_REPEATABILITY_PASSED` after focused security
and two independent full-lab runs pass with no fixture-manifest residue and
preserved Audit/outbox history. Stage A keeps its focused source, focused
PostgreSQL capability and full-lab checks and now also verifies manifest absence
and canonical Audit/outbox prefix preservation. Stage C requires an
exact-candidate Stage A PASS; missing/mismatched prerequisite returns exit 2
`OWNER_STAGE_PREREQUISITE_BLOCKED` with `testsExecuted=false`.

Expected: SECURITY exit 0 with `security-preflight-results.json`,
`security-results.json`, `lab-run-1-results.json`, `lab-run-2-results.json`;
focused security `20 passed`; each full Engineering Lab run `42 passed` (22
capability + 20 security), no teardown errors, no skips/xfails, no manifest
residue, Audit/outbox preservation true. Stage A exit 0,
`OWNER_STAGE_A_PASSED`, ledger `fp005_007`; Stage C exit 0 with
`OWNER_STAGE_C_REPAIR_REGRESSION_PASSED_NOT_S06_ACCEPTANCE`. Stop on any
SQLSTATE/constraint mismatch/test/teardown/fixture-manifest residue or Audit
preservation failure and return JSON; a further migration defect is not
authorization for unreviewed SQL edits.

## Evidence to return

`%LOCALAPPDATA%\Temp\opencode\fp005-owner-repair-evidence\`:
`security-preflight-results.json`, `security-results.json`,
`lab-run-1-results.json`, `lab-run-2-results.json`,
`stage-security-results.json`, `stage-a-results.json`,
`stage-c-results.json`, `foundation-results.json`; retain earlier
`preflight-results.json`, `recovery-results.json`,
`capability-run-1-results.json`, `capability-run-2-results.json` and any
archived failed `stage-*-results-*.json` / `security-*-results-*.json` /
`lab-run-*-results-*.json`. Do not send private `lab.json` or container
environment/credentials.
