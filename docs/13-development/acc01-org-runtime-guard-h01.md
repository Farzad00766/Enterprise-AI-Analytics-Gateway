# ACC-01-ORG-RUNTIME-GUARD-H01

Status: **ACC-01-ORG-RUNTIME-GUARD-H01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Validation orchestration hotfix only. Gate A BLOCKED; Production DISABLED.
No engineering/runtime acceptance, ACC-01-IAM or ACC-02 implementation.

## Baseline and successful evidence

Previous candidate:
`86ebc95458ef5335ed8397c2bdbaef2cc52f77842c51a7114bc36a0b263fc7f1`.
Exact byte archive:
`docs/acc01-org-runtime-guard-h01-previous-source-delta.json`.

Owner reports full source/Console checks, 704 successful backend executions,
isolated PostgreSQL behavioral/security parity and cleanup, retained 004→005
migration and independent structural verification, application build/recreation
and deployment validation completed successfully. None is invalidated merely by
this candidate change; none is relabeled as execution evidence for this hotfix.

Owner independently verified the deployed application:

```text
fingerprint: 3749e1324ea5b99ec2d8ded9b991e0d5aae3bcbc56ab8dab66ea849a906a9eca
image: sha256:6849301be7fc227eda9d69a6e766e56283decd727b17579216476ebca121ac66
container: 2020db17fc6d770eb34268fdbb1775632659a93d22c928ea35732972fc40ab37
cluster: 7720967072081985574
revision: acc01_005
productionAllowed: false
memoryFallbackEnabled: false
```

DurableHTTP fails before its journey with runtime-app-inspect/TargetGuardRejected
despite independently verified Docker facts and readiness HTTP 200.
The assistant has not executed tests, validators, Docker, HTTP/SQL connections,
migrations, runtime, cleanup, installation or Git commands.

## Confirmed source defects; no invented root cause

1. The compound `Assert-RunningApplication` threw the same message for missing
   app, running state, reference, image ID, fingerprint, Compose labels and
   readiness. `Get-TaskAppFacts` left runtime-app-inspect as the active operation,
   so **even a later readiness rejection could be reported as app inspection**.
2. `Test-AppReady` suppressed all exceptions into false, indistinguishable from
   non-200. This obscured parameter/proxy/HTTP/response issues.
3. App inspection accepted any positive number of output lines and used only the
   first, allowing unexpected success output to be ignored. Guard assignments did
   not explicitly validate return cardinality/type for fingerprint/image/app.
4. The cached fingerprint branch returned validated data without restoring the
   process fingerprint variable, unlike the cold branch. Use-OwnerEnvironment
   does restore it, so this asymmetry is **not proof** of the DurableHTTP failure.
5. Browser previously emitted a checklist without checking the current app.
   It now uses the same prepared environment and guarded readiness boundary.

The precise observed runtime cause remains **unconfirmed**. No source evidence
justifies claiming a startup delay, stale image, ordered-dictionary bug, proxy
failure or fingerprint mismatch. The correction exposes these boundaries and
rejects malformed output without weakening a comparison.

## Context review and implementation

Runtime uses Use-OwnerEnvironment then Ensure-Runtime; fingerprint computation
is normally cold during setup and cached during final app assertion.
DurableHTTP and Restart use Use-OwnerEnvironment then Assert-RunningApplication;
their cache is also populated during setup. These are separate PowerShell
processes, not a shared cache. Browser now follows that same preparation.

Use-OwnerEnvironment still validates exactly one fingerprint dictionary, silent
compose/env writers, five Compose arguments, resolved cluster and Owner settings,
and removes inherited COMPOSE_* selectors. The hotfix preserves these checks.
Get-RuntimeFingerprint validates cold JSON and cached ordered dictionary and
now restores NEXUS_RUNTIME_FINGERPRINT on either path. Stage initialization and
process environment restoration are unchanged.

Invoke-DockerCapture still rejects nonzero native exit and captures no stderr
content; it now explicitly rejects non-string success values. Get-ImageFacts
uses the same capture helper, exact one-line/two-field parsing and digest formats.
Get-TaskAppFacts requires one full container ID, one six-field inspection line,
and separates discovery from inspection. No string from external output becomes
an operation identifier or unrestricted failure message.

The assertion captures fingerprint/image/app output as explicit arrays, checks
cardinality/type, uses dictionary indexing for image/app fields and checks each
original comparison separately. No missing field becomes an accepted condition.
The existing Runtime-only build/recreate path remains distinct: acceptance callers
do not catch the guard and rebuild to evade it. **Do not rerun Runtime for this
hotfix:** it is not needed to apply an orchestration change.

Get-AppReadiness returns one bounded dictionary: ready bool, reason
(status/exception/shape) and numeric status. Invoke-WebRequest explicitly uses
NoProxy, fixed numeric-loopback URL, three-second timeout, no redirects and
SkipHttpErrorCheck, so non-200 is distinct from transport/parameter exceptions.
No response body, headers, proxy configuration or exception text is serialized.
Test-AppReady remains a bool compatibility adapter for polling/outage checks.
Assert-AppReady throws sanitized specific reasons and requires status 200.
Wait-AppReady retains its existing bound; this is not a longer-delay workaround.

New source-owned diagnostic operations:

```text
runtime-app-discovery
runtime-app-inspection
runtime-app-running
runtime-app-image-reference
runtime-app-image-id
runtime-app-fingerprint
runtime-app-project
runtime-app-service
runtime-app-readiness-exception
runtime-app-readiness-status
runtime-app-readiness-shape
runtime-app-fingerprint-shape
runtime-app-image-shape
runtime-app-facts-shape
```

New-ValidationFailureDiagnostic recognizes only this closed list; native exit,
existing safe PowerShell error IDs and sanitized context behavior remain.
Restart's pre/post/recovery assertions use the same guard; outage Test-AppReady
still returns false on failure and the independent unavailable probe is retained.
Browser still requires manual Owner acceptance; a guard pass is not acceptance.

## Runtime inputs and evidence continuity

The runtime fingerprint's explicit files/directories were inspected in
`scripts/acc01_runtime_fingerprint.py`: application/package sources, build inputs
and Dockerfile are included; orchestration scripts, tests, docs and manifest are
excluded. **Every changed file is outside that inventory.** No new app build,
recreation, Docker topology change or DB migration is required. Preserve the
existing image/container and all completed evidence.

The prior candidate and its source/Console, isolated, migration and deployment
evidence remain immutable historical records for that candidate. This candidate
references them as Owner-reported continuity, never edits/reseals their candidate
hashes. The exact changed-file delta is limited to orchestration/tests/docs and
integrity; no runtime inputs, migration bytes, fixtures or authorization changes.
New focused/full source checks and remaining acceptance stages must emit new
evidence for the **new** candidate. Existing exact-candidate isolated/migration
gates are not weakened or retargeted. They are not invoked again: the already
committed migration does not need another gate invocation or replay.

DurableHTTP checks the actual current fingerprint/image/container using fresh
inspection and HTTP readiness; it does not accept a historical deployment report
instead of those checks. If this now identifies a real mismatch, stop and inspect
the new specific code—do not rebuild, reset or repeat migration automatically.
If source validation finds unexpected runtime-input changes, continuity no
longer follows from this bounded hotfix and must be reassessed.

## Authored regression coverage

`tests/fp005/acc01-runtime-guard.tests.ps1` loads named AST functions only; it does
not dot-source the dispatcher. Docker and HTTP calls are mocked. Cases cover:
valid running app; discovery cardinality; inspection shape/noise; every running,
reference, image-ID, image/app fingerprint and Compose-label mismatch;
fingerprint/image/app output contamination; cached environment restoration;
Runtime/DurableHTTP/Restart/Browser shared setup with ambient proxy present;
HTTP exceptions, 503, redirects, response contamination; fail-closed bool polling;
and sanitized diagnostic serialization. Existing regressions are retained.
The new test is included in SourceContracts.
No tests have been executed by the assistant; mock regressions are not runtime
evidence or confirmation of the original failure cause.

## Consolidated Owner commands

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$config = 'C:\OwnerProtected\acc01-demo.env'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'

# 1. Focused pure PowerShell regression; no Docker/HTTP/native deployment.
& pwsh -NoProfile -File .\tests\fp005\acc01-runtime-guard.tests.ps1
if ($LASTEXITCODE -ne 0) { throw 'STOP: runtime guard regression failed.' }

# 2. New-candidate source integrity and complete source regression/contracts.
# Existing tests remain, and the focused test is also wired into this stage.
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage SourceContracts -Python $python
if ($LASTEXITCODE -ne 0) { throw 'STOP: candidate/source validation failed.' }

# 3. Remaining acceptance only; preserve existing image/container initially.
# DurableHTTP performs fresh read-only guard checks before starting the journey.
foreach ($stage in @('DurableHTTP','Restart','Browser')) {
    & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
        -OwnerRun -Stage $stage -Python $python -ConfigFile $config -TaskId $task
    if ($LASTEXITCODE -ne 0) { throw "STOP: $stage failed; inspect its specific sanitized operation." }
}
```

The Owner reports the previous failures occurred before the HTTP journey.
DurableHTTP therefore expects its existing fresh-checkpoint prerequisite to hold.
If a checkpoint already exists, stop; do not delete/overwrite it to rerun a
journey. Restart intentionally restarts the app and exercises its existing
guarded DB outage/recovery test; these are remaining acceptance effects, not a
new build or migration. Browser emits a pending manual checklist, not a pass.
No Runtime, Fresh, All, upgrade/parity, isolated Plan/Run/cleanup or reset is
required by this hotfix. Existing successful evidence is preserved.

## Exact changed-file inventory and limits

1. `scripts/acc01-org-owner-validation.ps1`
2. `tests/fp005/acc01-runtime-guard.tests.ps1`
3. `docs/13-development/acc01-org-runtime-guard-h01.md`
4. `docs/13-development/acc01-org-ux-r02.md`
5. `docs/13-development/open-issues-and-validation.md`
6. `docs/acc01-org-runtime-guard-h01-previous-source-delta.json`
7. `docs/acc01-org-source-delta.json`

Byte sizes/hashes and preserved inventory are in the current manifest; its
self-hash is provided in the delivery reply. No existing evidence files,
runtime inputs, migrations, product/schema/security code, grants or Docker
topology changed. Owner execution must confirm the new diagnostics and remaining
acceptance behavior; the exact original rejection remains an evidence gap.
