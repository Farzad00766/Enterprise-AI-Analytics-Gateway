# Phase 1 — Slice 04.1 coordination candidate report

## Executive outcome and authorized scope

Implemented isolated cross-context transaction ports, authoritative narrow eligibility
adapters, coordinated tenant AccessService participation, principal disablement capability,
fixed platform role persistence and same-transaction bootstrap grant participation.
This is **Partially complete / PostgreSQL validation pending**, not production authorization.
The user explicitly took responsibility for Docker, service/database tests, commit and push.
No new PostgreSQL result is fabricated; use the [execution handoff](slice-04-1-execution-handoff.md).

Scope contributes only to P1-002, P1-004, P1-006, P1-007, P1-008 and the existing P1-013
bootstrap subset. P1-009/010, groups, general platform/resource administration, Policy Engine,
real OIDC, production Audit/Secrets, emergency recovery and protected endpoints are absent.

## Baseline findings and actual validation

Pre-change inventory contains 778 file hashes, retained outside the repository. Git main
already contained substantial uncommitted Slice02–04 work; none was reset/staged/committed.
Baseline was first blocked by inactive Docker, then an empty disposable PostgreSQL instance
with absent runtime roles. Verified container labels and empty database before rebuilding
only existing disposable roles/migrations/test support using retained synthetic configuration.
Historical database contents were absent on arrival and are NOT claimed restored/preserved.
Historical repository files/evidence were preserved exactly throughout baseline execution.

After recovery the actual existing suite passed **243 tests, zero failures/errors/skips**,
including 31 persistence + 34 Identity + 21 Access PostgreSQL tests. PostgreSQL container
reported 17.7. Existing Python/dependency versions remain those in the Slice03 hash-verified
lock. No package/dependency was added. pip check, import boundaries, Ruff lint/format, Mypy,
JSON Schema/OpenAPI foundation validation all exited 0 at baseline.
See `docs/slice-04-1-baseline-*-tests.json`,
[baseline checks](../slice-04-1-baseline-checks.json) and
[baseline foundation](../slice-04-1-baseline-foundation.json).

Baseline reused the existing runner compiled in memory with only its benchmark destination
literal changed to a Slice04.1 output; runner source was unchanged. This avoids its forced
Slice04 benchmark overwrite. New runner writes only `slice-04-1-*` evidence and clears DB
opt-in flags unless `--postgresql` is explicitly supplied.

All eight Slice04 coordination audit hypotheses were confirmed: independent physical
transactions, synthetic eligibility/grant staging, tenant-only local locks, blocked real
platform persistence/bootstrap and no managed Identity/lifecycle coordination. The old
synthetic paths remain fixtures; they are not silently promoted to production authority.

## Coordination design alternatives and ownership

[ADR-060](../adr/ADR-060-local-security-transaction-participants.md) is **Proposed**.
Sequential commits or compensation cannot satisfy strict atomicity. A shared unrestricted
owner login/SET ROLE violates least privilege. Distributed transactions/workflows are
unnecessary inside this modular monolith. Selected isolated candidate: one physical
Connection/transaction, explicit application ports, owned persistence participants and
narrow static PostgreSQL capabilities. Domain code remains framework-independent.

Coordinator owns lifetime/commit/cleanup, not Principal/Role/permission/password business
rules. Existing AccessService remains responsible for membership, delegation, revisions,
candidate permission resolution and local administrator coverage. Borrowed participants
may request completion but cannot physically commit; outer failure rolls back everything.
Principal disablement uses domain eligibility/version checks and an owning Identity
capability that atomically disables and revokes sessions. No external service call is made
while holding locks. No automatic retry is introduced.

## Coordinated Unit of Work and database privileges

Tenant operations use new `eaag_s041_coordination`: no superuser/BYPASSRLS/role membership,
schema ownership/DDL, Identity credential/session SELECT or generic platform table mutation.
Tenant table grants mirror the existing bounded Access adapter and retain scope RLS.
Identity projection/disablement are explicit function capabilities. Two NOLOGIN restricted
capability owners receive only required column/table privileges, explicit read policies
and fixed `pg_catalog` search paths. PUBLIC function execution is revoked; SQL is static.
Temporary schema CREATE during offline migration ownership transfer is revoked afterward.
Only the offline migration role is a member of capability-owner roles; runtime is not.

Bootstrap uses existing sensitive Identity runtime privileges, adding only a fixed role
projection and fixed grant function. It never gains unrestricted Governance SELECT/INSERT.
The capability owner may inspect credential presence/revoked metadata, never its verifier.
Compromised trusted runtime SQL/GUC manipulation is still a residual risk; database
capabilities are not final policy authorization. Actual privilege effectiveness awaits tests.

## Authoritative principal, organization and workspace eligibility

Identity exposes PrincipalReference, current AccountStatus and ConcurrencyVersion only.
Unknown/type-mismatched principals return no eligible projection. Organization's scoped
invoker projection reads current organization/workspace status/version, verifies immutable
ownership and requires active organization plus active workspace when applicable. Missing
or foreign scope denies; no credential/display-name/session/claim data enters projections.
Reads are transaction-bound, uncached and not final runtime authorization.

## Lock namespaces, order and freshness

Existing bootstrap integer advisory lock 310016 remains installation-only. Organization
locks remain `hashtextextended(orgId,404)`. Disablement acquires principal namespace 405,
then every membership organization in lexical order. Tenant access takes one organization
lock, never a later principal lock. No global tenant lock is introduced; collisions can
serialize unrelated keys, never broaden access. Five-second timeout; failures roll back.
Small tests do not establish deadlock freedom or throughput guarantees.

Discovery includes all memberships, not merely current administrative assignments. New
coordinated transactions use SERIALIZABLE so membership creation/enrollment eligibility
reads and Identity disablement participate in SSI phantom/conflict detection. Old fixture
writers cannot update coordinated coverage; standalone Identity status changes for managed
subjects are rejected by a DB guard. Database operations using arbitrary privileged SQL
remain outside this trusted-adapter guarantee. SSI design is **not verified until real
PostgreSQL race tests run**; projections returned earlier cannot recall committed effects.

## Administrator continuity, disablement and multi-organization behavior

Continuity uses existing explicitly enrolled required permissions, eligible principals,
active organization memberships and exact active RoleAssignments; no universal admin flag.
Disablement checks every enrolled affected organization and rejects the whole transaction
if any loses coverage. Other organizations are not mutated or disclosed through ordinary
query APIs. Narrow synthetic operator approval is required for this platform security path.
Membership/assignment revocation, role edits and enrollment reuse existing domain/application
rules under the shared transaction. Database guards reject legacy managed-subject bypasses.

Organization suspension/reactivation for coordinated coverage is blocked pending reviewed
retention/coverage semantics; no destructive lifecycle was invented. Workspace coverage is
not generalized beyond existing canonical rules. The initial platform subject cannot be
disabled while no approved platform replacement/recovery operation exists.

## Platform role and atomic bootstrap integration

New explicit platform tables do not reinterpret absent tenant scope as platform authority.
The sole candidate role grants exactly `organization.create`, never all future permissions.
Initial assignment has fixed canonical ID, human principal, platform scope, version 1,
active state and singleton uniqueness. Governance reconstitutes actual domain Role and
RoleAssignment before invoking its fixed persistence capability.

`AtomicBootstrapStore` extends the existing Identity transaction without rewriting the
state machine. Existing capability consumption, principal/Argon2 verifier creation, actual
Governance grant, installation completion and synthetic mandatory audit all use the same
physical transaction. No participant commits independently. Completion requires actual
grant staging; a deferred constraint prohibits committing a grant without matching initialized
installation. Operator approval is checked for actual grant redemption as well as arming.
The original synthetic grant composition remains available only as an isolated fixture.
This does not establish real operator identity, production entitlement or durable audit.

## Rollback, audit and authored PostgreSQL tests

Any participant/constraint/audit/commit failure prevents final completion and returns the
connection after rollback. SQLSTATE 40001/40P01 maps to sanitized concurrency conflict with
no automatic retry. Audit exact-True semantics reject false/malformed responses; the new
ledger lives only in separately provisioned `s041_test`, not authoritative Audit schemas.
Delivery, retention, integrity, complete denied-request attribution and outage durability
remain VAL-017 work.

Authored real-PostgreSQL scenarios cover authoritative projections, last-admin disable,
disable racing assignment/membership/role changes, multi-organization rejection/race,
new membership+enrollment discovery race, audit rollback, old Identity-path denial, actual
role privileges, real bootstrap/replay/concurrent redemption, late participant rollback/
retry, fault-injection matrix and initial platform-subject protection. Independent connections
and bounded barriers/future timeouts are used. These are **authored, not executed**.
Barrier-start tests do not exhaust every internal SQL interleaving; deterministic database
wait-point/lock-timeout, network commit-ambiguity and full failure-matrix coverage remain
additional validation work. No unrelated infrastructure exception is counted as a valid race loss.

## Migration and preservation

Frozen s02_001/s03_001/s04_001/s04_002/s04_003 Python/SQL remain untouched.
New candidates s041_001 and s041_002 follow actual head s04_003. They are **unapplied**
by the agent after user handoff. Provisioning includes offline all-row before/after data
comparison, repeat-run evidence and restricted grants. Existing fixture truncation explicitly
includes the new platform assignment FK child; original Identity assertions remain unchanged.
Existing coverage INSERT now names its two legacy columns so adding coordinated metadata
does not break the old synthetic fixture path. No previous result/report is rewritten.

ADR index adds Proposed ADR-060; foundation validation now requires original 001..059 plus
060 and preserves every earlier status rule. This is a narrow validator extension, not a
waiver of existing architecture/security checks. Change inventory records intentional edits.

## Permission catalogue and contract parity

Reviewed existing five grants: organization.create→organization.create/platform,
membership.manage→membership.edit/organization, role.manage→role.edit/organization,
workspace.create→workspace.create/organization, workspace.manage→workspace.edit/workspace.
No confirmed new mismatch required changing them. Grant IDs remain candidates needing
product/security approval, distinct from concrete actions/delegation/final policy decisions.
No wildcard, aliases/prefix inheritance or future analytical permission expansion.
Canonical Role/RoleAssignment/Principal/membership mappings and parity regressions are
preserved. No internal coordinator DTO is added to OpenAPI or JSON Schema.

## Actual offline checks and commands

Final offline suite executed **171 tests, zero failures/errors/skips**
(157 original non-DB + 11 coordinator + 3 architecture tests). pip/import/Ruff/format/Mypy
and Foundation with JSON Schema/OpenAPI all exited 0.
See [offline evidence](../slice-04-1-offline-results.json) and
[final checks](../slice-04-1-check-results.json).

```powershell
.\.venv-validation\Scripts\python.exe scripts/run_slice041_tests.py --suite all --output docs/slice-04-1-offline-results.json
.\.venv-validation\Scripts\python.exe -m pip check
.\.venv-validation\Scripts\python.exe scripts/check_import_boundaries.py
.\.venv-validation\Scripts\python.exe -m ruff check .
.\.venv-validation\Scripts\python.exe -m ruff format --check .
.\.venv-validation\Scripts\python.exe -m mypy
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-04-1-final-foundation.json
```

New database commands are in the separate handoff and are not listed as executed successes.
No fresh dependency installation, production endpoint, stage, commit or push was performed.
Historical source/evidence preservation is recorded in separate change inventory; existing
working-tree changes were not treated as this slice's newly authored files.
See [created/modified file inventory](../slice-04-1-change-inventory.json): no missing files
and no differences in protected historical reports/evidence, original ADR bodies,
frozen migrations or resources/images. ADR index changes are intentional and listed.

## Backlog, validation issues and separate readiness

Canonical task names/dependencies are unchanged. P1-002 Composition/application ports and
P1-004 Organization domain receive incremental isolated integration; no completion claim
is expanded. P1-006 Identity abstraction, P1-007 Membership management, P1-008 Roles and
permissions and P1-013 Local authentication/optional OIDC remain **Partially complete**.
Group management, resource RBAC, general platform administration, production delegation,
OIDC/recovery/audit/security review remain missing. P1-009/010 are not started.

| Area | Assessment |
|---|---|
| Cross-context transaction coordination | Candidate implemented; DB validation pending |
| Authoritative eligibility | Narrow adapters implemented; real persistence checks pending |
| Administrator continuity | Local/DB capability candidate; cross-context races unverified |
| Multi-organization coordination | Candidate/negative tests authored; DB execution pending |
| Principal disablement | Coordinated candidate and legacy guard; real sessions/races pending |
| Platform roles | Fixed isolated candidate only; migration unexecuted |
| Atomic bootstrap | Actual same-connection participant authored; atomicity unverified |
| Database privileges | Narrow design/grants authored; actual effective tests pending |
| Permission catalogue | Unchanged reviewed candidate vocabulary; product approval pending |
| Existing Identity | Baseline passed; new-head DB regression awaiting user |
| Existing Membership/Governance | Baseline/offline preserved; new-head DB regression pending |
| Production dependencies | VAL-001/002 approval outstanding |
| VAL-006 | Open: no final policy/ABAC/obligations/runtime PEP |
| VAL-016 | Open: no real operator/recovery/OIDC/durable audit approval |
| VAL-017 | Open: synthetic transaction evidence is not durable compliance |
| Protected runtime | Disabled |
| Production deployment | Blocked/not authorized |
| P1-009/010 readiness | Not declared ready; review user DB evidence first |

See [incremental VAL matrix](../slice-04-1-validation-matrix.json). VAL-013 remains open.
Next dependency-ordered action: user runs disposable migrations/privilege/race/regression
tests, then review/fix actual failures and approve/refine ADR-060. Do not start a later
subsystem or claim this integration fully complete before that evidence exists.
