# FP005 S06 — Owner-approved canonical history interoperability decisions

The Owner resolved `FP005-S06_BLOCKED_PROTECTED_IDENTITY_AUDIT_INTEGRATION`
at the authorization level, not by claiming implementation or live validation.
S05-AD-001–029 and bounded S05/H01 engineering acceptance remain effective.

| ID | Owner-approved requirement |
|---|---|
| S06-AD-001 | One platform history supports valid Identity and Management representations without exposing history through Identity APIs. |
| S06-AD-002 | Reconstruction compatibility never grants write authority. |
| S06-AD-003 | Keep closed Identity taxonomy, resource-free writes, actors, scope, ownership and sanitized errors. |
| S06-AD-004 | Use one minimal shared canonical reader at an allowed dependency boundary; no reverse FP004→FP005 dependency or arbitrary permissive hook. |
| S06-AD-005 | Preserve schema/taxonomy/actor/resource/partition/sequence/link/digest validation and historical meaning. |
| S06-AD-006 | Never filter, reorder, rewrite, rehash, truncate or silently normalize history. |
| S06-AD-007 | Only fp004_identity.py is additionally authorized for protected source reclassification, retaining original binding/before hash/rationale/final hash. |
| S06-AD-008 | Previously valid FP004 histories/digests remain valid; malformed histories remain rejected; no data migration. |
| S06-AD-009 | Keep existing writers/store/partition/chain; no parallel canonical authority. |
| S06-AD-010 | Reproduce reader/writer failures, validate INT-01–16 and regressions, preserve inventory; interoperability resolution is not S06 completion. |

Authorized protected path:
`packages/persistence/src/eaag_persistence/fp004_identity.py`.
Verified before SHA256:
`0900ef9241a39a564fb575f484f494871d787325265f500732b3a409361abce4`.
The original discovery evidence is preserved, not reclassified as a passing run.
Current blocker checkpoint snapshot: `docs/fp005-s06-resumption-starting-candidate.json`.

Chosen reader placement: persistence-owned `platform_audit.py`, depending only on
canonical domain Audit/value/error contracts. Identity and Management delegate
to it; neither imports the other's writer. No caller-supplied validation callback.
Existing SQL Identity write constraints remain authoritative; matching early
source validation must not broaden them. Complete previous-link validation does
not detect a removed terminal suffix without a separate trusted head anchor.

## Capability migration authorization — S06-AD-011–025

The Owner accepted the interoperability correction under
`S06-INTEROP-OWNER-ACCEPT-001`, bounded to source/offline validation, and resolved
the migration-source authorization blocker. This does not claim implementation
of fp005_006 or full S06 acceptance.

| ID | Owner-approved requirement |
|---|---|
| S06-AD-011 | Exactly one forward capability migration source candidate fp005_006 is authorized; no execution. |
| S06-AD-012 | Exact predecessor fp005_005; no extra branch, merge or dependency. |
| S06-AD-013 | Preserve all historical bytes and 21 relationships, root s02_001, branch s072_001 and FP004 head; authorized FP005 head becomes fp005_006 when implemented. |
| S06-AD-014 | Define the authoritative management_allowed() contract and required envelope, not unconditional success. |
| S06-AD-015 | Revision alone cannot prove capability availability. |
| S06-AD-016 | Missing/contradictory/unverifiable signatures, privileges, roles, ownership, security settings and predicate evidence fail closed. |
| S06-AD-017 | Minimum authoritative privileges only; no generic privileged execution. |
| S06-AD-018 | No direct runtime protected-table access, broad inheritance/ownership/role-switching workaround. |
| S06-AD-019 | Review each function's caller/owner/mode/path/PUBLIC/RLS/actor/scope/transaction/error boundary. |
| S06-AD-020 | Capability availability, composition readiness and operational authorization remain independent. |
| S06-AD-021 | Bounded fp005_target.py and exact graph-test updates authorized; preserve current classification and before/final evidence. |
| S06-AD-022 | No dummy markers/registry/fallback/no-op/direct-table/RLS bypass or hidden SQL outside migration graph. |
| S06-AD-023 | S06 source/offline implementation; S07 harness preparation; S08 separately authorized actual live execution. |
| S06-AD-024 | Exact graph/historical preservation, source security review, simulated verifier/runtime tests, regressions and preservation required; static is not live proof. |
| S06-AD-025 | Continue all S06 work after capability source resolution unless an actual unresolved conflict is found. |

Resolved paths/classes before any capability edit:

- `packages/persistence/src/eaag_persistence/fp005_target.py`: already candidate,
  SHA256 `57e64536c75c2bf1300e3139b02aa088acfaa7d2efbb0c72543f2ed5c715ce3c`.
- `tests/audit/test_audit_lease_hardening.py`: already candidate under H01,
  SHA256 `6237409f47eddaf97c578da9966e2b7544d6df902acfd8a4c44d3d6b2b7c1399`.

Neither path is reclassified again. The new coordinated-writer contract stop
is documented in [capability envelope preflight](fp-005-s06-capability-preflight.md);
the migration authorization above is not being re-requested.

## H02 — Option D, dedicated bounded coordinated management

Explicit Owner direction, not H02/S06 acceptance or operational authority:

| ID | Accepted requirement |
|---|---|
| S06-AD-026 | Ordinary Identity keeps eaag_s03_identity, READ COMMITTED and existing permissions/semantics. |
| S06-AD-027 | Dedicated management routing derives from trusted operation semantics, never caller flags. |
| S06-AD-028 | Coordinated work starts SERIALIZABLE before transactional work; no downgrade/fallback. |
| S06-AD-029 | Requester/business actor/subject/approver/Policy/session/effective/capability principals remain distinct. |
| S06-AD-030 | Capability independently enforces operation/scope/actor/subject/approval/Policy/intent/lifecycle/Audit. |
| S06-AD-031 | GUCs/selectors/booleans/IDs/ownership/current_user alone are not authority. |
| S06-AD-032 | Preserve coordinated-writer invariant; only demonstrated equivalent/stronger forward refinement. |
| S06-AD-033 | Derive managed lifecycle from authoritative domain contracts; undefined paths stay denied. |
| S06-AD-034 | Preserve accepted atomicity/intent/Audit/continuity; no parallel chain or collapsed required boundaries. |
| S06-AD-035 | Explicit conflicts/idempotency/duplicate/known/unknown outcomes; no retry after unresolved commit. |
| S06-AD-036 | Least-privilege closed coordination, no unrestricted Identity escalation/table rights/role membership. |
| S06-AD-037 | Only authorized fp005_006 after fp005_005; no historical edit/merge/new dependency. |
| S06-AD-038 | Separate source/static/offline/preservation/live/operational/production evidence categories. |

[Normative H02 contract and feasibility](fp-005-s06-h02-coordinated-management-execution.md).
The prior Identity/READ COMMITTED rule remains authoritative for ordinary
Identity; the new coordinated management profile is SERIALIZABLE. This is not a
global Identity profile change. Prior failure evidence remains historical.

## Governance/lab/H02 resolution — explicit Owner authorization

| ID | Accepted requirement |
|---|---|
| S06-AD-039 | ENG-GOV-001 permits scoped contract-preserving accepted implementation evolution with before/final provenance and regressions; material trust/security/product changes remain Owner-reserved. |
| S06-AD-040 | ENG-LAB-001 permits new isolated disposable synthetic PostgreSQL lab, development credentials/images/dependencies/migrations/security tests; production and retained targets remain forbidden. |
| S06-AD-041 | Dedicated bounded management login/profile is authorized; exact internal names delegated, ordinary Identity and existing coordination NOLOGIN unchanged. |
| S06-AD-042 | Protected durable approval binding and authoritative issuer within existing authorization architecture are authorized; no Boolean/GUC proof, external PKI/service or parallel Policy/Audit. |
| S06-AD-043 | Approval binds actor/operator/subject/operation/scope/Policy/intent/validity/consumption as applicable; execution independently verifies authoritative persistence and prevents substitution/replay. |
| S06-AD-044 | Approval consume/mutation/success Audit follow explicit transaction/rollback/unknown-outcome rules; no automatic replay or unresolved-commit retry. |
| S06-AD-045 | Development live integration is independent of formal S07/S08 and production authority; preserve immutable historical evidence/migrations and append actual execution provenance. |

[Governance policy](engineering-governance-evolution.md).
The prior profile/approval prerequisite decisions are resolved by this Owner
authorization; prior reports remain historical. Implementation and actual
validation must be reported separately and are not presumed complete.

## fp005_006 capability envelope — delegated implementation record

Baseline repair is closed (Owner Stage A: fp005_004 and fp005_005 now create
successfully, ledger fp005_005 on cluster 7720300443366457382). These forward
capability decisions implement already authorized S06 direction; no new Owner
authority is claimed.

| ID | Implemented contract |
|---|---|
| S06-AD-046 | fp005_006 after fp005_005 defines the protected durable approval record, SECURITY DEFINER issuer (eaag_fp005_operator only) and consumer (eaag_fp005_management only), plus a real non-constant readiness predicate. |
| S06-AD-047 | Three bounded roles: eaag_fp005_approval_owner (NOLOGIN owner), eaag_fp005_operator (issuer), eaag_fp005_management (executor); development-only LOGIN credentials are lab-provided, production credentials remain S07/S08. |
| S06-AD-048 | Coordinated canonical Audit accepts READ COMMITTED (ordinary) AND SERIALIZABLE (coordinated) via a bounded CREATE OR REPLACE of audit.fp005_append_management; ordinary Identity fp004 audit stays READ COMMITTED only. |
| S06-AD-049 | Coordinated-writer guard refinement adds eaag_fp005_management to the SERIALIZABLE-gated coordinated writers, preserving eligibility, migrator/admin and legacy coordination semantics. |
| S06-AD-050 | Management profile has no direct tenant/Audit/approval table access, cannot issue approvals, and ordinary Identity cannot consume; least privilege via exact bounded EXECUTE grants only. |

The guard refinement and audit isolation broadening are security-equivalent (a
bounded, non-superuser, NOBYPASSRLS, SERIALIZABLE-gated role; and accepting a
stricter isolation alongside the original). Actual behavior is Owner-validated in
Stage A/C and CAP tests, not inferred from source. Material lifecycle semantics
beyond authoritative suspend/reactivate remain rejected; no transition invented.

## H02-R02 capability integration and execution completion - Owner decisions

Registered 2026-12-17 from explicit Owner H02-R02 direction; prior decisions preserved.

| ID | Accepted requirement |
|---|---|
| S06-AD-046 | Bounded SECURITY DEFINER management execution entrypoints are authorized. |
| S06-AD-047 | Use a dedicated NOLOGIN execution owner with minimum necessary privileges; no SUPERUSER or BYPASSRLS. |
| S06-AD-048 | Runtime roles retain no direct protected-table access and no unrestricted role switching. |
| S06-AD-049 | Approval consumption, business mutation, Durable Intent and canonical Audit must be atomic. |
| S06-AD-050 | Capability verification must provide sanitized, actionable failure diagnostics while remaining fail-closed. |
| S06-AD-051 | PostgreSQL integration tests must be isolated and repeatable. |
| S06-AD-052 | Preserve already-applied fp005_006; corrective/completion SQL uses forward migration fp005_007. |

### Owner-reported fp005_006 execution evidence

Candidate `432eb32d32c6a1ff6e0d1aaa50125e8eb2ca6f66b640f4604c3f6fbd01505a38`,
cluster `7720300443366457382`: migration `fp005_006` PASS from ledger `fp005_005`
to `fp005_006`; source/wrapper tests 67 PASS; actual PostgreSQL integration
22 PASS / 7 FAIL (CAP profile verifier, issuer privilege, and five fixture
isolation failures); Stage A `OWNER_EXECUTION_FAILED_STOP`; Stage C not
executed; production disabled. This is capability/fixture failure, not a
migration creation failure. Raw evidence record:
`docs/fp005-s06-capability-owner-evidence.json`.

### Forward migration fp005_007_management_execution

- Repairs approval-owner schema/function visibility and management ledger read;
  revokes standalone issue/consume paths.
- Adds protected durable-intent table and exact actor/session/payload digest
  binding to approvals, with independently validated active Identity session,
  active operator/subject, platform/tenant role authority, scope, operation,
  expiry, consumption and revocation.
- Adds NOLOGIN `eaag_fp005_execution_owner` with bounded table DML owned by
  four closed SECURITY DEFINER execution entrypoints; no dynamic SQL, no runtime
  protected-table grant, no role switch. Transaction-local scope GUC only selects
  RLS rows after authoritative validation; it is not authorization.
- Business mutation, approval/intent consumption and canonical platform Audit +
  outbox are in the same transaction/root; failure rolls all back.
- Readiness predicate checks actual objects, owners, roles, ACLs and grants.
- Verifier reports sanitized step + SQLSTATE diagnostics and fail-closed failure.

Source prepared, not executed by agent. CAP-01..20 matrix:
`docs/13-development/fp-005-s06-cap-validation-matrix.md`. Remaining limitations:
production activation/formal S07/S08 are NOT_STARTED; managed lifecycle remains
authoritative-only (coordinated unresolved transitions remain denied); ordinary
Identity remains READ COMMITTED.

## H03 final validation closure and audit capacity architecture - Owner decisions

Registered 2026-12-17 from explicit Owner H03 direction; all prior decisions
S06-AD-001 through S06-AD-052 are preserved.

| ID | Accepted requirement |
|---|---|
| S06-AD-053 | Permit controlled evidence-bound reuse of successful historical Owner evidence only when candidate integrity, evidence provenance, dependency equivalence and unchanged relevant source are established; fail closed to full SECURITY -> A -> C otherwise and never relabel old evidence as new execution. |
| S06-AD-054 | Prepare a completely independent disposable PostgreSQL FP005 final lab for clean-install/latest-baseline validation without modifying, resetting, reconstructing or repurposing the retained Engineering Lab. |
| S06-AD-055 | Prepare actual organization-outbox capacity exhaustion/recovery and platform 4096-limit characterization using synthetic data only on an independently verified disposable target; no destructive testing against the retained lab. |
| S06-AD-056 | Treat all 19 previously skipped FP004 PostgreSQL contract tests as required preservation evidence; prepare a separate disposable FP004 target and never execute FP004 wrappers against an FP005 target. |
| S06-AD-057 | A permanent lifetime limit of 4096 canonical platform audit events is not accepted as the final enterprise product architecture; investigate the authoritative contract and propose a sustainable resolution before S06 acceptance. Architectural analysis/design only is authorized, not an unreviewed change to canonical audit semantics. |

H03 remains source-prepared pending Owner validation and explicit architectural
approval. No `fp005_008`, privilege change or active resume skip is authorized.

## H04 scalable Audit and independent migration execution - Owner decisions

Registered 2026-12-17 from explicit Owner H04 direction; all prior decisions
S06-AD-001 through S06-AD-057 (including the existing historical duplicate
H02/H02-R02 identifiers) are preserved without rewriting.

| ID | Accepted requirement |
|---|---|
| S06-AD-058 | Implement an additive, target-profile-aware FP005 migration adapter; preserve historical migration sources and prove equivalence with historical wrapper controls. |
| S06-AD-059 | Implement an independent FP004 target adapter; preserve all 19 original PostgreSQL contract tests and their assertions; minimal source changes solely for explicit verified target profile acceptance are authorized and documented. |
| S06-AD-060 | Implement Option D as the bounded S06 Audit capacity architecture; Option B remains the long-term direction. |
| S06-AD-061 | Remove the permanent 4096-event platform Audit lifetime limitation and implement bounded history access and incremental hash-chain verification while preserving existing security and transaction boundaries. |
| S06-AD-062 | Authorize source-level implementation of `fp005_008_platform_audit_capacity` and related product source changes within the approved architecture; operational migration execution remains Owner-only. |
| S06-AD-063 | Defer advanced archival, retention, segmented history, external immutable archives, archive checkpoints and restoration infrastructure to a future governed work package. |
| S06-AD-064 | Consolidate all authorized source changes before final operational validation; use evidence-bound resume only for demonstrably unaffected gates and execute all gates affected by product/migration changes. |
| S06-AD-065 | Preserve historical fp005_007 exhaustion characterization; prove successful operation beyond 4096 events under fp005_008; verify the exact organization backlog capacity boundary and authorized recovery semantics. |

H04 state: **FP005-S06-H04_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
No operational Docker/PostgreSQL/test/linter/validator execution was performed
by the agent. Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED.
Archival/retention remains deferred; no `fp005_009` is authorized.

## H04-R01 validation bootstrap hardening - delegated implementation record

Registered 2026-12-17 as validation-tooling remediation only; no new product or
architecture decision is claimed and all prior decisions S06-AD-001..065 are
preserved unchanged. The Owner-reported H04 attempt on candidate `57c1092a...`
passed candidate integrity but `RetainedMigrationPreflight` failed with
`ModuleNotFoundError: No module named 'eaag_domain'` before `fp005_008`.
R01 adds a centralized inert validation bootstrap, hardens the PowerShell
orchestrator/interpreter propagation, adds a non-operational sanitized bootstrap
preflight and source tests. It does not change product Audit, canonical digests,
`platform_chain_state`, `fp005_008` SQL/wrapper, historical migrations,
privilege/RLS/Audit guards, Identity/Management authorization or organization
capacity semantics. `FULL_SECURITY_A_C_REQUIRED` remains mandatory; no
evidence-bound resume skip is authorized. Status:
**FP005-S06-H04-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**; Gate A BLOCKED,
Production DISABLED, S07/S08/FP006 NOT_STARTED; no `fp005_009`.