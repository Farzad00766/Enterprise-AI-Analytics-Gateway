# IAM-P01-H08/017 - Browser Validation Input Lifecycle Remediation

Status: **IAM-P01-H08-017_OFFLINE_VALIDATED_PENDING_OWNER_BROWSER_AND_FULL_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Real Browser journey validation and fresh full Owner validation remain
**unexecuted** and are not claimed passed. H08/017 is the task identifier; the
database revision remains `acc01_008`.

## 1. Accepted H08/016 baseline and failed full-cycle evidence

H08/016 candidate SHA-256 (also the preserved H08/016 manifest archive hash):
`c8398d088d11328273653157d920e3683518d54617bf811c2e386743a321278f`.

The Owner-reported H08/016 targeted PostgreSQL run exited 0 with all 9
scenarios and 20/20 checks. The subsequent fresh full validation passed all
nine source gates, Preflight, Prepare, AuthorizationCatalog, SQLRegression,
AuditReview, full PostgreSQL, Start, DurableHTTP, Restart and
RestartValidation, then failed **Browser** before Seal. Failed full run:
`nexus-val-945ffd4aec9e417393d6092456e339f5`, preserved under
`C:\OwnerProtected\IAM-P01-H08-016-full-90f17ed35ef54ca3a11d7908513c8d97`.
Cycle evidence:
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-cycle-51bbf048ded9481f8bb1bf5160417bf0`.
Browser stage runner evidence:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-611ca44d330248b9a7814d0d54429786`
(`report.json` SHA-256
`caef32785e3a07b4e3c8d5238e933de6763f58336009f7d7c7a9be9f5e277110`). The
evidence directory contains only that failed runner report; no
`browser-journeys.json` was produced.

Observed error:

```text
Warning: Detected unsettled top-level await at
scripts/iam-p01-browser-validation.mjs:24

const password = (await new Promise(resolve => {
                  ^

Owner browser journey validation failed.
Owner validation stage failed: Browser
```

The failed target is preserved and was not reused, continued, adopted,
restarted, modified or cleaned. Its run ID is registered in
`PRESERVED_RUNS`.

## 2. Confirmed root cause - H08-017-RCA-001

The production invocation chain is:

1. Owner orchestration: `scripts/iam-p01-h08-owner.ps1` calls
   `Invoke-IsolatedOwnerCapture`
   (`scripts/iam-p01-output-contract.ps1`), which starts the isolated-owner
   script through `ProcessStartInfo` (`UseShellExecute=false`, stdout/stderr
   redirected separately, stdin not redirected).
2. `scripts/iam-p01-isolated-owner.ps1` Browser branch calls
   `Invoke-RunnerStage` -> `Invoke-IsolatedRunnerStageProcess` ->
   `Invoke-IsolatedOwnerCapture`, starting
   `scripts/acc01-iam-p01-owner-validation.ps1` through another
   `ProcessStartInfo`.
3. The runner reads the Owner credential (`Read-OwnerPassword`, from the
   protected fixture file or interactive `Read-Host`) and in the pre-fix
   snapshot (line 199-200) executes:
   `$script:browserPassword | & $node $browserScript ...`.
4. The PowerShell pipeline **does** connect the password producer to Node
   stdin and appends a newline. The outer `ProcessStartInfo` boundaries do not
   disconnect the inner pipeline. The missing-stdin hypothesis is therefore
   disproven: the password arrived at Node.
5. In the pre-fix `scripts/iam-p01-browser-validation.mjs` (snapshot
   `docs/source-snapshots/iam-p01-h08-017/scripts/iam-p01-browser-validation.mjs`),
   lines 24-30 created a Promise resolving **only** on `process.stdin`'s
   `end` event. On receiving the newline-terminated credential, line 27 called
   `process.stdin.destroy()` immediately. Destroying a Node readable stream
   emits `close`, not `end`, so line 28's resolver never ran. The unresolved
   top-level-await Promise was reported exactly as observed, Node exited 13,
   and the runner mapped the nonzero child code to its generic
   `Owner browser journey validation failed.` exception.
6. No `error`, `close`, `aborted`, cancellation, empty/malformed input or
   timeout handling existed in the old protocol. The Browser process was never
   launched and the browser journey was never reached. Browser executable
   compatibility is therefore irrelevant to the observed failure.

### Before/after synthetic reproduction

Using synthetic credentials only (no real credential, application, database,
network, Docker or real browser):

- **Before (direct actual Node script via PowerShell pipeline):** a synthetic
  password pipe produced the exact warning
  `Detected unsettled top-level await at ...iam-p01-browser-validation.mjs:24`,
  exit code 13, empty output directory and no `browser-journeys.json`.
- **Before (actual `Invoke-IsolatedProcessCapture` + actual runner Browser
  stage with a synthetic password file and placeholder browser path):**
  reproduced the exact warning, non-zero failure, runner `report.json` with
  `status=failed`, `diagnostic=owner-check-failed`, `results=[]`,
  `diagnosticsPresent=false` and no `browser-journeys.json`.
- Stream-probe reproduction showed event order `data`, `destroy-called`,
  `close` with `resolvedByEnd=false` and input bytes received.
- **After:** the same synthetic credential path resolves input, reaches the
  placeholder browser spawn, fails closed as
  `BROWSER_LAUNCH_FAILED` / `browser.spawn`, writes strict JSON
  `browser-journeys.json` and `browser-validation-diagnostics.json`, exits 1
  without the unsettled-await warning, and discloses no credential. Real
  Browser journey validation remains unexecuted.

## 3. Minimal remediation

Only the Browser input/orchestration boundary was changed; no database,
migration, authorization, Audit, persistence, restart or product behavior was
modified.

- New `scripts/iam-p01-browser-input.mjs` owns the bounded input protocol.
  `readBrowserPassword` accepts one UTF-8 line (newline-terminated or
  EOF-terminated), strips one trailing CR, enforces 15-1024 characters,
  rejects NUL/control characters, multiple lines, invalid UTF-8, oversized
  input and blank/empty credentials, and settles exactly once for success,
  EOF, empty/malformed input, stream cancellation (`close`/`aborted`/abort
  signal), stream `error`, or a bounded 10-second timeout. It removes all
  listeners/timers and stops the stream only after settling, leaving no
  unresolved Promise. It never logs or echoes the credential; errors carry
  only a stable classification and check ID with fixed safe messages.
- `scripts/iam-p01-browser-validation.mjs` imports the production input
  module, parses and validates `--run-id` and `--candidate-sha256` (non-secret
  evidence binding), validates the output directory, and removes top-level
  awaits from the unguarded path (`main().catch` handles every outcome). It
  attaches a Browser process `error` and `exit` listener, handles synchronous
  and asynchronous spawn failure, maps failures to bounded classifications
  (`INPUT_*`, `PROCESS_INVOCATION_FAILED`, `BROWSER_LAUNCH_FAILED`,
  `AUTHENTICATION_FAILED`, `BROWSER_JOURNEY_ASSERTION_FAILED`,
  `EVIDENCE_GENERATION_FAILED`, `UNEXPECTED_FAILURE`), writes strict JSON
  journey and diagnostics evidence even for input/launch failures, and emits
  one sanitized diagnostic line on stderr only. It never writes raw exception
  text, credentials, session tokens, cookies or connection strings.
- `scripts/acc01-iam-p01-owner-validation.ps1` now dot-sources the shared
  output contract, validates the current-run run/candidate binding, captures
  Node stdout/stderr into separate files, records the authoritative Node exit
  code and stream hashes, writes sanitized fallback diagnostics for
  `INPUT_UNAVAILABLE` (missing producer) and `PROCESS_INVOCATION_FAILED`
  (Node invocation failure) without masking the original error, and marks
  Browser diagnostics as expected in the runner report. The password remains
  stdin-only through the existing PowerShell pipe and is cleared in `finally`.
- `scripts/iam-p01-output-contract.ps1` adds
  `Write-SanitizedBrowserFailureDiagnostics` (closed classification/check-ID
  allowlists, optional validated run/candidate binding, no overwrite of richer
  Node diagnostics, fixed redaction flags), registers Browser diagnostics in
  `Get-IsolatedStageEvidenceRecord`, and adds an optional
  `StandardInputText` path to `Invoke-IsolatedProcessCapture` for explicit
  ProcessStartInfo stdin testing without argv exposure.
- `scripts/iam-p01-isolated-owner.ps1` validates the prepared ownership
  binding for Browser and forwards `-RunId` and `-CandidateSha256` to the
  runner; Browser failed-stage diagnostics are expected/recorded in the
  journal marker and failure evidence.
- `scripts/iam_p01_isolated_owner.py`, `scripts/iam-p01-h08-targeted-owner.ps1`,
  `scripts/iam_p01_h08_live_harness.py`, and the Owner validation runner bind
  the H08/017 manifest schema/status/222-path contract and predecessor archive.
- `scripts/iam_p01_permission_successor.py` adds failed H08/016 run
  `nexus-val-945ffd4aec9e417393d6092456e339f5` to `PRESERVED_RUNS`.

## 4. Credential transport and redaction analysis

- **Transport:** the existing Owner-only password source (`Read-Host` secure
  string or regular protected password file, length 15-1024) -> runner
  PowerShell pipeline -> Node stdin. The credential is never in argv, never in
  environment variables, never written to a temporary file, and never sent
  over HTTP/network by the harness or remediation code. The browser journey
  itself still fills the authenticated product login form only against the
  numeric-loopback runtime, as before.
- **Lifecycle:** the hash of the credential is not logged; no default password
  or authentication bypass was added. The PowerShell variable is cleared in
  `finally`; Node keeps the credential only in process memory for the form
  submission and never serializes it into evidence or diagnostics. The
  synthetic harness canary was absent from all captured stdout/stderr and all
  generated evidence files.
- **Safe diagnostics:** classifications are closed allowlisted identifiers;
  messages are fixed strings; check IDs are stable literals validated against
  a closed pattern; run IDs and candidate SHA-256 are regex-validated;
  browser executable diagnostics carry only a sanitized basename; raw exception
  content, raw stderr, SQL/HTTP/connection data, session tokens and cookies are
  excluded. Diagnostic writing is best-effort and cannot replace the primary
  failure or authoritative nonzero exit code.
- **Stream separation:** Browser validator stdout remains empty; sanitized
  diagnostics travel on stderr or JSON files. The runner captures Node stdout
  and stderr into separate hashed files; its stdout remains the single
  Evidence line on failure. Seal refuses any non-`passed` external evidence.

## 5. Offline validation (executed; no live operations)

All commands used `.venv-fp005\Scripts\python.exe -B` with `PYTHONPATH` set to
`packages/domain/src`, `packages/application/src`,
`packages/persistence/src`, `packages/identity-adapters/src`,
`packages/policy-engine/src`, `apps/control-plane/src`, `scripts`. No Docker,
live PostgreSQL/SQL, migrations, runtime start, real Browser, credential,
network or preserved target was executed or accessed.

- H08/017 targeted tests: **9 tests, OK**, exit **0** (input lifecycle,
  actual Browser validator launch/input failures, secure wiring, actual
  production PowerShell-to-Node orchestration harness and preservation).
- H08/016 targeted regressions: **17 tests, OK**, exit **0**.
- H08/015 targeted regressions: **25 tests, OK**, exit **0**.
- H08/014 targeted regressions: **9 tests, OK**, exit **0**.
- H08/013 orchestration regressions: **6 tests, OK**, exit **0** (includes the
  existing offline orchestration harness).
- Full H08 group (`test_iam_p01_h08*.py`): **155 tests, OK**, exit **0**.
- Full Application suite (nine groups: directory, management, audit,
  PostgreSQL boundary, isolated owner, H06, prepare diagnostics, H07, H08):
  **213 tests, OK**, exit **0**.
- Actual production Browser orchestration harness
  (`tests/identity/iam_p01_h08_017_browser_harness.ps1`) covers: successful
  credential delivery (newline and EOF), paths with spaces, nested
  ProcessStartInfo invocation, input completion/EOF, empty/malformed
  rejection, cancellation/stream error/timeout, missing credential producer,
  child nonzero exit, no unresolved top-level await, no indefinite wait,
  no credential disclosure in stdout/stderr/arguments/evidence, strict JSON
  stream separation, Browser executable argument forwarding, failed-stage
  evidence registration, failed/successful Browser stage orchestration, and
  Seal eligibility only after all required stages pass. It uses synthetic
  processes/credentials only and explicitly reports
  `realBrowserJourneyValidated=false`.
- All nine mandatory offline source gates (`SourceIntegrity`, `Preservation`,
  `Application`, `Boundaries`, `Contracts`, `MemoryHTTP`, `Domain`, `Console`,
  `AuthorizationContracts`) were rerun against the final manifest: see the
  final offline report for exact exit codes and evidence hashes.
- Node syntax checks (`--check`) for both `.mjs` files; PowerShell parser
  checks for changed IAM `.ps1` files and the new harness; Python syntax/AST
  parse checks; actual Ruff check on changed Python files: recorded in the
  final offline report. Final candidate SHA-256 is the SHA-256 of the rebuilt
  `docs/acc01-iam-p01-source-delta.json` and is recorded in the final report.

## 6. Preservation and migration integrity

- H08/016 manifest archived byte-for-byte at
  `docs/acc01-iam-p01-h08-016-source-delta.json`, SHA-256
  `c8398d088d11328273653157d920e3683518d54617bf811c2e386743a321278f`.
- 13 pre-H08/017 source snapshots preserved under
  `docs/source-snapshots/iam-p01-h08-017/` (Browser validator, runner,
  isolated-owner, output-contract, targeted-owner, live harness, isolated
  owner Python, permission successor, open-issues, H08/016 targeted harness,
  H08 tests/preservation).
- All migration SQL files `acc01_001`-`acc01_008` remain byte-for-byte
  unchanged; in particular `acc01_008_iam_p01_authorization_closure.sql`
  remains
  `75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f`.
  No grants/ACLs, RLS policies, authorization predicates, SECURITY DEFINER
  boundaries, IAM business logic, Audit function bodies, persistence or
  restart behavior were modified.
- H08/016 successful targeted evidence, full-cycle evidence and failed
  preserved target remain untouched. The failed H08/016 run is denied before
  Docker/SQL by `PRESERVED_RUNS` and static-harness checks.
- No Git commit, push or staging was performed.

## 7. Final manifest and Owner command

Final manifest: `docs/acc01-iam-p01-source-delta.json`, schema
`iam-p01-h08-017-source-v1`, status
`IAM-P01-H08-017_OFFLINE_VALIDATED_PENDING_OWNER_BROWSER_AND_FULL_VALIDATION`,
**222** task paths (**17 changed rows**, **205 preserved rows**; manifest
self-excluded from rows and emitted by SourceIntegrity). Predecessor:
`docs/acc01-iam-p01-h08-016-source-delta.json`.

One exact Owner-operated fresh full validation command (must use a new fresh
parent and fresh approvals; never reuse, continue, adopt or clean the
preserved H08/016 target or any earlier target; explicitly supply the
Owner-reviewed Edge executable):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-017-full-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages `
  -BrowserExecutable 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
```

Efficient validation strategy without weakening any acceptance gate: run the
offline source-only diagnostic only if desired
(`pwsh -NoProfile -File .\scripts\iam-p01-h08-owner.ps1 -OwnerRun -SourceGatesOnly`),
then run **one** fresh full Owner command above with `-RuntimeStages` and the
explicit Browser executable. Do not spend a separate fresh target on another
targeted PostgreSQL run merely to repeat H08/016's already-passed 9/9 targeted
evidence; the full command revalidates source gates, Preflight, Prepare,
AuthorizationCatalog, SQLRegression, AuditReview, fresh approvals, PostgreSQL,
runtime, DurableHTTP, restart, Browser and Seal on the new candidate and fresh
target. If it fails, preserve the target/evidence and diagnose the failure;
do not retry the same target. Independent Owner review of the displayed
approval hashes and an explicit positive database bound remains mandatory.

**Final status: `IAM-P01-H08-017_OFFLINE_VALIDATED_PENDING_OWNER_BROWSER_AND_FULL_VALIDATION`**.
