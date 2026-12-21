# ACC-01-ORG-UX-FINAL-H02 — Settings alignment and tab deep links

Status: **ACC-01-ORG-UX-FINAL-H02_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Owner selected source-only investigation/correction of both screenshot findings.
Gate A BLOCKED; Production DISABLED. No engineering acceptance.
No ACC-01-IAM/ACC02 implementation.

## Confirmed source causes and bounded changes

**Alignment:** the floating list no longer occupies form flow, but Organization
Settings used `items-end` for whole field groups. TimezoneSelect's persistent
helper text made its group taller and lifted its input relative to neighbours.
The form now top-aligns groups; the three simple field labels use explicit block
spans, giving them the same label/control spacing as SearchableSelect. The Save
button has the corresponding label-row offset (1.25rem line + .375rem gap).
No Locale/Policy value, handler or persistence logic changes. The selector's
portal, Radix direction fix, search, themes, focus and dismissals are untouched.

**Plain Not found:** `console_runtime.ProductConsole` rejected every nonempty
query string before SPA matching. The application intentionally uses
`/organizations/<id>?tab=settings`, so direct navigation/refresh of that existing
UI route returned plain text 404 instead of index.html. The second screenshot is
consistent with this source defect. Whether the Owner reached it via refresh,
direct navigation or another action was not supplied; no claim about that
interaction or a separate Save bug is made.

Allow **only** one exact ASCII query on an Organization detail path:

```text
tab=overview
tab=workspaces
tab=settings
tab=lifecycle
```

This is product-shell routing compatibility, not an API/business-logic change.
The known Organization ID syntax is retained. No query values enter a filesystem
path or a protected API request. Unknown/duplicate/encoded/additional queries,
asset queries, other routes and malformed paths remain rejected. API-like paths
still delegate to the protected API before SPA handling. Same numeric-loopback
Host/client checks, forwarding-header denials, GET/HEAD-only serving, path/link
guards, size limits, content types and security headers are unchanged.
Serving the same shell for a foreign/nonexistent Organization conveys no tenant
data or authority; the real API still enforces identity, scope and Policy.

Reviewed the installed shared/Velora foundation and relevant host/console
README/subsystems. These changes reuse existing controls and layout utilities;
no dependency, custom overlay framework or unrelated Settings redesign.

## Authored regression coverage

- `test_acc01_console.py`: GET/HEAD known tab deep links, exact shell response
  without resource disclosure, API delegation including foreign IDs; duplicate/
  unknown/encoded queries, asset/other-route queries, remote/alias/forwarded
  requests and POST still denied. Existing tests are retained.
- `org-management.test.tsx`: client starts directly at the Settings-tab URL;
  normalized field structure and action offset; popup remains outside the form;
  form subtree stays stable on opening; Locale unchanged and no PATCH issued.
  Existing save, eligibility and denial tests remain.

DOM structure checks are **not pixel-level layout evidence**. Actual input/Save
coordinates and responsive/RTL label alignment still require Owner browser checks.
Pure ASGI tests are not a deployed refresh/HTTP execution result.

## Exact inventory and continuity

Changed files:

```text
apps/control-plane/src/eaag_control_plane/console_runtime.py
apps/web-console/src/features/organizations/OrganizationsPage.tsx
tests/fp005/test_acc01_console.py
apps/web-console/src/features/organizations/org-management.test.tsx
docs/13-development/acc01-org-ux-final-h02.md
docs/acc01-org-ux-final-h02-previous-source-delta.json
docs/acc01-org-source-delta.json
```

Previous candidate archived unchanged:
`493f971bf93e041ca5eb2692995a76d655e3262ed11dedff19c88cf92425d728`.
All historical evidence and the existing hierarchy checkpoint are untouched.
Backend business/API/schema/authorization/RLS/privileges, migrations and Docker
topology are unchanged. The console-shell wrapper changes only the bounded
query-routing contract above.

Three runtime fingerprint inputs changed: console_runtime.py,
OrganizationsPage.tsx and its source-root test file. A new application image/
fingerprint is required; Owner computes it through the existing guarded workflow.
The backend console test is not a runtime input. Historical source/deployment
evidence retains its original candidate; do not relabel it as the new result.

No new journey, migration, database reset or isolated PostgreSQL validation is
needed. Existing UI/reference-data and database evidence remains applicable to
unchanged semantics. Fresh source/Console/deployment and targeted browser results
must bind this candidate. The earlier response-hydration risk remains separate.

## Consolidated Owner commands

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$config = 'C:\OwnerProtected\acc01-demo.env'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'
$oldPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = @(
        "$PWD\packages\domain\src", "$PWD\packages\application\src",
        "$PWD\packages\persistence\src", "$PWD\apps\control-plane\src",
        "$PWD\scripts"
    ) -join [IO.Path]::PathSeparator
    & $python -B -m pytest -q -p no:cacheprovider tests/fp005/test_acc01_console.py
    if ($LASTEXITCODE -ne 0) { throw 'STOP: console routing/boundary tests failed.' }
} finally { $env:PYTHONPATH = $oldPythonPath }

# Console runs frontend typecheck, existing/new tests and build.
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Console -Python $python
if ($LASTEXITCODE -ne 0) { throw 'STOP: Console validation failed.' }
# Runtime includes SourceContracts under the existing wrapper, then updates
# APP ONLY as required by the new fingerprint; PostgreSQL is not migrated.
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Runtime -Python $python -ConfigFile $config -TaskId $task
if ($LASTEXITCODE -ne 0) { throw 'STOP: source/deployment verification failed.' }
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Readiness -Python $python -ConfigFile $config -TaskId $task
if ($LASTEXITCODE -ne 0) { throw 'STOP: runtime readiness failed.' }
```

Use the newly deployed application in the Owner's browser:

1. Open an existing Organization Settings URL at `127.0.0.1:8765`; refresh and
   paste the same `?tab=settings` URL into a new tab. Both must load the app,
   authenticate normally and select Settings—not return plain Not found.
2. Repeat known tab URLs and confirm protected resource denial for an unavailable
   Organization remains an API/client result, not newly disclosed data.
3. At the screenshot's wide viewport compare Business timezone, Locale, retention,
   locality and Save rectangles before/during/after popup open. Input/button
   tops must align and must not move on open/close. Repeat narrow and RTL layouts.
4. Verify search, keyboard, selection, internal scroll, outside dismissal and
   Escape without saving; the existing selected value is not persisted by merely
   opening the control. Keep the earlier modal/light/dark checks.
5. Retain fresh candidate/fingerprint-bound evidence and preserve checkpoint hash
   `b77c5d9676e78a1cda06147faf780152c23c19645040e13ecc93a021539b21eb`.

Do not run DurableHTTP's fresh journey, Fresh, All, migration or isolated Plan
to validate these screenshots. Do not delete/rename the checkpoint.

Publication allowlist is the new manifest's exact changedFiles paths plus the
manifest and the two unchanged final reconciliation annexes:
`docs/acc01-org-final-historical-source-delta.json` and
`docs/13-development/acc01-org-final-evidence-reconciliation.md`.
Exclude all unrelated working-tree changes, protected credentials/checkpoints
and external evidence directories. Owner reviews actual Git diff before staging.

Assistant performed source inspection, source-byte hashing/archive preparation
and authoring only. No tests, validators, Docker, HTTP/SQL requests, deployment,
dependency installation or Git operations were executed.
