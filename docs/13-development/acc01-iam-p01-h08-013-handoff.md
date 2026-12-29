# IAM-P01-H08/013 — Orchestrator Invocation Closure and End-to-End Offline Validation

Status: **IAM-P01-H08-013_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Owner runtime validation remains mandatory and was **not executed**. H08/013 is
the task identifier; the database revision remains `acc01_008`.

## 1. Authoritative H08/012 evidence and preservation

Failed H08/012 candidate SHA-256:
`754e78fda7b7372a9f380fbbc6c17d70fd727f00b9819b749d114446b1e23a15`.
Cycle report `iam-p01-h08-cycle-968565ec5f6d4ecaa3f06201569fc9cc` records all
source gates, Preflight, Prepare, AuthorizationCatalog, SQLRegression and
AuditReview exit **0**; PostgreSQL stage exit **1**; runtime stages not reached.
Preserved run root:
`C:\OwnerProtected\IAM-P01-H08-012-f9502631845d41e2a108e8d9673ce508`.
Preserved run:
`nexus-val-34cc949f1d354b9c9dbadff676fc2e1a` (now denylisted in
`PRESERVED_RUNS` in `scripts/iam_p01_permission_successor.py`; both successor
ports and isolated owner reject it before Docker/SQL actions, regression
included). Only the non-secret cycle report, offline diagnostics and JSON
evidence files were inspected; no credential was read and no database/container
was accessed. Owner-entered approval hash values and the database bound are
historical evidence only and were **not** reused: the harness uses distinct
synthetic values inside temporary fixtures.

Historical archives created before any H08/013 edit (original bytes/hashes):
- `docs/acc01-iam-p01-h08-012-source-delta.json` (`754e78fd…`, 24521 bytes)
- `docs/source-snapshots/iam-p01-h08-012/scripts/iam-p01-isolated-owner.ps1`
  (`bfcb1b81b9ec5c861218e089309e475bc059ed16ed74b82603d509b351b8447f`)
- `docs/source-snapshots/iam-p01-h08-012/scripts/iam-p01-h08-owner.ps1`
  (`eea4f5d875b0d225273876eac1cc4351ca30a021364498acb7d4fd0f5ce2008a`)
- `docs/source-snapshots/iam-p01-h08-012/scripts/iam-p01-output-contract.ps1`
  (`82f1149a266c2ab3662899ebca8ed2d07a09b9e0e7d03e9beb35baf6fc533747`)
- `docs/source-snapshots/iam-p01-h08-012/scripts/iam_p01_permission_successor.py`
  (`3fcccde277bb11e7cc1bc498d8583542b7d4ffe63502bfde2ae6417856705294`)

All H08/008–012 archives/snapshots and preserved runs/evidence remain untouched.
New offline evidence is in
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-013-offline-4e8b2c6f1a9d4b3e8f7a5c2d6e1b9f30`
(separate from historical evidence).

## 2. Confirmed root cause — H08-013-RCA-001

**Defect:** `scripts/iam-p01-isolated-owner.ps1` `Invoke-RunnerStage` invoked the
validation runner (`scripts/acc01-iam-p01-owner-validation.ps1`) with PowerShell
array splatting:

```powershell
$output = & $runner @Arguments 2>&1
```

`$Arguments` for PostgreSQL was built at the isolated-owner call site as:

```powershell
@('-OwnerRun','-Stage','PostgreSQL','-Attestation',$attestationPath,'-Secrets',$credentials,
  '-Python',$Python,'-ApprovedAuditBodySha256',$ApprovedAuditBodySha256,
  '-ApprovedAuthorizationBodiesSha256',$ApprovedAuthorizationBodiesSha256,
  '-ApprovedMaxDatabaseBytes',[string]$ApprovedMaxDatabaseBytes)
```

PowerShell array splatting to a `.ps1` script passes array elements as
positional arguments; it does not treat embedded `-Name` strings as named
parameters. The runner's first positional parameter is:

```powershell
[Parameter(Mandatory=$true)]
[ValidateSet('SourceIntegrity',...,'PostgreSQL','DurableHTTP','Browser')]
[string]$Stage
```

Therefore binding produced `$Stage = '-OwnerRun'`, left the `OwnerRun` switch
unbound, and the `ValidateSet` rejected `-OwnerRun` before the runner body
executed. The same call path would have failed identically for DurableHTTP and
Browser; PostgreSQL was simply the first `Invoke-RunnerStage` consumer reached.
The error text names the runner's `Stage` ValidateSet list; PowerShell reports
the error at the calling script frame (`iam-p01-isolated-owner.ps1`).

### Expected vs actual vector

- **Expected named binding:** `-OwnerRun` (switch true), `-Stage PostgreSQL`,
  `-Attestation <run>\attestation.json`, `-Secrets <run>\credentials`,
  `-Python <reviewed interpreter>`, `-ApprovedAuditBodySha256 <hash>`,
  `-ApprovedAuthorizationBodiesSha256 <hash>`, `-ApprovedMaxDatabaseBytes <long>`
  bound to runner parameters `OwnerRun`, `Stage`, `Attestation`, `Secrets`,
  `Python`, `ApprovedAuditBodySha256`, `ApprovedAuthorizationBodiesSha256`,
  `ApprovedMaxDatabaseBytes`.
- **Actual positional binding:** element 0 `'-OwnerRun'` bound to `Stage`;
  remaining elements shifted positionally; switch `OwnerRun` unbound; binding
  failed at ValidateSet before body/inventory/Python execution.

### Reproduction

Offline reproduction against the unchanged script used a synthetic empty
directory and synthetic approval values with the actual isolated-owner script
(no database/files were touched; parameter binding failed before any child
runner body):

```powershell
pwsh -NoProfile -File scripts\iam-p01-isolated-owner.ps1 -OwnerRun -Stage PostgreSQL `
  -Directory <synthetic-empty-dir> -ApprovedAuditBodySha256 ('a'*64) `
  -ApprovedAuthorizationBodiesSha256 ('b'*64) -ApprovedMaxDatabaseBytes 1024
```

Result: exit **1**, stderr:
`iam-p01-isolated-owner.ps1: Cannot validate argument on parameter 'Stage'. The argument "-OwnerRun" does not belong to the set "SourceIntegrity,...PostgreSQL,DurableHTTP,Browser" specified by the ValidateSet attribute.`
Saved as `baseline-postgres-invocation.stderr.txt` in the H08/013 offline
evidence. No PostgreSQL behavioral check ran: `iam_p01_postgresql_validation.py`
was never invoked; there was no DB connection, assertion or target mutation.
Owner's `audit-review.json`/approval entry occurred before this binding failure.

**Did H08/012 introduce it?** No. `Invoke-RunnerStage` and its array splatting
predate H08/012; H08/012's stdout/stderr capture work made the workflow proceed
far enough for PostgreSQL to be reached and exposed the latent defect. Existing
offline tests checked source strings/helpers and the parent capture path but
never invoked `Invoke-RunnerStage`/isolated-owner stage forwarding with a
synthetic runner, so it was undetected.

## 3. Minimal remediation and additional confirmed defects

1. **Invocation forwarding** (`scripts/iam-p01-output-contract.ps1`,
   `scripts/iam-p01-isolated-owner.ps1`):
   - Added `Invoke-IsolatedRunnerStageProcess` using the existing ProcessStartInfo
     capture helper with an explicit `ArgumentList` vector. The child
     `pwsh -NoProfile -File <runner> -OwnerRun -Stage ...` parses named
     parameters itself; stdout/stderr stay separated; child stderr is forwarded
     to isolated-owner stderr; exit code is authoritative; only `Evidence:` line
     is parsed. Same error messages for nonzero exit / missing evidence are
     preserved.
   - `Invoke-RunnerStage` now calls this helper and keeps the existing
     `Assert-SafeEvidenceDirectory`, artifact hashing and external-evidence
     registry behavior. `iam-p01-isolated-owner.ps1` dot-sources the helper.
2. **Shared invocation argument builder** (`New-IsolatedOwnerInvocationArguments`
   in output-contract helper): `iam-p01-h08-owner.ps1` now builds every stage
   command through this production function (fresh and upgrade, including
   optional `-UpgradeFrom`, `-ConsoleDirectory`, `-BrowserExecutable`,
   `-ApprovedMaxDatabaseBytes` as string for named binding). This preserves
   explicit named tokens and gives the offline harness the exact production
   argument vectors instead of a duplicate implementation.
3. **H08-013-DEF-002 — second confirmed orchestration defect: runtime readiness stdout**
   (`iam-p01-isolated-owner.ps1` `Assert-RuntimeReady`): the runtime
   `iam_p01_isolated_runtime.py --action ready` prints a JSON object to stdout;
   the previous command output was not suppressed, so PowerShell folded those
   lines into the `$runtimePort` returned by `Assert-RuntimeReady`. Callers
   `DurableHTTP`/`Browser` then built malformed `$runtimeUrl` such as
   `http://127.0.0.1:{ / "status": ... 54321 }`. Reproduced with a synthetic fake
   Python in the offline harness. Fixed by piping the readiness command output
   to `Out-Null` while retaining `$LASTEXITCODE` check and returning only
   `[int]$state.port`. Regression: actual isolated-owner DurableHTTP stage with
   fake Python asserts exact `--base-url http://127.0.0.1:54321`.
4. **H08-013-DEF-003 — PowerShell JSON depth truncation**: `h08-owner` wrote
   `authorization-contracts.json` via `$authorizationDocument | ConvertTo-Json
   -Depth 12`. Its parsed document contains deeply nested
   `inheritedPolicyChecks[].clauses.*.redactedStructure` arrays exceeding depth
   12; PowerShell emitted the depth warning and serialized two deep arrays as
   literal `"System.Object[]"` strings (confirmed in preserved H08/012
   `authorization-contracts.json`; all other preserved JSON evidence files
   parsed valid and contained no `System.Object[]`). This is a real evidence-loss
   defect, not a truncation of authorization verdicts (the ACL/policy/edge
   comparisons and success predicates are stored at shallower levels). Fixed by
   adding `Write-VerbatimJsonEvidence` and writing the exact strict-validated
   `$authorization.StandardOutput` / `$sql.StandardOutput` text for new
   `authorization-contracts.json` and `permission-validation.json` files. Other
   `ConvertTo-Json` calls were reviewed and depth-checked against their actual
   object shapes (cycle report 8, runtime journal 10, external-evidence registry
   8, sealed-evidence 8, runner report 8; all structurally below the requested
   depths and no truncation observed).
5. **Owner approval helper extraction** (`Assert-OwnerHashApproval`,
   `ConvertTo-ApprovedDatabaseBound`): preserves the exact existing blank/wrong
   hash and invalid/below-current database-bound rejection messages and makes
   those checks exercisable offline. Actual interactive prompts remain
   `Read-Host`; no approval automation/consent was added. Owner-entered
   historical values are not reused.
6. **Historical denylist**: failed H08/012 run added to `PRESERVED_RUNS`.
7. No migration SQL, PostgreSQL grants, RLS, function bodies, authorization
   predicates, envelope verification, body-hash checks, target attestation,
   candidate binding, strict JSON contract, or failed-run preservation semantics
   changed. `ValidateSet` and `OwnerRun` checks remain untouched/authoritative.

## 4. Full orchestration review matrix

| Stage / path | Caller → callee and forwarding | Parameters / expected vector | Binding, output and failure contract | Confirmed defect / remediation | Offline coverage |
|---|---|---|---|---|---|
| Source gates (`SourceIntegrity` … `Console`, `AuthorizationContracts`) | `iam-p01-h08-owner.ps1` `Invoke-SourceGate` → native `& pwsh -NoProfile -File acc01-iam-p01-owner-validation.ps1 -OwnerRun -Stage $Name 2>&1` | runner Stage param; runner reads manifest/candidate | native command line parses named parameters; parses `Evidence:` line; exit code checked; output not JSON-parsed | none | all eight gates executed via canonical runner in §7; source harness uses builder for isolated stages |
| Docker image availability | `h08-owner.ps1` → native `& docker image inspect $Image --format '{{json .RepoDigests}}' 2>$null` | image reference; JSON array stdout | stderr nulled; exit checked; local Docker only | none | **not safely simulatable offline** (Docker prohibited); source reviewed |
| Preflight | `h08-owner.ps1` builder `New-IsolatedOwnerInvocationArguments -Stage Preflight` → helper capture → `iam-p01-isolated-owner.ps1` → Python `iam_p01_isolated_owner.py --action preflight` | `-OwnerRun -Stage Preflight -Directory <parent> -Image <pinned>` | helper named forwarding; exit code; line output | none (fixed owner→isolated capture in H08/012) | harness fresh/upgrade synthetic child with paths containing spaces; actual Python preflight not run offline (would inspect local env/only static; executed via wrapper separately) |
| Prepare (fresh) | h08-owner builder `-Stage Prepare`; h08-owner parent-directory checks; isolated-owner `plan` then `prepare` Python | `-OwnerRun -Stage Prepare -Directory <parent> -Image` | helper capture; parent parses `Isolated run directory:` lines; isolated-owner checks empty parent; Python exit checked | none for invocation; H08/012 helper fixed stdout/stderr | harness fresh sequence; synthetic child; actual Python plan/prepare creation not executed offline (no target) |
| Upgrade from `acc01_007` | h08-owner builder `-Stage Upgrade -UpgradeFrom acc01_007`; isolated-owner `plan`, `prepare-007`, `upgrade` Python | `-OwnerRun -Stage Upgrade -Directory <parent> -Image -UpgradeFrom acc01_007` | builder includes UpgradeFrom only for Upgrade; synthetic child ValidateSet acc01_006/007; Python exit checked | none | harness upgrade-007 full sequence; actual Python chain not executed offline |
| Upgrade from `acc01_006` | same with `-UpgradeFrom acc01_006`; `prepare-006` then `upgrade` | same, value `acc01_006` | same | none | harness upgrade-006 full sequence |
| AuthorizationCatalog | h08-owner builder → helper capture → isolated-owner → Python validator → strict parser → binding helper | `-OwnerRun -Stage AuthorizationCatalog -Directory <run>` | stdout one strict JSON; stderr diagnostic line; diagnostics file path/hash recorded; exits authoritative | H08/012 output contract retained; raw evidence writer fixes depth truncation (§3.4) | H08/012 13 tests + H08/013 harness strict parse/binding/malformed; actual H08/012 live succeeded |
| SQLRegression | h08-owner builder → helper capture → isolated-owner → Python JSON → strict parser | `-OwnerRun -Stage SQLRegression -Directory <run>` | strict JSON + existing SQL success predicates; raw verbatim evidence writer | H08/012 contract retained; evidence depth fix | H08/013 harness; existing H06/H08 tests; actual H08/012 live passed six checks |
| AuditReview | h08-owner builder → helper capture → isolated-owner → Python audit-review (file read by parent) | `-OwnerRun -Stage AuditReview -Directory <run>` | parent checks exit; parses `audit-review.json` file; approval prompts remain interactive; no JSON stdout parse | none | harness stage progression; actual H08/012 live passed; interactive approval cancellation covered via helpers/harness |
| PostgreSQL | h08-owner builder `-Stage PostgreSQL` with approval hashes + bound → helper capture → isolated-owner approval guard and `$pgArgs` → `Invoke-RunnerStage` → `Invoke-IsolatedRunnerStageProcess` → runner → Python `iam_p01_postgresql_validation.py` | `-OwnerRun -Stage PostgreSQL -Directory -ApprovedAuditBodySha256 -ApprovedAuthorizationBodiesSha256 -ApprovedMaxDatabaseBytes`; runner gets `-Attestation -Secrets -Python -Approved...` | named binding now via ArgumentList; approval/numeric checks preserved; stderr separated; evidence dir/registry preserved; exit authority | **H08/013-RCA-001 fixed**; actual isolated-owner + fake Python test passed | actual isolated-owner PostgreSQL + fake Python shim offline; harness builder/runner helper; real DB assertions not executed |
| Start | h08-owner builder `-Stage Start` (optional `-ConsoleDirectory`) → isolated-owner `$startArgs` → Python runtime `--owner-run --action start --directory --operator --initial-administrator [--console-directory]` | `-OwnerRun -Stage Start -Directory [ -ConsoleDirectory ]` | helper capture; isolated-owner empty optional omission; native Python args; exit checked | none | harness Start path/console directory with spaces; synthetic child; real runtime start not executed |
| Restart (pre-restart readiness) | h08-owner builder `-Stage Restart` → isolated-owner `Assert-RuntimeReady` | `-OwnerRun -Stage Restart -Directory` | helper capture; fixed readiness stdout suppression; `Assert-RuntimeReady | Out-Null`; prints readiness line | **H08-013-DEF-002 fixed** | harness stage progression; actual DurableHTTP readiness uses same helper; restart runtime not executed |
| RestartValidation | h08-owner builder → isolated-owner → Python `iam_p01_restart_validation.py` | `-OwnerRun -Stage RestartValidation -Directory` | helper capture; exit checked; evidence file expected by Seal | none | harness stage progression; real runtime restart/HTTP not executed |
| DurableHTTP | h08-owner builder → isolated-owner `Assert-RuntimeReady` + probe args → `Invoke-RunnerStage` helper → runner → Python durable probe | isolated-owner runner args `-OwnerRun -Stage DurableHTTP -Python -BaseUrl -Account -PasswordFile [OrganizationId AdmittedSubject]`; runner receives BaseUrl/Account/PasswordFile/optional org/subject | helper named binding; `Assert-RuntimeReady` returns only int port; password read from file/stdin never argv; runner route exit | **H08-013-DEF-002 fixed** (malformed URL from ready JSON) | actual isolated-owner DurableHTTP + fake Python offline (asserts exact base-url/account/org/admitted); harness; real network probe not executed |
| Browser | h08-owner builder with `-BrowserExecutable` → isolated-owner readiness + browser args → helper → runner → Node browser validation | runner args `-OwnerRun -Stage Browser -Python -BaseUrl -Account -PasswordFile -BrowserExecutable` | same helper forwarding; readiness int port fix; browser executable existence/regular check retained | **H08-013-DEF-002 fixed** applies to Browser URL too | harness builder/synthetic runner binding verifies args; **actual Node/browser execution not simulated offline** (runtime/browser prohibited) |
| Seal | h08-owner builder `-Stage Seal`; pre-seal journal written (depth 10) | `-OwnerRun -Stage Seal -Directory` | helper capture; isolated-owner checks required evidence, validates JSON files, sealed-evidence manifest depth 8 | none | harness stage progression synthetic; actual Seal file checks not executed offline |
| Cleanup / RecoverCleanupBinding / InspectEnrollment | not part of validation success flow; separate explicit stages | preserve parameters | cleanup/recovery prohibited and not run | none | not simulated by policy; historical preservation review only |
| `Invoke-Native` / strict parser / approval helpers | `h08-owner` → `Invoke-IsolatedOwnerCapture`; `ConvertFrom-SingleJsonDocument`; `Assert-AuthorizationCatalogSuccessDocument`; new approval helpers | production helpers | stdout/stderr separate; strict JSON; binding/approval fail-closed | H08/012 intact; approval helper extraction | H08/012 + H08/013 harness and tests, all passing |

## 5. End-to-end offline orchestration harness

**Executable harness:** `tests/identity/iam_p01_h08_013_orchestration_harness.ps1`
(invoked by `test_iam_p01_h08_013.py`). It dotsources the actual production
`scripts/iam-p01-output-contract.ps1` and drives:
- fresh validation sequence (Preflight, Prepare, AuthorizationCatalog,
  SQLRegression, AuditReview, PostgreSQL, Start, DurableHTTP, Restart,
  RestartValidation, Browser, Seal) through actual
  `New-IsolatedOwnerInvocationArguments` + `Invoke-IsolatedOwnerCapture` +
  synthetic isolated child with strict `param`/ValidateSet;
- upgrade-from-007 and upgrade-from-006 sequences (Upgrade stage carrying the
  exact `-UpgradeFrom` switch), full step order, received argument log matching;
- paths with spaces (temp root, parent/run/console/browser/approval paths),
  switch `-OwnerRun`, numeric bound `536870912` (synthetic, not Owner's bound),
  synthetic hashes (`b…`/`c…`), candidate/run document binding, diagnostic
  stderr separation;
- failure progression: synthetic child fails SQLRegression with exit 2 and
  stderr diagnostic; later stages do not execute; synthetic run marker remains
  preserved;
- malformed JSON rejection via actual strict parser; candidate/run mismatch via
  actual binding helper; actual runner helper success for PostgreSQL/DurableHTTP/
  Browser-shaped named vectors; runner nonzero exit and missing Evidence line
  rejection with stderr forwarding; approval blank/wrong/valid and database
  bound blank/invalid/below/valid rejection via actual helpers; verbatim deep
  JSON evidence exact preservation.

Harness result: `status=passed`, all scenario flags true; exit **0**.
Additional actual script tests in `test_iam_p01_h08_013.py`:
- actual `iam-p01-isolated-owner.ps1` PostgreSQL stage with synthetic `.cmd`
  Python shim (path with spaces) → exit 0; runner report/evidence/registry
  verified; fake Python received exact attestation/secrets/hashes/bound/output;
- actual `iam-p01-isolated-owner.ps1` DurableHTTP stage with synthetic files +
  fake Python → exit 0; asserts `--base-url http://127.0.0.1:54321`, account,
  org, admitted subject, `ready` call and probe call; no network;
- actual isolated-owner PostgreSQL approval rejection (missing/blank/zero) never
  creates evidence; unauthorized `-OwnerRun:$false` on isolated-owner/runner
  rejects with `OwnerRun required; no stage executed.`;
- failed H08/012 run denied by both successor ports before `verify_all`;
- PowerShell parser syntax check of all modified/harness scripts (0 errors).

**Not safely simulatable paths (reported):** full top-level `iam-p01-h08-owner.ps1`
fresh/upgrade execution (Docker image inspection, `C:\OwnerProtected` symlink/
ownership checks, real Prepare Python/attestation publication, real PostgreSQL
Python, live application startup/HTTP/browser/Seal, interactive Owner prompts) —
these were reviewed at source/argument-contract level and simulated through
production helpers/synthetic children; real Browser runner invokes the pinned
Node/browser executable and was not run. No real credentials or preserved
targets were touched.

## 6. Commands and offline gate results

All entry points were inspected for offline safety before execution; the full
real Owner orchestrator was never run. Python commands used
`.venv-fp005\Scripts\python.exe -B -m unittest discover ...` with the wrapper
`PYTHONPATH` (domain/application/persistence/identity-adapters/policy-engine/
control-plane source dirs). PowerShell wrapper stages used the canonical
`pwsh -NoProfile -File scripts\acc01-iam-p01-owner-validation.ps1 -OwnerRun
-Stage <Stage>`.

- Exact H08/012 invocation reproduction: actual `iam-p01-isolated-owner.ps1`
  with synthetic empty dir/approvals → exit 1 and exact ValidateSet error
  (`baseline-postgres-invocation.stderr.txt`).
- H08/013 targeted tests (`test_iam_p01_h08_013.py`): **Ran 6 tests, OK**, exit 0
  (26.7 s), including orchestration harness, actual isolated-owner PostgreSQL/
  DurableHTTP fake-Python tests, approval guard/unauthorized-stage test,
  preservation denylist test, wiring/syntax test.
- Complete H08 suite (`test_iam_p01_h08*.py`): interim run **Ran 95 tests, OK**,
  exit 0; final rerun after final manifest recorded in `final-offline-report.json`.
- All nine offline Application groups via canonical wrapper `-Stage Application`:
  Application 10, management 4, audit capacity 4, PostgreSQL root negative 4,
  isolated-owner plan 7, H06 14, H06 diagnostics 9, H07 6, H08 95 = **153
  tests**, all exit 0/OK.
- Remaining offline source gates via canonical wrapper: SourceIntegrity,
  AuthorizationContracts, Preservation, Boundaries, Contracts, MemoryHTTP,
  Domain, Console — all exit 0/passed against final candidate. Exact final
  evidence paths/exit codes are in
  `...\iam-p01-h08-013-offline-4e8b2c6f1a9d4b3e8f7a5c2d6e1b9f30\final-offline-report.json`.
- PowerShell syntax validation of `iam-p01-output-contract.ps1`,
  `iam-p01-isolated-owner.ps1`, `iam-p01-h08-owner.ps1`,
  `acc01-iam-p01-owner-validation.ps1` and the harness: all syntax OK, 0 errors.
- No test skipped/removed/weakened; no production predicate relaxed. No Docker,
  live PostgreSQL, SQL, migration, real runtime, browser, credential access,
  cleanup or Git push performed.

## 7. Changed-file inventory

| File | Change / justification |
|---|---|
| `scripts/iam-p01-output-contract.ps1` | Added runner stage process helper, invocation argument builder, verbatim JSON evidence writer, approval/bound helpers; existing strict capture/parser/binding unchanged |
| `scripts/iam-p01-isolated-owner.ps1` | Dot-source helper; `Invoke-RunnerStage` uses ProcessStartInfo named forwarding; `Assert-RuntimeReady` suppresses runtime ready stdout and returns only port |
| `scripts/iam-p01-h08-owner.ps1` | Uses shared stage argument builder; verbatim JSON evidence writes; approval helpers; existing strict parsing/binding retained |
| `scripts/iam_p01_permission_successor.py` | Adds H08/012 failed run to `PRESERVED_RUNS` |
| `scripts/iam_p01_isolated_owner.py` | H08/013 inventory contract (153 paths), 012 predecessor/snapshot pins, offline flags |
| `scripts/acc01-iam-p01-owner-validation.ps1` | Matching inventory status/schema/count |
| `tests/identity/iam_p01_h08_013_orchestration_harness.ps1` | New executable offline orchestration harness |
| `tests/identity/test_iam_p01_h08_013.py` | New targeted regressions (6 tests) |
| `tests/identity/test_iam_p01_h08.py` | Count 153 |
| `tests/identity/test_iam_p01_preservation.py` | New H08/012 archive/snapshot pins; prior pins retained |
| `docs/13-development/acc01-iam-p01-h08-013-handoff.md` | This handoff |
| `docs/13-development/acc01-iam-p01-handoff.md` | Current status/direction |
| `docs/13-development/open-issues-and-validation.md` | H08/013 entry; prior history retained |
| `docs/acc01-iam-p01-source-delta.json` | Final manifest (153 = 13 changed + 140 preserved; inventory self-excluded) |
| `docs/acc01-iam-p01-h08-012-source-delta.json` | New failed H08/012 archive |
| `docs/source-snapshots/iam-p01-h08-012/scripts/{iam-p01-isolated-owner.ps1,iam-p01-h08-owner.ps1,iam-p01-output-contract.ps1,iam_p01_permission_successor.py}` | New pre-H08/013 snapshots |

## 8. Security invariant review

- `OwnerRun` mandatory authorization, Stage `ValidateSet` restrictions, explicit
  named parameter binding, candidate/run binding and Owner approval prompts
  remain enforced; no automation or bypass introduced.
- PostgreSQL approval hashes/database bound validation remains exact; synthetic
  fixture values are isolated tests only, never authorization for a real target.
- Exit-code authority, stdout/stderr separation, strict single-JSON parser,
  malformed/multiple/trailing rejection, exact body/catalog predicates and
  sanitized diagnostics remain in force.
- Migration SQL 001–008, grants, RLS/FORCE RLS, function bodies, envelope
  verification, target attestation, failed-run denylist, historical evidence and
  production-disabled flags untouched.
- Only change to PowerShell serialization is more faithful evidence writing
  (verbatim strict JSON) and removal of a proven stdout truncation risk; no
  semantic truncation was added or hidden.

## 9. Remaining runtime-only uncertainties and next Owner command

Runtime-only items remain unexecuted: Docker image verification/topology, live
PostgreSQL connection and behavioral regressions, real Prepare/attestation/
upgrade Python execution, real runtime start/readiness/restart, DurableHTTP,
Browser, Seal and interactive Owner approval on a new target. The harness cannot
execute real Browser/Node or Docker/C:\OwnerProtected paths offline; those are
source-reviewed and argument-tested only.

Manifest: `docs/acc01-iam-p01-source-delta.json` — schema
`iam-p01-h08-013-source-v1`, status
`IAM-P01-H08-013_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`, 153 task
paths, all rows hash-matched. Final candidate SHA-256 is the manifest SHA-256
emitted by final SourceIntegrity and recorded in `final-offline-report.json`
(not embedded here to avoid self-reference). All final offline gates must be
exit 0 before delivery.

Exact next Owner command (**not executed**; new private parent; never reuse or
continue the preserved H08/012 target; new Owner approval values required):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-013-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages
```

Use `-Upgrade` for a new 007→008 baseline and `-Upgrade -UpgradeFrom acc01_006`
for the historical chain, each with a fresh parent. Owner must review the
fresh audit bodies/capacity and type new approvals interactively.
**Final status: `IAM-P01-H08-013_OFFLINE_VALIDATED_PENDING_OWNER_RUNTIME_VALIDATION`.**
Gate A BLOCKED; Production DISABLED; Engineering NOT ACCEPTED.
