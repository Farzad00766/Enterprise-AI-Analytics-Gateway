# Slice06 / 06.1 / 06.2 — Final validation closeout and audit security review

## 1. Executive disposition

**REMEDIATION REQUIRED — SLICE 06.3**

The user-operated migration, **28/28** focused integration, **161/161** PostgreSQL regression,
**624/624** combined regression and non-empty preservation evidence are coherent and
source-matched. They remain valid evidence of their actual assertions.

However, **AUD-LEASE-001 is a SOURCE-CONFIRMED DEFECT**: applied `audit.transition` captures
database time before a possible row-lock wait and uses that stale timestamp for lease
validation/creation. A late acknowledgment can be accepted after actual expiry and release
undelivered capacity. Existing passing tests do not exercise that schedule. Unconditional
isolated acceptance is not recommended. No implementation or existing assertion was changed
in this assignment; applied `s06_001` must remain immutable.

## 2. Actual repository baseline

Observed branch `main`, HEAD `a2340195c4a8b20f52a059a18c9f2f0fbac6c510`, with existing
uncommitted Slice06–06.2 implementation/evidence. Local tracking state was not treated as a
remote-server inspection; no fetch/pull occurred. Fresh pre-review inventory recorded **1,128**
tracked/nonignored untracked files outside the repository; its content/hash comparison is
included in [final integrity](../slice-06-closeout-integrity.json).

Database revision **s06_001** is established by supplied user execution artifacts, not by a
new agent connection. Migration source still says “candidate/not applied” historically; that
comment was deliberately not repaired in an applied migration.

## 3. Scope, authority and restrictions

This is evidence/architecture/source review and documentation closeout, not implementation
remediation. Root/nested instructions, [platform contracts](../06-contracts/platform-foundation.md),
[audit contract](../06-contracts/audit-event.md), canonical schema/examples, security requirements,
backlog/readiness and VAL-017 were reviewed against actual source.

FR-AUDITINTENT-001 and SEC-AUDIT-001 remain normative. ADR-020 requires central policy
enforcement; ADR-048 is Analytical Trust Framework, **not** detailed audit cryptography approval;
ADR-060 accepts limited owned local shared-database participation, not every transaction
schedule, distributed atomicity or production readiness.

No Docker, PostgreSQL connection/test, preflight, migration, provisioning, fixture reset,
dependency installation, private credential read, Git publication or runtime/test edit occurred.
Only the required offline Foundation validator was executed after documentation changes.
Read/hash/AST comparison helpers do not execute or import the tests/provisioners.

## 4. Complete user evidence inventory

[Evidence review](../slice-06-closeout-evidence-review.json) records exact repository paths,
byte sizes and SHA-256 for **14 files**: all **13 requested artifacts** plus the safe
`slice-06-2-user-all01-password-benchmark.json` metadata artifact.

| Tags/files under `docs/slice-06-2-user-` | Reviewed result |
|---|---|
| `pre01.json`, `pre02.json` | Both read-only preflight passes at s051_001; identical recorded data |
| `mig01.json` | Passed s051_001 → s06_001; 22 original tables preserved, four tables added |
| `ver01.json`, `rep01.json`, `ver02.json` | Passed independent verification/empty-audit repeat at s06_001 |
| `int01.json` | 28 unique tests passed, zero failures/errors/skips |
| `pg01.json` | 161 unique tests passed, zero failures/errors/skips |
| `all01.json` | 624 unique tests passed, zero failures/errors/skips |
| `all01-foundation.json` | Passed, zero errors/warnings; 1,815 JSON parsed |
| `cap01.json`, `rep02.json`, `ver03.json` | 26 non-empty table snapshots match exactly |
| `all01-password-benchmark.json` | Algorithm/cost/timing metadata; exported-password/verifier flag false |

No required file is missing or malformed. Reports are internally coherent and match current
fingerprinted source. These are reviewed user artifacts, not cryptographically attested
external audit records; hash agreement does not independently prove every database fact.

## 5. Source fingerprints and applied migration protection

All **nine** fingerprints match current bytes in each of **12 source-bound artifacts**
(108 individual recorded-source comparisons). Foundation and benchmark artifacts do not have
source sets; this absence is appropriate to their actual formats.

The source set covers migration wrapper/SQL, validation script, persistence adapter/configuration,
application service, audit integration tests, runner and PowerShell handoff. Migration hashes also
match the recorded Slice06.2 candidate-after evidence:

- `s06_001_audit.py`: `a7dcf0a4fc088e833fb15f8ce66a458e72a36d80d5a0884addab9338aa2c6e7d`
- `s06_001_audit.sql`: `7b4e281bc05643294fbc748a10fc3ee0db5021436a6b97088d5cf79e80bd0d3e`

All **15 tracked migration artifacts predating s06_001** match HEAD byte-for-byte, not merely
after line-ending normalization. Older candidate hashes differ intentionally across pre-application
Slice06/06.1/06.2 histories; historical records were preserved rather than made to match retroactively.
No applied migration was modified for this finding.

## 6. Preflight and Windows ACL review

Both `pre01`/`pre02` passed, record s051_001 → s051_001, preserve all 22 captured tables and
report unchanged existing security. Actual validation source verifies loopback/test-marker and
explicit identities before mutations; preflight uses read-only transactions.

Between preflights the user reports ACL hardening of six filesystem items: current Windows
user, SYSTEM and Administrators FullControl; broad Authenticated Users/Users removed; root
inheritance protected; ACL backup outside the repository. This is **user-reported operational
evidence only**. No private contents or unrelated ACL backup location were inspected.
It is not production Secret Management, and P1-012 is not started.

## 7. Migration acceptance evidence

`mig01` records successful s051_001 → s06_001, `existingDataPreserved=true`,
`existingSecurityPreserved=true`. Independent artifact comparison confirms all 22 original
table count/hash pairs survive; the additions are exactly `audit.events`, `audit.outbox`,
`audit.claim_ids`, `s06_test.mutations`.

The capability projection contains eight operations: append_event, append_head, counts,
delivery_row, pending_events, read_event, recover, transition. It records no ordinary direct
audit-table access, owner membership or PUBLIC EXECUTE.

Source grants CREATE on the new audit schema only during function ownership transfer, then
revokes it; the provisioner temporarily grants owner-role membership to the offline migrator,
then revokes it in cleanup. The executed verifier tests absence of memberships/schema CREATE.
This is actual user-run verifier evidence plus source interpretation, not a new live grant dump.

`existingSecurityPreserved` means the script's bounded security snapshot matched before/after
that stage. The raw security digest/catalog rows are not exported, so independent **cross-stage**
security-hash equality cannot be recomputed. The exported capability projections do compare equal.

## 8. Initial repeat provisioning

`ver01`, `rep01`, `ver02` all pass at s06_001. Their 26 table sets/counts/hashes match exactly,
including initially empty audit/claim/mutation tables. This proves the recorded empty-audit
repeat case; it is not conflated with the later 3,129-event preservation case.
Credential retention follows reviewed source and successful repeat/config matching; the agent
did not inspect credentials or claim an independent private-configuration hash comparison.

## 9. Focused integration

`int01`: **28 run, 28 passed, 28 unique**, exit zero, zero failures/errors/skips.
All current `AuditPostgresTests.test_*` method IDs match the focused artifact exactly.
[Assertion review](../slice-06-closeout-assertion-review.json) records each method's actual
line range, assertions, all three execution artifacts and diagnostic interpretation.
Test names are not accepted as proof of broader behavior.

Notable limits: the “lost ack” database method sends no transport event; the “reader and
delivery cannot append or update content” method directly tests append_head privilege denial,
not every content update; the stale-claim methods expire fixtures **before** acknowledgment,
not during lock waits.

## 10. PostgreSQL regression

`pg01`: **161 run/passed/unique**, exit zero, zero failures/errors/skips. Exact set decomposition:
**133 historical PostgreSQL + 28 audit PostgreSQL**. Every focused ID is included.
These are user-executed results; no new database test execution by the agent.

## 11. Combined regression

`all01`: **624 run/passed/unique**, exit zero, zero failures/errors/skips. Independent set
comparison gives **463 offline + 161 PostgreSQL**, disjoint and exactly equal to the combined
set. Focused/PG/combined totals overlap and must not be added as unique coverage.

## 12. Historical identifier and assertion parity

[Parity review](../slice-06-closeout-test-parity.json) independently finds no missing or duplicate
IDs from published **509**, Slice06 **568** or Slice06.1 **583** populations. Original seven
audit integration IDs remain. Published offline 376 and PostgreSQL 133 classification is retained.
The historical 383 “baseline” was 376 plus seven new AuditBoundaryTests in current-directory
discovery, not duplicated or misclassified database tests.

All **44 published tracked test files** match HEAD content; no published assertions were weakened.
Audit tests were untracked additions after published HEAD. Historical inventories retain their
hashes, not old source bodies: an exact old-body assertion diff cannot be reconstructed from
hashes alone. The remediation history/current line comparison supports the specifically documented
changes: real mutation added to rollback test; conflicting content actually changed; sequence==1
assumption replaced by returned-sequence checks; invalid expiry input replaced by valid lease and
fixture expiry; unsafe deletion replaced by unique retained namespaces. Do not claim unavailable
historical source snapshots were inspected.

## 13. Foundation results

User `all01-foundation`: passed, no errors/warnings. Actual recorded counts match the supplied
expectations: 2,838 links; 417 Markdown; 60 ADRs; 295 requirement/acceptance definitions;
203 required pages; 25 schemas; 108 examples; 89 positives; 585 negative mutations;
59 inventoried contracts; **1,815 JSON**; two YAML; 41 OpenAPI operations; 353 OpenAPI examples;
19 validation issues; 11 priority assertions; 18 backlog tasks.

Fresh documentation-only review Foundation evidence is
`docs/slice-06-closeout-foundation-results.json`. Its actual output, not historical expected
counts, is authoritative for the updated documentation. Neither run establishes production
functionality/security, dependency licensing, deployment or retention correctness.

## 14. Transaction atomicity acceptance

The successful test passes **the same SQLAlchemy Connection** to `mutate` and `append_intent_on`
inside `store.transaction`. Append/head/capacity/event/outbox execute in that physical transaction.
After context commit it independently reads exact mutation/event/outbox identity, payload,
digest, sequence, predecessor, pending state and counts.

Explicit rollback; synthetic business failure before and after intent; direct metadata
validation failure; post-intent business CHECK failure; actual exact-event outbox CHECK failure;
and capacity-race failure all verify persisted absence/state using subsequent transactions.
The outbox fault test specifically exercises real audit storage rejection, not just a Python
exception. Sequence gaps from rolled-back allocations are allowed.

The aborted-driver guard's specific caught-INERROR test is a **mocked offline test** included
in combined execution, not a live PostgreSQL caught-error-commit case. Commit connection-loss/
ambiguous outcomes are not demonstrated as rolled back. Independent readback may reuse a pooled
physical session; it is transaction-independent, not necessarily a different backend.
No production business-context mutation is integrated by these synthetic tests.

## 15. Duplicate, chain and integrity evidence

Equivalent retry returns the original record/counts; changed reason_code produces the exact
conflict and local `23505`; equivalent concurrent appends create one row. The same-chain
append test has two open transaction connections behind a barrier and verifies predecessor
link/count. Stale predecessor rejects with `40001`. Full-capacity identical retry adds no row.

Deployment-global event-ID uniqueness is a source constraint; no explicit cross-organization
global-ID collision method exists among the 28. Claim history primary key prevents nonce reuse,
with rollback-preserved attempt count asserted. SQL verifies digest format/predecessor;
Python verifies canonical event digest during construction/readback. This is not a signature,
independent authenticity, full-chain malicious-operator verification or external anchoring.

## 16. Capacity, transport and recovery

The model is 1,024 **non-acked obligations per organization**, not payload bytes or storage/disk
SLO. Source counts pending/claimed/quarantined; only ack removes an obligation from this count.
The real 1,023-prefilled/two-transaction race asserts one accepted mutation and one exact `53000`,
independently inspects both outcomes and ends at 1,024. Full mixed claimed/quarantined saturation
is supported by the predicate and synthetic tests, not a separate full-boundary database race.

Synthetic transport outage/exception/retry evidence is retained from offline/combined tests.
The database reconstruction test establishes persisted pending/claim/recover/acked states and
stable event identity, but simulates lost acknowledgment without actually sending to a transport.
No real network-ack loss, external durable ingestion, process crash or power-loss guarantee.
AUD-LEASE-001 undermines the claim that only an unexpired worker can release capacity.

## 17. Scope and privilege boundaries

Three restricted LOGIN identities split append/read/delivery. Three NOLOGIN, non-owner,
non-BYPASSRLS capability owners hold only required scoped operations; runtime has no owner
membership or direct audit-table DML. Fixed `pg_catalog` search paths, qualified relations,
PUBLIC revocation and nested helper rights were checked in source and the executed verifier.

Organization RLS and explicit local binding; missing-scope rejection; foreign reads empty/
claim false; unsupported platform/workspace rejection; runtime UPDATE/DELETE/INSERT/outbox
UPDATE/TRUNCATE/owner SET ROLE/DDL denial are actually asserted by the named methods.
No acceptance of foreign workspace ownership is claimed: workspace persistence is unsupported.

**The GUC is not authentication against compromised arbitrary SQL.** Trusted Identity/context/
policy/acquisition remains required. Audit Allow/outcome cannot authorize a protected operation.
Verifier coverage is bounded: `has_table_privilege` is not a complete future column-grant audit,
and exported projections do not contain all ACL/catalog rows. Current source grants no such
runtime column access; no actual unexpected privilege widening was found.

## 18. Lease-expiration concurrency investigation

**SOURCE-CONFIRMED DEFECT — AUD-LEASE-001.**
[Full analysis and deterministic regression design](../slice-06-closeout-lease-fencing-review.json)
cites the applied SQL and authoritative PostgreSQL documentation.

`s06_001_audit.sql:385` evaluates `stamp := clock_timestamp()` at block entry, before UPDATE
row-lock acquisition. Lines 414/424 compare expiry to that fixed variable; line 398 creates
the new lease from it. PL/pgSQL does not refresh the variable after a lock wait.

For an active current nonce, an independent transaction may lock the unchanged row. Ack starts
before expiry, captures stamp and blocks. Actual time passes the deadline; the blocker releases
within the configured timeout; ack can update/return true using the old stamp. READ COMMITTED
predicate re-evaluation after a benign concurrent update still compares against the **same**
old stamp. If nonce/state changed first, it can reject; this does not remove the counterexample.
Recovery queued behind the late successful ack can skip the now-acked row and cannot restore
the obligation. Retry and claimed quarantine have the same stale-time predicate. Claim creation
can report a lease already expired on installation after a wait longer than a short TTL.

The adapter's five-second lock timeout does not eliminate the schedule: short supported leases
and nearly-expired claims can expire within that bound. The comment at adapter lines 234–236
claiming a `clock_timestamp()` predicate overstates the actual applied implementation.

**No current audit test holds an actual outbox row lock, starts ack before expiry, proves its
lock wait, releases after database-clock expiry and verifies rejection/persisted nonce.**
Claim/thread races, sequential nonce tests and already-expired fixture tests are not equivalent.

The current isolated documentation requires a current nonce and unexpired database lease;
there is no approved arrival-time grandfathering rule. Canonical contracts do not specify
fine-grained commit-time lease validity. Slice06.3 should explicitly confirm a post-lock
transition linearization boundary; commit-after-deadline semantics are a separate question,
not a reason to reinterpret an entry-time timestamp as safe.

Required follow-up: fresh unique fixtures; distinct blocker/transition/observer connections;
verified `pg_blocking_pids`/wait state; bounded database-clock polling beyond the actual
deadline; exact false result and independent unchanged state/nonce/attempt/capacity assertions.
Separate ack, retry, claimed-quarantine and delayed-claim creation tests, plus benign-row-update
and queued-recovery variants. A sleep alone or an unexpected SQL timeout is not acceptance.
The proposed harness was not authored as executable tests or run in this review.

## 19. Additional security findings and evidence limits

| Finding | Classification and impact |
|---|---|
| AUD-LEASE-001 | Confirmed material isolated defect; blocks acceptance |
| Frozen timestamp for claim creation | Same confirmed defect family; may create immediately expired claims |
| Marker missing in capacity thread | Instrumentation limitation: ContextVar does not propagate into executor worker; exact local `53000` and final state assertions still run |
| Empty outer databaseEvents | Nested capture replaces outer collector; raw DBAPI denials also bypass mapped collector. Not proof denial was missed |
| “Lost ack” method | Evidence overstatement if called actual transport loss; it only omits persisted acknowledgment |
| Integrity verifier/quarantine path | Persistence reconstructs `AuditRecord` and can reject a digest mismatch before worker can quarantine it; fail-closed but durable corrupt-row quarantine/recovery is not demonstrated |
| Global collision/full mixed-state saturation/physical restart | Coverage gaps, not automatically failed behavior; source constraints/synthetic evidence separated |
| Security snapshots | Per-stage equality internally asserted; no exported digest to independently prove cross-stage full security-state equality |
| Arrival/lock/commit ordering | Post-lock fencing needs remediation; commit-time validity must be explicitly specified rather than implicitly promised |

Focused diagnostics have **14 true/14 false expected-rejection markers** in each of the three
audit executions. Positive, normal false/empty and sequential stale tests legitimately lack a
marker. Capacity's marker remains false due to thread-local context; tests locally assert
the exact capacity SQLSTATE. Locally captured duplicate, foreign append and outbox fault errors
are asserted even where outer event arrays are empty. No unexpected runner error/failure
records are reported. This does not certify untested security boundaries.

## 20. Final non-empty preservation

[Exact comparison](../slice-06-closeout-data-preservation.json) finds all **26 table names,
counts and content hashes identical** across cap01, rep02 and ver03, including both sides
of each stage. Zero mismatches; zero exported capability differences; s06_001 throughout.

| Retained table | Count | SHA-256 content projection |
|---|---:|---|
| audit.events | 3129 | `35f21d3e8b58d0dc62d840953eee040b7d7462f9acf7fe15a53175308e8251db` |
| audit.outbox | 3129 | `f9724372be061ca916d49927f92c1f39a11084d62f2a62e2f8fdbcd105a3dcd9` |
| audit.claim_ids | 39 | `f6835e2589dddff14d49062b9d78960f33bfa185ebd3b6edf62a0426302c2227` |
| s06_test.mutations | 6 | `cbf5969ed5638ac5a5c8d15c8588cb38d367c6d46267024c336eda8c42551554` |
| organization.organizations | 1535 | `109c9870b1bb0035bc500d4a19a706291dfdc59fc2a4cf70e7ba134a34f33335` |
| organization.workspaces | 614 | `c4b40c1fefd19eba17f7f21a4f84693f91715d16ceb41d0fe1224ffb01360a4d` |

Equal event/outbox counts alone do not prove a global bijection. Outbox PK/FK ensures each
outbox references exactly one existing event; atomic append inserts both, runtime cannot
delete, and tests assert exact event/outbox IDs and rollback triplets. An all-row anti-join
result is not exported, so do not claim independent enumeration of every captured pairing.

## 21. Historical fixture changes

Pretest ver02 → cap01: organizations **1227 → 1535 (+308)**; workspaces **488 → 614 (+126)**;
`s04_test.audit_intents` remains five rows but its content hash changes. Other new audit/test
table changes are expected test inserts. These are not migration-time losses.

Published persistence fixtures create retained run-ID-scoped Organization/Workspace rows;
Access fixtures truncate/repopulate named synthetic governance/membership/evidence tables;
Identity/coordination fixtures reset their explicit synthetic security tables. The current
handoff explicitly authorized historical fixture behavior for regression. The source is
unchanged from published HEAD. The interval is consistent with those opted-in fixtures,
not proof that all pretest security rows remained unchanged during testing.

Strict preservation applies to preflight/migration/repeat/verify intervals and the **post-test
cap01 → rep02 → ver03** interval, not the entire test execution interval. Exact row-content
lineage of all 308/126 additions is not exported in aggregate hashes.

## 22. VAL-017 disposition

[Updated closeout matrix](../slice-06-closeout-val017-review.json): storage/atomicity, scoped
roles, duplicate and named capacity scenarios have real isolated PostgreSQL evidence.
Transport remains synthetic; retention, external anchoring, privileged attacker resistance,
production sizing and crash certification remain unvalidated/deferred. Lease fencing and
dependent recovery/capacity-release guarantees are **blocked by AUD-LEASE-001**.
VAL-017 is Open; no other issue is closed.

## 23. Backlog and readiness

P1-011 **Partial**; P1-010 and applicable prerequisites **Partial**; P1-012 **Not started**.
Gate A **Blocked**. VAL-001/002/006/013/016/017 and every other open issue remain Open.
Production authorization, audit and protected runtime remain disabled.
No Slice07/Secret Management or later backlog work is started or authorized.

## 24. File integrity, historical evidence and exposure review

[Final integrity](../slice-06-closeout-integrity.json) records the fresh pre-review comparison,
published HEAD/older inventory comparisons, protected-file hashes, bounded scans and intended
documentation edits. Runtime, tests, applied migrations and accepted ADRs must be unchanged
from review entry. Existing successful/failed evidence and benchmarks remain historical.
Only five current tracking/traceability documents plus fresh report/review artifacts are
intended changes. No files are staged or Git-published.

Ignored private files were excluded and never read. Newly created review output contains
only public source references, bounded diagnostic classifications and artifact/content hashes.
Bounded credential/private-key/verifier pattern scans are not universal secret detection.
The existing public Argon2 example exception remains confined to historical dependency/install
evidence, not a newly added review exception. No raw parameter/exception/private pending content
is copied into this report.

## 25. Residual limitations

Organization-only scope; synthetic mutation and transport; no production PEP/PDP or durable
denied-operation boundary; no production workspace/platform/resource audit; no external
integrity anchor or privileged tamper-proof guarantee; no exactly-once external delivery;
no process-crash/power-loss certification; no production retention, sizing/performance,
platform-wide worker or quarantine administration. Passing isolated tests do not remove these.

## 26. Required next action

Architecture owner should authorize a separate **Slice 06.3 — Audit Lease Fencing and
Concurrent State Transition Hardening**. Choose a **new incremental migration following
s06_001** after graph review. Preserve all events, outbox, claim history, roles/RLS, capability
signatures unless separately approved, identifiers/assertions and production-disabled composition.
Do not edit applied s06_001 files.

Recommended correction direction: acquire the scoped row lock first; sample database time
after acquisition; validate the current row/nonce/deadline and mutate under that lock; create
leases from the documented post-lock boundary. Simply substituting `clock_timestamp()` in
a single UPDATE predicate is not proven sufficient because predicates may be evaluated before
waiting on an unchanged row. Require deterministic regression evidence.

This closeout neither implements that correction nor runs its reproduction. No new database
command is authorized by this report. Keep all existing passed evidence and add fresh failed/
corrected evidence in the separately authorized follow-up.

## 27. Architecture-owner acceptance recommendation

Select **REMEDIATION REQUIRED — SLICE 06.3**, not unconditional or non-blocking acceptance.
Record the substantial validated subset and clean evidence/integrity results without treating
them as proof of the missing lease schedule. A targeted reproduction is a required regression
for the confirmed defect, not a reason to mark the whole candidate safe until reproduced.
The next decision belongs to the architecture owner.
