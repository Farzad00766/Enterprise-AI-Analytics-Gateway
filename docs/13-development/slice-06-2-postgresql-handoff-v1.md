# Slice06.2 PostgreSQL validation handoff v1

Candidate validation only; not production approval. Review the
[report](phase-01-slice-06-2-report.md), candidate SQL, capability/payload/blocker matrices and
test inventory first. The agent executed none of these stages and did not connect to PostgreSQL.

## Preconditions and safety

Run from `E:\Enterprise AI Gateway` with the existing `.venv-validation` environment and
already-running disposable loopback database. No Docker/start/reset/volume operations are
included. Expected previous revision `s051_001`; candidate target `s06_001`.
Private `.slice02-test/connections.json` must remain local, including all existing entries.
The existing local `.slice02-test/admin-password` supplies the existing offline provisioning
identity; no credential rotation is authorized.

Review Windows directory ACLs for `.slice02-test` before provisioning. New audit credentials
use `secrets.token_hex`, private pending recovery state, exclusive config backup and atomic
replacement. Never print/export pending files, config, backups or admin password.
Mismatch/conflicting recovery state means stop for investigation, not delete/reset/rotate.

Each command below is a **separate operator-authorized stage**, not a paste-all script.
Inspect preceding evidence and select fresh tags on every retry. The wrapper throws on any
nonzero exit, never advances to another stage automatically, and uses no `Read-Host` bypass.
Python reserves evidence with exclusive creation. Source fingerprints bind reviewed evidence
to the migration/adapter/provisioning/test/runner/handoff version.

## Stage 1 — Read-only preflight

```powershell
.\scripts\run_audit_validation.ps1 -Stage Preflight -Tag pre01
```

Read `docs/slice-06-2-user-pre01.json`. Require `passed=true`, revision `s051_001`, valid
marker/identities/role assumptions and safe snapshots. Preflight cannot provision, migrate,
reset fixtures or modify records. Existing Slice06.1 preflight remains read-only but is
insufficient for this design's full source-bound snapshot workflow; use the new stage.

## Stage 2 — Explicit provisioning and migration

Only after reviewing Stage 1 and authorizing **candidate migration plus synthetic fixture setup**:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Provision -Tag mig01 -Reviewed pre01 -AuthorizeMigration -AuthorizeFixtures
```

Require `docs/slice-06-2-user-mig01.json` passed, `s051_001` → `s06_001`,
`existingDataPreserved=true`, `existingSecurityPreserved=true`, expected new objects and
privilege verification. No manual role creation or unspecified SQL is required.
Stage creates three NOLOGIN capability owners and three independent restricted logins,
temporarily grants/revokes migration transfer permissions, applies only the candidate and
creates scoped `s06_test.mutations`. No previous table is deleted or data rewritten.
Default migration remains guarded; only this explicit validation Config permits the candidate.

If provisioning fails, preserve its evidence and all private pending/backup state. A failed
migration transaction does not establish success; do not bypass the guard or rerun historical
Docker provisioners. Review actual state before any new authorization.

## Stage 3 — Independent post-migration verification

```powershell
.\scripts\run_audit_validation.ps1 -Stage Verify -Tag ver01 -Reviewed mig01
```

Inspect `docs/slice-06-2-user-ver01.json`: revision, preserved row hashes/counts, new role
attributes/no memberships, function ownership/search paths/callers, scoped RLS, no ordinary
direct table/DDL access. This stage is read-only; it does not run runtime acceptance tests.

## Stage 4 — Repeat provisioning/idempotency and re-verification

```powershell
.\scripts\run_audit_validation.ps1 -Stage Repeat -Tag rep01 -Reviewed ver01 -AuthorizeMigration -AuthorizeFixtures
```

Inspect `docs/slice-06-2-user-rep01.json`: `s06_001` → `s06_001`, existing config entries/
credentials retained, no widened existing privileges, and all prior rows including any audit
rows preserved. Then separately authorize another read-only verification:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Verify -Tag ver02 -Reviewed rep01
```

Review `docs/slice-06-2-user-ver02.json` before any fixture execution.

## Stage 5 — Focused audit integration

```powershell
.\scripts\run_audit_validation.ps1 -Stage Integration -Tag int01 -DatabaseEvidence ver02 -AuthorizeFixtures
```

Expected **28 audit PostgreSQL tests**, no failures/errors/skips.
Fixture authorization permits synthetic INSERTs and explicitly scoped migrator fault injection,
not arbitrary cleanup. Audit fixture **cleanup table list is empty**. Each method uses unique
`af-<uuid>` event/operation namespaces and retains its rows; it does not delete Organization/
Workspace rows or audit evidence. Temporary storage-fault constraints are named uniquely and
removed in `finally`; claim expiry injection targets only the exact fixture event.
Run suites sequentially, not alongside another validation process.

Read `docs/slice-06-2-user-int01.json`. Rejection diagnostics must complement exact SQLSTATE/
exception expectations and independent persisted-state assertions. Unexpected SQL failures
remain failures. A safe diagnostic report intentionally withholds raw exception/parameter text.

## Stage 6 — Full PostgreSQL regression

After reviewing focused success:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Postgresql -Tag pg01 -Reviewed int01 -DatabaseEvidence ver02 -AuthorizeFixtures
```

Expected **161 PostgreSQL tests** (133 published + 28 audit), zero failures/errors/skips.
Historical test fixture behavior remains unchanged: explicit consent covers their established
synthetic Identity/Governance/coordination fixture mutations. Review those historical reset
conventions before authorization. The new audit fixture performs no broad cleanup.

## Stage 7 — Combined regression and required Foundation

After independently reviewing full PostgreSQL success:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Combined -Tag all01 -Reviewed pg01 -DatabaseEvidence ver02 -AuthorizeFixtures
```

Expected **624 unique combined tests = 463 offline + 161 PostgreSQL**, all historical
509/568/583 identifiers retained, zero failures/errors/skips. Foundation then runs with
`--require-jsonschema --require-openapi`, only if combined execution exits zero.
Artifacts: `docs/slice-06-2-user-all01.json` and
`docs/slice-06-2-user-all01-foundation.json`. Require Foundation passed with no errors/warnings.
Its schema/link validation is not production audit acceptance.

## Final preservation recheck

After reviewing combined and Foundation success, capture the authorized retained test state
read-only, then independently authorize a repeat and verification:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Capture -Tag cap01 -Reviewed all01
```

Inspect `docs/slice-06-2-user-cap01.json`; this stage accepts only successful, source-matching
PostgreSQL execution evidence and snapshots the now-retained fixture/audit data. It does not
silently compare post-test inserts to an obsolete pre-test snapshot or authorize mutation.

```powershell
.\scripts\run_audit_validation.ps1 -Stage Repeat -Tag rep02 -Reviewed cap01 -AuthorizeMigration -AuthorizeFixtures
```

Review preservation of every captured historical and newly inserted audit/fixture row, then:

```powershell
.\scripts\run_audit_validation.ps1 -Stage Verify -Tag ver03 -Reviewed rep02
```

Each command is a separate stage with evidence review before the next. No cleanup is needed.

## Stop boundaries and residual limits

Any nonzero stage stops. Keep all failed reports and choose new tags only after investigation.
No reset, credential rotation, manual grant expansion, skipped test acceptance or migration
guard bypass is authorized. Do not interpret connection failures as proven rollback.
Adapter reconstruction is not an actual process-crash/power-loss test. Synthetic send acceptance
does not prove durable external delivery; distributed exactly-once and privileged tamper-proof
storage are not claimed.

P1-011 remains Partial; all VAL gates remain Open; production audit/authorization/protected
runtime stay disabled. User database validation evidence must be reviewed before a later
acceptance/publication decision. No Git staging, commit or push is part of this handoff.
