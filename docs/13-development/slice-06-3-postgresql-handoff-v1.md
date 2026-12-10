# Slice06.3 audit lease fencing — PostgreSQL handoff v1

Status: authored user-operated workflow, **not executed by the agent**. Read the
[report](phase-01-slice-06-3-report.md), decision/correction/capability inventories and source
before authorizing any stage. This workflow does not confer production acceptance.
The separate persisted-corruption quarantine blocker described in the report is not corrected
here; architecture-owner review is required before claiming overall isolated Audit acceptance.

## Preconditions and authority

Use the repository root, existing `.venv-validation`, already running disposable loopback
PostgreSQL 17 database and existing private identities. Expected predecessor `s06_001`;
exact corrective target `s063_001`. Do not use the historical provisioner, generic upgrade
to head, Docker, reset, credential rotation or manual grants. The agent has not inspected
private configuration or current live state.

Each fenced command is a **separate operator decision**, not a paste-all script. Read its
JSON before issuing the next. The PowerShell wrapper stops on nonzero; no `Read-Host` or
automatic progression exists. Every tag reserves a fresh file exclusively; preserve failed
attempts and select a fresh tag only after investigation. Never export `.slice02-test`,
pending/backup files, passwords, DSNs or raw exception messages. Verify local Windows ACLs.

The stage machine requires successful source-matching predecessor evidence; no stage can
skip an unreproduced defect. Read-only preflight still opens DB connections **only when you
execute it**. Config/marker/role checks and exact revision checks precede mutation.
Run stages sequentially with no concurrent fixture/migration processes or ordinary workers.

## 1. Read-only preflight at applied s06_001

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Preflight -Tag pre01
```

Inspect `docs/slice-06-3-user-pre01.json`: `passed=true`, `before.revision` and
`after.revision=s06_001`, same 26-table snapshot, sequence, security digest and capabilities.
Require the live transition body to match applied source, no role memberships/direct runtime
table or column privileges, no PUBLIC EXECUTE or schema CREATE. Current counts may exceed
the historical 3129/3129/39/6: never overwrite historical evidence to match live state.

## 2. Authorize retained pre-correction diagnostic fixtures

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Reproduce -Tag repro01 -Reviewed pre01 -AuthorizeFixtures
```

Inspect `docs/slice-06-3-user-repro01.json`. Require all schedule facts: distinct physical
blocker/restricted dispatch/observer connections; exact retained `af63-UUID` fixture;
`pg_blocking_pids` proves contention **before** the persisted deadline; database clock
passes that deadline while dispatch remains blocked; lock releases; exact boolean result;
independent persisted state inspected. No fixed sleep substitutes for these observations.
The diagnostic is not in ordinary acceptance suites.

Only `outcome=defective-transition-accepted`, `passed=true`, persisted acked state, zero
undelivered fixture obligation, unchanged immutable event and claim history establish the
intended historical defect reproduction. `defective-transition-not-reproduced`,
`harness-failed` or `unexpected-database-error` do **not** authorize progression. Review
safe schedule markers and bounded SQLSTATE; lack of monitoring visibility is a harness
blocker, not permission to grant pg_monitor or to bypass observation. Preserve all fixtures,
including unsafely acknowledged records, forever as this validation's defect evidence.

## 3. Fresh read-only pre-migration capture

Only after reviewing actual successful reproduction:

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Capture-Before -Tag capbefore01 -Reviewed repro01
```

Inspect `docs/slice-06-3-user-capbefore01.json`. It must equal the reproduction's post-state
and preserve counts/content hashes for all tables, audit sequence and security projections.
This is the migration preservation baseline, not the older 3129-event snapshot.

## 4. Explicit exact-target incremental migration

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Migrate -Tag mig01 -Reviewed capbefore01 -AuthorizeMigration
```

Inspect `docs/slice-06-3-user-mig01.json`: `s06_001` → `s063_001`, unchanged complete table
snapshot/sequence/capabilities/security boundary digest. Exactly the transition function
definition digest changes. No event/outbox/claim-history/mutation row is repaired or rewritten.
No new fixture consent is implicit in this stage.

The existing offline admin temporarily grants **only** delivery-owner membership to the
offline migrator. Within the migration transaction, schema CREATE is temporarily granted
only to that existing owner, role is selected, `CREATE OR REPLACE` replaces its existing
function, role is reset and schema CREATE revoked. Membership is revoked in `finally`,
including migration failure. No runtime obtains either privilege. Ownership, function ACL,
signature, return type, SECURITY DEFINER and fixed search_path are independently checked.

## 5. Independent read-only verification

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Verify -Tag ver01 -Reviewed mig01
```

Inspect `docs/slice-06-3-user-ver01.json`, including live body/source parity, full scoped
security metadata/digests, table/column grants, RLS, sequence and all migration snapshots.

## 6. Repeat exact migration/idempotency and verify

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Repeat -Tag rep01 -Reviewed ver01 -AuthorizeMigration
```

Review `docs/slice-06-3-user-rep01.json`: ledger-guided no-op at `s063_001`; no temporary
membership, reprovisioning or credential writes. All data/security/function digests unchanged.

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Verify -Tag ver02 -Reviewed rep01
```

Review `docs/slice-06-3-user-ver02.json` before fixture authorization.

## 7. Corrected lease-only regression

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Lease -Tag lease01 -Reviewed ver02 -AuthorizeFixtures
```

Expected **19/19 lease PostgreSQL methods**, authored but not executed by the agent.
Review `docs/slice-06-3-user-lease01.json` and
`docs/slice-06-3-user-lease01-tests.json`. Exact test IDs/schedules are in
`docs/slice-06-3-concurrency-test-inventory.json`. Require all discovered lease methods
run/pass, zero errors/failures/skips, complete safe lease diagnostics. Timeouts/deadlocks/
unexpected SQLSTATEs are errors, never expected false results. Fixtures and claim history
are retained; no broad cleanup or persistent testing privilege is added.

## 8. Complete audit PostgreSQL regression

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Audit -Tag audit01 -Reviewed lease01 -AuthorizeFixtures
```

Review `docs/slice-06-3-user-audit01.json` and `docs/slice-06-3-user-audit01-tests.json`:
Expected **47/47 audit PostgreSQL methods**: all original 28 identifiers plus 19 new lease
identifiers. Existing meaningful
assertions remain; only the explicit Slice06.3 revision-opt-in in historical fixture setup differs.
Historical exact-fixture fault-constraint teardown failures remain failures.

## 9. Full PostgreSQL regression

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Postgresql -Tag pg01 -Reviewed audit01 -AuthorizeFixtures
```

Expected **180/180 PostgreSQL methods** (133 historical + 28 audit + 19 lease).
Review `docs/slice-06-3-user-pg01.json` and `docs/slice-06-3-user-pg01-tests.json`.
Consent for this stage additionally covers **unchanged historical synthetic fixture behavior**:
Identity/Governance/coordination tests reset their established synthetic tables and Organization/
Workspace tests retain run-ID rows. Review those historical conventions first. No new audit
test resets any business-context table or deletes audit rows. Run suites sequentially.

## 10. Combined regression and required Foundation

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Combined -Tag all01 -Reviewed pg01 -AuthorizeFixtures
```

Expected **669 unique combined methods = 489 offline + 180 PostgreSQL**; all historical
509/568/583/624 identifiers retained. Review
`docs/slice-06-3-user-all01.json`, `docs/slice-06-3-user-all01-tests.json`,
its optional `docs/slice-06-3-user-all01-tests-password-benchmark.json`, and
`docs/slice-06-3-user-all01-foundation.json`. Require exact population/parity matching
`docs/slice-06-3-historical-test-parity.json`, all tests passed with no errors/failures/skips,
and Foundation with mandatory JSON Schema/OpenAPI passed without errors/warnings.
These counts overlap the preceding suites; do not add them as unique tests.

## 11. Post-test read-only non-empty capture

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Capture-After -Tag capafter01 -Reviewed all01
```

Review `docs/slice-06-3-user-capafter01.json`. Source-bound combined success **and** successful
Foundation are required. This captures newly retained fixtures after the authorized regression
interval; it does not pretend aggregate table hashes remain constant while tests add rows or
historical synthetic security fixtures reset. Preserve historical reproduction fixtures.

## 12. Final repeat and independent verification

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Repeat -Tag rep02 -Reviewed capafter01 -AuthorizeMigration
```

Review `docs/slice-06-3-user-rep02.json`: every post-test snapshot count/content hash,
sequence, security boundary and function definition digest must be identical.

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Verify -Tag ver03 -Reviewed rep02
```

Review `docs/slice-06-3-user-ver03.json`. Return sanitized new evidence for architecture-owner
review; none of these commands stages, commits or pushes Git.

## Failure, investigation and forward recovery

- **Reproduction schedule not reached:** stop before capture/migration; retain fixtures and
  diagnostics. Investigate existing observer visibility, actual deadlines and blockers. Do not
  count lock timeout, deadlock, unexpected false/exception or an unrelated failure as reproduction.
- **Source/revision mismatch:** stop; do not update historical fingerprints, bypass guards,
  change the ledger or apply generic head. Reconcile reviewed source and actual state separately.
- **Migration/cleanup failure:** preserve report/private pending/backup state. Transactional DDL
  normally rolls back on error, but lost commit acknowledgment is ambiguous. A fresh separately
  reviewed read-only investigation is required before retry; do not silently repeat migration.
  Preflight will fail closed if the live revision/body no longer matches s06_001.
- **Privilege/data/sequence mismatch:** stop, retain evidence; do not issue broad grants, reset,
  rotate credentials, repair retained rows or edit applied migrations. Inspect the non-sensitive
  projections locally. A cleanup failure is not masked as success.
- **Corrected test failure or SQL timeout:** stop before later suites; preserve raw sanitized
  test JSON and lease markers. Choose a new tag only after source/state review.
- **Recovery:** no downgrade restores the vulnerable function. A separately reviewed forward
  migration or independently authorized restore plan is required; this handoff authorizes neither.

VAL-017 remains Open; lease fencing/recovery/capacity release remain pending user validation.
P1-011/P1-010/prerequisites Partial, P1-012 Not started, Gate A Blocked, production audit/
authorization/protected runtime Disabled. No Slice07 work is authorized.
