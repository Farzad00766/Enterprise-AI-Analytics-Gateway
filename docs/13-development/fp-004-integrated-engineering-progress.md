# FP-004 integrated completion — actual execution checkpoint

**Historical checkpoint, superseded.** Current closure:
[45-criterion reconciliation](fp-004-engineering-closure.md) and
[actual PostgreSQL execution](fp-004-postgresql-executed.md).
The blocked status below records the earlier Docker-unavailable run, not current status.

Status: **EAAG-FP-004_BLOCKED**. This is implemented source/offline progress,
not another claim that a PostgreSQL composition or protected harness is complete.
No Owner acceptance. Gate A BLOCKED; Production DISABLED.

## Initial verification and protected preflight

Branch `main`, HEAD `099b56a421fb09cc192366299a02b187d0eac159`, tree
`4219a140278078bc6d36c95256f84f5056296598` verified read-only.
Previous inventory SHA-256 exactly matched
`d5ec8d7aed2cade101309f0dae2d68c0ee4889fd0961d83ce8d53d5df7fffbeb`.
All recorded publication/exclusion/protected byte bindings verified before edits.
Initial snapshot is retained in local `.tools/fp004-validation/`, not publication.

Actual non-invasive Docker CLI attempts:
`docker ps -a --format ...`, `docker volume ls --format ...`,
`docker image ls --format ...`.
They failed (exit 1): Docker Desktop Linux Engine named pipe unavailable.
No container/volume/image names or ownership could be verified.
No image pull, daemon start/reconfiguration, target creation, DB connection,
migration, fixture or protected test was attempted after the failed preflight.
No native postgres/pg_ctl/psql executable was found on PATH.
The new Owner permission is recorded; missing infrastructure is not misreported
as missing permission.

## Implemented B04 — storage-independent Current Account

`LocalIdentityService.current_account` now returns the domain Principal through
IdentityStore/IdentityTransaction and the explicit PrincipalSelfAuthorization port.
It validates session/account/credential lifecycle, renews idle expiry, evaluates
principal-self Policy and stages mandatory Audit in **one owning transaction**.
`validate` reuses `_validate_on`; there is no second session implementation.
HTTP no longer reaches `ControlledStore.lock` or reads principal records itself.
ReferenceEvaluator implements the closed current-principal decision port.

Missing Policy, Deny, obligations or mandatory Audit failure deny/roll back.
The public mapper still exposes only Principal fields, never credential material.
This shared application path is executable with Memory; actual SQL proof awaits
the missing persistent composition and verified environment.

## Implemented B05 — Memory corrected to accepted SQL semantics

- Memory now uses the SQL adapter's existing fixed-window admission contract.
  Exactly at window expiry, a new window opens; success does not clear attempts.
  Capacity is bounded; reservations serialize under the existing transaction.
- Memory rejects disabling the fixed initial platform subject, matching the
  accepted `s041_002_platform_bootstrap.sql` guard.
- Disablement tests now create ordinary synthetic subjects through the real
  service; no privileged bootstrap bypass or weakened SQL guard.
- Added fixed-window boundary, concurrent reservation, protected-subject,
  credential-change invalidation and shared account-port/Policy rollback tests.

These are source/Memory parity corrections, **not actual PostgreSQL parity**.

## Implemented B03 groundwork — exact dedicated base verifier

New `eaag_persistence.fp004_target.FP004TargetVerifier` checks explicit public
connection endpoint, exact database `eaag_fp004_controlled`, marker
`eaag-fp004-controlled-synthetic-only-v1`, restricted `eaag_s03_identity`,
PostgreSQL 17.7 (`170007`), exact base migration `s072_001`, no privilege escalation/
membership/table ownership, and existing bootstrap capabilities.

It uses an explicitly supplied connection; no DSN lookup/driver import/connection
occurs on import. Wrong identity stops before ledger/capability queries; driver
errors are sanitized. Historical `configuration.verify_target` is unchanged.
This verifies the **base only**; the future platform Audit capability migration
and persistent composition must extend activation checks before SQL runtime can
be enabled. Tests use probes, not a database; B03 is not marked fully validated.

## Remaining affected operations

B01/B02 remain material source gaps: canonical platform Audit capability,
RLS/chain/integrity participation on the Identity physical transaction and a
reviewed forward-only migration are not implemented. No dummy organization,
synthetic successful Audit, direct unrestricted INSERT or separate best-effort
commit is substituted.

The PostgreSQL selector continues to reject safely until the persistent
prerequisites are real. No working SQL runtime/harness, durability or accepted
protected result is claimed.

## Actual checks at this checkpoint

- Initial affected Memory regression: 41 tests passed.
- Final affected backend/profile/verifier regression: **50 tests passed**.
  This includes the existing 38; totals are not added together.
- Initial Ruff found one E501 line-length error; source corrected and affected
  retry passed and recorded separately. No test weakened to fix lint.
- FP002 runtime regression: 13 unit and 6 real loopback HTTP tests passed.
  Non-duplicated total across these and FP-004: 69 tests; not 41+50+19.
- Architecture: 107 modules, zero violations. Foundation passed with JSON Schema
  and OpenAPI requirements; this validates docs/contracts, not persistent behavior.
- Frontend untouched: reuse existing 138 tests / 11 files and existing build
  artifacts, not newly executed frontend evidence.
- No browser/visual tool used. Existing screenshots and bundle evidence preserved.

Future persistent packages must share application contracts/owning ports;
never depend on ControlledStore internals. Memory is for fast isolated work,
PostgreSQL for required durable integration. Stateless components need no database.
No required persistence is silently deferred as a completed feature; FP-005 not begun.
