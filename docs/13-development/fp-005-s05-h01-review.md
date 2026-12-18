# FP005 S05-H01 — validation reconciliation and security review

Owner explicitly authorized H01 and S05-AD-021–029, not engineering acceptance.
The [decision register](fp-005-s05-audit-decisions.md) preserves 001–020 and
historical blockers. Original incomplete S05 evidence is unchanged.

## Checkpoint and failure traceability (WP-H01-01/02)

Starting candidate SHA256:
`7069a0aaf4e3b0a3226b29c4cb5fdaa9ce6a087479e71d8d3b5632ce7ce4cf7f`.
89 proposed / 17 modified / 72 new; 87 direct / 1898 protected / 18 exclusions /
two self exceptions. Full bindings/status/index and S04 snapshot verified.
Acceptance artifacts are byte-bound, unchanged: 4 PASS / 51 BLOCKED.

All six node IDs from `docs/fp005-s05-validation-results.json` were executed
individually with `.venv-fp005/Scripts/python.exe -B -m pytest -p no:cacheprovider
<node-id> -q`: every one failed, exit 1. The same six together failed, exit 1,
6 FAIL. Working directory was repository root; Python 3.12.10, pytest 8.4.2.
PYTHONDONTWRITEBYTECODE=1, PYTEST_DISABLE_PLUGIN_AUTOLOAD=1,
EAAG_FP004_RUN_POSTGRESQL=0; established workspace PYTHONPATH only in parent.

| Exact node ID | Reproduction / root cause | Baseline relationship / correction |
|---|---|---|
| `tests/audit/test_audit_lease_hardening.py::AuditLeaseOfflineContracts::test_incremental_graph_single_head_and_exact_predecessor` | Expected `['s072_001']`; actual `['fp004_002','fp005_005']` | Confirmed stale historical assertion against explicitly documented FP005 branch; reconcile exact entire graph under AD-021/022/023 |
| `tests/architecture/test_access_boundaries.py::AccessBoundaries::test_import_has_no_network_or_migrations` | `ModuleNotFoundError: eaag_control_plane` in `python -I -c` | Source import-side-effect test; bounded source bootstrap under AD-024–026 |
| `tests/architecture/test_coordination_boundaries.py::CoordinationBoundaries::test_import_starts_no_services_or_migrations` | same | Source composition import must not start services/migrations; same bounded bootstrap |
| `tests/architecture/test_identity_boundaries.py::IdentityBoundaries::test_identity_imports_start_no_network_or_migration` | same | Source Identity import must not start network/migrations; same bounded bootstrap |
| `tests/architecture/test_persistence_boundaries.py::PersistenceBoundaries::test_new_composition_import_does_not_connect_or_migrate` | same | Source persistence composition import must not connect/migrate; same bounded bootstrap |
| `tests/architecture/test_slice_boundaries.py::ImportBoundaryTests::test_all_implemented_modules_import_without_network_initialization` | `ModuleNotFoundError: eaag_domain` | Source-wide import/no-network/forbidden-framework test; replaces single policy path with validated allowlist, preserves all forbidden imports |

Five failures are confirmed test execution infrastructure/environment defects.
No workspace distributions are installed in the existing pinned venv. None of
these five tests asserts installed-package independence: source AST checker and
explicit source path in the fifth demonstrate their objectives. `-I` ignores
PYTHONPATH. Historical relationship is **source-based inference**, not a claim
that an old checkout was executed: six original protected hashes are bound by
the historical snapshots and unchanged test sources; pre-S05 graph is reconstructed
from verified source excluding only S05's additive migration. Active candidate
was never restored/rewritten to recreate history. Failures prevented architecture
assurance; suppressing them would have hidden potential effects/dependencies.

All six corrected tests were rerun individually, each 1 PASS, exit 0.
Final generated evidence records current exact commands, output and exit codes.

## Migration graph (WP-H01-03)

Authority: `fp-005-infrastructure-handoff.md` Stage 04 explicitly documents
`s072_001 → fp005_000 → fp005_001` and unchanged FP004 wrappers restricted to
FP004 marker. `fp-005-resumed-engineering.md` also records the new target branch;
accepted S01–S04 extend it. `fp-004-owner-engineering-acceptance.md` preserves
executed FP004 `fp004_001/002`. This is not inferred solely from source heads.

Full graph (all labels/dependencies None):

```text
s02_001 → s03_001 → s04_001 → s04_002 → s04_003
 → s041_001 → s041_002 → s041_003 → s051_001
 → s06_001 → s063_001 → s064_001 → s072_001
   ├─ fp004_001 → fp004_002
   └─ fp005_000 → fp005_001 → fp005_002 → fp005_003
      → fp005_004 → fp005_005
```

Only base `s02_001`; only branch point `s072_001`. Pre-S05 heads:
`fp004_002`, `fp005_004`; current: `fp004_002`, `fp005_005`.
Branches are independently guarded target lineages, not independent ancestral
roots. FP005 baseline reuses the unchanged canonical FP004 SQL bodies, not its
marker-specific Python wrappers. No merge/relabel/revision rewrite.
Reconciled test asserts ALL 21 exact predecessor relationships, unique complete
revision set/count, exact two heads, base, branch point, no labels/dependencies.
Alembic revision traversal detects missing predecessors/cycles; exact set/count
also rejects duplicates/orphans/unexpected heads. Historical assertions remain.
S08 must use guarded FP005 branch-specific migration contract, never bare
ambiguous `upgrade head` or FP004 wrappers on FP005. Actual S05 SQL validity,
installation and privilege behavior are not established by this graph.

## Isolated import strategy (WP-H01-04)

`tests/architecture/isolated_workspace.py` is a child-test-only helper:
requires `sys.flags.isolated == 1`, deterministically resolves six allowed
package source paths inside the repository, requires package `__init__.py`,
never inserts repository root/CWD/environment paths, verifies all loaded workspace
module `__file__` and package `__path__` origins. No package install, no runtime
source change, no global environment mutation. All original socket guards,
forbidden dependency assertions, migration absence checks, subprocess failure
status and timeouts remain. `-I` remains in every child invocation.
H01 negative controls reject missing paths, unexpected/test module origins and
non-isolated mode; a deliberately loaded forbidden dependency still fails.
Untrusted PYTHONPATH is ignored. These controls are not installed-wheel tests.

## Comprehensive source review (WP-H01-05)

Review scope: all six S05 modules, application internal contracts/orchestration,
S05 Python/SQL migration, canonical Audit domain/store, S02 failure latch,
S03 initial-administration contracts, S04 management Policy boundaries,
logging adapter and S05 tests. No unrelated refactoring.

| Requirement / decisions | Review finding and evidence |
|---|---|
| Durable intent / AD-001, canonical audit-event.md:32/42 | PASS source: transaction-local management staging is not external effect; same root commit precedes success. No external dispatch/source/secret/exposure effect is introduced or authorized in callbacks. Actual atomicity DEFERRED_TO_S08. |
| SEC01 / AD-001–004 | CONFIRMED_DEFECT corrected: unordered set of actions admitted reversed initial sequence; enforce implementation order organization.create / workspace.create / organization.initial-administration. Types are ORGANIZATION_CHANGE / WORKSPACE_CHANGE / ORGANIZATION_CHANGE; platform / owning org / owning org; issuer actor separate from administrator resource. Authoritative SEC01 requires atomic explicit grants and Audit, not global total event order; this is the bounded implementation order. Existing positive three-event test checks exact scope/resource and same physical mocked root; new reversed-order test poisons before append. |
| Business root mandatory success | CONFIRMED_DEFECT corrected: ID-only gate could accept a terminal failure fact sharing a required ID. Commit now verifies matching typed staged facts, IDs and SUCCEEDED outcomes, in addition to original exact mandatory set/latch/active-root checks. |
| Participant ownership boundary | CONFIRMED_DEFECT corrected: staging callback previously received the owning root and therefore its commit/rollback methods. It now receives no owner; trusted use cases close over borrowed application services only. Existing business-stage tests exercise the same operations through test-owned closures. S06 composition must supply borrowed ports, never ownership handles. |
| Sequential roots / AD-002–004/008 | CONFIRMED_DEFECT corrected: failed business factory could be called again. Attempt latch now prohibits retry. Distinct SQLAlchemy wrapper on prior DBAPI connection also rejected using retained original driver identity. No Audit-only business repositories, callbacks, source or secret access. |
| Startup uncertainty / AD-011/017 | CONFIRMED_DEFECT corrected: Audit constructor cleanup uncertainty was lost to generic startup failure. Bounded internal AuditRootStartFailure carries cleanup classification only; original denial remains and both MANDATORY_AUDIT_FAILED / AUDIT_ROLLBACK_INDETERMINATE are observable. |
| SQLSTATE/commit/rollback / AD-011 | PASS conservative source classification: known transaction-rejecting SQLSTATEs roll back; transport/unknown completion invalidates and stays indeterminate. No replay or fabricated terminal event after uncertain business outcome. Actual driver states/pool cleanup DEFERRED_TO_S08. |
| Actor/resource/partition / AD-004/014 | CONFIRMED_DEFECT corrected: resource ID allowlist alone permitted a wrong kind; participant now checks action-specific kind. Actor/scope/correlation, unresolved-auth-only platform partition and redacted metadata remain enforced; cross-tenant/actor tests remain. |
| S04 Policy and isolation | PASS preservation: no S04 Context/Policy/discovery source changed; regression suite retained. Audit binding is a trusted internal snapshot, NOT authentication/authorization. S06 must derive it from verified Identity/Context and canonical PDP; UI/input objects never grant scope. |
| Diagnostics AD-012–020 | PASS source: mandatory port, five immutable validated code/correlation payloads, fixed logging identity/template ERROR, no exception/traceback/resources, no DB dependency, no no-op/test helper, no recursion/retry/fallback. Reporting failures remain in returned internal OperationResult, not public DomainError. |
| Logging handlers/DI/observable output | DEFERRED_TO_S06: no global handler/configuration/wiring activation; normal return is delivery unconfirmed, filtering/suppressed errors remain possible. |
| Migration source | PASS static: qualified canonical tables/outbox, SECURITY INVOKER, restricted pg_catalog search_path, explicit owner, PUBLIC/runtime EXECUTE revoked, no grant/RLS expansion, fixed canonical platform scope, validated actor/action/type/outcome/IDs, lock/head/capacity checks, forward-only guarded wrapper/hash/predecessor. No business-table writes. SECURITY DEFINER review NOT_APPLICABLE: new function is INVOKER. Runtime capabilities remain disabled. |
| Migration/live RLS/capacity/locks | DEFERRED_TO_S08: no claim of SQL syntax execution, actual privileges/RLS, physical lock/concurrency/connection-loss/cleanup/capacity behavior. Existing Identity→Organization→Governance ordering unchanged; Audit follows business authorization; Audit-only does not reacquire those business locks. |
| Crash window AD-009/018 | PASS documented limitation: pre-confirmed-Audit-only-commit loss remains accepted; no zero-loss/crash-safe/exactly-once or guaranteed diagnostic delivery claim. |

New regression tests reside in `tests/fp005/test_s05_h01_bootstrap.py` and
the two existing S05 test files. All corrections are within S05 source paths;
no historical migration, public DomainError, canonical schema or runtime factory
changed. There are no architectural changes to approved transaction roots.

## Validation and preservation (WP-H01-06/07)

Actual final commands/results and protected before/final hashes:
`docs/fp005-s05-h01-validation-results.json`. The original six failures and old
S05 results remain in their original evidence file.
Inventory generator retains exact H01 starting candidate bytes; six authorized
test paths are reclassified with original protected rows and explicit Owner
references, never silently dropped. All remaining protected/excluded bytes and
acceptance artifacts must verify before classification. No new self exceptions.

## Handoff and limits

S06 remains NOT_STARTED: mandatory adapter injection, actual handlers/levels/
filters/output, trusted binding creation, activation guards and complete
connection handle lifecycle remain separate runtime obligations. Startup
rejection/ambiguity must never return a live uncertain connection to the pool.
S08 remains unexecuted: branch-specific guarded migration, atomicity/RLS,
SQLSTATE/concurrency/locking/connection loss/commit ambiguity/cleanup,
Audit-only failure/capacity/crash windows. No credentials or retained targets
accessed. Gate A BLOCKED; Production DISABLED; FP006 NOT_STARTED.
Offline validation is not Owner acceptance or authorization to begin S06.
