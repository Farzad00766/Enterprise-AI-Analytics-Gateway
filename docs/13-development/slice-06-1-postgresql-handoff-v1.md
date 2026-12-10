# Slice06.1 user database handoff v1 — read-only stage only

**PARTIALLY REMEDIATED — NOT READY FOR MIGRATION.** The previous Slice06 READY handoff is
superseded by the [remediation report](phase-01-slice-06-1-report.md). This is deliberately
not presented as the requested complete provisioning/migration procedure: that work remains
unfinished. The unapplied candidate's source guard rejects upgrade before acquiring a bind.

## Stage 1 — Preflight (independent user invocation)

From `E:\Enterprise AI Gateway`, after reviewing the source and local target:

```powershell
& .\.venv-validation\Scripts\python.exe scripts/preflight_slice061.py --tag review01
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; stop and inspect evidence.' }
```

This command was **not executed by the agent**. It uses the existing private `migrator`
connection, verifies loopback/test-marker identity and uses a read-only transaction. It expects
`s051_001`, no audit schema/roles/config entry, and records only safe revision/role attributes,
object presence and retained Organization/Workspace counts. It writes a fresh exclusive-create
`docs/slice-06-1-user-review01-preflight.json`. Counts alone do not prove row-content preservation.
It never prints DSNs, passwords, SQL parameters or raw exceptions. Failure stops with nonzero
exit. Do not overwrite evidence; choose a fresh tag for a separately reviewed retry.

Inspect the saved evidence independently. A passing preflight neither authorizes mutation nor
transitions to another stage. There are no paste-ahead confirmation prompts or chained stages.

## Stage 2 — Provisioning/Migration: BLOCKED

No executable audit provisioning mechanism is supplied yet. Do not manually create roles or
adapt `provision_slice051.py`: it invokes Docker and does not establish this candidate's complete
capability path. No new credential is generated, existing config entry changed, or credential
rotated. Required work: exact restricted owners/runtime capabilities, local-only audit credential
creation with private config preservation, temporary ownership-transfer grant/revoke, before/after
data/privilege snapshots, migration/repeat preservation and fail-stop evidence handling.

## Stage 3 — Post-migration verification: BLOCKED

Requires a completed stage 2, reviewed evidence and a separately invoked verifier for revision,
objects, least privileges, memberships and preserved existing/new audit data. No command is
invented for a verifier that has not been implemented. Do not remove the migration source guard.

## Stage 4 — Integration: BLOCKED

The original seven authored audit tests retain their IDs, but their cleanup and atomicity harness
are not safe/complete. They delete all audit rows under runtime and do not test a real mutation
triplet. No fixture cleanup is authorized. Do not grant runtime DELETE or truncate audit tables.
Required replacement cleanup must identify only explicitly authorized disposable fixture rows,
preserve retained Organization/Workspace rows and meaningful audit data, and require separate
operator authorization before fixture mutation. New exact-capability/concurrency/fencing/state
tests and safe expected-rejection diagnostics are still needed.

## Stage 5 — Regression: BLOCKED

After stages 2–4 are implemented, tested offline and separately reviewed, a new versioned
handoff must provide focused, all-PostgreSQL, combined and Foundation commands with fresh tags,
explicit fixture authorization, evidence review and fail-stop behavior at every stage.
Current discovery is 583 unique IDs: 443 offline + 140 PostgreSQL. Only the offline population
was executed by the agent. Do not count discovery as database passes.

No Docker, reset, volume deletion, Git publication, production activation or Secret Management
work is authorized by this document. VAL-017 and other open validation issues remain Open.
