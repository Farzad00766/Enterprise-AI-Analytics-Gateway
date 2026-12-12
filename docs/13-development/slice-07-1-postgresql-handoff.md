# Slice 07.1 owner-operated PostgreSQL handoff

Expected revision `s064_001`. This is a no-migration exercise for the existing organization Audit capabilities. It cannot certify dual-actor secret admission or a workspace provider operation. The owner operates every PostgreSQL stage. Existing appender and reader roles retain their exact privileges. The focused Secret Audit fixtures never acquire a dispatcher credential. The reviewed legacy Audit regression still exercises its existing restricted dispatcher identity separately.

## Commands

Run in the repository with the existing validation environment. Replace the three reviewed offline tags if a newer successful evidence set was selected. Use fresh live tags for a separate attempt. The wrapper throws as soon as a stage fails.

```powershell
function Invoke-Secret071Stage {
    & .\.venv-validation\Scripts\python.exe -B scripts/run_slice071_handoff.py @args
    if ($LASTEXITCODE -ne 0) { throw 'Slice 07.1 validation stopped. Preserve the stage evidence.' }
}

Invoke-Secret071Stage --stage review --tag sec071-review --authorize-review --offline-tag candidate02 --quality-tag candidate02 --foundation-tag closeout01
Invoke-Secret071Stage --stage preflight --tag sec071-pre --previous sec071-review --authorize-read-only
Invoke-Secret071Stage --stage verify-before --tag sec071-before --previous sec071-pre --authorize-read-only
Invoke-Secret071Stage --stage focused --tag sec071-focus --previous sec071-before --authorize-read-only --authorize-fixtures
Invoke-Secret071Stage --stage audit-policy --tag sec071-audit --previous sec071-focus --authorize-read-only --authorize-fixtures
Invoke-Secret071Stage --stage postgresql --tag sec071-pg --previous sec071-audit --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild
Invoke-Secret071Stage --stage combined --tag sec071-all --previous sec071-pg --authorize-read-only --authorize-fixtures --authorize-legacy-fixture-rebuild
Invoke-Secret071Stage --stage capture --tag sec071-capture --previous sec071-all --authorize-read-only
Invoke-Secret071Stage --stage verify-after --tag sec071-after --previous sec071-capture --authorize-read-only
Invoke-Secret071Stage --stage preservation --tag sec071-preserve --previous sec071-after --authorize-read-only
Invoke-Secret071Stage --stage closeout --tag sec071-close --previous sec071-preserve --authorize-review
```

Authorize each command independently. The final two fixture runs include older tests that truncate owned test tables and rebuild the synthetic installation singleton. The legacy fixture flag is required even if earlier stages succeeded. It authorizes only the documented fixture-only effects. Stop if that authorization is unavailable or if any reviewed empty table now contains rows. The runner must see the accepted five-row `s04_test.audit_intents` population and the accepted installation singleton before running those stages. No user-data reset or cleanup is offered. A different live database state requires a separate reviewed baseline and preservation plan.

## Stage gates

| Stage | Required evidence and expected result |
|---|---|
| Offline review | Three successful, source-matching offline, Foundation and quality reports with the exact discovered test populations. No database access. |
| Preflight | Exact approved environment, PostgreSQL 17, `s064_001`, accepted table and Audit privilege projection, and accepted Slice 06.4 `ver03` snapshot. Capture bounded row commitments in a read-only repeatable-read transaction. |
| Verify before | Independent catalog, snapshot and row commitment read must equal preflight. |
| Focused | Check preserved prior rows and privilege projection before running the four new tests in fresh `secret71-` scopes. Confirm organization append and separate readback, rollback invisibility, outbox creation, role restrictions, and rejection of unsupported attribution. |
| Audit and policy | Check preserved prior rows and exact privilege projection; run reviewed existing Audit, lease and policy tests. Do not select or mutate historical Audit fixture organizations. |
| PostgreSQL and combined | Match exact reviewed identifiers. Require separately reviewed legacy fixture rebuilds, a clean result, unchanged privilege projection, and fresh run namespaces. |
| Capture and verify after | Compare independent repeatable-read snapshots including catalog and privileges, revision, Audit sequence, and all row commitments. |
| Preservation | Compare the exact historical row-hash multiset for each table. Entire canonical rows include their identities. Report any missing or changed row. The only approved exception to verify separately is the five-row synthetic Audit intent rebuild. The installation singleton still must reproduce the accepted endpoint. |
| Closeout | Bind and review all predecessors. Record only organization Audit capability evidence. Workspace and dual-actor durable admission remain blocked. |

Each stage uses a fresh `docs/slice-07-1-live-<tag>.json` and binds its reviewed predecessor by SHA-256. A skip, unexpected test population, schema/privilege change, fingerprint mismatch, unsettled fixture or unreviewed digest change is a stop condition. Row commitments are taken from the accepted catalog in read-only transactions and contain no row contents. They establish endpoint preservation, with no claim about transient fixture rebuilds or actions taken between captures. No migration or ledger mutation is part of this sequence. The isolated file interlock guards one checkout. Run stages serially against an exclusive validation window.
