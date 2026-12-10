# Slice 06.3 final evidence closeout

**A. READY FOR ISOLATED SLICE 06.3 ACCEPTANCE — SLICE 06.4 REMAINS REQUIRED**

The user reproduced expired-lease ACK acceptance on `s06_001`, validated the correction on
`s063_001`, recovered Combined evidence under `rec01`, and verified preservation of the
post-regression database state. All 15 stage records and their companions reconciled. The
recommendation covers the lease correction, validation harness and measured preservation in the
isolated PostgreSQL profile. Overall Audit Management acceptance remains blocked by
AUD-INTEGRITY-002. [Final evidence inventory](../slice-06-3-closeout-evidence.json)

Audit Management owns the immutable audit record and outbox transition under
FR-AUDITINTENT-001, SEC-AUDIT-001 and SEC-TENANT-001. The reviewed scope is the existing
organization-scoped participant and synthetic transport. Slice 06 through 06.2 evidence is
used for lineage and preservation. ADR-060 supplies the local transaction boundary, and
ADR-020 and ADR-048 supply the enforcement and evidence context.
[Audit contract](../06-contracts/audit-event.md) · [Audit security](../08-security/audit-security.md) ·
[ADR-060](../adr/ADR-060-local-security-transaction-participants.md) ·
[ADR-020](../adr/ADR-020-central-policy-engine.md) · [ADR-048](../adr/ADR-048-analytical-trust-framework.md)

## User-operated stage inventory

| Tag | Outcome verified from the artifact | Evidence |
|---|---|---|
| `pre01` | Read-only preflight at `s06_001` | [Stage](../slice-06-3-user-pre01.json) |
| `repro01` | Defective expired ACK accepted on `s06_001` | [Schedule and persisted state](../slice-06-3-user-repro01.json) |
| `capbefore01` | Pre-migration capture equals the retained reproduction post-state | [Stage](../slice-06-3-user-capbefore01.json) |
| `mig01` | Exact corrective migration to `s063_001` | [Stage](../slice-06-3-user-mig01.json) |
| `ver01` | Independent verification of the corrected state | [Stage](../slice-06-3-user-ver01.json) |
| `rep01` | Exact-target repeat at the already applied revision with identical state | [Stage](../slice-06-3-user-rep01.json) |
| `ver02` | Pre-regression verification equals the prior corrected snapshot | [Stage](../slice-06-3-user-ver02.json) |
| `lease01` | 19/19 PostgreSQL lease tests passed | [Stage](../slice-06-3-user-lease01.json) · [Raw tests](../slice-06-3-user-lease01-tests.json) |
| `audit01` | 47/47 PostgreSQL Audit tests passed | [Stage](../slice-06-3-user-audit01.json) · [Raw tests](../slice-06-3-user-audit01-tests.json) |
| `pg01` | 180/180 PostgreSQL tests passed | [Stage](../slice-06-3-user-pg01.json) · [Raw tests](../slice-06-3-user-pg01-tests.json) |
| `all01` | Test process passed 669/669. Combined stage failed during Foundation | [Failed stage](../slice-06-3-user-all01.json) · [Raw tests](../slice-06-3-user-all01-tests.json) · [Failed Foundation](../slice-06-3-user-all01-foundation.json) |
| `rec01` | Combined evidence recovery passed using historical results and fresh offline checks | [Recovery](../slice-06-3-user-rec01.json) · [Discovery](../slice-06-3-user-rec01-discovery.json) · [Offline](../slice-06-3-user-rec01-offline.json) · [Foundation](../slice-06-3-user-rec01-foundation.json) |
| `capafter01` | Post-regression baseline captured at `s063_001` | [Stage](../slice-06-3-user-capafter01.json) |
| `rep02` | Already-applied exact-target repeat preserved the complete final baseline | [Stage](../slice-06-3-user-rep02.json) |
| `ver03` | Final independent verification matched Capture-After and Repeat | [Stage](../slice-06-3-user-ver03.json) |

The regression runner commands record the reviewed predecessor tags. Recovery also records
cryptographic bindings. The database-only stage JSONs contain their source maps and full
before/after state. The user stage sequence, predecessor rules and matching snapshots establish
their continuity. Those records omit reviewed tag fields and timestamps. `ver01` and `ver02`
are byte-identical, as expected from the same deterministic verification output on the same
state. The bytes alone cannot distinguish the two invocations. All expected companion names
were present and parseable. [Original database workflow](slice-06-3-postgresql-handoff-v1.md) ·
[Recovery workflow](slice-06-3-validation-recovery-handoff-v1.md) ·
[Predecessor checks](../../scripts/audit_lease_validation.py#L88)

## AUD-LEASE-001 reproduction and correction

The synthetic fixture had one undelivered obligation. Three distinct physical connections
appear in the diagnostic as blocker, observer and transition. The recorded wait was independently
observed before expiry. Database time crossed the deadline while the transition waited.

| Recorded time on 2026-12-10, UTC | Value |
|---|---|
| Claimed | `15:32:12.465365+00:00` |
| Lock wait observed | `15:32:12.561791+00:00` |
| Lease deadline | `15:32:14.465365+00:00` |
| Deadline crossed | `15:32:14.466792+00:00` |
| Release lower bound | `15:32:14.468730+00:00` |

The old function returned true. The same row moved from claimed to acked, undelivered count fell
from one to zero, and immutable digest `2413c63487d1e92c0c9342a45308dd20a27fdbf4760d213ae966e969c7dc3ec4`
and claim history matched. The final marker identifies the retained reproduction fixture.
The loss demonstrated was premature release of the synthetic outbox obligation.
External transport remained synthetic. [Reproduction artifact](../slice-06-3-user-repro01.json)

The applied SQL retains the scope helper, identifier and operation checks, bounded quarantine
reasons, restricted SECURITY DEFINER and RLS-based table access. A scoped locking read returns
the current row and `clock_timestamp()` is sampled only after row acquisition. ACK and retry
require a claimed row, current nonce and a lease strictly later than the sample. Claimed
quarantine applies the same live-lease rule. Pending quarantine separately requires no nonce.
The claim path stamps both times after acquisition, limits TTL to 1–300 seconds, caps attempts
at five, and inserts nonce history within the same transaction. A duplicate nonce aborts the
transition. Rejected expired transitions perform no state update or capacity release. The
existing scoped recovery function remains unchanged and was exercised in the named schedules.
The timestamp is a decision point. Scheduling and commit can occur later.
[Applied transition SQL](../../infrastructure/database/migrations/versions/s063_001_audit_lease.sql) ·
[Existing recovery and policies](../../infrastructure/database/migrations/versions/s06_001_audit.sql#L433)

## Corrective migration and integrity

The migration changed `s06_001` to `s063_001`. All 26 before/after table counts and digests,
sequence `[3142, true]`, privilege inventory and seven full catalog projection sections matched.
Exactly one of 34 body hashes changed, for
`audit.transition(text, text, text, text, text, integer)`. Its definition digest changed from
`bef2c3f42ae5d656a1217493751d07077d42f229e25ff6241e8c49f36fcaf782` to
`a5caed9af792a974706f91cca08b0341db05d605dd4a5c6845d2d294e6d5e6f8`.
The other 33 function names and digests matched, including `audit.recover`. `ver01`,
`rep01` and `ver02` matched the corrected snapshot. [Before capture](../slice-06-3-user-capbefore01.json) ·
[Migration evidence](../slice-06-3-user-mig01.json) · [Full digest inventory](../slice-06-3-closeout-evidence.json)

All 19 migration artifacts matched their historical byte hashes. The four applied artifacts
critical to this closeout are listed below. Historical `s06_001` values also match the earlier
user migration evidence. [Slice 06.2 migration evidence](../slice-06-2-user-mig01.json)

| File | SHA-256 |
|---|---|
| `s06_001_audit.py` | `a7dcf0a4fc088e833fb15f8ce66a458e72a36d80d5a0884addab9338aa2c6e7d` |
| `s06_001_audit.sql` | `7b4e281bc05643294fbc748a10fc3ee0db5021436a6b97088d5cf79e80bd0d3e` |
| `s063_001_audit_lease.py` | `f0f7889b5089a0d646f2c4b52d04f1668bd0a97694cc00a166b7771853337efb` |
| `s063_001_audit_lease.sql` | `9003d28ed10f3b18d54857d099cfe35634c4a9a3e5d7735d4fb8dca7fb045489` |

## Lease diagnostics and test populations

The same 19 lease identifiers and contention markers appear across the lease, Audit, full
PostgreSQL and original Combined raw results. The table distinguishes recorded markers from
source assertions attached to those passing test identifiers.

| Cases | Emitted evidence | Assertions reviewed in source |
|---|---|---|
| Expired ACK, retry, claimed quarantine, and benign concurrent update | Verified wait before expiry, database deadline observed, transition returned false, persisted state inspected, expected rejection. Benign update has its own marker. | Full row, attempts, nonce history, immutable digest and capacity preserved before recovery. Recovery returns the row to pending, a new nonce works and the old nonce cannot ACK it. |
| Delayed claim | Verified wait, database time observed, transition true, persisted state inspected | Claim timestamp follows the release lower bound and elapsed control deadline. The new lease has the requested TTL and one obligation is retained. |
| Expired ACK with queued recovery | Both wait markers, false transition, persisted state inspected | Recovery returned one, left the row pending and retained its obligation, history and digest. |
| Competing recovery after valid ACK, retry, quarantine, new claim, and another recovery | Recovery-wait marker identifies the competing operation, with persisted inspection and fixture retention | Second recovery returned zero. Winning state, attempts, nonce, history, digest and obligations matched case-specific expectations. |
| Expired sampled deadline, missing/foreign scope, TTL/attempt boundaries, valid ACK/retry/quarantine, distinct pending quarantine | Fixture-created marker | Exact outcomes, persisted state, no disclosure or mutation for denials, positive boundaries and duplicate nonce rollback. Literal clock equality is covered by the SQL predicate, while the database test observes rejection at or after a sampled deadline. |

The simple cases deliberately emit only fixture markers. Missing `expected-rejection` in the
queued-recovery case likewise reflects placement of the marker, while that test asserts false
and records the transition result. The results demonstrate tested interleavings only.
[Lease raw evidence](../slice-06-3-user-lease01-tests.json) ·
[Lease tests and assertions](../../tests/integration/audit_lease/test_audit_lease_postgresql.py) ·
[Authored scenario inventory](../slice-06-3-concurrency-test-inventory.json)

| Population | Reconciliation |
|---|---|
| Lease PostgreSQL | 19 exact IDs, 19/19 passed |
| Audit PostgreSQL | 28 prior Audit IDs plus 19 lease IDs, 47/47 passed |
| Full PostgreSQL | 161 prior PostgreSQL IDs plus 19 lease IDs, 180/180 passed |
| Historical Combined test process | 489 offline plus 180 PostgreSQL, 669/669 passed. All 624 earlier IDs retained, 45 added since the Slice 06.2 execution. |
| Recovery offline | 489 prior offline plus 21 remediation IDs, 510/510 newly executed |
| Recovery discovery | 690 unique IDs, partitioned into 510 offline and 180 PostgreSQL. Discovery ran zero tests. |

Every listed execution recorded exit 0 and zero failures, errors or skips. Earlier Audit and
PostgreSQL sets matched independently against Slice 06.2 evidence. The 510 and 180 sets are disjoint.
The current evidence consists of the user’s new offline execution and applicable historical
PostgreSQL execution. [Earlier PostgreSQL results](../slice-06-2-user-pg01.json) ·
[Earlier Audit IDs](../slice-06-2-postgresql-test-inventory.json) ·
[Exact identifier sets](../slice-06-3-closeout-evidence.json)

## AUD-VALIDATION-003 and evidence recovery

`all01` passed the test process and failed the Combined stage with `stage-not-completed`.
The original Foundation report has exactly one error,
`Invalid JSON: docs\slice-06-3-user-all01.json: Expecting value: line 1 column 1 (char 0)`.
The original `main()` reserved its final JSON with mode `x` before invoking Foundation.
Foundation discovered the zero-byte file before the stage wrote its report. The previously
recorded isolated reproduction observed that failure using the original harness and actual
JSON scanner. Later parsing and independent Foundation validation succeeded. The original
24,122-byte failure report still has SHA-256
`aaba7e938b4407b44978f36516e56bd4751f6a83f057c052e181f7710ff59d99`.
[Original Foundation failure](../slice-06-3-user-all01-foundation.json) ·
[Independent Foundation result](../hardening-validation-results.json) ·
[Root cause and reproduction](phase-01-slice-06-3-validation-harness-remediation-report.md)

The corrected flow uses an exclusive reservation directory, validates complete UTF-8 JSON with
duplicate-property and nonfinite-number rejection, and publishes from closed same-volume
scratch files outside JSON discovery by suffix. Windows rename rejects an existing destination.
The POSIX branch uses a no-overwrite hard link and had no POSIX execution in this review.
The runner stages the benchmark, and the harness stages the Foundation subprocess output.
Completed failure reports remain evidence. Interrupted work can leave a reservation, scratch
data or completed companions, with downstream eligibility withheld until checks succeed.
Guarantees are per artifact. Multi-file transactions, power-loss durability, resistance to
privileged local tampering, and repairs to legacy direct-write mechanisms are outside scope.
[Publication implementation](../../scripts/audit_lease_evidence.py) ·
[Runner](../../scripts/run_slice063_tests.py) ·
[PowerShell stage wrapper](../../scripts/run_audit_lease_validation.ps1) ·
[Offline publication tests](../../tests/audit/test_audit_lease_evidence.py)

`rec01` recorded `combined-evidence-recovered` and `postgresqlTestsExecuted=false`.
The historical `all01` and reviewed `pg01` records, test results, Foundation failure and
population references passed hash, outcome, identifier and source checks. Recovery reused
669 results (489 offline, 180 PostgreSQL) and retained all 624 earlier identifiers.
Fresh discovery, 510/510 offline tests including 21 remediation cases, and Foundation passed.
All three named companion digests matched. The recovery Foundation file shows 1,901 JSON files,
25 schemas, 89 positive examples, 585 rejected structural mutations, 41 OpenAPI operations and
353 OpenAPI examples, with empty errors and warnings. Its successful child exit is enforced by
the workflow; the JSON omits an exit-code field. The local recovery benchmark parsed, reports
no password/verifier export, and has a closeout inventory hash. It is not among the three
digests bound by recovery. The original Combined benchmark is pinned as historical evidence.
[Recovery record](../slice-06-3-user-rec01.json) · [Recovery Foundation](../slice-06-3-user-rec01-foundation.json) ·
[Recovery benchmark](../slice-06-3-user-rec01-offline-password-benchmark.json) ·
[Historical benchmark](../slice-06-3-user-all01-tests-password-benchmark.json) ·
[Recovery eligibility implementation](../../scripts/audit_lease_recovery.py)

## Source and byte preservation

The 188-entry original source map matched every original Slice 06.3 stage and applicable raw
test execution. Recovery and the three later database stages matched the 191-entry current
map. The only delta was three adapted harness entry points, two new harness modules, the
single hash-pinned change adapting the old Preflight test's output fixture, and one new offline
test module. The other 184 original fingerprints match. The checkout matches the recorded
product and PostgreSQL regression source bytes and public product inventory. The original
execution remains bound to its original source. Both exact maps and all pre-review working-tree
entries are retained in the machine-readable inventory.
[Source and preservation inventory](../slice-06-3-closeout-evidence.json) ·
[Remediation source delta](../slice-06-3-harness-remediation-preservation.json)

The inventory covers 190 pre-review JSON artifacts, including all 25 final user-stage and
companion records. The 17 originals and 58 Slice 06.2 artifacts also match the earlier
remediation inventory. The historical failed stage and both original test and Foundation
results keep their original bytes. The published baseline is
`a2340195c4a8b20f52a059a18c9f2f0fbac6c510`. The closeout adds documentation and JSON evidence
only. Source, tests, validation harness and applied migrations retain their prior bytes, and
gate statuses remain as recorded below.
[Exact pre-review hashes and Git inventory](../slice-06-3-closeout-evidence.json)

## Final preservation and security

All six snapshots (before and after each of `capafter01`, `rep02` and `ver03`) are exactly
equal. The common state is at `s063_001`. All 26 table counts and digests, the sequence
`[6359, true]`, seven catalog projection sections, 34 function definitions and privilege
inventory match. The post-regression capture is the baseline. Authorized regression fixtures
changed table contents and sequence values since the pre-regression baseline.
[Capture-After](../slice-06-3-user-capafter01.json) · [Final Repeat](../slice-06-3-user-rep02.json) ·
[Final Verify](../slice-06-3-user-ver03.json)

| Final table | Count | SHA-256 |
|---|---:|---|
| `audit.events` | 6,335 | `57e6eb9ead69a43b97c939b5b4b1349cf1f33fbd791671cd84195d03832fd433` |
| `audit.outbox` | 6,335 | `0872a356f65809dcff77a5549691c2f94c4f4b31d4d4f50c94609ce9852e7cff` |
| `audit.claim_ids` | 179 | `ee77a9fbe11ca20b20f25c6806d8b98c1278e955c476629330a19ce1f7650ef5` |
| `s06_test.mutations` | 12 | `dd8532cbf23ce15c573ab21e8f3cdf02fce14743a8ee2bce97cf9fa4937da838` |
| `organization.organizations` | 1,843 | `99e4700ea05c6809b32e6f2fb9923de930691e8fb3b49f90e0190d906e0cc220` |
| `organization.workspaces` | 740 | `043a5b7413b48e417920be59b9c0dbe5def1322bbe2d475d22ce3e55e6943b3a` |

The user-operated repeat targets the revision already recorded in Alembic's ledger. The
preservation check supports a ledger-guided no-op at this state, with no evidence of
re-executing the migration body or general migration idempotency.
[Repeat implementation](../../scripts/audit_lease_validation.py#L271)

The recomputed catalog projection digest is
`369e82f485ce4382675b8e183572fc8d475922162c0ad90abd6ffffa9eb86b21`. It matches pre-migration,
corrected and final evidence. The eight runtime capabilities are `append_event`, `append_head`,
`counts`, `delivery_row`, `pending_events`, `read_event`, `recover` and `transition`.
The three Audit tables have RLS enabled under the migrator owner, with 11 organization-scoped
Audit policies. The delivery function owner is restricted, has fixed `search_path=pg_catalog`,
and its transition caller is the dispatch role. Recorded checks deny direct runtime table and
column access, owner membership, schema CREATE and PUBLIC execution. The tables have RLS
enabled without forced owner RLS. This evidence covers the projected schemas, roles and grants.
[Final catalog and privileges](../slice-06-3-user-ver03.json) ·
[Catalog inspector](../../scripts/audit_lease_validation.py#L179) ·
[Runtime privilege checks](../../scripts/audit_validation.py#L170)

## Dispositions and next decision

| Finding | Disposition |
|---|---|
| AUD-LEASE-001 | **REMEDIATED — ISOLATED POSTGRESQL VALIDATION PASSED** |
| AUD-VALIDATION-003 | **REMEDIATED — ISOLATED VALIDATION HARNESS AND EVIDENCE RECOVERY PASSED** |
| AUD-INTEGRITY-002 | **OPEN — SLICE 06.4 REMEDIATION REQUIRED** |

The evidence supports named isolated lease schedules, synthetic capacity accounting and
preservation across the captured intervals. It supplies no production approval for complete
protected-operation coverage, external transport reliability, exactly-once delivery, privileged
tamper resistance or cryptographic authenticity, external anchoring, retention or legal hold,
production performance or SLOs, power-loss recovery, full-cluster security, unrestricted SQL
compromise, or all concurrency schedules. The fixture population is a preservation baseline.
[Existing limits](phase-01-slice-06-3-report.md) · [Readiness gates](readiness-gates.md)

The architecture owner should record isolated Slice 06.3 acceptance against this report and
its inventory. AUD-INTEGRITY-002 requires separately authorized investigation before broader
Audit Management acceptance or Git publication. P1-011 stays Partial, VAL-017 Open, Gate A
Blocked, Production Runtime Disabled, and Slice 06.4 and P1-012 stay Not started.
[Informational integrity handoff](slice-06-4-integrity-remediation-handoff.md)

## Closeout quality checks

The focused validation-harness suite passed 21/21 offline under the existing interpreter.
The import-boundary checker reported 86 modules with zero violations, and targeted Ruff
passed. The 510/510 full offline result is user-operated recovery evidence.
Closeout Foundation ran with `python scripts/validate_foundation.py --require-jsonschema --require-openapi`
using the existing interpreter and a non-JSON scratch output. It returned 0 with no errors or
warnings, 1,907 JSON files scanned, 25 schemas and 41 OpenAPI operations. The post-documentation
hash check verified all 190 pre-review JSON artifacts, 19 migration files and 191 current source
fingerprints. [Closeout Foundation report](../slice-06-3-closeout-foundation-results.json) ·
[Fingerprints](../slice-06-3-closeout-evidence.json)

The reviewer used read-only local Git and offline checks. The review did not use Docker,
PostgreSQL, migrations, fixture creation or cleanup, dependency changes, remote Git operations,
staging, commits or publication.
