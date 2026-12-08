# Slice 03 proposed isolated security mechanics

Status: Proposed candidate mechanics for technical validation, not accepted production policy.
P1-006 owns principal/provider abstraction. Local login/session/bootstrap/recovery belongs
to P1-013; only independently testable isolated mechanics are authorized in Slice 03.
Dependencies P1-009/010/011/012 remain unavailable for protected runtime.

Local login uses the existing exact, lowercase canonical PrincipalId, never display name,
email matching or a new username normalization/uniqueness convention. No public registration.
Session strategy: opaque random 256-bit bearer, SHA-256 digest storage (NOT password hashing),
server-side issuer/audience/principal/session/absolute/idle/revocation state. No refresh flow.
Candidate TTLs: session absolute 1 hour, idle 15 minutes; bootstrap/recovery 10 minutes.
All thresholds are isolated candidates, not approved deployment defaults.

Argon2id candidate: argon2-cffi 25.1.0, memory 19456 KiB, time 2, parallelism 1, random
16-byte salts, 32-byte output; OWASP minimum profile, to be measured locally. Bound verifier
parameters before expensive verification, cap simultaneous hashes, reject input over 1024
UTF-8 bytes, permit exact Unicode without normalization/truncation, minimum 15 characters.
An explicitly supplied offline blocked-password set is mandatory; the test set is not a
complete breached-password corpus. No external password checks, pepper or key-store bypass.

Throttle reserves attempts before hashing, persists global/account/trusted-origin windows,
and does not reset global attempts on success. Candidate windows are 60 seconds with
global 100/account 5/origin 20 limits; absent trusted origin still consumes global/account.
Invalid login IDs use a common bounded bucket; changing IDs cannot evade the global limit.
Persistence reserves under a transaction advisory lock; hash work occurs outside that lock.
Security transactions use one coarse installation advisory lock in this spike, not a
production throughput/concurrency design or distributed lease claim.

Bootstrap/recovery arming requires an explicit synthetic operator authorization port.
There is no production arming route. Store only a one-use capability digest and expiry.
Bootstrap completion serializes installation state, principal/credential, synthetic initial
grant evidence, capability consumption and synthetic audit evidence in one database
transaction. The grant/audit evidence lives in test-only support tables, NOT Governance
or Audit authoritative tables. Production grant/audit adapters are unavailable; production
composition denies. Recovery targets an existing active human, changes no membership/grants,
consumes once, replaces verifier and revokes sessions. No disabled-user reactivation.
Emergency/dual-control/operator recovery and real OIDC remain blocked/contract-only.

RLS is not used to pretend platform identity records are tenant records. A separate restricted
identity login accesses only identity-owned records/test support; organization runtime cannot
read credentials, identity runtime cannot query Organization/Workspace. No identity success
confers membership, roles or TenantContext. Existing PostgreSQL migration history stays frozen.
