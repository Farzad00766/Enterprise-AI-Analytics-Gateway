# Phase 1 — Slice 02 persistence implementation report

## Latest verified result — user-run PostgreSQL retry

The user executed the corrected PostgreSQL suite successfully: **31 tests passed,
zero failures/errors/skips, exit 0**. Evidence:
[retry results](../slice-02-postgresql-retry-results.json). Server: PostgreSQL 17.7
(Debian 17.7-3.pgdg12+1), Docker 28.5.1, Compose 2.40.3-desktop.1; SQLAlchemy 2.0.41,
Alembic 1.16.2, Psycopg 3.2.9. The environment artifact records the actual image identity.
This supplements the separately executed 129 passing offline tests; a single opted-in
combined 160-test run is not yet claimed. The initial failed database evidence is preserved.

Isolated PostgreSQL repository, migration, role, RLS, transaction, concurrency and pool
test scenarios now have real execution evidence for this configuration. This does not
prove every compromised-runtime scenario, authorize production, resolve any VAL issue,
or complete P1-003. Dependency/legal approvals, authoritative security integration and
production release gates remain outstanding. Pending/not-evaluated statements below
describe the earlier handoff and are superseded by this scoped result, not erased.

## Executive outcome and scope

### User-run PostgreSQL follow-up

The user subsequently executed setup/migration successfully and ran all 31 database
tests: 6 error entries across 3 test methods, no assertion failures. The other 28 methods
completed; this is NOT a complete integration pass. Original acquisition environment,
migration and `docs/slice-02-postgresql-results.json` are preserved as actual run evidence.
Two fixture defects were confirmed: ID replacement retained events scoped to the old ID;
PostgreSQL forbids a TEMP table FK to a permanent table. Direct database-negative fixtures
now alter mapped records without fabricating invalid domain aggregates. The FK probe now
uses the test-only migration namespace and rolls back its whole DDL transaction, with
positive matching-scope insertion and exact 23503 foreign-reference rejection assertions.
No production migration, domain invariant or RLS rule was weakened. Retry is pending user
execution, using a distinct retry evidence file; complete PostgreSQL readiness stays blocked.
The runner's passed-method count was also corrected to count failed parent methods once
when multiple subtests error (the original report naively subtracted six error entries).
The initial evidence below describes the pre-database handoff, not a later full pass.

P1-003 is **Partially complete**: SQLAlchemy PostgreSQL repository adapters, explicit
aggregate mappings, transactional test UoW, reviewed candidate Alembic DDL, role/RLS
definitions and real PostgreSQL integration tests exist. No production service or protected
command is enabled. P1-001/002/004/005 remain **Partially complete**; no P1-006 through
P1-018 was started. This is Organization Management state only, not a shared-domain schema.

**Real database behavior is not yet validated.** Docker's engine was initially unavailable.
The user subsequently reported Docker running and asked to run database tests themselves.
Accordingly no container, migration or PostgreSQL integration test was run by the agent.
31 database tests are explicitly skipped, not passed. Database readiness stays Not evaluated.

## Initial state, baseline and preservation

Initial Git status: `## main...origin/main`, no working-tree changes. No Git staging,
commit, push, branch deletion or history mutation was performed. Existing source/fakes,
fixtures, resources, ADRs and historical evidence are preserved; change hashes are in
[change inventory](../slice-02-change-inventory.json).

The existing Windows Python 3.12.10 validation environment passed before implementation:
pip check, all 110 Slice 01 tests, import checker (17 modules, zero violations), Ruff lint,
format (24 files), strict Mypy (18 sources), and foundation JSON Schema/OpenAPI validation.
[Baseline foundation](../slice-02-baseline-validation.json) records 25 schemas, 59 contracts,
89 positive examples, 585 negative mutations, 41 operations, 353 OpenAPI examples, 59 ADRs.
The baseline test runner wrote a new `docs/slice-01-slice02-baseline-tests.json`, not the
historical Slice 01 test result. Initial file hashes were captured before modifications.

## Candidate technologies, dependency evidence and reproducibility

Selections follow existing technology-evaluation candidates, not an unreviewed latest-version
policy: SQLAlchemy 2.0.41 (MIT metadata), Alembic 1.16.2 (MIT metadata), Psycopg and
psycopg-binary 3.2.9 (LGPL metadata; bundled libpq/OpenSSL obligations require separate
review). Added transitives: greenlet 3.2.3, Mako 1.3.10, MarkupSafe 3.0.2. Exact metadata,
requires-python/platform declarations, upstream URLs, dependency declarations and artifact
SHA-256s for the entire 32-package candidate development graph are in
[dependency evidence](../slice-02-dependency-evidence.json).

SQLAlchemy Core is used instead of ORM entities: less state tracking for two immutable
aggregates; still implements existing repository ports and keeps database types private.
No additional runtime frameworks, database substitutes, test frameworks or services were
installed. Candidate PostgreSQL image is 17.7-bookworm; actual server/image digest is pending.
PostgreSQL compatibility, container layers, Docker Desktop distribution/licensing,
support/advisory/EOL and production security/redistribution clearance are NOT established.
Official review sources: [PostgreSQL](https://www.postgresql.org/docs/17/),
[SQLAlchemy](https://docs.sqlalchemy.org/en/20/), [Alembic](https://alembic.sqlalchemy.org/),
[Psycopg](https://www.psycopg.org/psycopg3/docs/) and [official image](https://hub.docker.com/_/postgres).
These are review references, not claims that all upstream obligations were approved.

`tooling/requirements-slice-02.lock` contains exact versions and registry artifact hashes,
installed with `--require-hashes`. The fresh `.venv-slice02` Windows 3.12.10 environment
successfully installed all 32 pins, then the editable local distribution with no build
isolation/dependency resolution. [Fresh install](../slice-02-clean-install.json) and
[existing-env additions](../slice-02-development-install.json) distinguish downloaded
artifact integrity from metadata. [Integrity comparison](../slice-02-integrity-results.json)
checks installed acquisition-report hashes against retrieved registry records.

This verifies a clean Windows dependency installation, not an offline deployment or POSIX
matrix. Binary wheels on other systems, PostgreSQL/driver interoperability, async cancellation,
signed offline bundles, notices/SBOM, vulnerabilities and legal approvals remain outstanding.
Update procedure is explicit in the [test README](../../infrastructure/database/testing/README.md).
The single development-only distribution still declares no mandatory runtime dependencies;
developers install the candidate lock explicitly. No production dependency approval is implied.

## Package, mapping and repository design

`packages/persistence/src/eaag_persistence/` contains private Core tables, explicit
record/domain mappings, sanitized error translation, strict test configuration, repository
adapters and UoW/factory implementing the existing protocols. Domain/application port
source files remain framework-independent and unchanged.

Organization records preserve ID, name, principal reference, canonical status, positive edit
version, aware timestamps, timezone, locale and optional policy references. Workspace records
preserve workspace/organization IDs, owner, status/version/timestamps, optional timezone and
exact resource/revision policy reference objects. Pending events are not aggregate storage.
Mapping reconstructs domain values and rejects invalid stored values/unknown policy keys.
Canonical JSON Schema remains the wire source; no public persistence DTO is introduced.

Repositories require an active UoW and OrganizationScope. Workspace SELECT/UPDATE uses both
organization and workspace IDs. Missing/foreign IDs are concealed as None, while the existing
fake may raise sanitized MissingReference for a foreign ID; shared tests permit both denial
forms without querying foreign existence. There is no unrestricted listing API, deletion,
tenant movement or implicit platform scope. Organization INSERT additionally requires
explicit PlatformScope and the separate platform test role; ordinary runtime add denies.
UPDATE is one atomic identity/scope/expected-version predicate, never read-check-write.
Immutable ownership metadata is excluded from SET and checked in WHERE/database triggers.
No automatic business-update retry is introduced. Duplicate/FK/check/privilege/unavailable
errors translate without driver exception details or credentials.

## Physical candidate, integrity and deferred references

Alembic `s02_001` creates only `organization.organizations` and `organization.workspaces`.
Explicit SQL defines PKs, NOT NULLs, scoped workspace UNIQUE, RESTRICT organization FK,
identifier/name/status/principal-type/version/timezone/finite timestamp/JSON policy checks.
An immutable-update trigger rejects ownership/ID/creation changes and invalid version/time
transitions. Display names have no invented uniqueness constraint. Future child relationships
can target `(organization_id,workspace_id)`; a test-only rollback-scoped probe exercises this integrity,
without adding a future subsystem/table to the candidate migration.

Principal and policy references are not treated as authoritative persisted identity/policy
facts. No fake production membership/identity/audit tables or cross-context FK stubs exist.
Therefore full creation workflows remain disabled. Timestamp inputs are trusted synthetic
domain instants in this spike; production server/clock authority integration remains deferred.
Database IANA names use server timezone data, potentially differing from Python tzdata;
their actual interoperability is not yet tested.

## Roles, tenant context, RLS and threat model

The disposable container's test admin only provisions. Owner is NOLOGIN; migrator is a
privileged offline owner-member login. Runtime/platform logins are NOINHERIT, non-superuser,
NOBYPASSRLS, no CREATE ROLE/CREATE DB and no privileged memberships. Runtime does not own
protected tables or receive DDL, DELETE, TRUNCATE or organization INSERT. Platform gets
scoped organization SELECT/INSERT only, no workspace access. PUBLIC access is revoked on
owned objects. Exact role checks must still run against real PostgreSQL.

TestDatabase accepts explicit opt-in, loopback Psycopg PostgreSQL targets with fixed test DB
name/roles and no arbitrary URL query options. The marker/database/session/current role are
verified before effects. SQL logging is disabled and parameters hidden; ignored local files
hold synthetic passwords only. Windows ACL hardening remains an operator responsibility.

UoW begins a transaction, parameterizes `set_config(..., true)` for organization ID, then
exposes repositories. Local scope expires on commit/rollback. Pool uses rollback reset;
tests inspect same-backend PID reuse with pool size one, alternating tenants, exceptions
and unscoped access. Independent connections test context separation and stale updates.
Repository database failures roll back; a caught database failure cannot later report an
aborted transaction as successfully committed. Closed UoW repositories reject further access.

RLS/FORCE RLS is defined for both tables. Separate SELECT predicates and INSERT/UPDATE
WITH CHECK prevent foreign visible/write scope; missing/invalid context matches no valid ID.
No DELETE policy or grant. No SECURITY DEFINER functions. Runtime role, ownership,
privilege-escalation and direct unfiltered SQL tests are implemented, **not executed**.

**A custom GUC is not authentication.** Arbitrary SQL under the runtime role can change its
own tenant setting, so RLS protects against accidentally omitted filters/scoped adapter
mistakes, not every SQL injection or compromised-runtime scenario. Superuser/BYPASSRLS,
owner/migrator compromise and local Docker administration remain privileged attack paths.
Verified identity, membership and Central Policy Engine enforcement are still required.
Full threat model and commands: [test README](../../infrastructure/database/testing/README.md).

## UoW, audit, composition and migration limits

The PostgreSQL UoW preserves the application protocol but normal `commit()`, audit intent
and initial-administrator registration fail closed: required authoritative/durable security
dependencies do not exist. Explicit `commit_persistence_for_test()` is for synthetic adapter
tests only, not a fake audit substitution. `isolated-postgresql-test` host returns test UoW
factory, not a protected CreationService. Wrong modes/roles/targets reject. Imports do not
connect, migrate or start services.

Migration tooling is separate, online only with a verified test migrator connection and
ledger in `s02_migrations`. Upgrade is transactional and uses explicit frozen SQL, with a
SHA-256 integrity guard, not ORM create_all/autogeneration. Downgrade explicitly denies
destructive drops; verified disposable container cleanup is separate opt-in. Repeat upgrade,
schema/constraint/role checks and failed DDL rollback tests await execution. Full production
backup/restore, migration recovery, async cancellation and schema evolution remain deferred.

## Tests and actual results

Final offline results: **129 passed, zero failures/errors**. Combined discovery:
**160 tests, 129 passed and 31 PostgreSQL tests skipped**. The unittest successful exit
does not make skipped PostgreSQL tests passed or ready.

| Layer | Passed | Skipped | Evidence |
|---|---:|---:|---|
| Original domain/application unit | 54 | 0 | `docs/slice-02-unit-results.json` |
| Architecture | 14 | 0 | `docs/slice-02-architecture-results.json` |
| Canonical parity | 4 | 0 | `docs/slice-02-parity-results.json` |
| Original structural contracts | 41 | 0 | `docs/slice-02-contract-results.json` |
| Persistence mapping/configuration | 9 | 0 | `docs/slice-02-persistence-results.json` |
| Shared contract against memory | 7 | 0 | `docs/slice-02-repository-results.json` |
| PostgreSQL/shared DB contract | 0 | 31 | `docs/slice-02-all-results.json` |

DB cases cover round trips/optional settings/inheritance, duplicate inserts, direct RLS
reads/writes, two tenants, immutable ownership, composite FK/invalid JSON/IDs/version,
actual roles/grants, commit/rollback/constraint failure, pooled reuse, independent concurrent
versions, migration revision/repeat/drift and failed DDL rollback. No observed DB denial,
concurrency/pooling behavior or migration success is claimed before user execution.
[Environment](../slice-02-postgresql-environment.json) and
[migration evidence](../slice-02-migration-results.json) explicitly say not executed.
No SQLite replacement exists and no coverage percentage is claimed.

Static checks passed: 24 source modules / zero import violations, Ruff lint, format
(42 files), strict Mypy (31 files including new adapter/migration/tooling sources), pip check.
Full command/exit/output evidence: [check results](../slice-02-check-results.json).
Earlier implementation checks found typing/style errors and a redaction-test assertion
that mistakenly matched the marker's word "synthetic"; those were corrected and rerun.

The old core import smoke test was narrowly adjusted to exercise core modules separately
from the new persistence imports: it STILL rejects SQLAlchemy/provider imports in core.
A new adapter smoke test permits SQLAlchemy but rejects network/migration initialization.
All original 110 tests remain; no assertion was weakened to permit domain ORM dependencies.

## Confirmed identifier defect and contract parity

Python/JSON Schema `$` can match before a final newline, unlike the domain fullmatch.
For the implemented Organization/Workspace/PrincipalReference/ResourceReference/settings
identifier fields (plus the adjoining OrganizationMembership fields) and all four inline
Phase 1 OpenAPI ID patterns, absolute ending is now `(?![\s\S])`. This preserves existing
valid constrained-string IDs, rejects newline/CRLF/Unicode separators, and adds regression
coverage. No UUID-only convention or schema redesign is introduced. Other pre-existing
schema patterns remain a separately reviewed follow-up in the validation register.
Existing fixtures are unchanged; final schema/OpenAPI validation is in
[final foundation evidence](../slice-02-final-validation.json).

## Exact execution commands

Baseline used `.\.venv-validation\Scripts\python.exe` with:
`-m pip check`; `scripts/run_slice_tests.py --suite all --output docs/slice-01-slice02-baseline-tests.json`;
`scripts/check_import_boundaries.py`; `-m ruff check .`; `-m ruff format --check .`;
`-m mypy`; `scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-02-baseline-validation.json`.
All exited 0. `docker version` initially exited 1 (engine unavailable); no DB was contacted.

Executed dependency commands:

```powershell
.\.venv-validation\Scripts\python.exe scripts/lock_slice02_dependencies.py
.\.venv-validation\Scripts\python.exe -m pip install --require-hashes -r tooling/requirements-slice-02.lock --report docs/slice-02-development-install.json
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe -m venv .venv-slice02
.\.venv-slice02\Scripts\python.exe -m pip install --require-hashes -r tooling/requirements-slice-02.lock --report docs/slice-02-clean-install.json
.\.venv-slice02\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-slice02\Scripts\python.exe scripts/validate_slice02.py
.\.venv-slice02\Scripts\python.exe scripts/run_slice02_tests.py --suite offline --output docs/slice-02-offline-results.json
```

The wrapper records exact child commands and exit codes for all layers/static checks.
Final structural command:
`.\.venv-slice02\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-02-final-validation.json`.
**Not executed:** provisioning `up/migrate/down` or opted-in PostgreSQL tests. Their
copy/paste commands are in the test README, not falsely recorded as executed here.

## Traceability, backlog and VAL disposition

FR-FOUNDATION-001: mapped immutable ownership/scoped persistence candidate; authoritative
creation/membership still absent. FR-FOUNDATION-003: platform insert separation, not general
platform ownership authorization. FR-WORK-002: immutable workspace organization and exact
settings storage; authoritative policy combination still absent. SEC-TENANT-001 and
AC-FOUNDATION-001: synthetic/core scope tests plus unexecuted real RLS negatives; no full
database security acceptance. AC-FOUNDATION-002: real stale-version test is not a membership
revocation implementation (P1-007). AC-FOUNDATION-003: no destructive operations, suspension
data retained in model; durable audit/dependency lifecycle still deferred.

| Task | Status | Missing acceptance |
|---|---|---|
| P1-001 | Partially complete | Legal/security/platform/release approvals despite fresh Windows lock install |
| P1-002 | Partially complete | Real security ports and protected composition |
| P1-003 | Partially complete | Real migration/role/RLS/pooling/concurrency execution, dependency and production design approvals |
| P1-004 | Partially complete | Authoritative identity/admin/membership/audit/uniqueness workflows |
| P1-005 | Partially complete | Authoritative membership/policy/sharing and integrated protected transactions |

VAL-001: metadata/hashes acquired, licensing approval missing. VAL-002: clean Windows Python
install/static tests verified; PostgreSQL/POSIX/offline compatibility missing. VAL-006: candidate
RLS only, full policy/revocation obligations remain open. VAL-015: edit versions and policy
reference strings only; no publication/revision/package mechanics implemented or approved.
VAL-013/016/017 remain unchanged mandatory blockers. No validation issue is Resolved.

## Readiness and next action

| Category | Assessment |
|---|---|
| Isolated domain | Compatible and offline-tested; Slice 01 preserved |
| PostgreSQL persistence | Not evaluated / blocked pending user-run database tests |
| Tenant isolation | Application/fake tests pass; DB guarantees not evaluated |
| Production dependency approval — VAL-001 | Blocked: legal/security review |
| Production dependency approval — VAL-002 | Blocked: broader compatibility/release matrix |
| Protected application runtime | Blocked: identity/policy/secrets/durable audit |
| Production deployment | Blocked, not authorized |

Next: user executes the disposable PostgreSQL instructions, supplies only summary/errors,
then review actual evidence and fix confirmed failures. Do not start identity or later tasks.
Created/modified file lists and historical preservation checks are in the change inventory.
