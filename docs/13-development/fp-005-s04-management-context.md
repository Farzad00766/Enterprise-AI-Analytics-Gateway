# FP005-S04 — borrowed management Context and canonical Policy

Status: **FP005-S04_OFFLINE_VALIDATED**. Overall **EAAG-FP-005_IN_PROGRESS**.
Gate A BLOCKED; Production DISABLED; FP006 NOT_STARTED. No Owner acceptance.
Offline-validated means the S04 source requirements and their executable offline
tests are complete; it does **not** imply any actual PostgreSQL validation.

Starting candidate SHA256:
`b4f42cbde027e8f548ceb6d644626a7d3a6b428facd2487b0e1f2f499d4a9fa0`.
Final candidate and detached binding: `docs/fp005-publication-candidate.json`
and `.sha256` (excluded from their own direct hashes).
Baseline HEAD/tree/origin/main and empty staged index matched Owner values.

## Implemented increment

- Application `context/management_context.py`: current projection + canonical
  ContextResolver management gate + actual ReferenceEvaluator port, uniform
  authorization denial, unsupported-result/obligation rejection and outer
  rollback-only latch. Recovery is selected by closed operation, not a caller
  boolean. Each call reacquires authority, not a reusable authorization token.
- Persistence `fp005_management_context.py`: `from_unit` borrows S02's exact
  participant, reuses Identity-owned ContextIdentity/SessionInputs/SessionFacts,
  canonical Role/RoleAssignment/permission catalogue/assemble_candidates and
  ManagementFacts. No engine, connection acquisition, begin/commit/rollback,
  nested transaction, new Identity or RBAC engine.
- Forward `fp005_004` follows actual `fp005_003`. Seven private
  SECURITY INVOKER functions, safe fixed search_path, explicit schema names,
  bound inputs and no runtime/table/role grants. PUBLIC and eaag_s03_identity
  EXECUTE are revoked. SQL bytes are digest-bound by guarded wrapper. It is
  source only, not a runnable management capability.
- Discovery is deliberately bounded preparation, not a new HTTP/list API.
  At most 1024 candidate identifiers (1025 sentinel) from current independent
  memberships are passed through per-resource canonical Policy before any
  resource hydration, name/search/count/pagination. No names or totals are
  returned by the candidate projection; overflow fails, never silently truncates.
  S06 must hydrate authorized IDs and apply search/count/pagination on the same
  root; this slice does not claim complete public SQL discovery integration.

## Reuse and protected scope

Existing ContextRead was directly verified to own REPEATABLE READ + READ ONLY
and a new connection. It is unchanged and not used for management mutations.
Historical membership/candidate projections require active resources and cannot
support authorized suspended-resource recovery; new invoker projections retain
lifecycle facts instead of relaxing historical functions. No S01/S02/S03 source,
domain aggregate, accepted migration, runtime, frontend or verifier was changed.
Only existing `scripts/check_import_boundaries.py` gains a narrow explicit
public-Governance-facade import allowance for this adapter; no layer is globally
opened. It was already an authorized modified path, not one of 1898 protected
unchanged paths. Those raw preservation bindings remain intact.

## Consistency and concurrency

Same connection alone is not protection against revoked authority. The source
protocol first takes the existing Identity installation advisory lock 310016,
then SHARE table locks in fixed Identity -> Organization -> Governance order.
The lock helpers cover principals/credentials/sessions, resources/memberships,
roles/assignments/permission bindings and the fixed initial platform grant.
READ COMMITTED is required so facts read after lock waiting see completed
writers; REPEATABLE READ is denied. Locks are held until the owner's root ends,
blocking ordinary uncoordinated DML revocation/lifecycle/version writes too.
Identity is re-read after Policy evaluation and current clock is checked against
absolute/idle validity. Every participant query re-enters S02's active/root/
driver/autocommit guard; failures poison the shared latch.

This is coarse locking, not a production scalability claim. Concurrent
management writers upgrading SHARE to write locks can deadlock: existing
database_call maps deadlock/serialization failure to a conflict, not a retry or
allow. All root changes, autocommit, nested roots and physical-handle replacement
remain S02 responsibility and are regression-tested there.

S05/S06 must freshly call authorization immediately at protected mutation
boundaries and preserve lock/root ownership through canonical Audit and sole
commit. They must bound clock/acquisition time, validate post-write state and
target, resolve final function ownership/RLS/capability composition, and handle
deadlock by full rollback. The functions here deliberately do not acquire a
definer role to make private source tests pass. Current normal verifier and
S02 commit remain fail-closed. No successful SQL commit was introduced.

## Actual offline evidence

Dedicated .venv-fp005: Python 3.12.10, pytest 8.4.2, Ruff 0.12.0,
SQLAlchemy 2.0.41, psycopg/psycopg-binary 3.2.9, Alembic 1.16.2.
pip check: no broken requirements. No installation/upgrade.
PYTHONDONTWRITEBYTECODE=1, PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 and pytest
`-p no:cacheprovider` used. No persistent pytest cache was requested.

Targeted synthetic SQL + real canonical Policy tests and full regression results
are recorded in `docs/fp005-s04-validation-results.json`; tests of SQL projections
use synthetic rows and prove neither actual RLS nor actual SQL concurrency.
Targeted S04 test population is now **58** and the combined offline run is
**437 PASS / 19 SKIP**; the 58 are included in the 437 and are not double-counted.
Full FP005/parity, selected context/policy and offline FP004 tests were executed.
The 19 skipped tests are exactly PostgreSQLContracts in
`tests/fp004/test_persistence_contract.py`, gated by absent
EAAG_FP004_RUN_POSTGRESQL=1. They are retained historical-target tests and must
not run for this slice. No skip is counted as a pass.
The legacy workspace-fixture helper test imports historical integration
fixtures and was not selected; actual integration/context and integration/policy
suites were not run. Initial collection failures from missing fixture PYTHONPATH
were recovered using the explicit verified offline file list; logs are retained.
Initial targeted fixture used an invalid opaque token shape; corrected to the
canonical token generator, not a product authentication bypass.

## Completion disposition

WP-S04-01 through WP-S04-04 source requirements and their dedicated executable
offline scenarios are now covered (see the requirement-to-test map in
`docs/fp005-s04-validation-results.json`). The coordinator now propagates
canonical `DomainError` subclasses unchanged and converts only unexpected
evaluator/infrastructure exceptions to uniform unavailability; no result, effect
or obligation path can surface as authorization success.

Explicitly deferred to real PostgreSQL validation (Owner S08): actual SQL
function syntax/ownership/search_path, RLS and capability privileges, and real
concurrent revocation/suspension race and deadlock semantics. The SHARE-lock
design blocks uncoordinated writers during the authorization window; a
management writer upgrading to a write lock can still deadlock and must fail
with full rollback, never a silent retry or allow.

Do not reconstruct S01–S03; this checkpoint is deterministic and complete for
the S04 offline scope. S05 integration must be implemented against the final
exact transaction owner, not this source-candidate arrangement.

## S05 handoff and prohibited actions

S05 must integrate mandatory canonical Audit on this exact root with no
participant commit and no synthetic Audit success. Denials must be durably
handled according to the final operation transaction policy. S06 owns runtime/
capability activation, not S04. S08 must test actual syntax/ownership/RLS/
privileges/revocation races/deadlocks/timeouts and rollback on the dedicated
Owner target. No PostgreSQL access, migration execution, Docker operation,
credential read, protected infrastructure change, staging, commit, push,
production activation or FP006 implementation occurred.
Formal A01–A55 matrix remains byte-preserved: 4 PASS / 51 BLOCKED.
