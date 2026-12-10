# Slice 06.4 Patch 2 — offline-only handoff

The [barrier source candidate](phase-01-slice-06-4-barrier-report.md) implements the approved
organization-local policy. It is not authorized for database migration or live testing yet.
Keep the original Patch 1 off01/disc01/found01 artifacts and any bound benchmark intact.
Use a stable checkout and existing Windows `.venv-validation`; do not install dependencies.

After an independently reviewed hash-checked Patch 2 installation, run one stage at a time:

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage offline --tag off02
```

Review `docs/slice-06-4-user-offline-off02.json` before proceeding. Require a successful stage,
no failures/errors/skips, `postgresqlTestsExecuted=false`, and all 535 Patch 1 offline IDs.
The expected inventory is 580 offline IDs, not an already demonstrated execution.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage discovery --tag disc02
```

Review `docs/slice-06-4-user-discovery-disc02.json`: expected 776 unique IDs (580 offline +196
PostgreSQL), all 721 Patch 1 IDs retained, zero tests executed. Expected counts must be checked
against actual discovery. Do not execute discovered PostgreSQL tests.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage foundation --tag found02
```

Review `docs/slice-06-4-user-foundation-found02.json`: mandatory JSON Schema and OpenAPI checks,
zero errors/warnings, exit zero. The runner verifies historical evidence, original Patch 1 report
source map and digests, and current source stability. It publishes only complete JSON under fresh
exclusive tags. Stop on failure or any mismatch; preserve outputs and reservations. Do not rerun
with the same tag. Do not manually set PostgreSQL flags or migration guard attributes.

The last user-verified live revision is `s063_001`. A separate reviewed live handoff must implement
preflight against current state, seed projection, restricted migration authorization, rollback/error
handling, preservation comparisons, exact new revision, repeat/verify, fresh fixtures and focused,
full and combined regression. It must not bypass existing evidence or apply old migrations.
No database, Docker, dependency installation or Git write operations are requested in this handoff.
