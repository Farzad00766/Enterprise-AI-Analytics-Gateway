# Slice 06.4 Patch 3 — offline validation and read-only preflight

Read [hardening report](phase-01-slice-06-4-hardening-report.md) first. Use the existing Windows
`.venv-validation`, stable local repository and previously verified isolated configuration.
Review the new hash-checked installer dry run before applying. Preserve the installer backup,
all historical evidence including `off02`, `disc02`, `found02` and their companions. Never reuse
a failed or completed evidence tag. Do not run stages concurrently.

## Offline stages (separate reviewed decisions)

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage offline --tag off03
```

Require 593/593 passes, 13 new offline IDs, all 580 previous offline IDs, zero failures/errors/skips,
`postgresqlTestsExecuted=false`. Inspect `docs/slice-06-4-user-offline-off03.json` and its bound
password benchmark. Stop on any mismatch.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage discovery --tag disc03
```

Require 792 unique IDs, all 776 previous IDs, 16 new IDs, 199 PostgreSQL IDs discovered only,
zero tests executed. Inspect `docs/slice-06-4-user-discovery-disc03.json`.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage foundation --tag found03
```

Inspect `docs/slice-06-4-user-foundation-found03.json`. Require exit codes zero, mandatory
JSON Schema and OpenAPI validation, zero errors and warnings. Review all three records before
separately authorizing the read-only preflight. These commands do not execute PostgreSQL tests.

## Read-only preflight (not yet user-authorized)

The following supported command requires a separate review of the preceding actual offline
outputs, a fresh `pre01` preflight tag, and the existing disposable database target. It will refuse
missing, failed, stale, source-mismatched or unbound evidence. Do not execute it until separately
reviewed.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_preflight.py --tag pre01 --offline off03 --discovery disc03 --foundation found03 --authorize-read-only
```

Review `docs/slice-06-4-user-preflight-pre01.json`. Expected `passed=true`,
`outcome=read-only-preflight-verified`, revision `s063_001`, no tests/migration/fixtures,
identical `before` and `after`, and expected seed projection. The old recorded snapshot has
26 tables, 34 functions, sequence `[6359, true]` and boundary SHA-256
`369e82f485ce4382675b8e183572fc8d475922162c0ad90abd6ffffa9eb86b21`. Do not assume live
state without a successful actual run. If it differs, preserve the failure evidence and review.
No migration or test execution command is supported here. The exact-target migration and
post-change validation workflow remain a separate required deliverable.
