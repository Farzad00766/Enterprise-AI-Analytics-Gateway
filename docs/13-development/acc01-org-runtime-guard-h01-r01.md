# Runtime guard H01-R01 — full-context readiness correction

Status: **ACC-01-ORG-RUNTIME-GUARD-H01-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A BLOCKED; Production DISABLED. No engineering/runtime acceptance.
No ACC01-IAM or ACC02 implementation.

## Baseline and confirmed findings

Authoritative prior candidate:
`67fe27da49609714c18743a11ead8ee36cff6f716f891370012d47d26e405a91`.
Exact archive: `docs/acc01-org-runtime-guard-h01-r01-previous-source-delta.json`.
Owner reports integrity, 109 pure guard assertions, 162 domain/backend, 392
regression, contracts and existing runtime/fingerprint checks passed.
Owner's AST-extracted actual helpers also passed on PowerShell 7.7.1, with one
BasicHtmlWebResponseObject/HTTP 200, one readiness IDictionary and true Boolean.
Original full-stage failure evidence remains unchanged:
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-14fe47ffa4d147b78f3d53a9bf976376\report.json`.

Confirmed source findings:

- Successful Assert-AppReady left `runtime-app-readiness-shape` active. Thus a
  later failure could be attributed to a readiness-shape check that had passed.
  Success now advances to guard completion and integrity-result construction.
- The same identifier covered helper cardinality/type, field types, reason,
  consistency and upstream HTTP shape. These now have distinct operations.
- HTTP status was coerced to int without first validating its type; malformed
  values could be accepted by coercion or conflated with HTTP exceptions.
  Accept only actual Int32/HttpStatusCode values in 100–599.
- Existing unit context tests mocked HTTP with PSCustomObject and extracted
  selected functions; they did not execute the full validator dispatcher.

**The exact full-stage rejection remains unconfirmed.** The Owner's successful
helper results are preserved, not contradicted. No evidence supports asserting
that a specific proxy, dictionary, command-shadowing or startup problem caused it.
This bounded correction fixes the above contract/attribution defects and supplies
the actual read-only execution context needed for verification.

## Narrow implementation and context review

The script establishes ErrorActionPreference Stop, StrictMode Latest and disables
native-command preference exceptions. Its dispatcher initializes Python path,
suppresses bytecode/user-site loading and restores process variables in finally.
Use-OwnerEnvironment loads the exact config/resolved cluster, obtains the
fingerprint, writes its stage-owned compose.env, installs Owner environment values,
clears inherited Compose selectors and returns five arguments. Set-OwnerEnvironment
does not intentionally emit success output. None of those mechanics changes here.

Invoke-WebRequest still uses the fixed numeric-loopback URL, NoProxy, no redirects,
three-second timeout and SkipHttpErrorCheck. No proxy config is logged or
changed. Command resolution is observed as `UtilityCmdlet` only for the actual
Microsoft.PowerShell.Utility cmdlet; anything else is classified `Other`, never
serialized as a command object or used as an unconditional success path.

Readiness output keeps its existing ready/reason/status contract, adding only
fixed upstream-shape codes when needed. The assertion checks individually:

```text
runtime-ready-http-cardinality
runtime-ready-http-status-property
runtime-ready-http-status-type
runtime-ready-helper-cardinality
runtime-ready-helper-type
runtime-ready-fields
runtime-ready-boolean
runtime-ready-reason
runtime-ready-inconsistent
runtime-ready-http-exception
runtime-ready-http-status
```

The diagnostic operation allowlist recognizes those exact strings. No arbitrary
reason is interpolated without allowlist validation. An actual successful
assertion advances beyond readiness, preventing stale attribution. Missing
dictionary fields, non-Boolean ready, invalid status/reason and false-ready/200
or true-ready/non-200 contradictions fail closed. Existing runtime identity,
image, fingerprint and Compose comparisons remain intact.

`report.json` now includes bounded `readinessMetadata`: capped output counts,
approved response/status/helper type labels, property/field/type/consistency
Booleans, numeric HTTP status and approved command classification. No body,
headers, credentials, config values, raw type names, command objects or exception
messages are recorded. HTTP shape codes also remain attributable when propagated
through the helper dictionary. Exceptions are separate from non-200 status.

## Full-validator read-only entry point

`-Stage Readiness` dispatches directly to **Invoke-DurableHTTP -ReadinessOnly**.
It retains active DurableHTTP context, same config/environment initialization,
same cached fingerprint and same Assert-RunningApplication path. It additionally
verifies source integrity and TaskId/config agreement, then writes
`full-context-readiness.json` and returns **before** checkpoint/journey code.
The normal finally/report/environment restoration path still runs.

It executes read-only Docker inspections and the readiness GET only. It never
builds, recreates/restarts containers, runs SQL/migrations, writes business data,
invokes the journey, or changes topology. Local stage evidence and compose.env
are written as usual; “read-only” means protected/runtime resources, not absence
of evidence files. It is not manual Browser or engineering acceptance.

`tests/fp005/acc01-readiness-context.tests.ps1` invokes this actual entire script
in-process and in an independent no-profile pwsh process without HTTP/Docker
mocks or AST-only extraction. It is Owner-operated and intentionally excluded
from offline SourceContracts. The original pure regression file is extended for
each new contract rejection; all previous security and guard cases remain.
SourceContracts continues to run the pure file.

## Owner commands — stop at first failure

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$config = 'C:\OwnerProtected\acc01-demo.env'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'

# Pure focused regressions (no actual Docker or HTTP).
& pwsh -NoProfile -File .\tests\fp005\acc01-runtime-guard.tests.ps1
if ($LASTEXITCODE -ne 0) { throw 'STOP: focused readiness contracts failed.' }

# Current candidate integrity and complete source/contracts regression.
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage SourceContracts -Python $python
if ($LASTEXITCODE -ne 0) { throw 'STOP: new-candidate source validation failed.' }

# Actual read-only full validator, including both execution contexts.
& pwsh -NoProfile -File .\tests\fp005\acc01-readiness-context.tests.ps1 `
    -OwnerRun -Python $python -ConfigFile $config -TaskId $task
if ($LASTEXITCODE -ne 0) { throw 'STOP: inspect the new report readinessMetadata and specific operation.' }

# Continue only after full-context readiness succeeds.
foreach ($stage in @('DurableHTTP','Restart','Browser')) {
    & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python -ConfigFile $config -TaskId $task
    if ($LASTEXITCODE -ne 0) { throw "STOP: $stage failed; preserve its candidate-bound evidence." }
}
```

To reproduce just the full-stage boundary:

```powershell
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Readiness -Python $python -ConfigFile $config -TaskId $task
if ($LASTEXITCODE -ne 0) { throw 'STOP: readiness failed; do not start the journey.' }
```

Do not delete an existing journey checkpoint. If one exists, stop rather than
force a fresh journey. Restart retains its existing intentional app restart and
guarded outage/recovery acceptance effects; it is not part of Readiness.
Browser remains a pending manual acceptance checklist.

## Evidence continuity, inventory and limitations

Changed files (exact byte sizes/hashes are in the current manifest):

1. `scripts/acc01-org-owner-validation.ps1`
2. `tests/fp005/acc01-runtime-guard.tests.ps1`
3. `tests/fp005/acc01-readiness-context.tests.ps1`
4. `docs/13-development/acc01-org-runtime-guard-h01-r01.md`
5. `docs/13-development/acc01-org-ux-r02.md`
6. `docs/13-development/open-issues-and-validation.md`
7. `docs/acc01-org-runtime-guard-h01-r01-previous-source-delta.json`
8. `docs/acc01-org-source-delta.json`

All changes remain outside the runtime fingerprint input inventory. Preserve the
existing image/container; no rebuild, isolated integration, migration or reset.
Historical successful evidence retains its original candidate hash. New source,
full-context readiness and remaining acceptance produce new candidate-bound
evidence; no old evidence is edited/resealed or silently reused as a new pass.

No product logic/schema/authorization/RLS/privilege/topology or frozen migration
source changed. Assistant execution: source inspection/hashing/archive preparation
and authoring only; no tests, validators, Docker, HTTP/SQL, runtime, cleanup,
installation or Git operations. Original root cause and actual full-context
resolution require Owner execution; no runtime success is claimed from mocks.
