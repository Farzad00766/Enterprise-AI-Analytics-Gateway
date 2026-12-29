# IAM-P01-H08/012 — PowerShell Output Contract Remediation

Status: **IAM-P01-H08-012_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Owner runtime validation (Docker, live PostgreSQL, migrations, runtime/HTTP/
browser, cleanup) remains mandatory and **was not executed**. H08/012 is the
task identifier; the database revision remains `acc01_008`.

## 1. Authoritative H08/011 evidence and preservation

Failed H08/011 candidate SHA-256:
`db9c96335b7061a66af9bba1df6bb40590eea87d8fb6724bd2542947d4b48666`.
Cycle report `iam-p01-h08-cycle-50b81927dcab47f0a4cb147f32b91243` records
SourceIntegrity, Preservation, Application, Boundaries, Contracts, MemoryHTTP,
Domain, Console, AuthorizationContracts, Preflight, Prepare and
AuthorizationCatalog all exit **0**, status `failed` with `runDirectory`
`nexus-val-40fd9436803d477bb6a26df99d36661d`; no runtime stage was reached.
Preserved run root:
`C:\OwnerProtected\IAM-P01-H08-011-c36cff735003402cb2a74657fb009dc7`.
`authorization-catalog-diagnostics.json` in that preserved run has SHA-256
`4fea4b3552e24c9504669d7ac99d2dbfc159e857c215894144b7fee7fdfc0e75`
(matches the reported value). Its single attempt has `attemptIndex: 1`,
`status: "passed"`, `failedCheck: null`, with the full completed inventory
including binding, attestation, envelope, 48 ACL checks, 5 policy checks,
42 function-edge checks and all installed-body checks. The two H08/010
session-projection grants are present and verified. Only the non-secret report,
diagnostics JSON and authorization-catalog stderr were read; no credential or
database content was accessed.

Historical preservation performed before any H08/012 edit:
- `docs/acc01-iam-p01-h08-011-source-delta.json` — failed H08/011 manifest
  (`db9c9633…`, bytes 23109)
- `docs/source-snapshots/iam-p01-h08-011/scripts/iam-p01-isolated-owner.ps1`
  (`0e1ec9b0f52b2ac2c13cb018dc02ab618443b7e31f11b164816e5fd8a57bca7a`)
- `docs/source-snapshots/iam-p01-h08-011/scripts/iam-p01-h08-owner.ps1`
  (`9ef2d97b0ca0baee29fc55004a02685eb9de0b29aa0e62b5643f080c0cf6bbf1`)
- `docs/source-snapshots/iam-p01-h08-011/scripts/iam_p01_permission_successor.py`
  (`641eaf689d9981bbb2faeedc08e745dfb174781b4425a5302c8f78dec0c4e59a`)
- `docs/source-snapshots/iam-p01-h08-011/tests/identity/test_iam_p01_h08_010.py`
  (`28a4ee1ae54b28292fd8cb7059f99ae08f5a4a9f8aa152f285f77de33b9eccfc`)

H08/008–010 manifests/snapshots, the preserved H08/011 run/evidence, and all old
diagnostic snapshots were left untouched. The failed H08/011 run
`nexus-val-40fd9436803d477bb6a26df99d36661d` is now in
`PRESERVED_RUNS` in `scripts/iam_p01_permission_successor.py` and is denied by
both successor ports and the isolated owner before Docker/SQL actions (regression
included). No cleanup, recovery, retry, continuation or target access was done.

New offline evidence is stored separately at:
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-012-offline-7c2f1d9a4b6e4f2e9a3c5d8f0b1e2a4c`.

## 2. Confirmed root cause and exact stream propagation chain

**H08-012-RCA-001 — confirmed source/evidence defect.**

`scripts/iam-p01-isolated-owner.ps1` (stage `AuthorizationCatalog`) executed
the Python validator, which prints exactly one JSON success document to stdout,
then printed the H08/010 diagnostic message with:

```powershell
Write-Host ('AuthorizationCatalog diagnostics: ' + $catalogDiagnostics +
    ' sha256=' + ...)
```

`Write-Host` writes to PowerShell's host/information output. When the isolated
wrapper itself runs as a child `pwsh -NoProfile -File` process (launched by
`Invoke-Native` in `scripts/iam-p01-h08-owner.ps1`), its host output is written
to the child process's standard output when redirected. The parent's
`Invoke-Native` used:

```powershell
$output = @(& $pwsh -NoProfile -File $isolated @Command 2>&1)
```

which merged the child's stdout and stderr and captured every line as strings,
including the appended human diagnostic line. The success document's stdout was
therefore JSON followed by `AuthorizationCatalog diagnostics: <path> sha256=<hash>`.
At the orchestrator's `($authorization.Output -join "`n") | ConvertFrom-Json`
(`scripts/iam-p01-h08-owner.ps1:212` in H08/011), `ConvertFrom-Json` rejected
the trailing diagnostic text as:

`Conversion from JSON failed with error: Additional text encountered after
finished reading JSON content: A. Path '', line 1463, position 0.`

The leading `A` is the first character of `AuthorizationCatalog`. The isolated
AuthorizationCatalog exit was 0; the defect is entirely output-stream
contamination, not an authorization, catalog or migration failure. The prior
"console stream only" assumption in the comment was wrong for nested `pwsh`.

## 3. Offline reproduction (before remediation)

Baseline artifacts in the offline evidence directory:
`synthetic-h08-011-child.ps1`, `baseline-capture.ps1`,
`baseline-reproduction.stdout.json`, `baseline-reproduction.stderr.txt`.
The synthetic child emits a multiline synthetic JSON success document on stdout
followed by the same `Write-Host` diagnostic line; the baseline capture executes
the exact pre-remediation `@(& $pwsh ... 2>&1)` + `($output -join "`n") |
ConvertFrom-Json` expression. Result (exit 0 script, parsed false):

```json
{"childExitCode":0,"capturedLineCount":6,"parsed":false,"parseError":"Conversion from JSON failed with error: Additional text encountered after finished reading JSON content: A. Path '', line 6, position 0.","lastCapturedLine":"AuthorizationCatalog diagnostics: C:\\synthetic\\authorization-catalog-diagnostics.json sha256=0000..."}
```

This reproduces the exact error class/message and the exact contamination line;
the Owner run's line 1463 is the same trailing content after the full pretty
printed document. No live database was needed.

## 4. Minimal remediation

### 4.1 New shared helper: `scripts/iam-p01-output-contract.ps1`

- `Invoke-IsolatedOwnerCapture`: starts `pwsh -NoProfile -File <script> <args>`
  with `ProcessStartInfo`, `UseShellExecute=false`, redirected UTF-8 stdout and
  stderr, incremental `ArgumentList` (safe paths/arguments), and async reads to
  avoid deadlocks. Returns `Code` (authoritative `ExitCode`), raw
  `StandardOutput`, raw `StandardError`, and stdout line view `Output`. Child
  streams are never merged.
- `ConvertFrom-SingleJsonDocument`: fails closed on empty output; first validates
  the complete text with `System.Text.Json.JsonDocument.Parse` using comments
  disallowed and trailing commas disallowed (so malformed JSON, multiple
  documents, trailing content/comments/commas are rejected), requires the root
  to be a JSON object, then returns `ConvertFrom-Json -ErrorAction Stop` of the
  exact text. There is no stripping, first-object extraction, line filtering or
  exception swallowing.
- `Assert-AuthorizationCatalogSuccessDocument`: carries all original H08/010
  success-document predicates unchanged (schemaVersion, passed, readOnly,
  productionAllowed, revision acc01_008, catalogEnvelopeVerified,
  installedBodiesMatchPinnedSource, diagnosticsFile, 64-hex body-set hash,
  owned runId and candidateSha256), throwing the original message
  `Authorization catalog evidence has incorrect binding.`

### 4.2 `scripts/iam-p01-isolated-owner.ps1`

The AuthorizationCatalog diagnostic message now uses
`[Console]::Error.WriteLine(...)` (stderr) instead of `Write-Host`; the Python
validator's stdout remains exactly one JSON document. The diagnostics file path
and SHA-256 are still emitted on both success and failure and still preserved in
the run directory/stage evidence.

### 4.3 `scripts/iam-p01-h08-owner.ps1`

- Dot-sources `scripts\iam-p01-output-contract.ps1`.
- `Invoke-Native` uses `Invoke-IsolatedOwnerCapture` for the nested pwsh stage
  process, records `Code` in `stageResults`, displays stdout/stderr lines via
  parent `Write-Host` (outside captured JSON), and returns `Code`, `Output`,
  `StandardOutput`, `StandardError`. Exit codes remain authoritative.
- AuthorizationCatalog parses `$authorization.StandardOutput` via
  `ConvertFrom-SingleJsonDocument -StageName 'AuthorizationCatalog'` and calls
  `Assert-AuthorizationCatalogSuccessDocument -Document ... -Owned $owned`.
- SQLRegression parses `$sql.StandardOutput` via the same strict helper
  (`-StageName 'SQLRegression'`); all existing regression success predicates
  are unchanged.
- No predicate was loosened and no authorization/attestation/SQL/RLS/function
  content was changed.

### 4.4 Preservation control

`scripts/iam_p01_permission_successor.py` `PRESERVED_RUNS` adds
`nexus-val-40fd9436803d477bb6a26df99d36661d` (failed H08/011 run). Existing
successor/owner guards already reject `PRESERVED_RUNS` before effects.

## 5. Preventive review — downstream JSON consumers

| Consumer / stage | Producer | Invocation / capture | Expected schema | Stream and diagnostic handling | Exit-code handling | Contamination risk / action | Existing / new coverage |
|---|---|---|---|---|---|---|---|
| `docker image inspect` in h08-owner (~line 146) | local Docker CLI stdout | direct native `& docker ... 2>$null`; stdout piped | JSON array of repo digest strings | stderr explicitly discarded; no diagnostic message on stdout | checked immediately with `$LASTEXITCODE` | Docker protocol stdout only; not a nested pwsh diagnostic path; unchanged | Owner runtime preflight; not offline-testable |
| AuthorizationCatalog | `iam-p01-isolated-owner.ps1` -> Python `iam_p01_authorization_contracts.py` JSON stdout | `Invoke-Native` -> `Invoke-IsolatedOwnerCapture`; strict parser | `iam-p01-authorization-contracts-v1` success document | diagnostic to stderr via `[Console]::Error.WriteLine`; capture separates streams; parent displays both; diagnostics path/hash preserved; strict fail-closed parse | helper returns child `ExitCode`; parent throws on nonzero before parsing | **Fixed** H08/012 defect: Write-Host stdout -> stderr; stream merge removed | 13 H08/012 tests incl baseline contamination, strict parser, binding predicates, stderr preservation; updated H08/010 test |
| SQLRegression | `iam-p01-isolated-owner.ps1` -> Python `iam_p01_h06_sql_validation.py` JSON stdout | same `Invoke-Native` helper; strict parser | `iam-p01-h08-sql-regression-v1` success document | no PowerShell diagnostic emitted by isolated wrapper; stderr now separate, never merged; existing success predicates unchanged | helper `Code` authoritative; parent throws on nonzero | Same output-contract class hardened proactively; no silent stripping | H08/012 wiring + parser tests; H08/010 SQL contract tests preserved |
| AuditReview | `iam-p01-isolated-owner.py` JSON stdout and `audit-review.json` file | `Invoke-Native` display only; consumer reads file via `Get-Content | ConvertFrom-Json` | audit review file schema | stdout not parsed; diagnostics/file write atomic via `persist`; malformed file throws | parent checks `Code`, then file predicates | No process-stdout JSON consumer; file contract unchanged | existing H08 source tests; file parser fail-closed |
| Prepare / Upgrade | isolated-owner prints `Isolated run directory...` and Python prepare JSON/attestation | `Invoke-Native` line capture; stdout only now | line prefix + files | stderr no longer merged into `Output`; lines still parsed by regex; diagnostics visible from stderr display | `Code` checked; failure preserves run | Corrected separation; no JSON stdout parse | existing H08 plan/upgrade tests; H08/012 argument/capture tests |
| PostgreSQL / DurableHTTP / Browser / Start / Restart / RestartValidation / Seal | isolated-owner delegates to runner or Python runtime/probes; artifacts `postgresql-validation.json`, `durable-http.json`, `browser-journeys.json`, restart file | `Invoke-Native` for runtime stages (display only); `Invoke-RunnerStage` searches `Evidence:` line; file reads via `ConvertFrom-Json` | stage file/registry schemas | `Invoke-RunnerStage` captures merged output only to find `Evidence:` path, no JSON parse; evidence files consumed from disk; malformed/hash drift throws | runner child exit code and `Invoke-Native` `Code` checked | No structured stdout JSON consumer in parent; file paths/hash remain strict; unchanged | existing restart/runtime/source tests; no offline runtime execution |
| `Invoke-SourceGate` | `acc01-iam-p01-owner-validation.ps1` output | merged `& $pwsh ... 2>&1`; regex `^Evidence:\s+(.+)$` | evidence path line only | not JSON; stderr on success is empty; nonzero fails closed | checked | No JSON contamination consumer; not affected by fix; unchanged | source gate wrapper executions |
| `acc01-iam-p01-owner-validation.ps1` inventory and `iam-p01-isolated-owner.ps1` file reads | manifest/ownership/fixtures/attestation/runtime-state/evidence files | `Get-Content -Raw | ConvertFrom-Json` | file JSON schemas | file reads only, never process-stdout merge; malformed throws | owner/runner exit and existing validation predicates | No stream contamination path; unchanged | all offline gates + H08/012 binding tests |
| Browser JS `JSON.parse` and Python `json.loads` for HTTP/CDP | browser CDP / HTTP probe responses | direct protocol/HTTP body parse | browser journey / probe records | not PowerShell output; no host diagnostic mixing | existing probe exit handling | No PowerShell stream path; unchanged | existing offline memory HTTP/source suites; runtime browser unvalidated |

All `ConvertFrom-Json` uses in the relevant Owner workflow were inspected; the
only two that consumed captured nested-process stdout were AuthorizationCatalog
and SQLRegression, both now routed through the strict capture helper.

## 6. H08/012 executable regression coverage

`tests/identity/test_iam_p01_h08_012.py` — 13 offline tests, all executed OK
(9.7 s first run; final rerun included below):

1. exact H08/011 contaminated stdout (`Write-Host` diagnostic) is captured and
   rejected by strict parser (`not a single strict JSON document`);
2. stderr diagnostic with valid multiline JSON stdout: stdout parses, parsed
   fields correct, diagnostic preserved only on stderr with path/SHA;
3. multiline pretty JSON capture;
4. argument list preserves spaces/quotes through nested pwsh;
5. nonzero child exit code 2 with stderr diagnostic preserved, stdout clean;
6. malformed JSON rejected;
7. multiple JSON documents rejected;
8. unexpected trailing content rejected;
9. trailing comments and trailing commas rejected (strict JsonDocument);
10. non-object JSON (`null`, array) rejected;
11. all AuthorizationCatalog binding mismatches rejected by actual
    `Assert-AuthorizationCatalogSuccessDocument` helper (schema, passed, readOnly,
    productionAllowed, revision, envelope, bodies, diagnosticsFile, body hash,
    runId, candidateSha256; valid accepted);
12. production source wiring assertions (helper used, stderr diagnostic,
    strict parsing of StandardOutput, no old `$authorization.Output`/`$sql.Output`
    join parse);
13. failed H08/011 run is in `PRESERVED_RUNS` and both successor ports deny it
    before `verify_all` is called.

All subprocess tests exercise the actual production helper through nested
`pwsh -NoProfile -File` processes with synthetic files in temp directories; no
duplicate helper implementation is tested. PowerShell source syntax of the four
changed/tracked `.ps1` files was also checked with the PowerShell parser (0
errors).

## 7. Changed-file inventory and justification

| File | Change / justification |
|---|---|
| `scripts/iam-p01-output-contract.ps1` | New shared capture helper (separate stdout/stderr), strict single-JSON parser, unchanged catalog success binding predicate |
| `scripts/iam-p01-isolated-owner.ps1` | AuthorizationCatalog diagnostic moved from `Write-Host` to `[Console]::Error.WriteLine` (stderr) |
| `scripts/iam-p01-h08-owner.ps1` | Dot-source helper; capture via Process API; strict JSON parsing for AuthorizationCatalog and SQLRegression; binding predicate delegated to helper |
| `scripts/iam_p01_permission_successor.py` | Add failed H08/011 run to `PRESERVED_RUNS` denylist |
| `scripts/iam_p01_isolated_owner.py` | H08/012 inventory contract: status/schema, 145 paths, 011 predecessor/hash, archive/snapshot pins, truthful offline flags |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Matching inventory schema/status/count/flags |
| `tests/identity/test_iam_p01_h08_012.py` | New executable output-contract/preservation regressions |
| `tests/identity/test_iam_p01_h08_010.py` | Source assertion updated to new stderr diagnostic contract (old Write-Host expectation obsolete) |
| `tests/identity/test_iam_p01_h08.py` | Inventory count 145 |
| `tests/identity/test_iam_p01_preservation.py` | New H08/011 archive/snapshot pins; retained all prior pins |
| `docs/13-development/acc01-iam-p01-h08-012-handoff.md` | This handoff |
| `docs/13-development/acc01-iam-p01-handoff.md` | Current status/direction |
| `docs/13-development/open-issues-and-validation.md` | H08/012 root-cause/closure entry; prior history retained |
| `docs/acc01-iam-p01-source-delta.json` | Final H08/012 manifest (145 = 13 changed + 132 preserved; inventory self-excluded) |
| `docs/acc01-iam-p01-h08-011-source-delta.json` | New archive of failed 011 manifest |
| `docs/source-snapshots/iam-p01-h08-011/scripts/iam-p01-isolated-owner.ps1` | New pre-fix snapshot |
| `docs/source-snapshots/iam-p01-h08-011/scripts/iam-p01-h08-owner.ps1` | New pre-fix snapshot |
| `docs/source-snapshots/iam-p01-h08-011/scripts/iam_p01_permission_successor.py` | New pre-fix snapshot |
| `docs/source-snapshots/iam-p01-h08-011/tests/identity/test_iam_p01_h08_010.py` | New pre-fix test snapshot |

No migration SQL, grants, RLS, function bodies, authorization predicates, Python
catalog validator behavior, envelope verification, attestation or failed-run
evidence were changed.

## 8. Offline quality gate results (executed by assistant)

All executed tests were inspected as offline-safe; no Docker, live PostgreSQL,
SQL, migration, application runtime, browser, credential access, cleanup or Git
publication was used, and the full H08 runtime orchestrator was never run.
Commands used `.venv-fp005\Scripts\python.exe -B -m unittest discover ...`
with the wrapper `PYTHONPATH` (domain/application/persistence/identity-adapters/
policy-engine/control-plane source dirs) and the canonical wrapper
`pwsh -NoProfile -File .\scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun
-Stage <Stage>` for gates.

**Before remediation:** offline baseline reproduction output above
(`parsed=false`, exact trailing `A` error). Also existing h08 group on H08/011
source? Baseline failure of the new test/regression was the output-contract
reproduction; after initial wiring an old expectation in
`test_iam_p01_h08_010.PipelineHardeningTests` still asserted `Write-Host` and
failed once, confirming the obsolete expectation; it was updated to the new
stderr contract.

**Targeted H08/012 tests:**
`python -B -m unittest discover -s tests/identity -p test_iam_p01_h08_012.py -v`
→ **Ran 13 tests, OK**, exit 0.

**Complete H08 regression suite:**
`python -B -m unittest discover -s tests/identity -p 'test_iam_p01_h08*.py' -v`
→ **Ran 89 tests, OK**, exit 0 (76 existing H08 tests + 13 H08/012).

**All nine Application groups:** wrapper Application evidence
(interim final-source run)
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-0a27a6468d3f4da59579565fd519f741`
exit 0; final candidate rerun recorded in offline evidence. Group totals:
Application 10, management 4, audit capacity 4, PostgreSQL root negative 4,
isolated owner plan 7, H06 14, H06 diagnostics 9, H07 6, H08 89 = **147 tests,
all exit 0/OK**.

**Remaining verified offline source gates** (interim run before final handoff
sync; final rerun recorded in offline report): SourceIntegrity,
AuthorizationContracts, Preservation, Boundaries, Contracts, MemoryHTTP,
Domain, Console all exit 0; final wrapper evidence paths are in
`final-offline-report.json` in the offline evidence directory. Every final
re-run after manifest rebuild is exit 0/`passed` and recorded there.

Offline evidence directory:
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-012-offline-7c2f1d9a4b6e4f2e9a3c5d8f0b1e2a4c`.
Files include baseline reproduction, targeted H08/012 logs, complete H08 group
logs, wrapper reports and `final-offline-report.json`.

## 9. Security invariant review

- Fail-closed strict JSON contract: output must be nonempty, a single strict JSON
  object; malformed/multiple/trailing/comment/trailing-comma/contaminated output
  throws and never yields an accepted document.
- No stripping, no first-object extraction, no swallowing of exceptions, no
  skipping of checks and no mock success substitution.
- All existing AuthorizationCatalog and SQLRegression success predicates remain
  unchanged; binding failure still throws `Authorization catalog evidence has
  incorrect binding.`; exit code remains authoritative and nonzero fails before
  parsing.
- Diagnostics path/SHA metadata remains available on success and failure (written
  to run directory by validator; stderr line from isolated wrapper; stage result
  fields populated by parent; file allowlisted in Seal).
- No change to migration SQL (001–008), grants, RLS/FORCE RLS, function bodies,
  SECURITY DEFINER/search_path, attestation, candidate binding, read-only
  transactions, envelope verification or authorization predicates.
- Failed H08/011 target is preserved and denied before effects; historical
  evidence untouched.
- Gate A remains BLOCKED; Production remains DISABLED; Engineering NOT ACCEPTED.

## 10. Final manifest, candidate fingerprint and next Owner command

Manifest: `docs/acc01-iam-p01-source-delta.json` — schema
`iam-p01-h08-012-source-v1`, status
`IAM-P01-H08-012_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`, 145 task
paths (13 changed + 132 preserved; inventory self-excluded), H08/011 predecessor
archive pinned at `db9c9633…`, `testsExecuted: true`,
`offlineValidationExecuted: true`, `runtimeValidationExecuted: false`.
The final candidate SHA-256 is the SHA-256 of this manifest, emitted by the
final SourceIntegrity wrapper and recorded in
`final-offline-report.json` (not embedded in this handoff because the handoff is
a manifest row; the final response records the exact value).

Exact next Owner command (runtime validation; **not executed**; requires the
approved image locally and a new private parent; do not continue or adopt the
preserved H08/011 target):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-012-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

For real 007→008 upgrade use `-Upgrade`; for 006→007→008 use
`-Upgrade -UpgradeFrom acc01_006`, each with a new parent.

## 11. Remaining runtime-only uncertainties

Docker image/target attestation, live PostgreSQL fresh 001–008 install and
upgrades, live ACL/RLS/MVCC/function-body/catalog-diagnostics verification,
AuthorizationCatalog on an actual newly prepared 008 target, protected
PostgreSQL behavioral regressions, runtime startup, restart/revocation
persistence, DurableHTTP, Browser and Seal. Owner approval of Audit body hashes,
database bound and browser executable remains interactive; Engineering remains
NOT ACCEPTED and Production remains DISABLED.
