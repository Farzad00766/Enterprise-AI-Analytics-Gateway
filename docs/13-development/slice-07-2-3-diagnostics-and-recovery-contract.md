# Slice 07.2.3 diagnostics and recovery contract

This contract covers the isolated Attribution validation fixture under P1-011,
P1-012, VAL-013 and VAL-017. Audit owns durable intent and integrity state. Secret
Broker uses the protected admission port. This diagnostic flow adds no product
capability. It stays within the approved local transaction and role boundary of
[ADR-060](../adr/ADR-060-local-security-transaction-participants.md).

## Diagnostic evidence

The [closed JSON Schema](../slice-07-2-3-race-diagnostics.schema.json) applies to
the `raceDiagnostics` object for the existing committed-latch test identifier.
The runner records at most 48 boundary events and four case errors. Case errors
carry the unittest phase. Exceptions use typed categories, approved repository
path and function pairs with source lines, and allowlisted SQLSTATEs actually
found in the bounded exception chain. An unsupported exception or SQLSTATE
receives the existing unclassified category or an empty SQLSTATE list.

Boundary events distinguish seed, latch, submission, worker, worker append,
worker readback, observer, observer query, poll, dispatch, worker result,
blocked assertion, candidate absence and unrelated scope. The poll records
timeout separately from a query or transaction error. The supplemental fields
are the matched latch reason boolean, participant identification, wait
visibility in the sample, expected advisory key, exact blocking relationship,
dispatch outcome, and worker admission enum. Absent fields represent
unavailable observations. A false visibility sample alone does not establish
why wait information was unavailable.

In addition to the final-sample booleans, the evidence records four monotonic
ever-observed booleans (`legacyWaitObserved`, `exactBlockingObserved`,
`advisoryKeyObserved`, `waitVisibleObserved`), an `observationOutcome`
(`completed`, `timeout`, `query-error`, `exact-observation-rejected`), a
bounded `sampleCount`, a bounded `pollElapsedMs`, and a bounded `samples`
array. Each sample entry carries the legacy wait, participant identification,
wait visibility, advisory-key and exact-blocking booleans from a single
observer query. This correlated evidence lets a reviewer establish whether the
expected advisory lock and the exact blocking relationship occurred in the
same sample. Independent positive samples are never combined into a fabricated
exact observation; a masked legacy predicate never erases the retained exact
lock observations, and the completion sample must itself carry every required
fact.

The bounded `samples` array retains only the first 32 observation samples. Two
additional bounded witnesses preserve correlated observations that would
otherwise fall outside that limit: `exactWitness` holds the first correlated
sample in which the exact participants, expected advisory-lock identity and
exact blocking relationship are simultaneously established (regardless of the
legacy predicate), and `terminalWitness` holds the last observed sample. Each
witness originates from one actual observation query and carries its sample
ordinal and the same five booleans. A missing witness is explicitly `null`, so
an unobserved witness is distinguishable from an observed one.

The worker receives the collector explicitly and resets it at exit. Primary
errors survive observer/dispatch cleanup and diagnostic failures. Dispatch
outcome distinguishes committed, rolled back, and unknown. Published evidence
contains no free-form exception text, parameters, raw tracebacks, backend IDs,
organization or event IDs, credentials, or driver detail.

## Lock observation

The existing migrator observer uses one short read-only transaction per probe,
with a per-statement budget of 800 ms and the existing poll deadline. The
participant PIDs come directly from the two connections and stay in process
memory. The observer matches both halves of the bigint organization lock key,
the current database, object sub-ID, lock mode, and granted versus waiting
state in `pg_locks`. It also requires `pg_blocking_pids(waiter)` to contain
the exact holder. No monitoring or additional runtime grant is required or
requested.

The observation completion criterion is the positively established exact
blocking relationship: in a single sample, the participants are distinct and
identified, the expected organization-specific bigint advisory key matches
both unsigned words, the current database, the object sub-ID and the lock
mode, the holder holds a granted lock, the waiter holds an ungranted lock, and
the exact holder appears in the waiter's `pg_blocking_pids` result. Neither the
legacy `pg_stat_activity` wait predicate nor wait visibility is a mandatory
completion condition; both remain diagnostic observations. Timeouts, query
errors and generic or unrelated lock presence can never complete the
observation. Bounded statement and polling timeouts are retained.

## Recovery records

| Record kind | Required evidence | Authority |
|---|---|---|
| `offline-review` | Exact historical chain, old and new source maps, fresh offline report and companion hashes, and exact identifier parity. | Review consent. No PostgreSQL access. |
| `read-only-assessment` | The exact successful offline-review record (tag and independently approved report SHA-256, matching source sets, chain and offline evidence), the same chain and reports, exact failed before/after hashes, and a fresh independent capture equal to the failed after-state. | Read-only consent plus the bound review predecessor. No fixture execution. |
| `recovery-checkpoint` | The bound review record, exact accepted assessment tag and SHA-256, its recovery capture hash, approved source digest, and the one reserved Attribution attempt tag. | Explicit Architecture Owner CLI attestation plus the bound review predecessor. Approval itself grants no fixture execution. |
| `attribution-attempt` | The bound review record, exact approved checkpoint tag and SHA-256, same assessment and sources, fresh capture before any fixture runs, same seven IDs, and a retained after-capture whenever a run started and observation is available. | Separate read-only, Architecture Owner and fixture consent plus the bound review predecessor. The runner stops at publication. |

Every stage after `offline-review` binds the exact successful offline-review
record as an explicit predecessor: its tag, independently approved report
SHA-256, old and new source sets, historical evidence chain and offline
validation evidence. A missing, failed, tampered or mismatched offline-review
predecessor prevents any database access. The review record itself performs no
PostgreSQL access or fixture execution.

The original Stage 07 outcome stays false in every record. All seven original
evidence hashes are pinned. The six successful stages also pass the existing
normal predecessor verification. A recovery attempt binds the complete
failed after-state, including full v1alpha2 actor commitments, and preserves
those rows and historical baseline commitments without fixture rebuild
exceptions. Unavailable capture, unexpected catalog, drift, or mismatched
source or evidence hashes prevents execution. Recovery reports have their own
namespace and cannot satisfy normal Stage 08 predecessor validation.

Approval uses the trusted operator's filesystem and CLI context. The invocation
records an explicit Architecture Owner attestation and requires the independently
verified assessment hash. The subsequent attempt requires the independently
verified checkpoint hash. The attestation is an operator assertion, so the
independent reviewer must verify who supplied the approved hashes. There is no
new identity-provider or cryptographic signer in this isolated workflow.

The attempt exclusively creates a durable assessment-consumption marker before
its final read or fixture execution. It records both the assessment and exact
checkpoint hashes. A stop, error, or interrupted process leaves that marker in
place. Any alternate checkpoint derived from the same assessment is also
blocked. A future attempt requires fresh independent assessment and approval.
If the fixture differs from the original failed after-state, this contract
requires a stop and Architecture Owner review of the new evidence.

## Recovery continuation after the second failed attempt

The Slice 07.2.3 diagnostic revalidation established the failure mechanism: an
observation-harness timeout under the legacy `pg_stat_activity` predicate,
followed by dispatch rollback and successful admission after rollback. No
committed-latch enforcement failure was demonstrated. The correction replaces
the legacy completion predicate with the exact blocking relationship above; it
does not change the race schedule or product security logic.

The consumed Slice 07.2.3 checkpoint is not reused, its consumption marker is
not removed, its evidence is not replaced, and recovery never targets the
earlier `v722-attr` endpoint. A separately authorized continuation binds the
complete original six-stage accepted chain, the original failed `v722-attr`
evidence, the Slice 07.2.3 offline review and read-only assessment, the
approved and consumed recovery checkpoint, the failed `v723-attempt01` evidence
and its exact hash, the previous and new source sets, and fresh offline
validation evidence. The continuation assessment requires exact equality with
the retained after-state of `v723-attempt01`, exact historical linkage from the
retained `v722-attr` after-state to the second attempt's before-state, and
preservation of all historical and both failed-attempt additions including the
complete v1alpha2 actor commitments. A new checkpoint is separately approved,
bound to a fresh assessment and attempt tag, and single-use. No failed attempt
is rewritten as passed, and normal predecessor validation is unchanged.
