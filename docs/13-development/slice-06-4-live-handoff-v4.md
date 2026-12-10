# Slice 06.4 — staged live validation handoff (candidate)

Read [report](phase-01-slice-06-4-live-harness-report.md). The previously executed pre01
remains immutable. Use the existing Windows validation interpreter, local NTFS checkout, and
only the existing isolated disposable PostgreSQL container on port 55432. Run serially; no
other workers, tests, migration sessions or edits during a stage. Preserve all prior evidence
and backups. No dependency installation, Git publication or production activation.

## First: offline review only

After the installer dry run and separately reviewed installation, execute:

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage review --tag review01
```

This binds pre01 and all 12 referenced artifact hashes, distinguishes the 210 historical and
212 current source fingerprints, and freshly runs offline 604/604, discovery 803, mandatory
Foundation, benchmark. No live database connection, migration or fixtures. Inspect
`docs/slice-06-4-user-live-review01.json` and the four `-offline`, `-discovery`, `-foundation`,
`-password-benchmark` companion JSON files. Require stage `review`, `passed=true`,
`outcome=stage-verified`, exit 0, `databaseConnected=false`, `snapshotsReused=true`, no tests
PostgreSQL, and all companion digests. All 792 prior IDs retained; 11 new offline tests.
Do not execute the next stage until this evidence has been reviewed.

## Separate migration authorization

The following are supported candidate commands, not blanket authorization. Review each
predecessor independently. Before migration, the architecture owner must explicitly accept
INT-R03 only for the isolated trusted Dispatch adapter, not a production or arbitrary-SQL
security claim. The following flag records this decision; do not use it as a workaround:

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage migrate --tag mig01 --reviewed review01 --authorize-migration --accept-isolated-dispatch-boundary
```

Require s063_001 -> s064_001, preservation of all 26 old tables and sequence, empty new table,
27 total tables, 38 function definitions, 12 capabilities, no new runtime direct table/column
access, owner membership or PUBLIC execution, `migrationCommitOutcome=committed`,
`temporaryMembershipCleanupRequired=false`. No tests or fixtures. The helper compares actual
precommit and postcommit state; any unexpected RLS expression or catalog difference stops.
A report with unconfirmed commit or cleanup-required status is a stop, not permission to retry.
Never force the migration guard or modify either applied migration.

## Subsequent separate stages

The following commands are deliberately listed in dependency order. Do not run as a batch.
Use fresh tags and review each output before the next authorization. The first independent
Verify and Repeat must match mig01 exactly. The repeat is a ledger-guided no-op, not a second
execution of the DDL body.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage verify-migration --tag ver01 --reviewed mig01 --authorize-read-only
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage repeat-before --tag rep01 --reviewed ver01 --authorize-migration
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage verify-before --tag ver02 --reviewed rep01 --authorize-read-only
```

Only after separately reviewing ver02, authorize synthetic fixture creation and regression:

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage integrity --tag int01 --reviewed ver02 --authorize-fixtures
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage audit --tag audit01 --reviewed int01 --authorize-fixtures
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage postgresql --tag pg01 --reviewed audit01 --authorize-fixtures
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage combined --tag all01 --reviewed pg01 --authorize-fixtures
```

Expected exact counts: 19 Integrity, 66 Audit (19 Integrity + 47 prior Audit/Lease), 199 PostgreSQL,
803 Combined. Each requires zero failures/errors/skips and current source binding. Combined
must additionally pass mandatory Foundation and publish its benchmark. These are expected
populations, not execution evidence. Historical test suites may reset their authorized synthetic
fixtures, and new retained corrupted fixtures are limited to fresh synthetic scopes. Do not
clean up or repair records to make tests pass. The run-counter is incremented only by an
explicitly authorized fixture stage. All scopes remain non-production.

After successful Combined review:

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage capture-after --tag capafter01 --reviewed all01 --authorize-read-only
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage repeat-after --tag rep02 --reviewed capafter01 --authorize-migration
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_migration.py --stage verify-after --tag ver03 --reviewed rep02 --authorize-read-only
```

Final snapshots must match the post-regression capture exactly, not pre-regression row counts.
All stage reports are `docs/slice-06-4-user-live-<tag>.json`, with `-tests.json` for test stages
and additional Foundation/benchmark companions for Combined. The harness stores predecessor
hashes, source bindings, full before/after states, and companion digests. No general recovery
bypass is provided. If a stage fails, preserve every output and reservation, do not reuse tags,
stop further DB operations and review the sanitized stage report. Do not output connection
configuration, credentials or raw exception messages. All stages must be independently reviewed;
no isolated acceptance or publication is automatic.
