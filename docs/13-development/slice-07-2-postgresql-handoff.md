# Slice 07.2 owner-operated PostgreSQL handoff

Candidate migration `s072_001` after applied `s064_001`. **Not executed.** The owner operates every
live stage; each command is a separate reviewed authorization, and the wrapper stops on nonzero
exit. No automatic progression, no default migration path, no reset, rotation, broad grants or
legacy fixture rebuild without explicit authorization. Expected target environment: the already
running disposable loopback PostgreSQL 17 database with the accepted Slice 06.4 `ver03` snapshot.

## Stage authorization model

`--authorize-review`, `--authorize-read-only`, `--authorize-migration`, `--authorize-fixtures` and
`--authorize-legacy-fixture-rebuild` are distinct and independently required. A successful earlier
stage never authorizes a later stage. Read-only stages never invoke migration execution.

## Stage sequence

```powershell
function Invoke-Secret072Stage {
    & .\.venv-validation\Scripts\python.exe -B scripts/run_slice072_handoff.py @args
    if ($LASTEXITCODE -ne 0) { throw 'Slice 07.2 validation stopped. Preserve the stage evidence.' }
}

Invoke-Secret072Stage --stage review        --tag sec072-review     --authorize-review --offline-tag candidate01
Invoke-Secret072Stage --stage preflight     --tag sec072-pre        --previous sec072-review  --authorize-read-only
Invoke-Secret072Stage --stage verify-before --tag sec072-before     --previous sec072-pre     --authorize-read-only
Invoke-Secret072Stage --stage migrate       --tag sec072-mig        --previous sec072-before  --authorize-migration
Invoke-Secret072Stage --stage verify        --tag sec072-verify     --previous sec072-mig     --authorize-read-only
Invoke-Secret072Stage --stage ledger-noop   --tag sec072-noop       --previous sec072-verify  --authorize-migration
Invoke-Secret072Stage --stage attribution   --tag sec072-attrib     --previous sec072-noop    --authorize-fixtures
Invoke-Secret072Stage --stage secret        --tag sec072-secret     --previous sec072-attrib  --authorize-fixtures
Invoke-Secret072Stage --stage audit-policy  --tag sec072-audit      --previous sec072-secret  --authorize-fixtures
Invoke-Secret072Stage --stage postgresql    --tag sec072-pg         --previous sec072-audit   --authorize-fixtures --authorize-legacy-fixture-rebuild
Invoke-Secret072Stage --stage combined      --tag sec072-all        --previous sec072-pg      --authorize-fixtures --authorize-legacy-fixture-rebuild
Invoke-Secret072Stage --stage capture       --tag sec072-capture    --previous sec072-all     --authorize-read-only
Invoke-Secret072Stage --stage ledger-final  --tag sec072-finalnoop  --previous sec072-capture --authorize-migration
Invoke-Secret072Stage --stage verify-after  --tag sec072-after      --previous sec072-finalnoop --authorize-read-only
Invoke-Secret072Stage --stage preservation  --tag sec072-preserve   --previous sec072-after   --authorize-read-only
Invoke-Secret072Stage --stage closeout      --tag sec072-close      --previous sec072-preserve --authorize-review
```

## Stage gates

| Stage | Required evidence / expected result |
|---|---|
| review | Source-bound offline/Foundation/quality reports with exact populations; no database access |
| preflight | `s064_001`, PostgreSQL 17, accepted catalog/privilege/row-commitment projection |
| verify-before | Independent read-only read equals preflight |
| migrate | `s064_001 → s072_001`; only the documented column/capability delta; unchanged data/sequence/security digest |
| verify | Live function bodies match candidate SQL; no widened grants; historical rows intact |
| ledger-noop | Repeat migration is a ledger no-op; no candidate SQL re-executed |
| attribution | Six new owner-only tests in fresh `secret72-` scopes; versioned/Workspace/dual-actor/digest/ownership behavior |
| secret | Durable positive and negative Secret Broker paths against real capabilities |
| audit-policy | Existing Audit, lease, integrity, requester-authority and Policy Engine regression |
| postgresql / combined | Exact reviewed identifier populations; legacy fixture rebuild separately authorized |
| capture / ledger-final / verify-after | Independent snapshots, revision, sequences, row commitments |
| preservation | Exact historical row-hash multiset per table; only approved fixture exceptions verified separately |
| closeout | Bind all predecessors; factual acceptance package |

Each stage writes a fresh `docs/slice-07-2-live-<tag>.json` bound to its reviewed predecessor by
SHA-256. A skip, unexpected population, schema/privilege change, fingerprint mismatch, unsettled
fixture or unreviewed digest change is a stop condition.

## Stop conditions and recovery

- **Reproduction of any blocker** (migration, privilege, data, source, or SQLSTATE): preserve
  evidence and private pending/backup state; do not silently retry or bypass guards.
- **Migration failure or ambiguous commit:** forward-only recovery after state review; no downgrade
  (downgrade is denied), no reset, no credential rotation, no applied-migration edit.
- **Workspace ownership verification failure:** confirm the exact `(organization, workspace)` fact
  and the migrator's read access; do not grant broad Organization table access.
- **Integrity admission blocked:** investigate the existing `audit.integrity_blocks` row; do not
  clear, repair or bypass the latch.

VAL-017 remains Open; P1-011/P1-012 Partial; INT-R03 unresolved; Gate A Blocked; production
Disabled. No Git staging/commit/push is part of this handoff.
