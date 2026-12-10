# Slice 06.4 — Partial-remediation offline handoff

The candidate is not yet ready for live PostgreSQL execution. This handoff deliberately permits
only user-operated offline validation while the architecture decision about chain-dependent
delivery remains unresolved. [Implementation report](phase-01-slice-06-4-report.md)

Use the source overlay's separate hash-checked apply helper. Keep the existing `.env.example`,
private connection files, installed validation environment, Docker and database state unchanged.
Run from the root of the local Windows checkout. No dependency installation is needed for the
previously validated environment. Each stage uses a fresh tag and creates complete JSON through
the accepted Slice 06.3 reservation/publication helper. Stop on any nonzero exit; do not overwrite
failed evidence. The runner has no live database option and clears inherited database opt-ins
before test discovery/execution. The historical password benchmark is redirected to scratch.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage offline --tag off01
```

Expected source-inventory population: 535 offline IDs (510 existing and 25 added). Actual
counts must be established by the runner. `passed=true`, `postgresqlTestsExecuted=false`,
no missing historical identifiers, failures, errors or skips. Review
`docs/slice-06-4-user-offline-off01.json` before the next stage.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage discovery --tag disc01
```

Expected source inventory: 721 unique IDs (535 offline + 186 PostgreSQL), no execution in
discovery and all 690 historical IDs retained. This is not a new PostgreSQL result. Review
`docs/slice-06-4-user-discovery-disc01.json`.

```powershell
& .\.venv-validation\Scripts\python.exe -B scripts/run_slice064_offline.py --stage foundation --tag fnd01
```

The strict Foundation command requires JSON Schema and OpenAPI. Its output is a non-JSON scratch
file until complete; the stage publishes a separate valid JSON record with source fingerprints.
Review `docs/slice-06-4-user-foundation-fnd01.json`, requiring exit 0 and zero errors/warnings.

Do not run the older Slice 06.3 PostgreSQL or recovery stages after source changes; their source
binding is intentionally strict. Do not manually set PostgreSQL or fixture opt-in variables.
A new reviewed live handoff will be necessary. The six prepared integration tests are discovery
only in this assignment. The next live preflight must re-establish the actual database state,
including the expected `s063_001` revision, 26-table snapshot, 34 function definitions and
historical security projection. No migration is necessary for the current partial triage source;
no database change is authorized by this handoff. AUD-INTEGRITY-002 and VAL-017 stay Open.
