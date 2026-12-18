# FP005-S06-H04-R03 validation contracts and evidence reconciliation

Status: **FP005-S06-H04-R03_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Validation tooling/tests/documentation only. S06-AD-001..065 preserved.
Gate A BLOCKED; Production DISABLED; S07/S08/FP006 NOT_STARTED.
`FULL_SECURITY_A_C_REQUIRED`; no engineering acceptance or fp005_009.

## Actual Owner evidence (not agent execution)

Starting candidate:
`63a273d8450f9b0528c67f69669f395bd2cd9a06e89897ac360982a74d1dd3c4`.
Exact manifest preserved in `docs/fp005-s06-h04-r03-starting-candidate.json`.
Owner-reported results are recorded, not synthesized raw logs, in
`docs/fp005-s06-h04-r03-owner-evidence.json`: integrity/bootstrap (11 steps)/
retained migration preflight/migration 007→008/prefix/full migration snapshots/
chain-state PASS; SECURITY 20, Engineering Lab repeats 42/42 passed.
Stage A focused source 210 passed / 3 failed; remaining A and C NOT_EXECUTED.
Cluster `7720300443366457382`, applied ledger `fp005_008`.
These historical failures and successful executions are not rewritten.

## Three exact source defects

1. `_stage_a_evidence` shared the global mutable `LAB` dictionary between
   `labBefore` and `labAfter`. Assigning the negative after-ledger mutated both
   and the global baseline, producing the earlier BEFORE error. All evidence
   fixture before/after/child labs and snapshot dictionaries now use independent
   deep copies. The expected AFTER assertion is unchanged.
2. Capacity assertion searched for substring `COUNT`, mistaking the legitimate
   `GET DIAGNOSTICS affected=ROW_COUNT` for aggregate counting. A token-aware
   `count` + opening parenthesis check, after removing comments/string literals,
   distinguishes aggregate syntax from diagnostics. Positive/negative controls
   cover COUNT(*), whitespace/case, literals/comments and ROW_COUNT. Recovery's
   claimed→pending transition, no ACK transition, 1024 non-ACK accounting,
   historical 4096 ceiling and fp005_008 ceiling removal remain asserted.
3. Inventory extraction split on `class MemoryContracts:` but the actual
   declaration is `class MemoryContracts(Contract, unittest.TestCase):`.
   The split failed to terminate the base-class region and counted 19 methods.
   AST inspection now selects direct methods of named top-level classes,
   verifies Contract inheritance and rejects duplicate/overriding identities.
   Nested/neighbor methods are tested separately. The protected FP004 file
   itself is unchanged, as are all assertions/opt-in conditions/count requirements.

## Verified FP004 inventory (source inspection, not test execution)

All identities use prefix:
`tests/fp004/test_persistence_contract.py::PostgreSQLContracts::`.
Inherited from `Contract` (10):

- `test_authentication_self_logout_and_old_session_denial`
- `test_invalid_unknown_and_throttled_are_denied`
- `test_ordinary_disable_and_bootstrap_subject_protection`
- `test_absolute_and_idle_expiry`
- `test_credential_change_revokes_all_prior_sessions`
- `test_fixed_window_boundary_and_no_reset_on_success`
- `test_required_audit_failure_cannot_commit_revocation`
- `test_required_audit_failure_cannot_publish_new_session`
- `test_bootstrap_unique_with_no_rearming`
- `test_concurrent_throttle_cannot_exceed_fixed_limit`

Declared in `PostgreSQLContracts` (9):

- `test_canonical_platform_history_integrity_and_direct_table_denial`
- `test_organization_runtime_cannot_use_platform_capabilities`
- `test_real_database_audit_failure_rolls_back_session_and_revocation`
- `test_actual_organization_audit_and_rls_remain_separate_from_platform`
- `test_missing_platform_outbox_fails_closed_in_rollback_only_fault`
- `test_platform_capability_rejects_mismatched_event_and_forbidden_action`
- `test_concurrent_session_revocation_is_fail_closed`
- `test_actual_target_wrong_role_marker_and_revision_are_rejected`
- `test_real_session_write_failure_rolls_back_insert`

No discrepancy with the approved 19-test contract; all 19 still require actual
independent FP004 PostgreSQL preservation execution.

## Candidate-bound ledger contracts and resume

`candidate_evidence_contract` derives expected revision/count from the
hash-verified manifest, not an arbitrary CLI ledger. Historical accepted
candidate `5a10fc9f...` retains ledger 007 / source count 137. Actual R02 Owner
candidate `63a273d8...` is explicitly bound to applied 008, with no reusable
successful source count because A failed. Other historical manifests lacking a
reviewed contract fail closed instead of guessing. Fixture manifests declare
their own hash-bound protocol; 007 is not globally replaced by 008.

Before/after/child SECURITY and Stage A ledgers are verified against that
contract; unsupported revisions, candidate substitution, failed stages and
cross-revision reuse are rejected. Current R03 manifest declares 008 and an
unverified reusable focused-source count (`null`), not an invented test result.
The current manifest also sets `requiresFullSecurityAC=true`.
CLI resume execution independently compares its expected-ledger option with the
verified plan candidate's contract.

SECURITY reuse is **not eligible for this R03 increment**: snapshot acquisition/
interpretation in the SECURITY harness changes. Required S06-AD-053 condition
"no impact on SECURITY execution or result interpretation" is therefore false.
No exact resume plan is approved; no reuse path is enabled for this candidate.
Failed Stage A can never serve as successful evidence.

## Snapshot discrepancy: what source proves

R02 `verify_audit_preserved(baseline, exact=False)` explicitly called
`audit_snapshot(baseline["maxSequence"])`. The query filters sequence <=866.
Both repeated Lab child `auditAfter` and the SECURITY stage `auditAfter`
serialized this **historical prefix**, not the complete post-run history.
Stage A separately acquired a fresh unfiltered snapshot, observing 915/915,
maximum sequence 980. Snapshot functions acquire fresh connections/rows and
digests; there is no snapshot cache or object reused between processes.

Thus 813/813→915/915 and max 866→980 are not proof that SECURITY produced zero
events or that all 102 appeared between phases. Capability tests execute
committing operations and cleanup intentionally leaves immutable canonical
Audit; successful Lab repeats can grow full history while preserving the old
prefix. Sequence difference 114 need not equal committed rows (102): sequences
can have gaps on rollback. This explains the misleading comparison, **not the
exact attribution of each additional event**. Supplied summaries do not contain
full per-child post snapshots or event-range provenance, so exact attribution
and whether any other inter-phase operation occurred remain unverified.

## Repaired evidence semantics

`scripts/fp005_audit_evidence.py` centralizes the unchanged historical projection,
ordering, string conversion and SHA-256 construction used by Owner snapshots.
No product digest/chain format changes. Snapshot reads now use explicitly
read-only REPEATABLE READ transactions for coherent event/outbox hashes.

SECURITY evidence independently acquires:

- stage `auditBeforeFull`;
- each child's full before and full after;
- each child's original historical-prefix after + explicit upper bound;
- stage full after, separately from historical-prefix after;
- `stageExitSnapshots` full/prefix/preservation views even on Stage A/C failure.

`snapshotSemanticsVersion=2`; new `auditAfter` means full current snapshot.
Historical version-1 records are never rewritten to version 2. Preservation
failure or inability to acquire required exit evidence fails closed, without
replacing the original test exception. Snapshots expose counts/hashes, not rows.

## Read-only Owner reconciliation

`scripts/fp005_reconcile_audit_evidence.py` requires an exact confirmation,
candidate integrity, existing Docker ownership checks, database marker/role,
cluster 7720300443366457382 and ledger 008. A single read-only repeatable-read
transaction recomputes prefix <=866 against reported hashes, prefix <=980, full
current snapshot, and counts/min/max plus outbox count for range (866,980].
No raw event payload/actor/resource/credential output, writes, migration,
provisioning, cleanup or history reset. Prefix mismatch exits nonzero.
The diagnostic establishes preservation/range counts, not causal attribution
to individual historical child runs that lack full snapshots.

## Broader source-contract review

Reviewed H03/H04 capacity/architecture/adapter/evidence/FP004/resume tests and
Owner orchestration for class splits, shared labs, COUNT substring, hardcoded
counts/revisions and snapshot labels. Historical 007 migration predecessor,
historical exhaustion and historical Owner-evidence assertions are intentional
and preserved; 137 is historical evidence protocol, not current test count.
19 FP004 tests and 20/42 SECURITY suites remain explicit protected expectations.
No inferred current PASS count is recorded.

The real inventory also includes two intentionally unhashed self-binding rows;
the resume hash-map previously rejected these before reaching delta checks.
Only those exact two metadata names may omit their hash. Other missing hashes
still reject; exact self-binding exception-set and detached-hash checks remain.

Manifest review additionally found a historical accounting omission:
`tests/fp004/test_persistence_contract.py` was already authorized under
S06-AD-059 in `authorizedChangeReconciliation` with current hash
`b7909f457d7efdabc52cb4af0a0fa793c4dfa32d364d4ba854712c3257e0cabd`,
but lacked a proposedPublication row. R03 adds that unchanged file's direct
binding only; no FP004 source edit/reclassification is performed.
Counts now mean actual proposed rows (modified + untracked/new), direct hash
bindings exclude exactly the two manifest/detached self-binding exceptions;
protected/exclusion sets remain byte-identical. Historical snapshots/counts are
preserved, not rewritten. Thus the proposed/direct delta includes seven new
files plus one restored historical binding, while modified/authorized-tracked
remain 25. This resolves the inherited 24-row versus 25-count discrepancy.

New/extended tests cover isolated fixture negative fields, valid 007 and 008
evidence, wrong before/after, candidate mismatch, failed A, unsupported revisions,
cross-revision plan rejection, precise SQL aggregate controls, AST inheritance,
independent full/prefix snapshots, tampered prefix, failure-stage evidence and
read-only diagnostic source. Tests are authored, **not executed**.

## Minimum safe Owner continuation

```powershell
& 'E:\Enterprise AI Gateway\scripts\fp005_h04_r03_validation.ps1'
```

Ordered: CandidatePreflight → explicit read-only reconciliation → full
RetainedValidation (SECURITY → A → C), stopping at the first native nonzero exit.
No RetainedMigrationPreflight (it expects pre-migration 007), RetainedAdvance,
reapplication, reset or reconstruction. Existing applied 008 is preserved.
Return reconciliation stdout and new stage JSON evidence. Independent final
FP005/FP004/capacity validation remains separately required, not authorized or
reported as executed by this command's completion.

All source-only constraints observed: no Python/tests/Ruff/Foundation/validators/
Docker/PostgreSQL/SQL/migrations/dependency installation/builds were run by the
agent; no staging/commit/push. Source hashing/manifest reconciliation is local
provenance, not operational validation or external attestation.
