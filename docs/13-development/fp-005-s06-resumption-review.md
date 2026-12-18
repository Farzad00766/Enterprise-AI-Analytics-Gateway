# FP005 S06 resumption — canonical interoperability and capability migration stop

Overall: **FP005-S06_BLOCKED_CAPABILITY_MIGRATION_AUTHORIZATION**.
Interoperability is separately eligible for
`FP005-S06_IDENTITY_AUDIT_INTEROPERABILITY_OFFLINE_RESOLVED` only after all
recorded final checks pass. Neither classification is S06 completion/acceptance.

## Checkpoint and decisions

Starting candidate SHA256:
`499b9865c5ada6e7762c708d489cb9fb031c497d7389a12f26df75f6e690a6c9`.
108 proposed / 23 modified / 85 new / 106 direct / 1892 protected /
18 exclusions / two self exceptions. Git identity, status, empty index, detached
hash, bindings and accepted S05/H01 snapshot verified before source edits.
Exact input retained in `docs/fp005-s06-resumption-starting-candidate.json`.
[Owner decisions S06-AD-001–010](fp-005-s06-audit-decisions.md) resolve the old
protected-source authorization blocker; S05/H01 acceptance remains effective.

## R01 — independent reproduction

Before correction the original discovery's pure reader reproducer was executed
without running its historical inventory-writing main. The first extraction
failed with NameError because the surrounding datetime import was omitted;
repeating with that import reproduced the original incompatibility:
S05 accepted a digest-valid resource-bearing organization.create, Identity
rejected it with `Unsupported platform Audit representation`. Exit 0 means the
expected incompatibility was reproduced, not that the reader passed.

`test_INT_15_historical_fp004_digest_and_original_failure` independently loads
the exact before source using read-only `git show`, verifies SHA256
`0900ef9241a39a564fb575f484f494871d787325265f500732b3a409361abce4`,
and invokes its actual CanonicalIdentityTransaction.stage_audit on a connection
double. It rejects the mixed-history append before the INSERT call. The same
test verifies an original valid resource-free history has identical old/new
AuditRecords/digests. No active candidate is reverted or temporarily replaced.

## R02/R03 — one shared canonical reconstruction authority

`eaag_persistence.platform_audit.reconstruct_platform_history` is the shared
reader. FP004 `reconstruct_platform` and FP005 `reconstruct_management_platform`
are aliases to that same function, not permissive injected callbacks.
No FP004→FP005 dependency. Shared module depends only on canonical domain types.

Protected `fp004_identity.py` change: remove its resource-prohibiting history
decoder, delegate to the shared reader, and apply matching closed SQL Identity
write restrictions before reading/appending. Existing Identity transaction,
writer SQL, authentication/authorization, resource-free gate, partition, metadata
checks and ownership remain. No second writer or new public API.

Management now uses the same decoder and shared action sets; its actor/scope/
correlation/resource-kind bindings remain. Successful creation/initial-grant
facts require a resource in both writer and reader so that the writer cannot
poison its own next history read. Other canonical optional resource semantics
are not replaced by a universal resource requirement.

Shared validation preserves v1alpha1 platform representation, resource-free
historical Identity events and approved Management resource semantics. It checks
typed actor/event/action/outcome, unsupported fields, malformed absent-resource/
principal pairs, sequence monotonicity, duplicate IDs, previous links and
AuditRecord's unchanged canonical digest calculation. Input rows are not changed,
filtered, reordered or rehashed. Sequence gaps are not blindly rejected: source
sequence need not be contiguous. Missing middle events fail through links; no
claim is made that removing a terminal suffix is detectable without trusted head.

## R04 — requirements to exact regression tests

All tests: `tests/fp005/test_s06_audit_interoperability.py`.

| Requirement | Test / actual check |
|---|---|
| INT-01–04 | test_complete_valid_histories parametrizations: Identity-only, Management-only, both mixed orders; same reader identity, no row mutation |
| INT-05 | test_INT_05_identity_actual_append_after_management: actual Identity writer method, correct previous digest, no acquisition/begin/commit/rollback |
| INT-06 | test_INT_06_management_actual_append_after_identity: actual participant append, correct predecessor and returned sequence, borrowed connection only |
| INT-07/08/11/12/13 | test_invalid_history_rejected: digest/link/kind/taxonomy/actor/partition/tenant/resource/schema/sequence |
| INT-09/10 | test_identity_write_permission_not_expanded: resource-bearing Identity and resource-free Management write attempts both rejected before SQL |
| INT-14 | test_INT_14_missing_middle_breaks_link_but_suffix_detection_not_claimed |
| INT-15 | test_INT_15_historical_fp004_digest_and_original_failure: original-byte verified old reader/writer and unchanged historical digest |
| INT-16 | test_INT_16_mandatory_mixed_append_failure_is_not_success: actual Identity append SQL failure, original transaction failure/rollback, no commit |
| Extra integrity | test_duplicate_or_reordered_chain_rejected; test_invalid_semantics_rejected_even_with_matching_digest |
| Extra writer safety | test_actual_writers_fail_closed_on_invalid_mixed_history for both writers; test_management_writer_correlation_binding_remains_enforced |

These are real writer methods on connection doubles, not live SQL, real pool
or RLS evidence. No duplicate append/replay/independent transaction is added.

## R05/R06 — security review and resolution boundary

PASS source/offline: separate read validation/write permission; closed Identity
SQL-matching taxonomy, resource-free Identity writes; unchanged Management
binding; one reader/writers/store/chain; no data/API exposure; no RLS bypass;
no reverse dependency, digest change, filtered history or ownership change.
No arbitrary hook exists. Only explicitly authorized protected fp004_identity.py
is reclassified under S06-AD-007; original binding and hashes remain in evidence.
Historical S05/H01 source/evidence and six earlier reclassifications are retained.

Final evidence: `docs/fp005-s06-interoperability-results.json`.
Intermediate failures (datetime setup and initial Ruff formatting) are retained,
not reported as passing executions. Formal package acceptance remains unchanged.

## Continuing S06 discovery — new actual authorization stop

The old blocker is NOT re-requested. After reader correction, capability source
discovery was resumed across all repository SQL/Python sources.

`organization.fp005_management_allowed()` has exactly a verifier reference in
`fp005_target.py:77–83`, but no CREATE FUNCTION definition in migration sources.
`fp005_target.py` remains pinned to fp005_001, while accepted source head is
fp005_005. S01 resource, S03 grant, S04 Context and S05 platform-Audit functions
are private source primitives, largely SECURITY INVOKER, and intentionally do
not provide a complete operational management privilege envelope. The verifier
also rejects direct runtime tenant/Audit table rights (lines 84–94).

Thus wiring Python alone cannot supply the missing reviewed database capabilities.
A dummy true marker, direct runtime table grants, unrestricted SET ROLE, Memory
fallback or skipping verifier checks is not a compliant implementation.
No new public capability registry/states/routes are proposed.

Authoritative requirement: S03 handoff lines 36–40 assigns S06 final bounded
capability ownership and target/transaction revalidation. S04 handoff assigns
capability activation to S06. The Owner's current instruction §15 explicitly
requires reporting BEFORE a new migration candidate or topology change, and
preserves fp005_005 / exact 21 predecessors. Existing graph test asserts exactly
those heads and revisions. No candidate/graph/test was changed to evade that gate.

**Minimum recommended Owner decision:** authorize a bounded forward S06
capability migration source candidate (for example fp005_006 after fp005_005),
with corresponding exact graph expectation reconciliation, target-verifier
revision/capability updates and source-level privilege/ownership/RLS review.
Keep every historical predecessor, no merge/rewrite, no execution and no direct
runtime table-right bypass. Final capability mechanics must stay within existing
canonical context ownership and mandatory Policy/Audit guards.

Alternative: Owner specifies another approved, versioned delivery contract for
the missing capability SQL while retaining the current migration graph. An
unversioned SQL script is not silently introduced as a workaround.

This request is only for the new migration-source/graph authorization boundary,
not protected fp004_identity.py authorization or S06-AD-001–010 again.

## Remaining original work packages and handoff

| WP | Status at new stop |
|---|---|
| S06-01 | Capability discovery established missing SQL envelope; BLOCKED on source candidate authorization |
| S06-02/03 | Full runtime/Context composition not implemented; cannot claim dependency-ready operational path |
| S06-04 | Reader/writer interoperability corrected and regression-tested; full runtime composition remains |
| S06-05/06/07/08 | Existing S05 diagnostics/lifecycle/guards preserved; new S06 wiring, logging readiness, lifecycle/activation integration tests remain, not shifted to later stages |
| S06-09 | Checkpoint/decision/review/interoperability evidence and preservation produced; not completion evidence |

Logging levels/handlers/filters/disabled/propagation runtime integration is NOT
claimed implemented. No operational configuration, credentials or capabilities
are activated. Existing H01 isolated imports, socket/origin/forbidden-dependency
controls and exact migration tests remain in full regression, not weakened.

S07 remains forward-chain wiring into Owner harness per S03 handoff; NOT_STARTED.
The missing S06 capability source work is NOT transferred there.
S08 remains actual migration/privilege/RLS/isolation/atomicity/locking/concurrency/
deadlock/SQLSTATE, real connection/pool cleanup/discard, commit/rollback ambiguity,
Audit-only failure, capacity/crash-window verification. Add live Identity append
after committed Management, Management after Identity, concurrent mixed appends,
database sequence/duplicate constraints and mixed-history chain integrity.

No live SQL, Docker, credentials, dependency acquisition, migration or operational
activation. No zero-loss/crash-safe Audit or diagnostic delivery guarantee.
A01–A55: 4 PASS / 51 BLOCKED / 0 FAIL / 0 N/A. Gate A BLOCKED; Production DISABLED;
S07/S08/FP006 NOT_STARTED. No S06 acceptance/offline-completion claim.
