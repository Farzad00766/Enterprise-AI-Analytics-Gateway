# Slice 02 — disposable PostgreSQL tests

Candidate adapters and migration only. No protected runtime or production approval.
Run from the repository root. Docker Desktop must be running with Linux containers;
user observed Engine 28.5.1 / Compose v2.40.3-desktop.1. Agent did not start a database.

## Windows PowerShell

```powershell
.\.venv-validation\Scripts\python.exe -m pip install --require-hashes -r tooling/requirements-slice-02.lock
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe scripts/provision_slice02.py up --confirm-disposable
```

Stop if any command fails. `up` creates ONLY the named `eaag-slice02` Compose project,
loopback port 55432 and tmpfs PostgreSQL data. It requires a fresh database and verifies
container labels before provisioning roles. Candidate image is `postgres:17.7-bookworm`;
actual downloaded image identity/version are recorded on successful setup. The tag is
not a pre-approved immutable digest: review/pin the recorded image before distribution.
Downloading the image requires network access. No enterprise database is accepted.

Then run:

```powershell
$env:EAAG_SLICE02_RUN_POSTGRESQL = "1"
.\.venv-validation\Scripts\python.exe scripts/run_slice02_tests.py --suite postgresql --output docs/slice-02-postgresql-results.json
Remove-Item Env:EAAG_SLICE02_RUN_POSTGRESQL
```

To run old and new tests together, replace `--suite postgresql` with `--suite all` and
use a different output filename. Offline-only tests use `--suite offline`; separate
`unit`, `architecture`, `parity`, `contract`, `persistence`, `repository` suites are supported.
No database opt-in means PostgreSQL tests are explicitly skipped, NEVER passed.
With opt-in, unavailable/misconfigured PostgreSQL fails rather than silently skipping.
Run suites sequentially: the local fixture counter is not a parallel-run coordinator.
Each run gets deterministic counter-prefixed synthetic IDs; no runtime DELETE is needed.

Migration recheck (non-destructive, explicit test identity required):

```powershell
.\.venv-validation\Scripts\python.exe scripts/provision_slice02.py migrate --confirm-disposable
```

Cleanup **destroys this disposable test database only**, after checking container labels:

```powershell
.\.venv-validation\Scripts\python.exe scripts/provision_slice02.py down --confirm-disposable
```

After successful cleanup, to start completely fresh remove only these generated local files:

```powershell
Remove-Item .slice02-test/connections.json, .slice02-test/admin-password, .slice02-test/run-counter -ErrorAction SilentlyContinue
```

These are synthetic local passwords, stored only in ignored `.slice02-test/`; do not
publish them. POSIX permissions are restricted; on Windows verify your user-directory
ACLs before use on shared machines (chmod is not a Windows ACL security guarantee).
The scripts never print DSNs/passwords. Docker operators are privileged and can inspect
container state: no claim of credential protection from a malicious local administrator.
If setup fails, do not point scripts at another database. Check Docker Desktop and port
55432; report the failing stage without disclosing `connections.json` contents.
Stopping/restarting the tmpfs container can erase data; use `down` and fresh setup, not
production recovery assumptions. No production persistence or volume is provisioned.

## Linux/macOS

Replace the interpreter with `.venv-validation/bin/python`. Set opt-in with
`export EAAG_SLICE02_RUN_POSTGRESQL=1`, then `unset EAAG_SLICE02_RUN_POSTGRESQL`.
POSIX execution is unverified. Fresh Windows dependency installation was executed.

## Roles, migrations and transaction boundary

- `eaag_s02_admin`: container-only provisioning/test admin. Never used by repositories.
- `eaag_s02_owner`: NOLOGIN owner of protected tables; FORCE RLS, no runtime membership.
- `eaag_s02_migrator`: explicit privileged offline migration login, member of owner;
  can modify schema and therefore must never be exposed to runtime. Owns migration ledger.
- `eaag_s02_runtime`: NOINHERIT, no superuser/BYPASSRLS/CREATE ROLE/CREATE DB,
  no role membership or DDL; organization SELECT/UPDATE and workspace SELECT/INSERT/UPDATE.
- `eaag_s02_platform`: separate NOINHERIT login, scoped organization SELECT/INSERT only;
  no workspace access or tenant-wide listing. Explicit PlatformScope AND organization ID
  are required in adapter tests. This is NOT a platform-authorization implementation.

PUBLIC database/schema/function privileges are revoked on owned objects. No DELETE grants
or policies. Composite `(organization_id,workspace_id)` uniqueness permits tenant-aware
FKs from future reviewed children; the suite creates a test-only probe in `s02_migrations`
and rolls back its entire DDL transaction, not a future subsystem. PostgreSQL TEMP tables
cannot reference permanent tables.
No authoritative identity/membership/policy tables or foreign-key stubs are invented.
Owners/policy references remain external references awaiting authoritative ports, so full
creation workflows are disabled, not made valid by these record constraints.

The reviewed Alembic candidate `s02_001` creates only Organization/Workspace records and
their checks, immutable-update triggers, RLS/grants and helper functions. Upgrade runs in
one explicit migration transaction, ledger in `s02_migrations`; no `metadata.create_all`.
Downgrade deliberately denies rather than dropping data. Disposal is separate opt-in.
Tests inspect constraints/keys/RLS/role metadata, repeat upgrade and test DDL rollback;
backup/restore, production schema evolution and destructive downgrade are NOT validated.

UoW verifies marker/database/effective role, begins a transaction, then binds
`set_config('eaag.organization_id', value, true)` before exposing scoped repositories.
Commit/rollback clear local context; pool reset uses rollback; tests force a one-connection
pool and inspect backend PID. Updates use a single scoped expected-version UPDATE;
zero rows produce sanitized conflict. No retries hide stale business writes.
Errors roll back, connections close, retained repositories reject use after UoW exit.
The complete application `commit()` and audit/admin registration deliberately deny.
Only `commit_persistence_for_test()` permits isolated synthetic persistence effects.

## RLS threat model and limits

Policies restrict SELECT visibility and INSERT/UPDATE checks to transaction-local organization
scope; missing/invalid settings match no valid ID. Application filters are independent defense.
Table ownership, database privileges, role inheritance, FORCE RLS and direct SQL denial
tests must actually run before any isolation readiness claim. Superusers/BYPASSRLS can
bypass RLS; migration/owner access remains privileged. No SECURITY DEFINER functions exist.

**The GUC is not authenticated authority.** A session with arbitrary SQL under the runtime
role can call set_config for another organization. These policies mitigate accidentally
missing filters and ordinary scoped repository mistakes, NOT a fully compromised runtime
or SQL injection executing arbitrary statements. Do not expose SQL sessions or accept tenant
context from headers. Verified identity, Central Policy Engine, membership, secret broker
and durable audit gates remain mandatory. No VAL issue closes on these tests.

## Dependency maintenance and remaining evidence

Candidate versions follow existing technology-evaluation inputs: SQLAlchemy 2.0.41,
Alembic 1.16.2, Psycopg/binary 3.2.9. Registry license metadata, requires-python,
transitives and artifact hashes are in `docs/slice-02-dependency-evidence.json`.
Binary Psycopg bundles libpq/OpenSSL: upstream notices, vulnerabilities and redistribution
review remain required. Image layers/Docker Desktop licensing are separate reviews.
No candidate is asserted current, vulnerability-free or production-approved.

To update: review new versions/advisories/licenses, edit candidate pins, explicitly run
`python scripts/lock_slice02_dependencies.py`, review metadata/hash diff, install with
`--require-hashes` in a fresh venv, then run all suites and database migration/security tests.
Lock contains authoritative registry artifact hashes, not a signed air-gap bundle. Hash-verified
fresh Windows install does not validate all platform wheels or offline/production readiness.
