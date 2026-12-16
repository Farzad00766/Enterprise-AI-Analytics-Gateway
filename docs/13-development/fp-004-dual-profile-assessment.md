# FP004-D01 — Dual controlled persistence profiles

Superseded blocker disposition: B01–B05 now implemented and exercised on the
dedicated new target; [actual execution](fp-004-postgresql-executed.md).
The following assessment is the original source-discovery checkpoint.

Latest integrated execution checkpoint:
[B04 implemented, B05 Memory corrections, B03 verifier groundwork and actual Docker preflight](fp-004-integrated-engineering-progress.md).
The original discovery findings below explain the earlier blocker; B04 and the
Memory side of B05 have now been remediated, without a claim of SQL parity.

Decision: **OWNER_APPROVED**, Option C, by the explicit FP004-D01 task.
Implementation: **EAAG-FP-004_BLOCKED** for PostgreSQL, not merely awaiting
protected execution. No Owner acceptance. Gate A BLOCKED; Production DISABLED.
No browser/visual workflow is authorized.

## Source-confirmed material conflicts

1. `packages/persistence/src/eaag_persistence/audit.py`,
   `PostgresAuditStore.append_intent_on`, accepts organization scope only.
   FP-004 constructs canonical platform AuthenticationAudit, including bootstrap
   before an organization exists. `s06_001_audit.sql` explicitly rejects platform
   audit writes. Replacing scope with a synthetic organization is not permitted.
2. Identity verifies `eaag_s03_identity`; Audit requires the restricted
   `eaag_s06_audit` capability. No accepted platform Audit participant for the
   Identity physical connection was found. Sequential independent commits break
   mandatory atomicity. `s041_test.audit_intents` is not canonical durable Audit.
3. `configuration.verify_target` fixes database `eaag_slice02_test` and marker
   `eaag-slice02-disposable-synthetic-only-v1`. A new dedicated target requires
   additive target-policy remediation; do not overwrite historical constants.
4. `identity_runtime.current` holds `ControlledStore.lock` across service
   validation, Policy/read/Audit. Persistent enforcement needs an owning
   database read transaction, not a process-local lock around separate commits.
5. Persistent `identity.reserve` uses fixed windows; Memory uses sliding
   timestamps. Window-boundary semantics are not equivalent.
6. `s041_002_platform_bootstrap.sql` forbids disabling the initial platform
   subject; the current Memory disable test permits it. Parity needs explicit
   lifecycle disposition, not removal of the persistent guard.

Under RD-P08 and the separately-reviewed security-boundary requirement, these
conflicts block a working composition. No new grant, migration, direct Audit
INSERT, RLS exception, fake successful PostgreSQL or Memory fallback is added.

## Storage reuse assessment

Paths are under `packages/` unless stated otherwise.

| Responsibility / port | Existing Memory | Actual PostgreSQL | Coverage / dependency / remediation / protected validation |
|---|---|---|---|
| Account / IdentityStore, PrincipalRepository | identity-adapters `controlled.ControlledStore` | persistence `identity.IdentityPostgresStore/Transaction` | FP-004 service tests; historical `tests/integration/identity/test_identity_postgresql.py`. Reuse mappings; resolve target/Audit/initial-subject guard; persistent active/version/role negatives |
| Credential / credential, replace_password | same store, SecretText verifier | `identity.py` credential mapping/versioned update | Same suites, real Argon2. No new ORM; require audit-coupled commit, version-race/rollback tests |
| Session / session, add_session, touch_session, revoke | digest records | `identity.py`, fixed audience `eaag-isolated` | Current expiry/rotation/version tests; historical integration. Reuse; persistent owning read transaction/restart tests needed |
| Throttle / reserve | sliding timestamp buckets | `identity.py:reserve`, persisted fixed window | Service/historical integration tests. Resolve boundary semantics; persistent recovery/concurrency/restart validation |
| Bootstrap / arm, consume, initialized, complete_bootstrap | installation flag/digest capability/actual grant | `bootstrap.AtomicBootstrapStore/Transaction`, `platform_grant.InitialPlatformGrant` | Memory uniqueness/rollback; historical bootstrap integration. Reuse fixed same-connection Governance grant; canonical platform Audit and duplicate/restart tests needed |
| Organization / owning context ports | no fabricated tenant for self | `context_organization.membership_projection`, `context_read` | Historical context integration. Not required by self-only APIs; no direct cross-context tables or invented organization |
| Membership / Organization-owned ports | no automatic membership | `membership.Memberships`, owning SQL projection | Historical membership/context suites. Login grants no tenant authority; scope negatives required if later composed |
| Audit / AuthenticationAudit, AuditIntentWriter | canonical AuditService + MemoryAuditStore | `audit.PostgresAuditStore.append_intent_on`, integrity/reconstruction modules | Canonical/secret-free/rollback Memory tests; historical Audit integration. Platform capability and single-commit bridge missing |
| Policy / PrincipalSelfContext | real service validation + ReferenceEvaluator | `context_identity.ContextIdentity` existing session projection; `context_governance` tenant facts | Self/foreign/action/production deny tests; historical context/policy suites. Preserve closed self action and DB-bound authoritative read |
| Transactions / IdentityTransaction | RLock/copy-on-write; Audit before state publication | `identity.IdentityPostgresTransaction`, bootstrap specialization, `coordination.CoordinatedPostgresTransaction` | Memory concurrency/rollback; historical coordination suites. Reuse one physical connection, no synthetic Audit or distributed transaction |

Historical Identity PostgreSQL tests read `.slice02-test/connections.json`, use
SyntheticSecurity and TRUNCATE retained fixture tables. They are **not** the
FP-004 workflow and were neither run nor repurposed.

## Implemented selector / actual status

`eaag_control_plane.identity_profiles` defines explicit `memory` / `postgresql`.
The launcher passes the selection; direct Python CLI requires
`--persistence-profile`. Invalid mode/profile/target fails before construction.
Memory imports no SQL driver, consults no DB configuration and remains functional.
PostgreSQL requires an explicit non-secret isolated target, then fails closed
with the material security conflict. **Working PostgreSQL composition is not
implemented.** No resources acquired, false readiness, public profile switch,
secret lookup, DSN or permissive fallback.

```powershell
.\scripts\fp004-runtime.ps1 -PersistenceProfile memory -Bootstrap
# Diagnostic only: expected failure before any DB access.
# Port is proposed, not verified/reserved.
.\scripts\fp004-runtime.ps1 -PersistenceProfile postgresql -PostgreSQLPort 55484
```

One unchanged `LocalIdentityService`, Argon2Passwords, OpaqueTokens and shared
Policy/Audit event construction remain authoritative. No frontend or HTTP
contract changes. POST login/logout and GET `/api/v1/auth/me` retain cookie,
exact Origin, `X-EAAG-CSRF`, UUID correlation, bounds and sanitized errors.
The fixed custom CSRF header is not a generated synchronizer secret.

## Restart and dependencies

Memory account/credential/session/throttle/bootstrap/Audit state disappears at
restart; explicit bootstrap is required again. No default password or argv secret.
Persistent session requirements remain one-hour absolute, 15-minute idle, current
account/credential version and revocation. Tokens use 32 random bytes and SHA-256,
not a per-process signing key; SQL restart restoration is plausible from these
contracts but **unverified and not composed end-to-end**.

No dependency installed or environment modified for D01. Memory uses `.venv-fp002`
and the approved four-package Argon2 addition. Historical
`tooling/requirements-slice-02.lock` pins SQLAlchemy 2.0.41, Psycopg 3.2.9 and
greenlet 3.2.3. Candidate pins do not prove FP-004 compatibility. SQLAlchemy/
greenlet MIT and Psycopg LGPL-3.0 distribution obligations need exact artifact
review. Required plan: official PyPI/upstream provenance, lock hashes, Python
3.12/Windows wheels, current security/license review, minimal combined graph,
separate approval and hash-required offline install into a dedicated environment.
No protected environment or credential file was inspected.

## Next required review and traceability

Approve concrete mechanics for canonical platform Audit scope/chain and narrow
append/read capability, same Identity/Governance/Audit connection privileges,
dedicated target verifier and throttle/initial-subject lifecycle parity.
Then implement additive adapters/migration candidates, offline transaction
contracts and the executable protected harness.
[Owner handoff plan](fp-004-postgresql-owner-handoff.md).

FR-IDENT-001/002/003, FR-BOOTSTRAP-001 and FP004-F01–F12 remain traced by the
[specification](fp-004-identity-session.md). D01 adds persistent parity,
durability and no-fallback obligations. Protected DoD items 15–24 remain
NOT EXECUTED. Working persistent composition, persistent contract harness and
protected execution workflow remain implementation gaps, not completed features.
