# Phase 1 — Slice 04 Membership/RBAC candidate report

## Outcome and authorized scope

Implemented Organization/Workspace independently versioned membership records, scoped
PostgreSQL repositories, immutable Role/RoleAssignment models, a closed permission
catalogue, exact-scope candidate resolution, restrictive delegation and transaction-local
synthetic audit. Organization-specific locks protect enrolled administrative coverage from
membership/assignment revocation and role permission removal races.

**P1-007 — Membership management** and **P1-008 — Roles and permissions** are both
**Partially complete**. P1-007 dependencies are P1-004/005/006; P1-008 depends on P1-007.
Their reviewed last-admin and production-security acceptance is not fully satisfied.
No P1-009 or later task was started by this slice. No final Policy Engine, ABAC, obligation
execution, production bootstrap/audit/secret provider, REST endpoint or UI was enabled.

Final combined test execution: **243 passed, zero failures/errors/skips**, including
all prior 211 tests, 8 new pure/contract tests, 21 PostgreSQL access tests and 3 architecture
tests. See [combined evidence](../slice-04-all-results.json). Real database tests use
restricted roles and synthetic inputs; current eligibility ports use explicitly synthetic
facts, not production authenticated Identity/organization projections.

## Baseline and preservation

Branch main tracked origin/main; prior Slice 02/03 work was uncommitted and preserved.
A pre-change hash inventory covered 745 files. Current baseline executed all **211 tests**
including 65 existing PostgreSQL cases; pip/import/Ruff/format/Mypy/foundation all exited 0.
Evidence: [baseline checks](../slice-04-baseline-checks.json),
[baseline tests](../slice-03-slice04-baseline-tests.json),
[baseline foundation](../slice-04-baseline-foundation.json).
No stage, commit, push, reset, branch deletion, initializer or documentation generator ran.
Old migration s02_001/s03_001 Python/SQL and prior test result reports remain unchanged.
The original database metadata test now selects the original two protected tables by name,
so additional Organization-owned membership tables do not invalidate its original assertion.
Core smoke imports exclude the new explicit test host; separate tests validate its imports.

**Preservation exception discovered:** the old password regression test writes its historical
`docs/slice-03-password-benchmark.json` on every combined run, including baseline execution.
It therefore refreshed that one benchmark with an actual new timing sample. The original
bytes were recovered and restored, including CRLF line endings; their SHA-256 exactly
matches the pre-Slice04 inventory.
The test now accepts a benchmark-output override and the Slice 04 runner redirects future
samples to a separate Slice 04 file without changing cryptographic assertions. The restoration
is recorded in the [change inventory](../slice-04-change-inventory.json).
Other historical evidence, images/resources, fixtures, ADR IDs and stable requirements remain.

## Ownership and model

Organization Management owns `organizations.membership` and its public exports, independently
from Principal/Organization/Workspace aggregate state. Composite identity is organization+
principal (plus workspace for workspace membership), no redundant membership ID convention.
Canonical active/revoked statuses and positive ConcurrencyVersion are immutable record values;
revoke returns a new version. No invitation, suspension, restore, deletion or automatic reactivation.
Organization revocation retains dependent workspace/role records but makes them ineffective.

Governance owns `eaag_domain.governance`: explicit platform/organization/workspace Scope,
Permission, Role and RoleAssignment. Scope/identity/ownership immutable, permission references
unique, recognized and scope-compatible, expected versions required. Role has no canonical
status, reserved-role marker or expiry, so disable/archive/expiry and fixed built-in roles are
not fabricated. Resource scope is unsupported and denies. Platform role representation exists
in the domain only; tenant persistence and composition reject platform mutation.
Public mappings validate OrganizationMembership, WorkspaceMembership, Permission, Role and
RoleAssignment against existing canonical schemas. No public authorization DTO is introduced.

## Permission inventory and delegation

Catalogue IDs are candidate assigned-grant vocabulary, not automatically interchangeable
concrete actions. No pre-existing approved mapping for these management grant IDs was found;
the narrow candidate mappings below are explicit, not wildcard/prefix inheritance:

| Permission ID | Concrete existing OpenAPI action | Scope | Owner / requirement |
|---|---|---|---|
| organization.create | organization.create | platform | Organization / FR-ORG-002 |
| membership.manage | membership.edit | organization | Organization / AC-FOUNDATION-002 |
| role.manage | role.edit | organization | Governance / FR-FOUNDATION-002 |
| workspace.create | workspace.create | organization | Organization / FR-FOUNDATION-001 |
| workspace.manage | workspace.edit | workspace | Organization / FR-WORK-002 |

Registry is code-owned and database runtime cannot insert/update Permission records.
No action is enabled by catalogue presence; analytical/resource grants are not invented.
The mapping correction is incremental s04_002, following s04_001, rather than silently
altering executed migration history. s04_003 adds exact workspace-role binding and
revoke-only transition guards; both have direct restricted-role negative tests.
OpenAPI remains unchanged.

Every mutation requires current actor/scope eligibility and an exact independently supplied
actor/action/scope/proposed-permission-set decision. Possession, role management and
delegation are distinct. Missing/false/malformed/unsupported-obligation decisions deny;
new or assigned permissions must be a subset of explicitly delegable references.
SyntheticAccessAuthority denies by default, stages audit only when explicitly available.
It is a fake policy boundary, not a second Policy Engine or production grant authority.

## Application services, resolution and freshness

AccessService coordinates explicit MembershipRepository and RoleRepository ports. It supports
organization/workspace add/revoke, role create/change, assignment add/revoke, exact-scope
candidate permission queries and explicit organization administrative-coverage enrollment.
Unknown/inactive principal, suspended organization/invalid workspace and missing memberships
deny through Eligibility ports. Workspace membership requires active organization membership;
workspace resolution requires both. Roles/assignments never flow across scope boundaries.
No unrestricted public listing; internal assignment enumeration is organization/scope bounded
for continuity. Queries require their own explicit authority.

Resolution consults current memberships, assignments and role revisions on each call, validates
all known permissions and returns immutable candidate-only evidence with scope/principal,
permission IDs, contributing assignment/role/membership versions and evaluation timestamp.
No cache/session permission snapshot and no final Allow. Empty candidates are not success
at a PEP. Subsequent resolution reflects revocation/removal/eligibility changes, but cannot
recall previously returned evidence or cancel already-running effects. Runtime reauthorization
and Central Policy Engine combining/ABAC/obligations remain future gated work.

## Administrator continuity and limits

Administrative coverage is an explicitly configured synthetic required-permission set backed
by eligible active assignments, not an admin boolean or default universal superuser role.
Enrollment validates at least one active principal with organization membership and required
candidate permissions. Enrolled organization mutations re-evaluate coverage before audit/commit.
Disabled principals and inactive memberships do not count. Removing the last effective
coverage through membership/assignment revocation or role permission removal rolls back.

Transactions acquire `pg_advisory_xact_lock(hashtextextended(orgId,404))`, with transaction-local
scope and 5-second lock timeout. Ordering: one organization lock, then local repositories;
there are no multi-organization writes or reuse of Slice 03's global installation lock.
Hash collisions may serialize unrelated organizations, never broaden access. Concurrent
different-admin revocations cannot both remove final coverage. No automatic retry/deadlock
or throughput claim. Snapshot/fact freshness outside owned local records remains an issue.

**Cross-context limitation:** principal disablement and organization suspension are explicitly
blocked through this service because Identity/lifecycle writers do not join its scoped lock.
Prior Slice 03 isolated Identity service remains a standalone fixture tool and must NOT be
composed with managed administrative subjects as a safe production path. Full cross-context
continuity, existing-host integration and authoritative eligibility read/disable transaction
coordination are not implemented. No complete administrator guarantee is claimed.

**Bootstrap integration remains blocked.** Existing IdentityTransaction offers only synthetic
grant staging; it cannot safely coordinate actual platform RoleAssignment repository ownership,
privileges and audit in the same transaction. Platform persistence is deliberately unavailable.
No sequential cross-context commits were labeled atomic, no initialized state reopened and
no real production grant copied from s03_test. Existing 34 Identity/one-use bootstrap tests
remain intact. This is a precise deferred coordination dependency, not completed VAL-016.

## PostgreSQL persistence, constraints and roles

Reuses SQLAlchemy 2.0.41/Alembic 1.16.2/Psycopg 3.2.9 on PostgreSQL 17.7, Windows Python
3.12.10, existing disposable test DB/marker. No new dependency or RBAC framework installed;
Slice 03 hash-verified lock remains unchanged, VAL-001/002 approval still outstanding.

s04_001 adds organization-owned membership tables; Governance permissions, roles, normalized
permission bindings, assignments and administrative coverage. PK/UNIQUE/CHECK/RESTRICT FK
constraints enforce version/status/ID/scope and tenant-aware organization/workspace relationships.
Triggers reject ordinary identity/ownership changes and non-unit version increments.
Scope/principal/role eligibility is additionally checked in the application. No private Identity
table read/FK stub or direct principal modification from Membership/Governance.
Cross-context authoritative principal integrity is a port requirement, not a DB-proven identity FK.

Repositories accept explicit scope, parameterize statements, use atomic expected-version
updates and translate sanitized conflicts. Role permission bindings are owned replaceable
children: DELETE is granted only for these rows, not role/assignment/membership history.
Repository DB failure rolls back; a caught failed transaction cannot silently commit partial
effects. Transaction commit requires staged synthetic audit; repositories never commit alone.
Production audit/outbox durability/integrity/retention is absent. Complete denied-request
auditing remains open. Test audit ledger is separately provisioned in s04_test.

Separate `eaag_s04_access` login: NOINHERIT, no superuser/BYPASSRLS/CREATE ROLE/DDL;
no Identity verifier/session/bootstrap access or platform assignments. Identity and ordinary
tenant roles receive no Governance access. Permission catalogue SELECT only. Runtime owns
no tables. FORCE RLS provides organization read/write checks; missing context exposes no rows.
GUC is not authentication: arbitrary SQL under this trusted role can change its scope;
RLS does not defeat compromised runtime or replace application policy. Scoped updates and
role/assignment validation remain independent defenses. Direct role misuse is tested.

Upgrade executed from s03_001 through s04_001 and later s04_002 mapping correction;
initial migration attempt exposed Psycopg percent-placeholder interpretation in frozen DDL
format strings, rolled back and was fixed before successful s04_001 upgrade. Previous migration
files were unchanged. Repeat provisioning is idempotent; destructive downgrade denies.
Integration fixtures reset only named new Membership/Governance/test-audit tables; existing
Organization/Workspace and Identity records are not truncated by these tests.

## Validation evidence and actual commands

Baseline commands/exit/output: baseline checks above. Current executable is
`.\.venv-validation\Scripts\python.exe`, from repository root.

```powershell
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe scripts/provision_slice04.py --confirm-disposable
.\.venv-validation\Scripts\python.exe scripts/run_slice04_tests.py --suite access --output docs/slice-04-domain-results.json
.\.venv-validation\Scripts\python.exe scripts/run_slice04_tests.py --suite postgresql --postgresql --output docs/slice-04-postgresql-results.json
.\.venv-validation\Scripts\python.exe scripts/run_slice04_tests.py --suite all --postgresql --output docs/slice-04-all-results.json
.\.venv-validation\Scripts\python.exe -m pip check
.\.venv-validation\Scripts\python.exe scripts/check_import_boundaries.py
.\.venv-validation\Scripts\python.exe -m ruff check .
.\.venv-validation\Scripts\python.exe -m ruff format --check .
.\.venv-validation\Scripts\python.exe -m mypy
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-04-final-foundation.json
```

Results/exit outputs are retained in [checks](../slice-04-check-results.json),
[domain/parity](../slice-04-domain-results.json), [PostgreSQL](../slice-04-postgresql-results.json),
[combined](../slice-04-all-results.json), [migration](../slice-04-migration-results.json),
[foundation](../slice-04-final-foundation.json).
No SQLite, mocked DB security claim, invented coverage percentage or POSIX compatibility claim.
Earlier intermediate 234-test pass preceded four added DB and three architecture cases;
final current combined count is 243. Formatting/type issues were corrected, not ignored.

New cases cover exact-scope models/parity, membership dependency and immediate revocation,
default denial, malformed audit rollback, inactive facts, unsupported obligations, delegation
versus possession, permission removal, concurrent last-admin/duplicate membership/assignment/
role updates, stale versions, caught-constraint rollback, RLS/no-scope/cross-write, actual
privileges, pool cleanup and production-composition rejection. Existing identity and tenant
tests run together. Unsupported lifecycle/expiry/platform mutation and full cross-context
admin/bootstrap/OIDC are not counted as implemented tests.

## Requirements, VAL and backlog disposition

FR-FOUNDATION-001/002/003, AC-FOUNDATION-001/002, SEC-TENANT-001 and FR-WORK-002
receive partial scoped model/delegation/concurrency/RLS evidence. Actual membership revocation
changes subsequent candidate resolution; it does not demonstrate final protected operation
revocation. Full acceptance still needs authoritative facts, policy, audit and runtime PEPs.
P1-007 lacks group management, full coordinated Identity administrator safety and approved
last-admin/security review. P1-008 lacks production delegation policy and resource/platform
persistence. Both remain **Partially complete**. No earlier task or P1-013 is promoted complete.

VAL-006: candidate role/membership/RLS and negative escalation evidence added; policy combining,
ABAC, unknown obligation execution, analytical row/column/destination/execution controls absent.
VAL-016: synthetic bootstrap unchanged; actual role-grant coordination remains blocked.
VAL-001/002 legal/production matrix, VAL-013 real secrets and VAL-017 durable audit remain open.
See [incremental matrices](../slice-04-validation-matrix.json). No issue is Resolved.

## Separate readiness assessments

| Category | Assessment |
|---|---|
| Existing domain | Preserved; old tests pass |
| Existing persistence | Regression tests pass; original migrations preserved |
| Existing Identity | All old Identity tests pass; cross-context managed-admin integration blocked |
| Organization Membership | Isolated candidate tested; authoritative production integration incomplete |
| Workspace Membership | Isolated dependency/revocation tested; no exceptions/inheritance |
| Permission registry | Closed candidate catalogue tested; mappings need review |
| Role management | Isolated create/edit tested; unsupported lifecycle/resource/platform cases deny |
| Role assignments | Tenant exact-scope tested; production delegation incomplete |
| Effective RBAC | Candidate-only current-state subset, NOT final authorization |
| Delegation | Explicit deny-default synthetic validation only |
| Administrator continuity | Enrolled local mutations/races tested; cross-context safety blocked |
| Initial administrator grant | Actual platform integration blocked; synthetic old flow preserved |
| PostgreSQL integration | Actual isolated tests executed successfully on this configuration |
| Production dependencies | Approval outstanding VAL-001/002 |
| VAL-006 | Open, not resolved |
| VAL-016 | Open, not resolved |
| Protected runtime | Disabled/blocked |
| Production deployment | Not authorized/blocked |

Next: review partial scope, registry mappings and cross-context continuity/transaction design;
separately authorize remaining gaps or next dependency-ordered task after review. Do not
automatically begin P1-009/010 or relax production gates.
