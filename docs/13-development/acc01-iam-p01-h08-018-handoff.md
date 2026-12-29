# IAM-P01-H08/018 - Browser Journey RCA, Frontend Contract Remediation and Targeted Live Browser Validation

Status: **IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION**.
Gate A **BLOCKED**; Production **DISABLED**; Engineering **NOT ACCEPTED**.
Targeted live Browser validation and any subsequent Full Owner validation were
**not executed** in this offline task and are not claimed passed. H08/018 is the
task identifier; the database revision remains `acc01_008`.

## 1. Accepted H08/017 evidence and exact failure

H08/017 candidate SHA-256:
`118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9`.
The Owner's H08/017 fresh full run `nexus-val-49398973d03144cf97312d6dd53da0a3`
passed all nine source gates, Preflight, Prepare, AuthorizationCatalog,
SQLRegression, AuditReview, full PostgreSQL, Start, DurableHTTP, Restart and
RestartValidation, then failed Browser before Seal. The preserved private
parent is not accessed or modified by this task. Cycle evidence:
`C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-cycle-bfc204ce0a6144d29fc15dde5a0e600c`.
Browser evidence:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-iam-p01-validation-0bdf6d072de540e0a735a61326fa95f0`
with registered diagnostics SHA-256
`3d018bc8b8c671e96ad8df4b27adee608e416beaeb9978abb14fe826ece47dc0`.

Sanitized evidence records `status=failed`,
`failureClassification=BROWSER_JOURNEY_ASSERTION_FAILED`,
`failedCheckId=journey.login-form`, `checksCompleted=0`, `msedge.exe`, and no
`browser-journeys.json` success. Evidence retained no raw HTML/HTTP response
from the failed page; that is a covered evidence limitation of H08/017, not a
reason to assume a selector mismatch.

## 2. Confirmed root cause - H08-018-RCA-001

The complete invocation/serving chain was traced:

1. `scripts/iam-p01-h08-owner.ps1` accepts optional `-ConsoleDirectory`
   (snapshot line 14) and passes it to isolated-owner Start (snapshot lines
   384-385). The H08/017 Owner command did not supply it.
2. `scripts/iam-p01-isolated-owner.ps1` Start only appends
   `--console-directory` when the value is non-empty (snapshot line 303).
   Runtime evidence therefore recorded `consoleDirectory: null`.
3. `scripts/iam_p01_isolated_runtime_app.py:30-31` wraps the FastAPI app in
   `ProductConsole` **only** when `args.console_directory` is truthy.
   With null, the process is the backend-only isolated PostgreSQL application
   (`create_isolated_postgresql_app`); it has health and API routes only.
4. `apps/control-plane/src/eaag_control_plane/http.py` has no `/login` route;
   its framework exception handler (line 171) returns the sanitized JSON 404
   error envelope (`application/json`, `{"error":{"code":"not_found",...}}`)
   for `/login`.
5. The Browser therefore navigated to the runtime loopback `http://127.0.0.1:8563/login`
   and received a JSON 404 document, not Frontend HTML. In the H08/017
   validator snapshot `navigate` (`docs/source-snapshots/iam-p01-h08-018/scripts/iam-p01-browser-validation.mjs:354-372`)
   accepted any document whose `document.readyState` was `complete` and whose
   `location.pathname` matched; it never checked HTTP status, response
   content-type, final route or application root. `waitFor` then polled for
   `input[name="username"]` and `input[name="password"]` in the JSON document
   for 12 seconds and reported `journey.login-form`.
6. The actual Frontend source is not the cause: `apps/web-console/src/App.tsx:39`
   defines `/login` with `LoginPage`; `LoginPage.tsx:70,74` renders
   `input[name="username"]` and `input[name="password"]`; the built
   `apps/web-console/dist` exists and `ProductConsole` serves `/login` as
   `text/html` with its `/assets/*.js|css` when supplied the built directory.
   The workflow defect was the omitted/missing Frontend serving directory in
   orchestration, not Edge compatibility, a missing product login route, or a
   missing built artifact.

The exact HTTP response body from the H08/017 live run was not retained by the
old validator diagnostics, so the status/content-type above is established
from the deterministic backend-only serving contract plus the observed
`consoleDirectory: null` and `journey.login-form` failure; it is not claimed
from a retained raw response. H08/018 enhanced diagnostics will record the
bounded HTTP status/content-type/route/readiness on the next targeted run.

## 3. Full Browser journey contract audit matrix

Actual Frontend contracts inspected: `App.tsx`, `LoginPage.tsx`,
`session.tsx`, `AppShell.tsx`, `Sidebar.tsx`, `navigation.ts`,
`UsersPage.tsx`, `Dialog.tsx`, `SystemHealthPage.tsx`, shared-ui `Input`,
`SearchableSelect`, `DataTable`/`DataGrid`, `StatefulButton`, and the built
`apps/web-console/dist` assets.

| Check ID / step | Journey purpose | Route; auth/authz state | Actual component | Expected DOM/application state; selector contract | Fixture; expected API behavior | Readiness condition; success predicate | Negative security predicate | Evidence produced | Confirmed defects | Remaining live-only uncertainties |
|---|---|---|---|---|---|---|---|---|---|---|
| `journey.login-form` / `login` | Show credentialed login form before authentication | `/login`; unauthenticated, session restore completed | `LoginPage` via lazy route, `SessionProvider`, `StatefulButton` | `form`, `input[name="username"]`, `input[name="password"]`, `form button[type="submit"]`, inputs/button enabled; existing selectors match actual source | Prepared isolated fixture actor/password; initial `/api/v1/auth/me` 401/expired; no credential in DOM/storage | Bounded condition wait for HTTP 200 HTML at `/login`, route `/login`, readyState complete, login controls present and enabled; success records `login` after submit and authenticated shell | Credential never in URL/argv/evidence; no password echo; login failure does not masquerade as authenticated shell | `browser-journeys.json`, sanitized diagnostics with phase/route/status/content-type/selectors | H08/017 backend-only serving/RCA; old navigation lacked HTTP/content-type checks; old wait did not require enabled controls | Real Edge render timing, session restore timing, API login response and cookie behavior |
| `auth.submit` / `auth.login` | Submit credentials and reach authenticated shell | `/login` → `/system-health`; authenticated platform actor | `LoginPage.submit`, `session.login`, `StatefulButton` | Click enabled submit after React controlled input state commits (two animation frames) and form validity; wait for pathname != `/login` and `h1` | `POST /api/v1/auth/login` returns sanitized account and `Set-Cookie`; `GET /api/v1/auth/me` returns account | Condition-based bounded wait; success is authenticated shell reached; rejection/timeout classified `AUTHENTICATION_FAILED` | Login rejection/alert remains unauthenticated; no auth bypass or password logging | Completed `login`; diagnostics error categories/selector presence | Same-task DOM input set/click race and initializing-disabled-button race in old validator | Live cookie/CSRF/session behavior and actual backend error path |
| `users-heading` | Verify actual Users & Roles product page after login | `/users`; authenticated actor with platform enrollment fixture | `UsersPage`, `AppShell` | `main#main-content h1` with `Users & Roles` or Persian `کاربران و نقش‌ها`; actual source matches | `GET /api/v1/iam/users?...` permitted platform page | Wait for h1 then check exact localized heading inclusion; success records `users-heading` | No fabricated data/authorization inference from heading | Completed check; selector presence | Wait only checked h1 existence before checks (minor race) | Actual API directory response and policy result |
| `seven-sections` | Verify seven IAM section controls | `/users`; authenticated | `UsersPage` IAM sections `<section><nav>` | 7 buttons inside `main#main-content section > nav button`; old selector counted sidebar 6 group toggles + IAM 7 = 13 | No mutation; directory read fixture | Condition after Users page rendered; success exactly 7 buttons in IAM nav | Not a substitute for backend authorization | Completed check; selector presence | **Confirmed validator defect:** `nav[aria-label] button` counted 13, not 7; corrected to IAM section nav scope | Button visibility in actual viewport and localized labels |
| `platform-directory-state-or-denied-honest` | Verify directory state or honest denied/error UI | `/users`; authenticated + platform fixture | `UsersPage`, `DataGrid` (`Table`) | `main#main-content table[aria-label]` not `aria-busy`, or `role="alert"`, or `role="status"`; actual DataGrid always renders table and error row alert | `GET /api/v1/iam/users` returns valid page or sanitized denied/error state | Bounded wait for non-busy table/alert/status; success accepts either actual table or honest denial state | Errors/forbidden are not rendered as successful empty directory; no sensitive data | Completed check; selector presence | Old check could pass while table was still loading skeleton | Actual policy/RLS directory response and locale formatting |
| `create-user-dialog-receipt` (or legacy unavailable branch) | Open creation dialog, populate principal/display/password, commit operation and observe receipt | `/users`; authenticated platform authority from prepared fixture | `UsersPage` dialog, `Dialog`, `SearchableSelect` (language/timezone), `Input`, `Button` | `[role="dialog"] form`; direct `:scope > label > input` yields principal and display inputs; `input[type="password"]` yields password; `button[type="submit"]` submits; wait dialog closes and receipt/status or created principal appears | `POST /api/v1/iam/operations` `identity.create` commits version 1 receipt, Audit/receipt consistency; fixture actor enrolled for platform action | Wait dialog form, set React inputs, wait two animation frames, submit, bounded wait for receipt/dialog close; targeted fixture requires `create-user-dialog-receipt` | Password never logged/evidence; malformed/denied response does not show false receipt; no automatic replay | Completed check; auth/authz booleans; diagnostics | **Confirmed validator defect:** old `dialog.querySelectorAll('input')[2]` targeted Preferred language combobox, not password (5 inputs exist), so password stayed empty; old same-task state race; fixed semantic selectors and frame waits; legacy unavailable branch retained in general validator but rejected by targeted exact inventory | Actual backend policy/CSRF/transaction/Audit response and real DOM timing |
| `reload-stable-initialization` | Reload page and verify stable authenticated initialization | `/users` after `Page.reload`; session cookie + restore | `SessionProvider`, `ProtectedRoute`, `UsersPage`, `DataGrid` | Reload, wait `main#main-content h1`, table non-busy or alert, session remains authorized | `GET /api/v1/auth/me` restores same account; directory read remains authorized | Bounded reload readiness condition; success records `reload-stable-initialization` | Revoked/invalid session must not show protected shell; no credential marker | Completed check; diagnostics | Old wait only h1 (could race loading); strengthened directory readiness | Actual browser reload/session storage/cookie behavior |
| `shell-six-groups-twenty-three-entries` | Verify complete navigation shell contract | `/system-health`; authenticated | `AppShell`, `Sidebar`, `navigation.ts` (6 groups, 23 entries) | `[data-nexus-sidebar] [data-nav-group]` count 6; `[data-nexus-sidebar] a[data-availability]` count 23; current h1 present | No mutation; health API read | Condition wait for 6 groups + 23 entries + h1; success exact counts | No authorization implication from navigation | Completed check; selector presence | **Confirmed validator defect:** old assertion only `document.querySelector('nav, aside')`; weakened named contract; corrected to exact attributes | Actual responsive viewport and localized labels |
| `no-credential-marker-in-dom` | Negative browser credential exposure assertion | `/system-health`; authenticated | Whole document DOM | `document.documentElement.innerHTML` contains neither `eaag_controlled_session=` nor `password` | Session uses HttpOnly cookie; no credential in DOM/localStorage/sessionStorage | Success only when both absent; bounded check | Negative security predicate retained and not weakened | Completed check; diagnostics | None confirmed in product; diagnostic evidence itself excludes DOM/raw content | Real DOM in Edge under live login/reload |

No existing journey assertion was removed, skipped or replaced with an
unconditional pass. The legacy "create control unavailable in scope" branch is
retained for general scope honesty, but the dedicated targeted Runner requires
the exact 8-check inventory including `create-user-dialog-receipt`, so it
cannot pass a partial/denied branch as a successful targeted Browser run.

## 4. Minimal remediation implemented

No migration SQL, database grant/ACL, RLS policy, authorization predicate,
SECURITY DEFINER boundary, IAM business logic, Audit body, persistence or restart
behavior was changed. No Edge replacement or authentication bypass was added.

- `scripts/iam-p01-browser-contract.mjs` (new pure closed contract module):
  exact 8 expected journey check IDs, allowlisted selector/classification/error
  categories/timeouts/safe messages, content-type and route classifiers,
  navigation/login-form failure classifiers, bounded sanitized diagnostics
  builder and journey predicate helpers.
- `scripts/iam-p01-browser-validation.mjs`:
  - enables CDP `Network` and captures main-frame response status/MIME/URL
    classification, redirect marker, failed static asset request IDs (bounded
    count), and `Runtime.exceptionThrown` count (bounded), without retaining
    raw headers/body/URL query/DOM text/console text;
  - navigation now requires a captured 2xx HTML response at the expected path
    and complete document readiness before any journey assertion; distinguishes
    `NAVIGATION_FAILED`, `HTTP_RESPONSE_FAILED`, `UNEXPECTED_CONTENT_TYPE`,
    `UNEXPECTED_ROUTE_OR_REDIRECT`, and `DOM_READINESS_TIMEOUT`;
  - login form wait requires inputs and submit enabled; login fill/submit and
    create-dialog fill/submit are separated with two animation-frame yields so
    React controlled state commits before click; login form timeout distinguishes
    `FRONTEND_UNAVAILABLE`, `STATIC_ASSET_LOADING_FAILED`,
    `JAVASCRIPT_INITIALIZATION_FAILED`, `LOGIN_FORM_MISSING`,
    `LOGIN_FORM_SELECTOR_MISMATCH`, and `DOM_READINESS_TIMEOUT`;
  - corrected `seven-sections` scope, exact create-dialog input selection,
    non-busy directory/reload readiness, exact sidebar 6-group/23-entry check,
    system-health shell readiness wait; writes `expectedChecks`, `installedRevision`,
    per-journey predicates, authentication/authorization booleans and bounded
    diagnostics; accepts `--installed-revision` (runner passes `acc01_008`).
- `scripts/iam_p01_browser_readiness.py` (new Owner helper): reads attested
  run state/ownership, probes loopback `/api/v1/health/live`,
  `/api/v1/health/ready` and Frontend `/login` plus referenced `/assets/*` JS/CSS;
  verifies backend data, content type, HTML shell, served index identity equals
  built `index.html`, asset status/content-type/hash identity, serving directory
  binding, timeout bound and sanitized failure classifications; never emits
  response bodies/headers/credentials/exception strings.
- `scripts/iam-p01-h08-owner.ps1`: Full Owner runtime stages now default
  `-ConsoleDirectory` to `apps\web-console\dist`, reject missing/reparse
  directory or missing index/assets before Start, pass the resolved path, and
  verify `runtime-process.json` records the same running Frontend directory.
- `scripts/iam-p01-isolated-owner.ps1`: Browser stage refuses a runtime state
  with absent `consoleDirectory` or missing built `index.html` before invoking
  the Browser validator (fail-closed defense in depth).
- `scripts/acc01-iam-p01-owner-validation.ps1`: passes
  `--installed-revision acc01_008` to the production validator; H08/017 credential
  stdin transport and evidence registration remain intact.
- `scripts/iam-p01-output-contract.ps1`: extended closed sanitized Browser
  fallback diagnostic classification allowlist.
- `scripts/iam-p01-h08-browser-targeted-owner.ps1` (new executable Owner runner):
  verifies current candidate manifest/source inventory; executes all nine
  mandatory source gates; verifies pinned local PostgreSQL image; requires a
  new fresh direct child of `C:\OwnerProtected`; runs read-only Preflight and
  production Prepare (isolated `acc01_008` migration path with fixture
  actor/operator/enrollment); validates ownership, target attestation and
  candidate binding; runs AuthorizationCatalog, SQLRegression and AuditReview
  prerequisites; requires fresh interactive Owner approvals for the
  authorization body-set and installed Audit body hashes; builds the actual
  Frontend with `scripts/fp003-node.ps1 -Task build`; validates
  `apps/web-console/dist` index/assets and computes build/index/asset identity;
  rejects incorrect serving directory; starts actual isolated runtime with
  `-ConsoleDirectory`; verifies runtime state binding; runs separate Backend
  and Frontend readiness; runs the actual production Browser stage/validator
  via isolated-owner; validates exact expected/completed journey inventory,
  per-journey predicates, auth/authz evidence, runner report/diagnostics hashes,
  run/candidate/revision/browser identity binding, redaction and authoritative
  exit code; writes bound hash-registered evidence
  `iam-p01-h08-targeted-browser-validation-v1` and cycle report
  `iam-p01-h08-018-browser-targeted-owner-v1`; preserves target/evidence on
  success/failure; never retries, adopts, cleans, seals or claims full Owner
  validation.
  - Reused prerequisites: production source-gate runner, manifest/source
    integrity helper, pinned image check, Preflight/Prepare, catalog/SQL/Audit
    review, fixture enrollment, runtime start and Browser stage/validator/
    output-contract helpers.
  - Intentionally excluded from targeted run: full PostgreSQL behavioral suite,
    DurableHTTP, Restart/RestartValidation, Seal, Cleanup. Browser login and
    platform identity creation still exercise authentication and a protected
    mutation; catalog/SQL/Audit prerequisites are enforced. The targeted run
    never substitutes for Full Owner validation / upgrade validation / Seal /
    engineering acceptance and records `fullOwnerValidationSubstituted: false`.

## 5. Enhanced Browser diagnostics contract

Additive fields in `iam-p01-browser-validation-diagnostics-v1` (still strict
single JSON document, bounded and closed allowlisted):

- `runId`, `candidateSha256`, `installedRevision`, `stage`, `status`,
  `failureClassification`, `failedCheckId`, `journeyPhase`;
- `expectedRoute`, `observedRoute` (allowlisted route classes or `other`/`off_origin`,
  no query strings), sanitized numeric `loopbackOrigin`;
- `httpStatus`, `contentTypeClass` (`html/json/javascript/css/font/image/text/other/missing`),
  `documentReadiness` (`loading/interactive/complete/unknown`);
- `expectedSelectorIds` and boolean `selectorPresence` for allowlisted selector
  identifiers (login, IAM nav/table/dialog fields, shell/sidebar counts, health);
- `failedAssetCount` and `javascriptErrorCount` (bounded 0..999);
- `errorCategories` (closed allowlist, deduplicated bounded), `elapsedMs`
  (bounded), `timeoutCategory` (closed allowlist), completed check IDs/count;
- `browserExecutableSupplied`, sanitized `browserExecutableName`;
- `safeProcessExit` (`validatorExitCode`, browser exited boolean/code);
- fixed redaction flags including `credentialValuesIncluded:false`,
  `rawBrowserSessionTokensExcluded`, `cookiesExcluded`,
  `connectionStringsExcluded`, `rawExceptionExcluded`,
  `rawDomOrRequestBodyExcluded`, `bounded`.

Failure distinctions cover: browser launch, CDP connection/command, navigation,
HTTP response, content type, route/redirect, Frontend unavailable, static asset
loading, JavaScript initialization, DOM readiness timeout, login form missing,
login selector mismatch, authentication failure/rejection, authenticated
journey assertion failure, evidence generation failure, input failures and
unexpected failure. No raw HTML, DOM text, page source, request headers,
response bodies, raw URLs with query strings, browser storage, credentials,
cookies, tokens or console messages are captured. No screenshot artifact was
introduced.

## 6. Offline orchestration harness and results

`tests/identity/iam_p01_h08_018_browser_targeted_harness.ps1` drives the actual
`Invoke-BrowserTargetedOwnerWorkflow` and shared production output-contract,
manifest/source-gate, evidence and validation helpers with synthetic subprocess
fixtures only. Its 25 passing result keys cover: successful synthetic journey
orchestration, fresh-parent enforcement, candidate/manifest mismatch, mandatory
source-gate failure, preparation failure preservation, approval rejection,
missing Frontend build, incorrect serving directory, backend ready/Frontend
unavailable, unexpected content type, missing login form, selector mismatch,
readiness timeout, browser process failure, later-journey failure, empty/
partial/duplicate/mismatched journey inventory rejection, malformed diagnostics
rejection, run/candidate/revision mismatch rejection, credential redaction,
evidence registration on failure, authoritative nonzero exit and no automatic
retry/adoption/cleanup/target reuse. It reports
`syntheticFixturesOnly:true` and `realBrowserJourneyValidated:false`; synthetic
success is not real Browser success.

Executed offline validation (no Docker, live PostgreSQL/SQL, runtime start,
real Browser, real credential, external network or preserved-target access):

- H08/018 targeted tests: **9 tests, OK**, exit **0** (Node contract/diagnostics,
  actual readiness helper against local synthetic loopback servers, actual
  targeted runner synthetic harness, preservation/denylist).
- H08/017 regressions: **9 tests, OK**, exit **0**.
- H08/016 targeted Owner runner regressions: **17 tests, OK**, exit **0**.
- H08/015 regressions: **25 tests, OK**, exit **0**.
- H08/014 regressions: **9 tests, OK**, exit **0**.
- H08/013 orchestration regressions: **6 tests, OK**, exit **0**.
- Full H08 group (`test_iam_p01_h08*.py`): **164 tests, OK**, exit **0**.
- Full Application suite (nine groups): **222 tests, OK**, exit **0**.
- All nine mandatory offline source gates: `SourceIntegrity`, `Preservation`,
  `Application`, `Boundaries`, `Contracts`, `MemoryHTTP`, `Domain`, `Console`,
  `AuthorizationContracts`: exit **0** against final candidate (evidence paths
  and hashes in final offline report).
- Node `--check` for `iam-p01-browser-input.mjs`, `iam-p01-browser-contract.mjs`,
  `iam-p01-browser-validation.mjs`: exit **0**.
- PowerShell parser checks for 10 changed/related `.ps1` files: exit **0**.
- Python AST syntax checks for 9 changed/new Python files: exit **0**.
- Ruff (actual `.venv-fp005\Scripts\ruff.exe`) on changed Python files:
  `All checks passed!`, exit **0**.
- Frontend local offline validation via `scripts\fp003-node.ps1`: typecheck,
  test and build checks exit **0** (counts/output recorded in final report).

## 7. Foundation validation baseline comparison and disposition

Baseline commit `9ce8e8944783296704c2366d16ebf4ff8ef666a6` was extracted to an
offline temporary directory using `git archive` and `scripts/validate_foundation.py`
was run with the same local validation environment: **passed=true, 0 errors,
exit 0**. The current H08/018 working tree reports **324 errors, exit 1**:
91 relative-link errors in each preserved open-issues snapshot for H08/016,
H08/017 and H08/018 (273 total), 1 duplicate JSON property in the H05 manifest,
2 schema inventory errors for `schemas/platform/iam-p01.schema.json`, and 48
OpenAPI metadata/example errors for `packages/contracts/openapi/controlled-iam.yaml`.
Therefore the current failures are NOT pre-existing in the repository baseline.
H08/018 itself introduces 91 additional snapshot-copy link errors of the same
preservation category and no other foundation error. Comparison of baseline,
H08/017 state and current H08/018 state:

| Failure category | Observed in baseline commit? | Introduced by | Disposition / blocking assessment |
|---|---|---|---|
| Broken relative links copied into preserved `docs/source-snapshots/iam-p01-h08-016/.../open-issues-and-validation.md`, `.../h08-017/...` and new `.../h08-018/...` snapshots | No | H08 snapshot-preservation convention (H08/016, H08/017; one additional copy introduced by H08/018) | Snapshot copies are required byte-exact historical evidence and cannot be rewritten without violating preservation pins. Resolution requires Owner-approved foundation-validator policy (for example excluding immutable `docs/source-snapshots/**` from link checking or accepting a documented snapshot exception). **Unresolved; blocks final engineering acceptance while foundation gate is required to pass.** |
| `docs/acc01-iam-p01-h05-source-delta.json`: duplicate JSON property `runtimeValidationExecuted` | No | Earlier IAM P01 / H05 historical manifest, not H08/018 | Historical manifest artifact; modifying it would break preservation history. Requires Owner/architecture disposition (documented historical exception or approved migration of historical metadata). **Unresolved; blocks final engineering acceptance until disposition.** |
| `schemas/platform/iam-p01.schema.json` / `packages/contracts/openapi/controlled-iam.yaml`: schema inventory coverage, missing positive example and missing OpenAPI summary/description/security/tenant/audit/validation/example metadata | No | Earlier IAM P01 contract authoring (H05/H06-era uncommitted files), not H08/018 | Broad schema/OpenAPI rewrite is outside H08/018 authorized scope; no unrelated docs/schema rewrite performed. Requires Owner/architecture contract-completeness remediation and revalidation. **Unresolved; blocks final engineering acceptance until schema/OpenAPI foundation contract debt is fixed or explicitly dispositioned.** |

No foundation failure is attributed to the new H08/018 Browser code, handlers,
readiness helper, targeted runner or tests; H08/018 adds only one more preserved
snapshot copy in the already-classified link debt category. This foundation debt
is recorded explicitly and is not claimed resolved; Gate A/Production/Engineering
statuses remain unchanged.

## 8. Preservation and migration integrity

- H08/017 manifest archived byte-for-byte at
  `docs/acc01-iam-p01-h08-017-source-delta.json` with SHA-256
  `118b03804b0614045acf913ef38ccc0eb8283364e5d806c507cf9fa854f86ef9`.
- 16 pre-H08/018 snapshots preserved under
  `docs/source-snapshots/iam-p01-h08-018/` (including H08/017 Browser harness
  updated only to supply the now-required synthetic console directory).
- Failed H08/017 run `nexus-val-49398973d03144cf97312d6dd53da0a3` is in
  `PRESERVED_RUNS`; preserved private parent was not accessed, reused, adopted,
  restarted, modified or cleaned.
- All `acc01_001`-`acc01_008` migration SQL is byte-for-byte unchanged;
  `acc01_008` remains
  `75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f`.
  No database grants/ACLs, RLS, authorization predicates, SECURITY DEFINER
  boundaries, IAM logic or Audit function bodies changed.
- Final manifest: `docs/acc01-iam-p01-source-delta.json`, schema
  `iam-p01-h08-018-source-v1`, status
  `IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION`,
  **245** task paths (**22 changed rows**, **223 preserved rows**; manifest
  self-excluded from rows and emitted by SourceIntegrity). Predecessor:
  `docs/acc01-iam-p01-h08-017-source-delta.json`.

## 9. Exact Owner commands and validation strategy

The next live execution must be the **Targeted Live Browser Validation**, not
Full Owner validation. Use a new fresh direct child of `C:\OwnerProtected` and
the Owner-reviewed Edge executable; interactive prompts require the exact
independently reviewed authorization body-set SHA-256 and installed Audit body
SHA-256. Preserve target/evidence on success or failure; never retry, adopt,
continue, clean or reuse a failed target.

```powershell
pwsh -NoProfile -File .\scripts\iam-p01-h08-browser-targeted-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-018-browser-targeted-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -BrowserExecutable 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
```

The runner defaults the built Frontend serving path to `apps\web-console\dist`
(and rejects any explicit path that differs). It builds it via the pinned local
toolchain (`scripts/fp003-node.ps1 -Task build`) before Start. On success it
prints `Evidence: <targeted evidence directory>` containing
`targeted-browser-validation.json`, `browser-readiness.json`, the registered
Browser evidence hashes and cycle `report.json`; on failure it preserves the
same evidence and returns the authoritative nonzero exit code.

Only after a passed targeted Browser run may the Owner perform a **subsequent,
separate fresh Full Owner validation** (never reuse the targeted target; new
fresh parent and new approvals):

```powershell
& .\scripts\iam-p01-h08-owner.ps1 -OwnerRun `
  -PrivateParent ("C:\OwnerProtected\IAM-P01-H08-018-full-" + [Guid]::NewGuid().ToString('N')) `
  -Image 'postgres@sha256:86e0b703649d7a792bd9243ee28afc9d8f7c6b2b5638077c9d6882d4d472bbfd' `
  -RuntimeStages `
  -ConsoleDirectory '.\apps\web-console\dist' `
  -BrowserExecutable 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
```

Validation strategy: offline gates/tests are complete and need not be repeated
before the next live attempt; run the targeted Browser runner first to obtain
actual login/dialog/readiness/API evidence on a fresh target with only the
required Browser prerequisites. Only if it passes, run Full Owner validation
once on a separate fresh target to cover full PostgreSQL behavioral,
DurableHTTP, Restart/RestartValidation, Browser and Seal gates. Do not merge
the two runs or reuse either target.

**Final status: `IAM-P01-H08-018_OFFLINE_VALIDATED_PENDING_TARGETED_LIVE_BROWSER_VALIDATION`.**
Gate A BLOCKED; Production DISABLED; Engineering Acceptance NOT ACCEPTED.
