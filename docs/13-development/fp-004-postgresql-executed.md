# FP-004 PostgreSQL — actual execution and security disposition

This supersedes earlier blocked checkpoints for B01–B05. Owner approval of
engineering results remains pending. Gate A BLOCKED; Production DISABLED.

## Implemented architecture

B01: forward-only `fp004_001` adds a platform partition to the existing canonical
`audit.events` and `audit.outbox`, not a separate log or dummy organization.
Existing organization entrypoints/rows/digests are unchanged. New RLS policies
apply only to the existing NOLOGIN writer and platform rows. Ordinary organization
roles cannot call platform history/append.

B02: CanonicalIdentityTransaction reuses AtomicBootstrapTransaction and the
accepted Identity SQL methods. Audit staging uses the same physical connection
and installation advisory lock as Identity/Governance. Rejected authentication
retains its independently committed admission/denial event, while failed mandatory
session/bootstrap/revoke Audit rolls back the associated mutation. Canonical domain
reconstruction validates every bounded platform chain before extending it.
`fp004_002` additionally rejects missing/invalid mandatory outbox obligations.
No external delivery is enabled.

B03: exact target/endpoint/version/revision/role verification plus capability owner,
fixed search_path, revoked PUBLIC execute, RLS and absence of direct runtime Audit
table privileges. Historical verifier remains the default; Identity SQL gained
only an overridable verification hook. No historical target constants changed.

B04: shared LocalIdentityService.current_account performs lifecycle, closed
principal-self Policy, idle renewal and mandatory Audit in one owning transaction.
No Memory lock in HTTP.

B05: both adapters use accepted fixed-window throttle and protect the bootstrap
subject; ordinary synthetic users cover disablement. Real SQL contract tests
confirm parity, credential changes, expiry, revocation, concurrency and rollback.

## Actual target and migration

- Container: `eaag-fp004-postgres`
- ID: `28382ba82e7a371090f92f3cde5d4c9a24b6da75b316c7eea999a5ae90a4533a`
- Volume: `eaag-fp004-postgres-data`, preserved throughout restarts
- Task marker: `5dbd2d8f30638cf38eeb6c9b00fc38b5`
- Database: `eaag_fp004_controlled`, numeric loopback `127.0.0.1:55484`
- Cluster: `7719777560986583084`; final revision `fp004_002`
- Image: `sha256:52d5e34fcf5c882a859c1269963b35bdc7dcc2814ef0a0de6b8b408b2eb09db1`
- Registry digest: `postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd`

Port/name/image metadata was verified before new resource creation. No image pull.
Baseline/preserved files and resource/cluster identities are verified before
protected stages. No historical workflow/configuration/database was used.
The maintained harness applies reviewed migration modules on an explicit
verified connection rather than weakening the historical Alembic env verifier.
Migration errors rolled back the entire initial transaction; no reset was used.
Raw-vs-compiled DBAPI placeholder handling was corrected in the harness.

## Dependency review and controlled limitations

Owner explicitly approved the bounded independent `.venv-fp004` installation:
unchanged FP002/Argon2 graph plus SQLAlchemy 2.0.41, Psycopg/binary 3.2.9,
greenlet 3.2.3 and tzdata 2025.2. Official PyPI artifact hashes and embedded
licenses were reviewed; hash-required offline install and pip check passed.
Historical environments were not modified. SQLAlchemy MIT; greenlet MIT/PSF;
Psycopg LGPLv3; tzdata Apache-2.0. No commercial redistribution clearance.

The binary driver reports libpq **16.4**, not server 17.7. PyPI version advisory
metadata reported no entries, but this is not a binary-library security clearance:
CVE-2025-1094 covers libpq before 16.7 in particular quoting-to-psql usage.
The harness uses bound SQL and UTF8; never routes escaped literals into psql.
This controlled limitation remains recorded; production/deployment and binary
redistribution require refreshed dependency/security review, not a PASS claim.

Platform history is bounded at 4096 records and reconstructed before append;
capacity/integrity errors fail closed. No retention/delivery solution is claimed.
Audit integrity remains the accepted plain SHA256 threat model, not resistance
to a malicious privileged database administrator.

Session state persists as digests, not raw credentials. No per-process signing
key is required. Valid sessions can survive restart only while account active,
credential version current, not revoked, and inside absolute/idle lifetime.
Memory loses all state on shutdown. Fixed HTTP Secure omission is controlled-only.
New optional loopback application ports allow owned validation without stopping
Owner runtimes; exact Host/Origin uses the configured port, no wildcard Origin.

## Actual evidence

`resume-final-tests-03.txt`: 81 tests, exit 0, including real SQL contracts and
Memory/ASGI/profile/verifier tests. Not all 81 are PostgreSQL tests.
`resume-runtime-unit.txt`: 13 tests; `resume-runtime-http.txt`: 6 real socket tests.
`http-durability-*.json`: real Memory/PostgreSQL HTTP; application PID restart;
same container/volume/cluster restart; account/credential/Audit/session/throttle/
revocation persistence; liveness during outage, readiness/auth denial and no fallback.
No browser, screenshots or frontend changes. Existing 138 frontend tests reused.

Organization Audit append and scoped reader isolation were exercised using the
accepted owning capabilities in the new target. Rollback-only approved faults
verified missing outbox and SQL statement failure; no privilege weakening persisted.
Historical failures remain in local logs; sanitized published stage history must
not erase them.

## Owner operation

```powershell
.\scripts\fp004-postgresql-owner-validation.ps1 -Stage Preflight
.\scripts\fp004-runtime.ps1 -PersistenceProfile postgresql -UseVerifiedTarget
# Existing persistent installation: do NOT bootstrap again.
.\scripts\fp004-runtime.ps1 -PersistenceProfile memory -Bootstrap
```

Fresh target only: separately run `Create`, then `Migrate` stages. Existing ledger
is rejected, never reset/replayed. `Contracts` and `HttpDurability` add synthetic
records without deleting retained data. `Stop` stops only verified owned container;
volume is never removed. Application foreground shutdown: Ctrl+C.
Credentials live only in a new ACL-restricted external task directory; no password
in argv, repository or evidence. `UseVerifiedTarget` resolves this directory privately.
