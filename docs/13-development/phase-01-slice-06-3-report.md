# Phase 1 — Slice06.3 audit lease fencing and concurrent transition hardening

## 1. Executive disposition

**B. PARTIALLY REMEDIATED — IMPLEMENTATION OR HANDOFF BLOCKERS REMAIN.**

AUD-LEASE-001 is corrected **in source**, with a guarded incremental migration and executable
user-operated reproduction/staged validation workflow. No PostgreSQL execution was performed.
An additional source/offline-confirmed persisted-corruption recovery defect,
**AUD-INTEGRITY-002**, remains outside this lease correction and blocks unconditional isolated
Audit acceptance. Do not interpret this report as readiness disposition A or database acceptance.

## 2. Actual repository baseline

Observed branch `main`, HEAD `a2340195c4a8b20f52a059a18c9f2f0fbac6c510`, no staged files,
existing uncommitted Slice06/06.1/06.2/closeout work. Fresh
[pre-change inventory](../slice-06-3-prechange-inventory.json) records **1,137** tracked and
nonignored untracked files, exact sizes/hashes and staged/unstaged status before changes.
No remote fetch/pull or cleanliness claim. The actual initial offline execution was
**463/463**, exit zero, zero failures/errors/skips, in
`docs/slice-06-3-baseline-offline-results.json`.

The 14 user artifacts still match the closeout's exact hashes. Actual user evidence records
28/28 focused, 161/161 PostgreSQL, 624/624 combined, successful Foundation, s06_001 application
and 26/26 non-empty table preservation with no capability differences. The last known counts
are 3129 events, 3129 outbox, 39 claim-history, 6 synthetic mutations, 1535 organizations,
614 workspaces. These are **historical user observations**, not current live state.

## 3. Authoritative contract reconciliation

Owner: **Audit Management**; aggregate/record boundary: AuditPartition, immutable AuditRecord
and separately mutable outbox state. Product ports remain `eaag_application.audit.ports`.
FR-AUDITINTENT-001, SEC-AUDIT-001 and SEC-TENANT-001 require scoped durable fail-closed evidence.
Audit Event and platform contracts, canonical AuditEvent schema/examples, security/subsystem
specifications, backlog/readiness, VAL-017 and actual domain/application/persistence/worker/
SQL/validation source were inspected. No canonical schema, OpenAPI, domain or application
contract changed.

ADR-020 remains central policy enforcement, ADR-048 Analytical Trust Framework (not detailed
audit cryptography approval), ADR-060 limited owned local participation (not every schedule).
This correction introduces no new architecture/dependency, so no ADR status was changed.
Production acquisition/authentication/policy remains mandatory; the GUC is not authentication
against a compromised arbitrary-SQL runtime.

## 4. LEASE-D01–D10 decision matrix

Full machine [reconciliation](../slice-06-3-lease-decision-reconciliation.json).

| Decision | Reconciliation / implementation |
|---|---|
| LEASE-D01 | Compatible internal correction: scoped row lock precedes DB time |
| LEASE-D02 | Expired ACK returns false; no capacity release |
| LEASE-D03 | Expired retry returns false; recovery stays separate |
| LEASE-D04 | Claimed quarantine requires current nonce and unexpired lease; pending path retained |
| LEASE-D05 | New claim timestamps derive from post-lock DB time |
| LEASE-D06 | Same-event persistent nonce PK/current nonce fencing retained |
| LEASE-D07 | Post-lock transition decision, not physical commit-time validity |
| LEASE-D08 | New s063_001 after applied s06_001, no applied-byte edits |
| LEASE-D09 | Independent physical connections, observed waits/deadlines/persisted assertions authored |
| LEASE-D10 | Existing interfaces, owners, roles, RLS/grants and disabled production preserved |

No material conflict or stronger commit-time lease requirement was found in the reviewed
contracts. Stronger commit-time semantics would require a separately approved decision,
not silent canonical changes or request-arrival grandfathering.

## 5. Confirmed defect analysis

Applied `s06_001_audit.sql:385` captures `clock_timestamp()` at PL/pgSQL block entry.
UPDATE may then wait on a conflicting row lock; the stored stamp does not advance.
Re-evaluating a predicate after a benign concurrent update still compares against that
old variable. A supported short/nearly-expired lease can expire within the five-second
lock timeout. Historical passing nonce/already-expired tests did not cover that schedule.

## 6. Exact affected transition paths

ACK and retry used `claim_expires_at>stamp` at old line414; claimed quarantine at line424.
New claim installed claimed_at/expiry from pre-wait stamp at line398. The new function
handles all four using current locked state and one post-lock time sample. Pending quarantine
still requires no claim identity and a bounded supported reason.

## 7. Corrected locking and timestamp design

`infrastructure/database/migrations/versions/s063_001_audit_lease.sql:31–40`:
validate organization/operation/identifier/TTL/reason first, then `SELECT o.* INTO locked`
with exact ID, explicit event organization predicate, existing RLS and `FOR UPDATE OF o`.
Missing/foreign rows return false without an unscoped lookup. Only after that SELECT returns
does `stamp := clock_timestamp()` execute.

The current locked row supplies state, nonce, attempts and deadline; the transaction retains
the lock through decision, mutation and commit/rollback. No authoritative state is reused
from a pre-lock read. ACK/retry reject `expiry<=stamp`; claimed quarantine requires
`expiry>stamp`; claim requires pending and attempts<5, and inserts nonce history atomically
with its UPDATE. A duplicate nonce aborts the transaction, including that UPDATE.
No caller timestamp, arbitrary SQL/table/column update or caller authorization fact is accepted.
TTLs remain integer 1–300 seconds; attempts remain bounded at five.

The protected boundary is the **post-lock decision**, not arbitrary time spent before physical
commit. Scheduling/commit delays can consume a newly created lease; the tests do not promise
otherwise. No timestamp used for these decisions is sampled before the relevant row-lock wait.

## 8. Recovery interaction analysis

`audit.recover` is **unchanged**. Its UPDATE uses a volatile clock expression, not a stored
pre-wait timestamp. Under supported READ COMMITTED, a concurrently committed changed row has
current state/deadline predicates rechecked. An unchanged eligible expired row remains
eligible under ordinary advancing DB time; a new future lease or terminal/pending state is
not recovered based on an old nonce. A row that becomes expired only after initial candidate
filtering may be conservatively missed until the next call; this does not release capacity.

Queued recovery plus expired ACK, and five recovery contention variants (valid ACK/retry/
claimed quarantine/new claim/other recovery) are authored. Their actual PostgreSQL behavior
remains unexecuted. Clock regressions, every possible schedule and physical-crash durability
are not certified.

## 9. Lock ordering and transaction profile

READ COMMITTED isolated transactions, five-second lock timeout and bounded statement timeout
remain. Transition takes one scoped outbox row lock, then same-event claim-history uniqueness.
It acquires no organization advisory/global lock. Append keeps its existing organization
advisory lock and reads capacity without outbox row locks. No reverse advisory/row-lock edge
was introduced. Recovery's existing multirow UPDATE can contend; no all-schedule deadlock
freedom is promised. Deadlock, timeout, statement cancellation or unexpected SQLSTATE always
fails validation; there are no unbounded/implicit retries.

## 10. Migration graph and incremental revision

Actual linear Alembic graph ends s051_001 → s06_001 → **s063_001**.
New files: `s063_001_audit_lease.py` and matching `.sql`.
Default upgrade rejects before bind acquisition; only the reviewed `slice063-v1` isolated
workflow attribute permits execution, and the migration checks exact predecessor s06_001.
The workflow targets `s063_001`, never generic head or historical provisioning.
Repeat uses ledger-guided no-op at that exact target.

Only the existing transition definition is replaced; no table/schema rebuild or data/sequence
rewrite. Downgrade explicitly denies restoring vulnerable behavior. Failure/ambiguous commit
requires state review and separately authorized forward recovery, not silent retries.

## 11. Existing migration integrity

All applied/historical migration bytes remain unchanged, including the 15 tracked
pre-s06_001 artifacts. Applied hashes still match actual successful user migration evidence:

- Python: `a7dcf0a4fc088e833fb15f8ce66a458e72a36d80d5a0884addab9338aa2c6e7d`
- SQL: `7b4e281bc05643294fbc748a10fc3ee0db5021436a6b97088d5cf79e80bd0d3e`

See [hash verification](../slice-06-3-migration-hash-verification.json). Historical “candidate”
comments were deliberately not repaired in applied source.

## 12. Capability and privilege preservation

[Capability inventory](../slice-06-3-corrected-capability-inventory.json) records unchanged
signature/defaults/boolean return type, delivery-owner SECURITY DEFINER, fixed
`search_path=pg_catalog`, qualified tables, exact dispatch caller and existing PUBLIC revocation.
`CREATE OR REPLACE` as the existing owner retains owner/ACL, unlike drop/recreate.
Existing SELECT and column UPDATE already authorize row locking; no broader table grant is added.

The existing offline admin temporarily grants only delivery-owner membership to the offline
migrator. SQL temporarily grants that owner schema CREATE inside the migration transaction,
selects the role, replaces the function, resets role and revokes CREATE. `finally` revokes
membership even on migration error; failure remains visible. Repeat needs no such privileges.
No ordinary runtime ownership, membership, SUPERUSER/BYPASSRLS, DDL, direct UPDATE, dynamic SQL
or monitoring grant is introduced. Scope/RLS/owner/caller/column privileges are checked by the
user-operated inspector before/after; these are authored checks, not new live evidence.

## 13. Capacity invariants

1024 non-acked obligations per organization, including pending, claimed and quarantined.
Only a current valid ACK releases capacity. Expired ACK/retry/claimed quarantine leave the
complete row, attempts, nonce/history and obligation unchanged. Recovery retains capacity;
delayed claim creates no extra event. All historical capacity-race assertions remain.
This is not a storage-byte/disk/retention SLO.

## 14. Pre-correction reproduction design

`scripts/audit_lease_harness.py` plus workflow `Reproduce` runs only at s06_001 and requires
explicit fixture consent. It is **not** an ordinary passing regression that calls unsafe
behavior correct. Existing migrator holds A's exact row lock; restricted dispatch uses B;
existing migrator observer C proves distinct backend PIDs and `pg_blocking_pids(B)` contains A
while DB time is still before the persisted claim deadline. B remains blocked until DB-clock
polling observes expiry; A releases; result and independently persisted row/history/event hash/
capacity are captured. B's commit outcome is collected before readback.

The report distinguishes `defective-transition-accepted`, `defective-transition-not-reproduced`,
`harness-failed` and `unexpected-database-error`, with explicit persisted-state markers.
Only the first, with exact persisted evidence, permits separately reviewed capture. Missing
monitoring visibility or a timeout is a blocker, never proof of reproduction or grounds for
extra monitoring grants. The unsafe fixture remains retained and is never repaired/reactivated.

## 15. Corrected concurrency regression design

[Exact authored inventory](../slice-06-3-concurrency-test-inventory.json):
**19 new PostgreSQL methods**, separate `integration/audit_lease` directory so old workflow
does not discover corrected-only methods at s06_001.

ACK/retry/claimed quarantine each start before expiry, prove actual contention, release after
DB deadline and require exact false plus unchanged complete state/history/immutable hash/counts.
Legitimate recovery and a new nonce then work; the old nonce stays rejected. Delayed claim
holds longer than its requested TTL after observed waiting, requires claimed_at at/after the
recorded DB release lower bound and exact expiry interval/nonce/one attempt/one event.
Benign no-op row update exercises current-version processing. Queued recovery does not assume
an arbitrary lock scheduling order. Five other recovery races check re-evaluation after current
state changes. Positive/boundary tests cover terminal states, pending/claimed quarantine,
TTL bounds, attempts, reused/stale nonce, foreign/missing IDs and missing binding.

Literal equality is covered structurally by the exclusive SQL predicate. The real-clock
boundary method sets expiry to a sampled DB instant and checks subsequent rejection; it does
not claim a physically controllable exactly-equal clock instant. The minimum TTL test does
not assume enough duration remains after slow readback; it uses actual DB expiry/recovery.

## 16. Fixture safety and diagnostics

Fresh `af63-UUID` namespaces, exact event IDs, no Organization/Workspace rows, no DELETE/
TRUNCATE/cleanup or new persistent privileges. Privileged no-op update/deadline boundary
injection is exact-fixture-only. No schema fault injection is added by lease tests.
Original audit fault-constraint teardown remains unchanged and failures remain failures.

Shared bounded records capture fixture creation, row lock, transition entry, verified wait,
deadline, release, worker completion, expected rejection, persisted state and retention.
New thread facts are explicitly returned/exported rather than relying on ContextVar propagation.
No credentials/private config, raw exception/SQL parameter dumps or sensitive payloads are exported.
Unexpected DB errors export only bounded approved SQLSTATE classes. Historical nested/thread
diagnostic limitations remain documented and their exact assertions are not weakened.

## 17. Additional closeout finding disposition

| Finding | Classification / action |
|---|---|
| Persisted digest mismatch before quarantine | **AUD-INTEGRITY-002, material isolated recovery defect; acceptance blocker** |
| Historical lost-ack test has no actual send | Evidence wording limitation; real transport remains unvalidated |
| Cross-organization global ID collision | Coverage improvement; UNIQUE source constraint is not dedicated DB coverage |
| Full mixed-state saturation boundary | Coverage improvement; existing predicates/race assertions retained |
| Worker-thread/nested collector markers | Evidence/instrumentation limitation; new harness explicitly preserves its facts |
| Retention/trust anchors/crash/sizing | Deferred production concerns, not passed |

Actual invalid-digest reconstruction raises `InvalidValue` before `pending()` can produce its
tuple; actual worker logic cannot reach verifier/quarantine when acquisition raises.
Two offline diagnostics confirm reconstruction rejection and worker's lack of send/quarantine.
This is fail-closed, not proven data loss; ordinary runtime cannot corrupt immutable rows.
However, a persisted corrupt pending row strands that batch and the promised durable quarantine
path does not work for this input. Privileged/disk-corruption prerequisites do not justify
claiming that path works. Separately authorize narrow persisted-corruption isolation/quarantine
and healthy-row continuation work, with a retained exact-fixture database test. No such repair,
quarantine override or canonical contract rewrite is included here.

## 18. Actual offline execution results

Complete final offline **489/489**, architecture **40/40**, contract/parity **273/273**,
zero failures/errors/skips. Overlapping suites are not additive. Baseline was 463; **26 new
offline methods** were added. Results: `docs/slice-06-3-offline-results.json`,
`docs/slice-06-3-architecture-results.json`, `docs/slice-06-3-contract-parity-results.json`;
the final rerun and exact commands are recorded in the verified quality artifact.

Ruff check/format, configured Mypy (117 files) plus explicit three new scripts, import
boundaries (86 modules) and pip check are recorded in
`docs/slice-06-3-verified-quality-results.json`. Foundation with mandatory JSON Schema/OpenAPI
is recorded separately at `docs/slice-06-3-foundation-results.json`; its actual errors/warnings
and counts, not historical expected counts, are authoritative.

Failed attempts are preserved: initial offline 482/483 found the comment-string assertion;
initial quality found formatting/import/type issues, later runs found remaining line-format
issues. Subsequent corrections retained identifiers and meaningful assertions.
No package acquisition, PostgreSQL, migration/provisioning/preflight or Docker execution occurred.

## 19. Authored PostgreSQL inventory

19 new lease + 28 retained audit = **47 audit PostgreSQL**; with 133 historical = **180 total
PostgreSQL**. All are discovered, **not executed in Slice06.3**. The pre-correction diagnostic
is separate and not counted as an acceptance method. Exact identifiers, revision, fixture
authority, schedules, expected results and retention appear in the machine inventory.

## 20. Historical identifier parity

**669 unique combined = 489 offline + 180 PostgreSQL**. All published509, Slice06 568,
Slice06.1 583, Slice06.2 624 and original28 audit IDs remain, no duplicates/exclusions/skips
used to conceal removal. [Parity evidence](../slice-06-3-historical-test-parity.json).

Original 28 database test method bodies/assertions are unchanged; class setup gains explicit
s063_001 acceptance only under the new runner's opt-in. The one strengthened historical offline
method retains shape checks but replaces an assertion about an inaccurate comment with actual
ACK delegation, current nonce/exclusive expiry predicates and lock-before-clock order.
Static SQL checks are never presented as PostgreSQL concurrency proof.

## 21. Non-empty preservation workflow

Fresh user read-only capture immediately after retained reproduction precedes migration.
Every table count/content hash and audit sequence value/is_called must survive the incremental
migration; only the expected transition definition digest changes. No historical corrupt/
expired/unsafely acked row is repaired as a side effect. Capture/repeat/verify after regression
proves preservation of the newer retained fixture population separately.
Historical regression fixture resets are unchanged and require separate explicit consent;
post-test aggregate hashes are not compared as though tests added no rows.

## 22. Security snapshot evidence

New workflow exports non-sensitive role attributes, membership flags, schema/relation ownership/
ACL/RLS, column ACLs, function signatures/results/owners/SECURITY DEFINER/search_path/ACL and
RLS policies for the named existing security/audit/test schemas. A stable boundary SHA-256
is separately compared from function-definition hashes; function bodies are hashed, not exported.
Effective audit runtime table **and any-column** privileges are denied; existing exact caller/
owner/PUBLIC checks remain. No pg_authid/password data is read/exported by the projection.
This is bounded catalog evidence, not a full cluster/default-privilege/role-setting certification.
Unlike old evidence, new cross-stage digests are actually exportable/comparable when user-run.

## 23. Required user-operated handoff

[Handoff v1](slice-06-3-postgresql-handoff-v1.md) and
[stage inventory](../slice-06-3-postgresql-handoff-inventory.json) contain actual implemented
PowerShell/Python arguments and exact filenames: preflight → reproduce → review → capture →
explicit migrate → verify → repeat/verify → lease → audit → PostgreSQL → combined/Foundation →
capture → final repeat/verify. No automatic advancement after failure, generic head, historical
provisioner, Docker command or bypass flag.

First authorized **read-only** command after source/report review:

```powershell
.\scripts\run_audit_lease_validation.ps1 -Stage Preflight -Tag pre01
```

Only the user executes it. Review AUD-INTEGRITY-002 and the non-favorable disposition before
separately authorizing any mutating validation stage; this report is not blanket migration
authorization. Failure/timeout/privilege/data/source mismatch requires retained evidence and
fresh state review, not reset, broad grants, credential rotation or editing applied migrations.

## 24. VAL-017 disposition

[Matrix](../slice-06-3-val017-matrix.json): **Open**. AUD-LEASE-001 is not database-validated as
corrected; recovery/capacity release remain dependent on actual user acceptance. Additional
persisted-corruption recovery is blocked. No unrelated issue is closed.
P1-011/P1-010/prerequisites Partial; P1-012 Not started; Gate A Blocked.
Production authorization/audit/protected runtime Disabled; no Slice07/Secret Management.

## 25. Remaining limitations

Organization-only persistence; synthetic mutation/transport; no production PEP/PDP integration,
platform/workspace/resource persistence, real send/lost network ACK/durable destination,
distributed exactly-once, physical crash/power loss, retention/admin override, privileged
tamper-proof anchoring or production sizing guarantee. No universal secret scan claim.
Neither SQL files nor structural validation prove live lock behavior/security.

## 26. File integrity and exact changes

`docs/slice-06-3-final-integrity.json` lists exact fresh-baseline differences/hashes. Existing
edits are limited to adapter comment, explicit fixture revision gate, the strengthened offline
assertion, Ruff scope configuration and five current tracking/traceability documents.
New source: guarded migration pair, shared harness, staged validator, test runner, PowerShell
wrapper, offline tests and separate corrected PostgreSQL tests. New docs: this report, handoff
and fresh machine/execution evidence. All historical reports/results/benchmarks, accepted ADRs,
locks, applied migrations, user resources and unrelated work remain preserved. Private ignored
files were not inspected by the agent. HEAD/index unchanged; no Git staging/commit/push.

## 27. Recommended next action

Architecture owner reviews the lease source and staged diagnostic/migration workflow, and
separately authorizes AUD-INTEGRITY-002 remediation rather than expanding this slice silently.
The read-only first stage can collect independent target evidence; any later reproduction/
migration/regression requires its own explicit reviewed authorization. Return sanitized actual
user evidence before deciding lease database acceptance. Do not declare overall isolated Audit
acceptance or proceed to Slice07 while the additional recovery blocker remains unresolved.
