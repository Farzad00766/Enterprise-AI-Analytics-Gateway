# Slice 07.2.2 owner-operated PostgreSQL handoff

**Independent source review is required before any live stage is authorized.**

The candidate was never applied during this assignment. The expected initial state is the
accepted `s064_001` PostgreSQL 17 loopback fixture, with the exact accepted `ver03` capture.
The [reviewed privilege delta](slice-07-2-1-migration-and-privileges.md) applies to `s072_001`.
Use an exclusive validation window. Approve each stage independently. The following commands
are separate operations, with fresh tags for each new attempt.

```powershell
function Invoke-0722 {
    & .\.venv-validation\Scripts\python.exe -B scripts/run_slice072_handoff.py @args
    if ($LASTEXITCODE -ne 0) { throw 'Slice 07.2.2 stage failed. Preserve evidence and stop.' }
}

Invoke-0722 --stage review --tag v722-review --authorize-review --offline-tag candidate02 --quality-tag candidate02 --foundation-tag candidate02
Invoke-0722 --stage preflight --tag v722-pre --previous v722-review --authorize-read-only
Invoke-0722 --stage verify-before --tag v722-before --previous v722-pre --authorize-read-only
Invoke-0722 --stage migrate --tag v722-migrate --previous v722-before --authorize-migration
Invoke-0722 --stage verify --tag v722-verify --previous v722-migrate --authorize-read-only
Invoke-0722 --stage ledger-noop --tag v722-noop --previous v722-verify --authorize-migration
Invoke-0722 --stage attribution --tag v722-attr --previous v722-noop --authorize-read-only --authorize-fixtures
Invoke-0722 --stage secret --tag v722-secret --previous v722-attr --authorize-read-only --authorize-fixtures
Invoke-0722 --stage audit-policy --tag v722-audit --previous v722-secret --authorize-read-only --authorize-fixtures
Invoke-0722 --stage postgresql --tag v722-pg --previous v722-audit --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild
Invoke-0722 --stage combined --tag v722-all --previous v722-pg --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild
Invoke-0722 --stage capture --tag v722-capture --previous v722-all --authorize-read-only
Invoke-0722 --stage ledger-final --tag v722-finalnoop --previous v722-capture --authorize-migration
Invoke-0722 --stage verify-after --tag v722-after --previous v722-finalnoop --authorize-read-only
Invoke-0722 --stage preservation --tag v722-preserve --previous v722-after --authorize-read-only
Invoke-0722 --stage closeout --tag v722-close --previous v722-preserve --authorize-review
```

| Stage | Expected independent evidence |
|---|---|
| Review | Exact offline populations and successful report/companion hashes, bound to candidate sources. |
| Preflight and verify before | Exact `ver03` scope, schema, privileges, sequence and snapshots. Independent read reproduces the preflight commitments. |
| Migrate and verify | One transaction from `s064_001` to `s072_001`. Three temporary SET-only memberships are revoked and verified. Only the reviewed catalog delta is allowed. Old-column row commitments and sequence remain identical. Every historical actor column is NULL. |
| Ledger no-op | The verified target ledger permits an Alembic repeat with no revision body execution. Compare complete captures before, during and after the repeat. |
| Focused attribution and Secret Broker | Only the reviewed suites in fresh `secret72-` or derived synthetic scopes. Assert exact identifiers, no skips and successful restricted capability behavior. |
| Audit/policy, PostgreSQL, combined | Same exact source and catalog gates. Complete regressions authorize the reviewed legacy fixture rebuilds explicitly. Existing empty fixture tables must be empty and the five-row synthetic intent endpoint and installation singleton must match the reviewed posture. |
| Capture, final no-op and verify after | Independent catalog, sequence, and compatible row commitments. A distinct old/new catalog digest records the deliberate security change. |
| Preservation and closeout | Exact row-hash multiset containment, with the reviewed five-row synthetic Audit intent rebuild disclosed separately. Closeout has no database operation and grants no acceptance. |

Stop on an authorization mismatch, repository or predecessor fingerprint mismatch, unexpected
test identifier or outcome, wrong role, database drift, unexplained row mutation or temporary
membership cleanup uncertainty. Evidence is written exclusively as complete JSON under
`docs/slice-07-2-2-live-<tag>.json`; preserve failed attempts. Do not retry an uncertain DDL
commit, reset fixtures, downgrade, or remove integrity blocks. A failed membership cleanup
requires explicit owner recovery. Historical `audit.events` comparisons omit only the four
new actor fields and verify legacy NULLs independently.

## Fixture observations

The runner applies the [exact stage opt-in matrix](phase-01-slice-07-2-2-report.md#fixture-opt-ins)
before discovery, rejects unexpected IDs and discovery skips, and restores stage
environment overrides. The owner supplies consent through the runner arguments.

Each fixture stage verifies the exact predecessor after-state and the migration
baseline with its own read-only capture. It takes a fresh read-only capture after
a started test run, independently of the test outcome. It records completed or
unavailable observation, test results when available, and preservation checks.
The after-state is the next stage's expected predecessor. An after-state from a
failed attempt is evidence for review only. No automated retry or recovery is
authorized by a failed stage. These observations establish preservation at their
observation points.

The sole historical row subset exception is the expressly authorized synthetic
five-row rebuild of `s04_test.audit_intents` during PostgreSQL and combined stages.
The installation singleton must match the accepted endpoint. The audit event
preservation checks also hash complete v1alpha2 rows, including actor fields.
An uncertain migration commit is reported separately from an executed or
unexecuted migration. Temporary migration-role cleanup requires independent
confirmation before any advancement.

## Candidate PostgreSQL identifiers

All IDs below share the prefix `test_secret_attribution_postgresql.SecretAttributionPostgresTests.`
The four preceding Slice 07.1 capability tests remain in the full population.

| Test method | Invariant |
|---|---|
| `test_organization_versioned_append_and_readback` | Exact organization and actor data plus digest survive independent relational readback. |
| `test_workspace_versioned_append_requires_owned_workspace` | Unknown, then owned, then foreign Workspace behavior through the actual ownership capability. |
| `test_conflicting_duplicate_rejected_and_equivalent_replay_idempotent` | Exact retry succeeds once and conflicting reuse fails. |
| `test_mixed_version_chain_is_consistent` | Legacy Organization and v2 Workspace events form one chain, preserve attribution, deliver and acknowledge in order through the integrity-aware worker. |
| `test_existing_roles_do_not_gain_direct_audit_table_access` | Existing append role has no direct event or block-table access. |
| `test_workspace_ownership_capability_is_narrow_and_public_revoked` | Reader and PUBLIC cannot execute Workspace ownership capability. |
| `test_committed_latch_wins_independent_protected_admission_race` | Separate appender waits on the scoped advisory lock and sees the winning committed block. A different organization remains clear. |
| `test_broker_confirmation_visible_before_protected_use` | Real isolated policy and broker confirm durable intent from the reader before the synthetic provider is invoked. |
| `test_broker_readback_failure_has_zero_provider_calls` | Missing independent confirmation denies even the provider probe. |
| `test_broker_final_durable_block_denies_and_never_reactivates` | A new durable block wins after confirmed intent. Provider remains untouched and the handle remains consumed. |
| `test_broker_revocation_during_admission_and_policy_audit_outage` | Local protective revocation wins with failed policy Audit recording and blocks synthetic use. |
