# Slice06 user PostgreSQL validation — version 1

User-operated only. No migration/provisioning is performed by the coding agent. Existing
last-confirmed revision is s051_001; the candidate `s06_001` adds an owned `audit` schema
(additive) and must preserve all prior data. No Docker start/reset, volume deletion, credential
rotation, grant expansion or downgrade is authorized. Keep `.slice02-test/connections.json` private.

## Safety and preflight

Review the disposable loopback target and the existing private connection configuration locally
without exporting it. Fixtures TRUNCATE only the new `audit.events`/`audit.outbox` plus the existing
documented synthetic Identity/Governance/coordination tables; existing Organization/Workspace rows
are retained. Confirm disposable cleanup scope before proceeding. A marker alone is not permission
to destroy data.

## Provisioning (roles + migration), user-executed

1. Verify marker/roles/revision read-only (reuse `scripts/diagnose_slice051.py`), then create the
   four audit roles as NOLOGIN/NOINHERIT/NOBYPASSRLS (plus `eaag_s06_audit` LOGIN) following the
   existing `provision_slice051.py` role pattern, add the private `audit` connection entry, and run
   the forward migration to `s06_001`. Repeat provisioning must be idempotent and preserve data.
2. Evidence: fresh `docs/slice-06-user-migration-results.json` (s051_001 → s06_001,
   existingDataPreserved=true) and `docs/slice-06-user-repeat-migration-results.json`
   (s06_001 → s06_001).

## Focused integration (7 tests), then full regression

```powershell
& .\.venv-validation\Scripts\python.exe scripts/run_slice06_tests.py --suite integration --postgresql --output docs/slice-06-user-integration-results.json
& .\.venv-validation\Scripts\python.exe scripts/run_slice06_tests.py --suite postgresql --postgresql --output docs/slice-06-user-postgresql-results.json
& .\.venv-validation\Scripts\python.exe scripts/run_slice06_tests.py --suite all --postgresql --output docs/slice-06-user-all-results.json
& .\.venv-validation\Scripts\python.exe scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/slice-06-user-foundation-results.json
```

Expected discovery: 140 PostgreSQL (133 historical +7 audit), 428 offline, 568 combined. Require
all509 published identifiers retained, zero unexpected failures/errors/skips, and Foundation
passed with no errors/warnings. Preserve failed reports and use fresh tags on retry; every nonzero
exit stops later steps. Reports reuse allowlisted diagnostics and withhold raw tracebacks, driver
parameters, session bindings and credentials.

These commands have **not** been run by the coding agent. Passing does not close VAL-017 or
activate production; it provides real-persistence evidence for the authored candidate subset.
