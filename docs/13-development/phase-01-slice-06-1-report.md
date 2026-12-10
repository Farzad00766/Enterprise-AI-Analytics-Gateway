# Slice06.1 — Audit persistence hardening (partial)

## 1. Verified repository baseline

**PARTIALLY REMEDIATED — SPECIFIC SECURITY OR PERSISTENCE GAP REMAINS.** This is not a
completed Slice06.1 delivery. The earlier Slice06 READY recommendation is superseded.
Do not provision audit roles, apply the candidate, or run its PostgreSQL tests yet.

Observed branch `main`, HEAD `a2340195c4a8b20f52a059a18c9f2f0fbac6c510`.
The working tree contained the uncommitted Slice06 implementation and seven tracked edits;
it was **not clean**. No fetch/pull or remote-server verification occurred. A fresh
[pre-change inventory](../slice-06-1-prechange-inventory.json) records 1,034 nonignored files.
It is the remediation baseline, not a reconstruction of a pre-Slice06 inventory.

## 2. Original migration status

No `docs/slice-06*user*` execution artifact was present at inspection. Historical Slice06
integrity evidence says candidate `s06_001` was not applied; the user confirms that status.
There is no conflicting available execution evidence. Live database state was not checked.
The unapplied candidate was edited directly; `down_revision = s051_001` is preserved.
Previously applied migration files are unchanged. No database or Docker operation occurred.

## 3. F01–F10 disposition

See [source-referenced findings](../slice-06-1-findings.json) for classifications and limits.

| Finding | Classification | Current disposition |
|---|---|---|
| F01 invalid outbox RLS | Confirmed source defect | Corrected in SQL source; not executed |
| F02 writer grants/RLS | Confirmed source defect | Grants/policies corrected; full provisioning/owner viability unverified |
| F03 unscoped outbox | Confirmed source defect | Event-derived scoped policies authored; not executed |
| F04 missing/inconsistent scope | Confirmed source defect | Null/shape guards added; all workspace writes fail closed pending owned validation |
| F05 missing runtime paths | Confirmed source defect | **Unresolved blocker** |
| F06 capacity race | Confirmed source defect | Serialized SQL check and synthetic tests; PostgreSQL race tests missing |
| F07 chain fork | Confirmed source defect | Serialized previous-head validation; database concurrency evidence missing |
| F08 persistent duplicate | Confirmed source defect | Equivalent replay/conflict SQL authored; database acceptance missing |
| F09 provisioning handoff | Confirmed test or evidence gap | **Incomplete**; only read-only preflight supplied |
| F10 baseline count | Confirmed test or evidence gap | Reconciled exactly; seven new architecture tests |

## 4. Confirmed source defects

`s06_001_audit.sql` referenced a nonexistent outbox column, allowed unscoped delivery reads,
omitted writer INSERT privileges/policies, allowed null organization binding, lacked atomic
capacity checks and chain serialization, and used plain INSERT for identical retries.
The adapter ignored database-assigned sequence and ignored acknowledgment attempt identity.
These are source defects, not merely missing execution evidence.

## 5. Additional investigation results

`configuration.TestDatabase.ROLES` excludes `eaag_s06_audit`. The runtime has schema USAGE
and append EXECUTE only, while the adapter directly reads/updates tables. Its methods call
`verify_target` after checking out a connection; with a one-connection pool verification may
exhaust the pool. Read/delivery methods do not bind organization scope. These remain unresolved.

The canonical audit contract, not ADR-048, supplies the outbox/idempotency direction.
ADR-048 is **Analytical Trust Framework**, not a detailed audit integrity approval. ADR-020
requires the central policy boundary; ADR-060 permits limited owned local participation,
not arbitrary cross-context access or automatic acceptance of this implementation.

## 6. Candidate migration changes

Outbox scope derives from its mandatory FK-linked immutable event. No tenant column was added
to outbox. Policies use `EXISTS` against scoped `audit.events`; reader, writer and delivery
roles have event SELECT privileges and applicable event RLS for that lookup. Writer event
INSERT/SELECT and outbox INSERT/SELECT grants and scoped policies cover append, RETURNING,
duplicate comparison, head lookup and capacity inspection. Runtime owner-role membership
was not added. No claim is made that the entire capability path now works.

An explicit source guard in `s06_001_audit.py.upgrade()` rejects **before** `op.get_bind()`.
An offline regression verifies this. It has no operator bypass flag. Removing the guard is
not authorized merely by offline passes; the unresolved implementation and acceptance work
must be completed first.

## 7. Before/after candidate hashes

SHA-256, exact bytes; full machine record: [migration hashes](../slice-06-1-candidate-migration-hashes.json).

| File | Before | After |
|---|---|---|
| `s06_001_audit.py` | `4bd9647e4f39b6a0193fd9e9f718db89756d838f67d8d510d7b65805b4ea6344` | `298a28c310e8a413c9444a2aa25b926e768786497638e321826a67d6b50d22b8` |
| `s06_001_audit.sql` | `1d0df862f9083a8d8ad83b1d068eed623e294893a3605140da8b48251e896684` | `b7021ef9573c2e8cfef41ec645044095b601ccb58d30993649a6cf4d1cc50520` |

## 8. Database privilege matrix

[Exact candidate privilege matrix](../slice-06-1-database-privilege-matrix.json) distinguishes
declared grants from missing invocation paths. Writer owns the append function, not tables;
it needs INSERT/SELECT under RLS and sequence access. Reader has scoped SELECT. Delivery has
scoped SELECT and column UPDATE under RLS. Runtime has append EXECUTE only. Migrator remains
privileged offline DDL authority. Actual role attributes/memberships were not inspected.

The append function has `search_path=pg_catalog`, qualified table references, PUBLIC EXECUTE
revocation and no dynamic SQL. Temporary CREATE privileges needed for function ownership
transfer, role creation and their subsequent revocation are **not implemented** in provisioning.
No existing role is expanded to hide these gaps.

## 9. Runtime capability invocation paths

Event append is the only declared runtime capability. Head/readback/capacity/pending/claim/
acknowledgment/quarantine/recovery capabilities are missing. Adding memberships in all owner
roles is not an acceptable remedy. Narrow static operations, trusted scoped connection
acquisition and exact negative tests are still required. This is unfinished engineering,
not an unresolved architectural permission to bypass security.

## 10. Tenant isolation and trust assumptions

SQL rejects missing/empty context, null/malformed organization, organization-with-workspace,
platform and unknown scope. Workspace-without-ID fails; **all** workspace writes subsequently
deny because the audit candidate has no authoritative ownership projection. This is an
explicitly reduced fail-closed persistence subset, not foreign-workspace validation success.
Domain `Scope` validation remains unchanged; a typed pair alone proves no workspace ownership.

Application authorization, authoritative TenantContext resolution, transaction GUC binding,
role privileges and direct SQL invocation are distinct boundaries. As documented in the
Slice02 threat model, arbitrary SQL can change a runtime GUC. RLS protects scoped queries
against missing filters; it does not authenticate organization authority under a compromised
runtime. No stronger isolation is claimed. No foreign-context table reads were introduced.

## 11. Capacity and concurrency semantics

Candidate append uses an organization-keyed transaction advisory lock, then counts all
non-acked obligations (pending, claimed, quarantined). The fixed 1,024 limit applies to
undelivered backlog per organization, not total immutable rows, bytes, retention or disk SLOs.
Only acknowledgment releases capacity; quarantine never discards the obligation. Capacity
checking occurs inside append, after duplicate recognition. A separate application preflight
check was removed because it wrongly rejects an identical retry at capacity.

The synthetic writer now counts claimed/quarantined records against capacity under its lock.
New tests establish saturation, replay, conflict, preservation, ack release and a bounded
two-thread race. These are **not PostgreSQL** capacity evidence.

## 12. Chain integrity and serialization

The SQL candidate accepts READ COMMITTED only, serializes per organization and compares the
supplied previous digest with the current partition head after acquiring its transaction lock.
A stale supplied head rejects with SQLSTATE `40001`, rather than creating a fork. The adapter
uses the database-returned sequence/previous digest instead of a predicted MAX+1 sequence.
Sequence gaps after rollback are not themselves a fork. No global total order is promised.

SERIALIZABLE coordinator integration, bounded lock-wait behavior, chain traversal verification
and independent-connection append races still require implementation/acceptance. This is not
full ADR-060 integration. An event SHA-256 covers `canonical_bytes(event)` fields, **not** a
signed chain head. SQL checks digest representation and previous-head equality but cannot
independently authenticate a caller-supplied digest. Privileged whole-chain rewriting remains
outside this trust model. No keys or cryptographic dependencies were introduced.

## 13. Persistent duplicate semantics

Within the serialized organization partition SQL compares immutable columns and content digest.
An equivalent ID returns its original sequence/previous digest before capacity inspection,
sequence allocation or INSERT; conflicting content rejects `23505`. Original event and outbox
content are never overwritten. Global event-ID uniqueness also rejects foreign-partition ID
reuse without exposing the foreign content. Unexecuted persistent/concurrent acceptance tests
remain necessary; the existing duplicate integration test does not yet test these semantics
correctly and is preserved as historical authored source.

## 14. Delivery transitions and stale workers

Candidate outbox adds `claim_id` and enforces claimed-state timestamp/identity presence and
expiry ordering. Adapter acknowledgment predicates on claim ID and unexpired database time;
recover clears the claim ID. Quarantine is restricted to pending state. Synthetic quarantine
cannot reactivate an acknowledged event. Transport remains outside an open store transaction.

This is **not a completed safe database state machine**: narrow transition capabilities and
scope acquisition are missing; column UPDATE available to the delivery owner can bypass
transition predicates; no new DB fencing tests were authored. Synthetic ack can still accept
an expired claim before explicit recovery because its interface lacks a current clock check.
These limits block delivery acceptance, not merely production scheduling.

## 15. Transaction atomicity

`append_intent_on` borrows a connection, but the existing audit rollback test makes no business
mutation. It therefore does not prove mutation + immutable event + outbox atomicity. A synthetic
mutation harness with one physical transaction and independently read committed/rolled-back
triplets is still missing, as are commit failure/ambiguous outcome cases. No context's existing
coordination/authority mechanism was replaced and no protected operation was enabled.

## 16. Sensitive-data and database input boundary

Typed application metadata and canaries remain intact. SQL JSONB metadata, category/schema,
actor/principal/resource combinations and string inputs are not yet a complete closed validated
boundary. Direct append invocation can bypass application validation. The adapter now explicitly
JSON-encodes/casts metadata instead of binding a Python list as a PostgreSQL array. That binding
fix does not validate its contents. No universal secret-detection, SQL digest-authenticity or
regulatory tamper-proofing claim is made. Full direct-capability negative tests remain required.

## 17. Baseline count reconciliation

[Exact identifier record](../slice-06-1-population-and-parity.json) lists all seven extra
`test_audit_boundaries.AuditBoundaryTests.*` IDs. The runner's baseline uses the **current**
architecture directory, so its 383 = 376 published offline + seven Slice06 architecture tests.
No duplicate discovery or PostgreSQL-as-offline misclassification was found. Historical
383/428/568 reports are preserved, not edited to conceal the discrepancy.

## 18. Actual offline validation

[Commands, exit codes and outputs](../slice-06-1-verified-quality-and-execution-results.json):
full offline **443/443**, audit **60/60**, architecture **40/40**, parity **227/227**, zero
failures/errors/skips. Overlapping suite totals are not additive. Ruff check/format, Mypy
(116 configured files plus the new preflight script), import boundaries (86 modules) and
`pip check` all exit zero. The initial quality/test record is retained: one new preflight-test
mock bookkeeping error was fixed without weakening its expected denial/safe-output assertions.
An earlier Ruff invocation found six line-length issues, fixed before the recorded passing run.

Foundation required JSON Schema/OpenAPI validation is recorded separately in
`docs/slice-06-1-foundation-results.json`. Its actual counts/errors/warnings are authoritative;
it validates structural foundation content, not PostgreSQL or protected behavior.

## 19. Authored PostgreSQL tests and missing acceptance

All seven existing audit integration identifiers and assertions are preserved byte-for-byte;
**no additional PostgreSQL tests were authored in this pass**. All 140 PostgreSQL tests were
discovered only, not executed or counted as passed. This does not meet the requested full
database-test expansion. The existing cleanup deletes all audit rows as restricted runtime;
do not execute it or grant DELETE to make it work. Its stale-claim test also supplies invalid
expiry ordering, and its duplicate test retries identical rather than conflicting content.

Required next tests cover actual capability viability, restricted owners, direct malformed
inputs, tenant read/transitions, persistent duplicates, independent-connection capacity/chain
races, stale workers, actual synthetic mutation atomicity, new-connection recovery and exact
diagnostic rejection markers plus independent state assertions. Preserve existing IDs while
correcting their harness. Cleanup must use explicitly owned synthetic fixture IDs or retained
data, never unrestricted deletion of audit evidence.

## 20. Historical identifier parity

583 unique combined IDs = **443 executed offline + 140 unexecuted PostgreSQL**. All 509
published IDs and all 568 Slice06 IDs remain; 15 new offline hardening tests are added.
The original seven audit PostgreSQL IDs remain. Existing test files/assertions are unchanged.

## 21. File integrity

Final comparison to the fresh 1,034-file baseline is in `docs/slice-06-1-file-integrity.json`.
Intended changes are candidate migration/adapter, application append capacity ownership,
synthetic capacity/quarantine behavior and current readiness warnings. New source consists
of offline hardening tests and a read-only preflight, plus new reports/evidence. Historical
execution reports, benchmarks, locks, applied migrations, accepted ADRs and user resources
must remain byte-identical. Ignored private configuration is excluded and was not read by
the agent. No staging, commit, push, dependency installation or database operation occurred.

## 22. Updated VAL-017 acceptance evidence

[VAL-017 matrix](../slice-06-1-val017-matrix.json) explicitly separates new synthetic/static
storage/transport/saturation/duplicate/tamper evidence from missing database acceptance.
VAL-017 remains Open. The old guarantee/security matrices are historical claims with the
limitations identified here; they are not strengthened by fresh offline passes.

## 23. Remaining limitations and decisions

F05 and F09, full SQL payload validation, safe fixtures, the real atomicity harness and new
PostgreSQL acceptance tests remain **implementation blockers**. They are not waived and are
not all architecture questions. The migration guard stays in place. The complete staged
provisioning/migration handoff requested by Slice06.1 has **not** been delivered.

Candidate tenant-bound delivery and organization-local chain/backlog are the smallest scoped
profile; platform-wide delivery would require separate authorization. Production partitioning,
quarantine release/operator intervention, production retry/capacity sizing, privileged integrity
trust anchors, retention and mandatory denied-operation durable boundaries remain decisions.
Recommended direction: tenant-bound explicit capabilities, non-acked backlog accounting,
preserved quarantine and separate denied-operation transactions; do not activate disputed paths.

P1-011 and P1-010/prerequisites remain Partial; P1-012 Not started. VAL-001/002/006/013/016/017
and all other open issues remain Open. Gate A blocked; production authorization, audit activation
and protected runtime disabled.

## 24. Exact next authorized action

Review this partial remediation and complete the remaining implementation before migration.
If the user wants independent **read-only** target evidence now, the first command is:

```powershell
& .\.venv-validation\Scripts\python.exe scripts/preflight_slice061.py --tag review01
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; stop and inspect evidence.' }
```

The agent did not run it. [Handoff v1](slice-06-1-postgresql-handoff-v1.md) authorizes only this
read-only stage and explicitly blocks provisioning, migration, fixture cleanup and integration
until the remaining code and acceptance work is complete. Do not follow the older Slice06
READY handoff, bypass the migration guard or rerun Docker-based historical provisioning.
