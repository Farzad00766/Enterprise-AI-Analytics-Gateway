# Phase 1 — Slice 03 isolated Identity implementation report

## Outcome and scope

Implemented isolated Principal/provider boundaries, local Argon2id authentication,
opaque sessions, throttling, one-use bootstrap/recovery and PostgreSQL persistence.
Final result: **211 tests passed, zero failures/errors/skips**, on Windows Python 3.12.10
and the verified disposable PostgreSQL 17.7 environment. No HTTP endpoint, production
authentication, real enterprise credentials, membership, RBAC, policy engine, secret
provider or production audit implementation was enabled.

The actual backlog names P1-006 **Identity abstraction**. Authentication/bootstrap belongs
to **P1-013 — Local authentication and optional OIDC adapter**. This prompt explicitly
authorizes its independently testable isolated subset only. Both tasks are **Partially
complete**; P1-009/010/011/012 production prerequisites remain unsatisfied, not bypassed.
P1-007/008 and subsequent unrelated tasks were not started. Earlier tasks are not marked
complete by identity tests. VAL-016 remains **Technical validation pending**, not Resolved.

## Repository baseline and preservation

Initial branch: main tracking origin/main. Slice 02 modifications/untracked implementation
and evidence were already present and were treated as protected prior work. A SHA-256
snapshot of 702 files was captured before Slice 03. No stage, commit, push, branch deletion,
reset, initializer or documentation generator was executed.

Actual current baseline executed before implementation: pip check, **160 tests passed**
(129 non-database plus 31 PostgreSQL), import checker (24 modules, no violations), Ruff
lint/format and Mypy passed, foundation JSON Schema/OpenAPI passed. Separate evidence:
[baseline checks](../slice-03-baseline-checks.json),
[baseline tests](../slice-02-slice03-baseline-tests.json),
[baseline foundation](../slice-03-baseline-foundation.json).
Historical Slice 01/02 outputs were not overwritten. Original s02_001 Python/SQL migration
files remain unchanged. The existing migration-head test now checks the Alembic current
head instead of hardcoding s02_001, preserving its original revision-consistency assertion.
Core smoke-import selection separates identity adapters while still forbidding SQLAlchemy
in core; new architecture tests verify identity import/dependency boundaries.
Created/modified paths and preservation evidence: [change inventory](../slice-03-change-inventory.json).

## Architecture, contracts and implementation

- `eaag_domain.identity`: frozen Principal, AccountStatus, provider-scoped external reference,
  AuthenticationContext/AuthenticatedIdentity, internal credential/session values and
  PrincipalRepository/ServiceIdentityProvider boundaries. Reuses existing PrincipalReference,
  PrincipalType, ResourceName and ConcurrencyVersion. No framework/password library imports.
- `eaag_application.identity`: product-owned password/token/clock/store/transaction,
  operator/audit/initial-grant/OIDC ports; LocalIdentityService and public canonical mappings.
  Internal credential/session records are not competing public schemas.
- `eaag_identity_adapters`: maintained Argon2id, secure standard-library opaque tokens,
  explicitly synthetic deny-default operator/audit/grant adapters.
- `eaag_persistence.identity`: PostgreSQL identity transaction/repository operations using
  existing SQLAlchemy/Psycopg/engine architecture. No cross-context organization-table reads.
- `identity_test.compose_identity_test`: explicit isolated mode and restricted identity
  DB role required; production selection rejects. Imports neither connect nor migrate.

Exact canonical lowercase PrincipalId is the local login selector; display name/email are
never identity keys. No new username normalization/uniqueness policy or public registration.
Disabled principals/nonhuman local login/revoked credentials deny. External binding uniqueness
is `(issuer,subject)`; no email merge, automatic provisioning or claim-to-role mapping.
Authentication proves identity only, not membership/roles/permissions/TenantContext.
Service/workload provider interfaces issue no service credentials. Production service
identity issuance and secret-provider integration remain deferred.

Public Principal and AuthenticationContext mappings parity-test existing JSON Schema.
The previously confirmed terminal-newline identifier issue was narrowly fixed for
Principal.principalId and AuthenticationContext.sessionId using the same absolute-ending
pattern as Slice 02. Valid IDs remain unchanged; no public credential/token fields added.

## Password dependency, parameters and evidence

Candidate additions: argon2-cffi **25.1.0**, argon2-cffi-bindings **25.1.0**, cffi **1.17.1**,
pycparser **2.22**. Registry license metadata: MIT for the first three, BSD-3-Clause for
pycparser. Declared Python requirements: >=3.8, >=3.9, >=3.8, >=3.8 respectively.
[Metadata/artifact hashes](../slice-03-dependency-evidence.json) record upstream PyPI
sources, transitive/runtime declarations and SHA-256 artifacts. The full 36-package
candidate graph uses the preserved Slice 02 pins plus those four additions, installed
with `--require-hashes`; no OIDC/JWT/framework dependency was installed unnecessarily.
[Install evidence](../slice-03-install-results.json),
[fresh Windows install](../slice-03-clean-install-results.json) and
[integrity comparison](../slice-03-integrity-results.json) distinguish registry metadata,
actual downloaded artifact hashes and successful installation. Production legal/security,
advisory/maintenance/SBOM/notices/redistribution approval remains outstanding. No claim of
absence of vulnerabilities is made. POSIX/offline installation is unverified.

Argon2id candidate parameters: memory **19456 KiB**, time **2**, parallelism **1**, random
16-byte salts, 32-byte output, encoded Argon2 version 19 verifier. No custom password crypto,
pepper, recoverable encryption or universal salt. Verification bounds hostile stored costs
before expensive work (memory <=65536 KiB, t<=3, p<=4) and caps simultaneous hashes at two
per adapter. Weaker supported profiles upgrade after successful login without downgrading
stronger memory/time parameters. Local measurement of one hash and two verifies:
approximately **0.131 seconds** in [benchmark](../slice-03-password-benchmark.json).
This is not a production CPU/memory benchmark or universal deployment calibration.

New-password candidate policy: >=15 characters, <=1024 UTF-8 bytes, exact Unicode/no
normalization or truncation, explicit offline blocked-password set. The test corpus is
not a complete compromised-password catalogue. No external password submission, mandatory
composition rule or periodic rotation. Production corpus/thresholds need approval.

## Authentication, throttling and sessions

Login validates canonical selector, reserves persistent attempt budget before hashing,
uses real verification/dummy hash for unknown accounts, rejects ineligible state, then
rechecks principal/credential snapshots inside the issuance transaction. Uniform generic
failure errors cover unknown/wrong/disabled accounts; timing equivalence is NOT proven.
Audit admission and final issuance/denial are separate internal test intents. Hashing
outage and audit false/malformed response do not create an authenticated session.

Persistent candidate throttle windows: 60 seconds, global/account/trusted-origin budgets
100/5/20; missing source still uses global/account. Changing IDs cannot escape global
budget; invalid IDs use a common bounded bucket. Security capability/password-change
attempts use additional global/account budgets. Success does not reset global attempts;
temporary expiry avoids permanent lockout. Trusted origin is an internal ID, never a
forwarded-header assertion. DoS against legitimate users, bucket retention/storage quotas,
multi-process hashing capacity and production load/fairness remain unvalidated.

Each login creates a fresh random 256-bit opaque bearer and separate session ID. Stored
SHA-256 digests are for high-entropy tokens, NOT passwords. Raw bearer/password/capability
values are repr-redacted and absent from ordinary stored records and reports. Session
records bind subject, issuer, test audience, credential version, absolute/idle expiry and
revocation. Candidate absolute lifetime 1 hour, idle 15 minutes; `now >= expiry` denies.
Validation rechecks account/credential state. Logout, disable, password change/recovery
revoke applicable/all sessions. Concurrent validate/revoke is serialized; a validation
linearized before revocation may succeed, subsequent validation denies. This is not immediate
authorization revocation or recall of already returned identity evidence.
No refresh infrastructure; stolen bearer replay remains possible until expiry/revocation.
TLS, cookie/CSRF/CORS/browser storage and production transport are unimplemented.

## Bootstrap and recovery

Explicit operator port is required to arm capabilities, with no production adapter/default
admin/public endpoint. Random one-use proof stores digest/expiry/revocation/consumption only.
Candidate lifetime 10 minutes. Bootstrap consumes proof, creates principal/verifier, stages
synthetic initial-grant/audit evidence and closes persistent installation state atomically.
Two concurrent attempts yield exactly one success; expiry/replay/revocation/tamper/unarmed
attempts deny. Grant/audit/persistence failure rolls back principal and proof consumption;
restart does not reopen installation. Database trigger rejects reopening initialized state.

Grant/audit records live in **s03_test**, separately provisioned test support, NOT Governance
or Audit authoritative tables. No admin boolean/role/membership subsystem was invented.
Synthetic operator and stage success are test prerequisites, not production authority.
Production bootstrap remains blocked on authenticated installation operator, authoritative
initial entitlement, policy and durable audit. No real administrator privilege is conferred.

Recovery requires the explicit operator port, an active existing human, single-use scoped
proof and audit. It replaces verifier, revokes sessions, grants no rights and never reactivates
disabled users. Expiry/revocation/replay/concurrent redemption and audit rollback are tested.
Organization-approved recovery, initial-admin identity verification, dual control when
configured, emergency installation recovery and key-loss runbooks remain **Blocked/Deferred**.
This is not a production emergency-access mechanism or backdoor.

## PostgreSQL and migrations

Verified disposable database only: PostgreSQL 17.7, Docker Engine 28.5.1/Compose 2.40.3,
Windows Python 3.12.10, SQLAlchemy 2.0.41/Alembic 1.16.2/Psycopg 3.2.9.
Incremental candidate s03_001 follows frozen s02_001; upgrade from s02_001 and repeat
initialization executed successfully. Evidence:
[migration](../slice-03-migration-results.json),
[repeat](../slice-03-migration-repeat-results.json). SQL integrity guard and denied
destructive downgrade are explicit; no production migration/recovery approval is implied.

Identity platform-owned tables: principals, credentials, external_bindings, sessions,
installation, capabilities, throttles. Constraints include canonical types/status/IDs,
positive versions, issuer/subject uniqueness, one installation, digest shape, session
time/audience and scoped capability shape. No Organization/Workspace identity FK stub.
The separate NOINHERIT/non-superuser/NOBYPASSRLS/no-role-creation identity login cannot
read organization tables, assume owner, truncate identity or perform DDL. Tenant runtime
cannot read identity credentials. Identity has its own sensitive platform capability, not
an accidentally unscoped tenant/RLS bypass. Schema owner/migrator remain privileged.

Synchronous transactions use one installation advisory transaction lock, database unique
constraints and CAS conditions for versions/consumption. Hash work occurs outside lock;
issuance rechecks snapshots. Connection rollback/close runs on failure, pool is reused.
Coarse serialization is a test-spike correctness mechanism, not production scale/cancellation/
timeout/deadlock or compromised-runtime isolation proof. A compromised identity DB role is
powerful; arbitrary SQL is never exposed. Existing tenant RLS tests still pass.

Identity integration tests explicitly truncate only named identity/test-support tables in
the verified disposable database. They preserve Organization/Workspace data and migration
history. This is privileged fixture reset, NOT a production rebootstrap/recovery path.

## OIDC, audit and open security boundaries

OIDCVerifier specifies maintained-adapter verification requirements: code/PKCE/state/nonce,
signature/algorithm/issuer/audience/expiry, discovery/JWKS/key rotation/outage and stable
mapping. Only mocked post-verification mapping denial is tested. No actual provider/library,
JWT signature verification or real SSO interoperability was implemented or claimed.

Mandatory audit staging requires exact True; synthetic transaction-local evidence is
atomic in tests but does not implement VAL-017 durability/integrity/retention/delivery.
Canonical public AuditEvent remains unchanged. Internal actions are test intent labels,
not competing public event types. Complete denied-request/capability-failure audit coverage,
production crash/outage handling and retention approval remain outstanding.
Local verifier storage does not implement general Secret Management or key rotation.

## Actual validation and commands

Final fresh-environment evidence: [check results](../slice-03-check-results.json).

| Suite/check | Actual result |
|---|---|
| Baseline old suites | 160 passed, no skips |
| Identity domain/password/parity | 14 passed |
| Identity real PostgreSQL | 34 passed |
| Existing PostgreSQL regression | 31 passed in combined suite |
| Combined old/new suites | 211 passed, no failures/errors/skips |
| AST dependency graph | 33 modules, zero violations |
| Ruff lint/format | Passed; 59 formatted files |
| Strict Mypy | Passed, 45 source/tool/migration files |
| pip check | No broken requirements |
| Foundation JSON Schema/OpenAPI | Separate final report; structural only |

Combined tests include all baseline 160, three new architecture tests, 14 identity tests,
34 identity database tests. No coverage percentage or full security guarantee is invented.
Earlier intermediate runs of 197/210 tests preceded added cases; use final 211 evidence.
Style/type issues encountered during development were corrected and rerun, not suppressed.

Executed from repository root (baseline command/output details in baseline evidence):

```powershell
.\.venv-validation\Scripts\python.exe scripts/lock_slice03_dependencies.py
.\.venv-validation\Scripts\python.exe -m pip install --require-hashes -r tooling/requirements-slice-03.lock --report docs/slice-03-install-results.json
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe scripts/provision_slice03.py --confirm-disposable
.\.venv-validation\Scripts\python.exe -m venv .venv-slice03
.\.venv-slice03\Scripts\python.exe -m pip install --require-hashes -r tooling/requirements-slice-03.lock --report docs/slice-03-clean-install-results.json
.\.venv-slice03\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-slice03\Scripts\python.exe scripts/provision_slice03.py --confirm-disposable
.\.venv-slice03\Scripts\python.exe scripts/validate_slice03.py --postgresql
.\.venv-slice03\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-03-final-foundation.json
```

The validation wrapper records exact child commands/exit codes for pip/import/Ruff/Mypy
and identity/DB/combined suites. Final foundation result is
[structural evidence](../slice-03-final-foundation.json). Reproduction and cleanup warnings:
[identity instructions](../08-security/isolated-identity-slice03.md).

## Traceability, VAL and readiness

FR-IDENT-001/002/003: isolated identity verification/session/provider mapping evidence only;
no membership references, real OIDC assurance or protected API acceptance. FR-BOOTSTRAP-001
and AC-BOOTSTRAP-001: one-use/race/rollback/no-default synthetic tests, not authoritative
platform-admin grant/durable audit. AC-BOOTSTRAP-002: hashing/throttle/session/offline-local
and recovery subset tested; OIDC/key rotation/emergency admin recovery missing.
Authentication never satisfies SEC-TENANT-001 or role/permission acceptance by itself.

Full original VAL-016 requirements are individually classified in
[machine-readable matrix](../slice-03-val016-matrix.json): local/password/session/throttle/
one-use DB mechanics have isolated evidence; administrator recovery/operator verification,
real OIDC, key custody/rotation, approved corpus/thresholds and durable audit remain missing.
VAL-001 license/advisory/SBOM approval, VAL-002 platform/offline/production matrix,
VAL-006 authorization, VAL-013 real secret protection and VAL-017 audit remain open.
No original gate was removed or redefined.

| Readiness category | Assessment |
|---|---|
| Existing domain/persistence preservation | Baseline and final real regression tests passed |
| Identity domain | Implemented/tested for isolated scope |
| Local authentication | Isolated validation only; production blocked |
| Session management | Isolated DB lifecycle tested; production transport/replay risks remain |
| Administrator bootstrap | Isolated one-use/atomic/race evidence; production grant/operator/audit blocked |
| Account recovery | Isolated mechanics tested; administrator/emergency recovery blocked |
| OIDC interoperability | Contract only; unverified |
| Identity persistence | Tested on this disposable configuration; production design/recovery not approved |
| Production dependencies | Approval outstanding VAL-001/002 |
| VAL-016 | Technical validation pending; NOT Resolved |
| Protected runtime | Disabled/blocked VAL-006/013/016/017 |
| Production deployment | Not authorized, blocked |

Recommended next action: review this slice, candidate mechanics and missing evidence before
separately authorizing the next dependency-ordered task (P1-007 after identity contract review),
or security validation follow-up. Do not start it automatically.
