# Isolated Identity Slice 03 — execution and security boundary

Status: implemented candidate technical validation only. No public login/bootstrap endpoint,
production composition, authoritative grant, membership, policy or durable audit implementation.
See [proposed mechanics](../13-development/slice-03-security-mechanics.md),
[report](../13-development/phase-01-slice-03-report.md) and
[VAL-016 matrix](../slice-03-val016-matrix.json).

## Reproduce on Windows PowerShell

Use the existing disposable Slice 02 environment only. If absent, first follow
[PostgreSQL setup](../../infrastructure/database/testing/README.md).

```powershell
.\.venv-validation\Scripts\python.exe -m pip install --require-hashes -r tooling/requirements-slice-03.lock
.\.venv-validation\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv-validation\Scripts\python.exe scripts/provision_slice03.py --confirm-disposable
.\.venv-validation\Scripts\python.exe scripts/validate_slice03.py --postgresql
.\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-03-final-foundation.json
```

**Warning:** opted-in Identity integration tests reset ONLY named identity/test-support tables
in the verified disposable database before each test. Organization/Workspace and migration
history are not truncated. Do not execute against any database with useful identity data.
Tests are sequential except explicit concurrent scenarios. No SQLite fallback.
Marker/loopback/roles/container labels must match; never edit scripts to target enterprise DBs.
`--suite identity` is domain/password tests; `--suite postgresql --postgresql` is identity DB
tests; `--suite all --postgresql` includes all prior suites and real tenant-isolation regressions.
Without opt-in database cases skip, not pass. Reports use `docs/slice-03-*` paths only.
Existing synthetic credentials stay in ignored `.slice02-test/connections.json`; never share it.
POSIX uses `.venv-validation/bin/python`; POSIX execution is unverified.

## Identity, providers and authorization

Principal, PrincipalReference/type, external `(issuer,subject)`, credentials, sessions and
authorization are distinct. Local login selects exact canonical PrincipalId (case-sensitive,
already lowercase by grammar), never a display name/email join. No username catalogue or
automatic registration. Disabled/nonhuman/revoked local credentials deny. Principals do not
require a tenant and authentication does not mint roles, membership or a TenantContext.
OIDCVerifier is a port only: maintained provider implementation must validate code/PKCE,
state/nonce, allowed algorithms/signature, issuer/audience/expiry, discovery/JWKS/key rotation
and outages. Mock mapping tests do NOT validate those protocol properties. No SSO support
claim or JWT crypto is implemented. Service/workload identity boundaries issue no credentials.

## Password, throttle and session candidates

Argon2id uses argon2-cffi, not custom cryptography. Parameters: 19456 KiB, t=2, p=1,
16-byte random salts, 32-byte output. Verifiers are bounded before verification (64 MiB,
t<=3, p<=4); weaker accepted Argon2id profiles upgrade on successful login without
downgrading a stronger memory/time profile. Two hash operations per adapter can run at once.
Input must fit 1024 UTF-8 bytes; new passwords need 15 characters. Unicode is exact, with
no truncation/normalization. A supplied offline blocklist is mandatory; the test blocklist
is NOT a production breached-password corpus. No forced periodic rotation or composition
rules. Benchmark is local sampling only, not universal deployment calibration.

Throttle reserves persistent global/account/origin attempts before verification. Unknown
accounts consume the same budget; missing trusted origin still consumes global/account.
Global/account/source candidate limits are 100/5/20 attempts per 60 seconds, and security
capability/password-change operations have separate bounded admission. Success does not
reset the global budget. Expiry is temporary, not permanent lockout. Trusted origin is an
internal validated ID, not arbitrary forwarded headers. Production adversarial lockout DoS,
bucket retention, multi-process CPU limits/load/fairness and capacity remain review work.

Each login creates a new 256-bit opaque bearer and separate random session ID. SHA-256
digests of high-entropy tokens are stored, never raw bearer material; this is NOT password
hashing. Stored session binds subject, issuer, fixed test audience, credential version,
issuance, absolute 1-hour and idle 15-minute expiration, revocation. Validation rechecks
account/credential state and exact `now >= expiry` denies. Logout, disable, password change
and recovery revoke sessions; no refresh-token system. Session bearer replay/theft is still
possible until revocation/expiry. TLS/cookies/CSRF/CORS/browser storage are unimplemented.

## Bootstrap, recovery and audit

OperatorAuthorization denies by default and has no production implementation. Explicit
synthetic approval can arm a random 10-minute one-time capability; only its digest persists.
Rearming revokes older outstanding proofs. Bootstrap has persistent singleton installation
state, CAS consumption, permanently closed initialized state and a synthetic single-grant
uniqueness constraint. Principal/verifier, consume, grant evidence and required audit evidence
commit atomically; failures roll back. Restart does not rearm bootstrap. The test administrator
can reset test tables; this privileged fixture operation is NOT a production recovery path.

Recovery targets an existing active human through the operator port, replaces password,
consumes once, revokes sessions and grants no additional entitlement. Disabled accounts do
not reactivate. Real organization-approved recovery, initial-admin identity verification,
dual control when configured and emergency installation/key recovery remain blocked.

Synthetic audit/grant support resides in `s03_test`, provisioned separately from the Identity
migration. It is not authoritative Audit/Governance persistence. Exact `True` is required
from stage ports; false/malformed/outage denies sensitive effects. Canonical `authentication`
events will need a durable audit adapter; action labels here are internal test intents, not a
competing public event schema. Complete denied-request attribution/retention/integrity,
crash delivery, key custody and production failure handling remain VAL-017 review work.

## PostgreSQL and limitations

Identity data is explicitly platform-owned, not missing-scope tenant data. The separate
NOINHERIT/NOBYPASSRLS/non-superuser `eaag_s03_identity` role has identity SELECT/INSERT/UPDATE
only (installation SELECT/UPDATE), no DDL/role escalation/DELETE/TRUNCATE or organization-table
access. Tenant runtime cannot read verifiers/digests. Test support grants are INSERT only.
Candidate schema migration `s03_001` follows frozen `s02_001`; grants/role/test support are
separate provisioning. Both upgrade integrity and disabled destructive downgrade are explicit.

Identity security transactions serialize on one installation advisory transaction lock. Hash
work is outside that lock; snapshots are rechecked before session issuance/password replacement.
CAS/unique constraints protect versions/bindings/consumption. This coarse synchronous test
design is not a production scale/timeout/deadlock/cancellation or compromised-auth-runtime
security claim. SQL injection or stolen identity DB credentials could undermine identity
records: the role is a sensitive trusted adapter boundary, not an arbitrary-SQL capability.
Production policy, Secret Management, durable audit and operator gates stay mandatory.
