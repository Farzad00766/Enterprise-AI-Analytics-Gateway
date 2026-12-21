# ACC-01-ORG — final evidence reconciliation

Status: **ACC-01-ORG_FINAL_EVIDENCE_RECONCILED_PENDING_OWNER_ACCEPTANCE**.
This is a reconciliation annex, **not engineering acceptance**.
Gate A BLOCKED; Production DISABLED. ACC01-IAM/ACC02 remain outside scope.

## 1. Decision: do not repeat the journey

The existing checkpoint is genuine historical journey output, not stale garbage
to remove. Preserve it exactly. Do not rerun DurableHTTP's fresh-journey stage:
its checkpoint-exists precondition correctly prevents another mutating journey.
The current operation label `runtime-app-integrity-result` is stale at that
precondition, not evidence that readiness failed. This finding does **not**
explain all prior readiness failures.

Shortest defensible closure:

1. Retain the successful historical journey/restart/outage evidence under its
   original candidate; retain current source, isolated parity, 005 migration,
   deployment and readiness evidence under their actual candidates.
2. Verify current existing checkpoint resources with the existing probe's
   **restart mode directly**, without restarting Docker or replaying the journey.
3. Obtain current manual UI acceptance (or an explicit existing manual record);
   a Browser-stage success alone is not manual acceptance.
4. Obtain an explicit Owner disposition of R03-RESP-001 and the evidence bridge
   for changed creation responses. Do not silently call either fully proven.
5. Owner may then grant **bounded** ACC-01-ORG engineering acceptance with those
   named limitations, or require separately authorized targeted work. Recommend
   against unconditional/production-ready acceptance while the response risk is
   unresolved. No automatic next package follows.

No product or orchestration code is changed by this reconciliation. Only this
annex and an exact historical manifest archive are added. The tested current
candidate manifest remains **unchanged**, avoiding another candidate-validation
cycle merely to document evidence.

## 2. Verified identities and inspection limits

Historical manifest was located through
`docs/13-development/acc01-org-pencil-ui-handoff.md:107–110`:

```text
C:\Users\user\AppData\Local\Temp\opencode\acc01-org-pencil-r10-candidate-manifest.json
SHA-256 d057ad41249211780da945b57fef7660c6b3c84353e4976cef7f8b1ff57a2852
22374 bytes
```

An exact copy is now at `docs/acc01-org-final-historical-source-delta.json`.
No historical manifest was rewritten. Its later archive file timestamp
(17:17 UTC) is not the time of the 14:13 journey.

Current manifest:

```text
docs/acc01-org-source-delta.json
SHA-256 b7b8f7a9dfe53ebff5ef44059bcf074df89daec99faaa3f0dd8a8cd87a3fd94d
```

Source-byte inspection found all **122 changed-file entries and 21 preserved
entries** matched their current manifest hashes; no Git commands were used.
The manifest is a declared candidate inventory, not a complete historical Git
tree. Absence of a path from the old inventory means **newly inventoried**, not
proof that the file did not exist historically. Old source bytes for every
changed file are not available here, so no complete historical line-level audit
is claimed.

The assistant read source, supplied reports/sanitized probe evidence and checkpoint
metadata/relationships, computed file hashes, and authored this annex/archive.
No tests, validators, Docker, HTTP/SQL requests, migrations, runtime, cleanup,
dependency installation or Git operations were executed. An initial read-only
PowerShell metadata command had a syntax error and was corrected; it performed
no writes. Existing checkpoint/evidence were never modified.

## 3. Historical evidence integrity and checkpoint relationship

Reports are in `C:\Users\user\AppData\Local\Temp\opencode\`, directories below.
All three reports say passed, bind candidate `d057…2852` and disallow production.

| Report directory | Stage | SHA-256 of report.json |
|---|---|---|
| acc01-org-validation-9a777d3741fc4b098733ba43f1aa8e33 | DurableHTTP | ed7ac6b86c091be0c2c216667530ae3ec024460f6c608496b4a0d533de4d95d8 |
| acc01-org-validation-dc8030d36240433a9d1da683eb429791 | Restart | c8d51970d7ec2c55b0e1c1ed0c0cf42590e31e9cd0a7095f9462c23bf799a010 |
| acc01-org-validation-877fa78923e344f09bc5a1fe5e3669c7 | Browser | 916cca49233cb32d10cdcf9703db30a1e1ed91025952a5d3aa76692ad17c77af |

Linked evidence files, inspected as existing records:

| File in corresponding directory | Result | SHA-256 |
|---|---|---|
| durable-hierarchy-journey.evidence.json | 44/44, zero failed/skipped; checkpoint.write passed | e9f424b211300663498ab9699be0a52f8347c3a10824aee7a10438db355228c2 |
| durable-hierarchy-restart.evidence.json | 12/12; checkpoint.validate passed | ba5a76cb0abef188cfbedb872029ea3ab6ee49ac68a1f7ad0f8ff782ffd9f255 |
| outage-fail-closed.evidence.json | 3/3 | 47fe567ce10d34f55e0d6acde8372bcc9dd27409f6add5f8480577f25bef7339 |
| r09-durable-provisioning.json (journey directory) | matching hierarchy references; revision acc01_004 | 298cd59f089b0159df6087f23b18632cdc05e1aa334ff0a5cc937e0ee11e325f |

All ten stdout/stderr artifacts whose hashes are recorded in the two executable
stage reports matched those recorded hashes. The sanitized probe files are linked
by report path, not by a report-embedded cryptographic digest; the table pins
their observed bytes now. This is consistency/integrity inspection, not proof of
an external signature, historical immutability or a new execution.

Checkpoint:

```text
C:\OwnerProtected\acc01-7eab8fbbf0784d6ab757eddeca657a9d\evidence\acc01-org-hierarchy-checkpoint.json
741 bytes
SHA-256 b77c5d9676e78a1cda06147faf780152c23c19645040e13ecc93a021539b21eb
Created 2026-12-20T14:13:35.0898442Z
Modified 2026-12-20T14:13:35.0909223Z
schema acc01-org-checkpoint-v1
```

The historical journey finished at 14:13:35 and recorded checkpoint.write.
The historical persistence evidence matches checkpoint Organization/default/parent
references and task, with two administrator memberships, two assignments and
two paired Audit results. The subsequent restart probe validated a checkpoint.
These are strong consistent links. Neither old report pins the checkpoint's
digest directly, and no new DB observation was performed here; do not describe
the current database state as independently reverified by this annex.

**Browser distinction:** its report has no executed tests/probe evidence. Its
`browser-acceptance-pending.json` explicitly says PENDING_OWNER_BROWSER_ACCEPTANCE
and ownerAcceptanceGranted=false. This confirms checklist generation, not a human
UI sign-off. The Owner may supply a separate actual manual acceptance record.

## 4. Historical versus current candidate comparison

Old inventory: 63 files. Current: 122. Among old entries, **42 unchanged and
21 modified**; **59 newly inventoried**, none removed. Thus 80 delta entries.
The categories below are exhaustive primary buckets; security/runtime-input
impacts overlap them. Classification is source/inventory analysis, not new
behavioral validation.

| Primary category | Delta files | Meaning / continuity |
|---|---:|---|
| Product behavior/security boundary | 7 | Management host/application and persistence projections/composition/reference catalogue; changed behavior requires current evidence, not historical-only claims |
| API contracts | 1 | controlled-organizations.yaml; creation receipt/minimal disclosure and R02 reference/principal contracts differ |
| Database | 1 | frozen additive acc01_005 principal-discovery SQL newly inventoried; historical journey ran at 004 |
| Frontend behavior | 13 | approved Pencil presentation, selectors, bounded hierarchy loading, receipt handling, timezone/policy controls |
| Validation infrastructure | 18 | migration inventory, isolated lifecycle/fixture/security/diagnostics and retained structural/readiness tooling |
| Validation tests | 17 | backend, frontend and orchestration regression delta |
| Documentation | 23 | decisions, handoffs, inventories, archives and validation register |
| **Total** | **80** | Candidate manifest itself is compared separately by its exact hash |

Explicit product paths (all seven):

```text
apps/control-plane/src/eaag_control_plane/organization_runtime.py
apps/control-plane/src/eaag_control_plane/acc01_postgresql.py
packages/application/src/eaag_application/coordination/organization_management.py
packages/application/src/eaag_application/reference_data.py
packages/persistence/src/eaag_persistence/acc01_management.py
packages/persistence/src/eaag_persistence/acc01_target.py
packages/persistence/src/eaag_persistence/memory_management.py
```

API: `packages/contracts/openapi/controlled-organizations.yaml`.
DB: `deployments/local/acc01/migrations/acc01_005_principal_discovery.sql`.

Frontend paths: under `apps/web-console/src/features/organizations/`,
`api.ts`, `Dialog.tsx`, `OrganizationsPage.tsx`, `WorkspaceExplorer.tsx`,
`presentation.tsx`, `organizations.css`, `PrincipalSelect.tsx`,
`PolicyReferencesEditor.tsx`, `hierarchy-loader.ts`; under
`apps/web-console/src/features/reference-data/`, `TimezoneSelect.tsx`, `timezones.ts`;
and `packages/shared-ui/src/components/searchable-select.tsx`,
`packages/shared-ui/src/index.ts`.

Validation-infrastructure paths (all eighteen):

```text
scripts/acc01_durable_probe.py
scripts/acc01_migrate.py
scripts/acc01_org_probe.py
scripts/acc01-org-owner-validation.ps1
deployments/local/acc01/ux-r02-migration-sources.json
scripts/acc01_org_ux_r02_upgrade.py
scripts/acc01_org_ux_r02_parity.py
scripts/isolated_validation.py
scripts/isolated_validation_docker.py
scripts/isolated_r02_suite.py
scripts/isolated_r02_validation.py
scripts/isolated_r02_security.py
scripts/acc01_r02_structural_migration.py
scripts/acc01-isolated-owner-validation.ps1
deployments/validation/r02/compose.yaml
scripts/isolated_validation_legacy.py
scripts/isolated_validation_diagnostics.py
scripts/isolated_validation_observation.py
```

The 17 test entries are exactly delta paths under `tests/` or ending `.test.ts`
or `.test.tsx`; the 23 documentation entries are exactly remaining delta paths
under `docs/`. Together with the explicit lists this classifies every delta row
without treating unrelated filesystem files as package changes.

Authorization/security overlay: changed host responses no longer imply creator
read authority; principal discovery requires active membership/current scoped
permissions; owning Identity summaries remain restricted; target version guards
and real runtime-role probes are added. Validation-only coordination credentials/
CHECK-helper grants are not runtime role memberships. No evidence continuity
argument permits bypassing Policy, RLS or the writer guard. Current isolated
security parity and denied/cross-tenant tests are the relevant newer evidence.

Runtime-input overlay: **26 delta entries** lie inside fingerprint source roots,
including six frontend test files (the fingerprint walker includes those source
files despite their test suffixes). Not all newly inventoried paths are proven
new source, but actual fingerprint change is independently evidenced:

```text
Historical report fingerprint: 3cb7c05ee366f6a31495f2b5d3916a31314c7fed23408ded3b72637e71a5ebdf
Historical fingerprint inputs: 307
Current deployed fingerprint (Owner verified): 3749e1324ea5b99ec2d8ded9b991e0d5aae3bcbc56ab8dab66ea849a906a9eca
```

Therefore the December 20 journey is not execution evidence for an identical
current runtime. Conversely no rebuild is needed now: Owner already deployed
and verified the newer runtime, and this annex/archive changes no runtime inputs.
Original 003/004 are preserved; 005 is the already applied frozen additive source,
not a reason to replay earlier migrations.

## 5. Evidence coverage and continuity matrix

| Requirement | Historical direct evidence | Current evidence / limit | Minimum closure |
|---|---|---|---|
| Hierarchical creation/lifecycle journey | 44 steps, d057 candidate/004 | Product/API/UI changed; not wholly transferable | Keep old success; use current source + SQL evidence; existing-state check below; Owner explicitly accepts the composition bridge |
| Restart, hierarchy durability | 12-step probe + actual restart | Current deployed runtime differs | Existing probe restart mode checks old resources on current runtime, no Docker restart |
| DB outage fail-closed | Historical actual stop/probe/recovery, 3 steps | New isolated security parity and no current reported fallback | Retain historical; no repeat outage without concrete changed-behavior gap |
| R02 projection/timezones/denials | Not covered by d057/004 | Owner reports completed isolated parity | Retain correct newer run evidence; pin actual bundle if not yet indexed |
| 005 migration/preservation | Not executed historically | Owner reports retained migration/independent verification done | No replay; retain those reports under their original candidates |
| Current readiness/runtime identity | Different historical image | Current full-context Readiness/fingerprint PASS, Owner-reported | Reuse current pass; optional fresh read-only guard only for immediate probe binding |
| API creation receipt | Historical response predates R03 minimal receipt | Current contracts/HTTP tests + SQL parity; no supplied current durable POST trace | Explicitly record evidence bridge limitation, or separately require a bounded creation-response check; a full journey is not intrinsically required |
| Frontend/Persian/theme/accessibility/new selectors | Browser report only emits checklist | Current Console/source results; actual manual record not supplied | Targeted human review of current UI; reuse existing resources and cancel create dialogs |
| Post-commit workspace responses | Happy paths cannot prove race safety | R03-RESP-001 remains in source | Formal bounded risk acceptance/defer, or separate authorized correction |
| Fresh journey prerequisite | Checkpoint created historically | Exists with exactly expected hash | Stop rerunning DurableHTTP; preserve checkpoint |

Current candidate/source/guard results (155 guard assertions, 162 domain/backend,
392 regression, contracts, SourceContracts and full-context Readiness) are
Owner-reported in this request, not newly executed here. Newer isolated,
migration and deployment bundles were not supplied by exact path in this task;
do not invent their hashes. Owner should reference their actual sealed/report
paths in the final acceptance record, without repeating successful operations.

## 6. Open-risk disposition

**R03-RESP-001 remains real.** In
`apps/control-plane/src/eaag_control_plane/organization_runtime.py:374–378,
414–443`, workspace rename/settings/lifecycle serialize via workspace_result,
which calls a fresh `service.workspace_view` after the service returns.
`ManagementService.finish` commits at lines 432–435; `workspace_view` opens a
separate transaction and requires workspace.read at lines 213–222.
Thus an authorized committed mutation may be followed by failed read hydration:
revocation, lack of independent read authority or dependency failure can make
the HTTP response fail after success. This is not evidence of unauthorized data
disclosure, nor is it solved by retrying the command. Do not promise atomic
mutation-and-response semantics or safe blind retries.

Recommendation: **do not grant unconditional engineering acceptance.** For a
bounded controlled-demo acceptance, Owner may explicitly defer this issue with
scope, impact, accountability and follow-up authorization recorded. Require
clients/operators to independently verify resource/version after an uncertain
response rather than automatically repeat writes. No permission widening or
product repair is authorized by this reconciliation. If response reliability is
an acceptance must-have without deferrals, this is the exact remaining blocker,
not grounds for another generic validation cycle.

Organization creation receipt correction is a different issue and remains in
place. Workspace creation uses create_workspace_view, not this later GET path.
The formerly reported timezone client allowlist mismatch is not still assumed:
current `api.ts:142` explicitly allows the reference-data/timezones path.

## 7. Minimum Owner commands — existing state only

No tests/Console rerun, rebuild, migration, isolated Plan, Docker restart/outage or
fresh journey is proposed. Use a fresh external evidence directory. The direct
probe below reads existing hierarchy but **does** authenticate/logout and may
produce normal session/Audit effects; it is not a zero-write SQL transaction.
It performs no business mutation or container restart.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$candidate = 'b7b8f7a9dfe53ebff5ef44059bcf074df89daec99faaa3f0dd8a8cd87a3fd94d'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'
$checkpoint = 'C:\OwnerProtected\acc01-7eab8fbbf0784d6ab757eddeca657a9d\evidence\acc01-org-hierarchy-checkpoint.json'
$expectedCheckpoint = 'b77c5d9676e78a1cda06147faf780152c23c19645040e13ecc93a021539b21eb'
if ((Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256).Hash.ToLowerInvariant() -cne $candidate) {
    throw 'STOP: different candidate requires reconciliation.'
}
if ((Get-FileHash -LiteralPath $checkpoint -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedCheckpoint) {
    throw 'STOP: checkpoint differs; never replace it.'
}

# Optional if the supplied successful Readiness no longer reflects current
# deployment state; read-only guard, not a rebuild or journey.
# & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
#     -OwnerRun -Stage Readiness -Python $python `
#     -ConfigFile 'C:\OwnerProtected\acc01-demo.env' -TaskId $task
# if ($LASTEXITCODE -ne 0) { throw 'STOP: current runtime guard failed.' }

$out = Join-Path $env:LOCALAPPDATA ('Temp\opencode\acc01-org-closure-' + [Guid]::NewGuid().ToString('N'))
if (Test-Path -LiteralPath $out) { throw 'Fresh evidence directory required.' }
$null = [IO.Directory]::CreateDirectory($out)
$probeEvidence = Join-Path $out 'current-checkpoint-verification.json'
$admin = Read-Host 'Existing initial administrator identifier (not password)'
if ($admin -cnotmatch '^[a-z][a-z0-9._-]{0,127}$') { throw 'STOP: invalid administrator identifier.' }
$beforeTask = $env:NEXUS_DEMO_TASK_ID
try {
    $env:NEXUS_DEMO_TASK_ID = $task
    & $python -B .\scripts\acc01_org_probe.py restart `
        --administrator-id $admin --checkpoint $checkpoint --evidence $probeEvidence
    if ($LASTEXITCODE -ne 0) { throw 'STOP: existing-state verification failed; do not repair checkpoint.' }
} finally {
    $env:NEXUS_DEMO_TASK_ID = $beforeTask
    if ((Get-FileHash -LiteralPath $checkpoint -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedCheckpoint) {
        throw 'STOP: checkpoint preservation violated.'
    }
}
$probe = Get-Content -LiteralPath $probeEvidence -Raw | ConvertFrom-Json
if ($probe.status -cne 'passed' -or $probe.mode -cne 'restart' -or
    $probe.summary.failed -ne 0 -or $probe.summary.skipped -ne 0) {
    throw 'STOP: incomplete current existing-state evidence.'
}
$link = [ordered]@{
    schemaVersion='acc01-org-closure-evidence-link-v1'
    candidateSha256=$candidate
    historicalCandidateSha256='d057ad41249211780da945b57fef7660c6b3c84353e4976cef7f8b1ff57a2852'
    checkpointSha256=$expectedCheckpoint
    currentProbeSha256=(Get-FileHash -LiteralPath $probeEvidence -Algorithm SHA256).Hash.ToLowerInvariant()
    existingStateVerified=$true; newBusinessJourneyExecuted=$false
    manualBrowserAcceptance='PENDING_OWNER_RECORD'
    responseHydrationRisk='PENDING_OWNER_DISPOSITION'
    engineeringAcceptanceGranted=$false; productionAllowed=$false
}
$linkPath = Join-Path $out 'evidence-link.json'
$bytes = [Text.UTF8Encoding]::new($false).GetBytes(($link | ConvertTo-Json -Depth 6))
$stream = [IO.File]::Open($linkPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try { $stream.Write($bytes,0,$bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
Write-Output ('Preserve closure evidence at: ' + $out)
```

This mode checks checkpoint schema/task, Organization name/version/status,
default Workspace version, child/root hierarchy/effective status, current
management actions and context inclusion. It does not assert every child/root
version, rerun denied mutations, exercise the new creation receipt or certify
all UI behavior. A mismatch requires investigation of actual state—not modifying
the expected checkpoint.

Then Owner records actual current manual inspection: existing-resource hierarchy,
navigation, Persian/English, RTL/themes/accessibility, new selectors/search,
policy assistance and creation forms without submitting another creation merely
to bypass a checkpoint. Reference current Console/HTTP/parity evidence for
covered behavioral changes. Explicitly decide whether that composition evidence
is sufficient for the new creation-response contract. If a durable POST trace is
mandatory, record that precise gap and authorize a bounded test; do not call the
existing-state probe proof of POST semantics.

Final Owner acceptance record must pin both candidates/checkpoint, actual current
probe hash, manual UI result, newer isolated/migration/deployment evidence paths,
and explicit R03-RESP-001 acceptance/defer or rejection. It must keep Gate A
BLOCKED and Production DISABLED. No script here grants that acceptance.

## 8. Exact publication allowlist; no Git effects

The exact package publication set is:

```text
every path in changedFiles[] of the current b7b8…d94d manifest (122 exact entries)
docs/acc01-org-source-delta.json
docs/acc01-org-final-historical-source-delta.json
docs/13-development/acc01-org-final-evidence-reconciliation.md
```

That is **125 unique paths**, not `git add .`, a directory glob or all working-tree
changes. PreservedFiles remain preservation assertions, not automatically added
publication files. The archive is verified at the historical hash; the annex is
documentation supplementary to b7b8, not a resealed replacement candidate.
An Owner acceptance record, when actually authored, is a separate explicit
publication addition; none is fabricated here.

Owner can materialize/check the exact allowlist without staging:

```powershell
if ((Get-FileHash .\docs\acc01-org-source-delta.json -Algorithm SHA256).Hash.ToLowerInvariant() -cne $candidate) {
    throw 'STOP: publication candidate changed.'
}
$manifest = Get-Content .\docs\acc01-org-source-delta.json -Raw | ConvertFrom-Json
foreach ($row in $manifest.changedFiles) {
    if ((Get-Item -LiteralPath $row.path).Length -ne $row.afterBytes -or
        (Get-FileHash -LiteralPath $row.path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $row.afterSha256) {
        throw 'STOP: candidate bytes differ; preserve unrelated/user work.'
    }
}
if ((Get-FileHash .\docs\acc01-org-final-historical-source-delta.json -Algorithm SHA256).Hash.ToLowerInvariant() -cne
    'd057ad41249211780da945b57fef7660c6b3c84353e4976cef7f8b1ff57a2852') {
    throw 'STOP: historical archive differs.'
}
$publicationPaths = @(@($manifest.changedFiles.path) + @(
    'docs/acc01-org-source-delta.json',
    'docs/acc01-org-final-historical-source-delta.json',
    'docs/13-development/acc01-org-final-evidence-reconciliation.md'
)) | Sort-Object -Unique
if ($publicationPaths.Count -ne 125) { throw 'STOP: unexpected publication set.' }
$publicationPaths | ForEach-Object {
    [pscustomobject]@{path=$_; bytes=(Get-Item -LiteralPath $_).Length
        sha256=(Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash.ToLowerInvariant()}
} | Format-Table -AutoSize
```

This identifies declared package paths and bytes, not whether each path is dirty
relative to Git HEAD; no Git inspection/staging/commit/push was performed. Owner
must review Git's actual diff before selectively staging and must exclude every
path outside the allowlist. Do not overwrite an unexpected user modification to
make it match. External protected config, credentials, checkpoint, local
session material and unrestricted evidence/log directories are **not** publication
inputs. Preserve them in approved Owner evidence storage, not public Git.

## 9. Final recommendation

Historical success is real, candidate-bound evidence; the checkpoint-exists stop
is not a reason to discard it or repeat business mutations. Reconciliation is
complete, but **unconditional acceptance is not established**.
The remaining minimum is a current checkpoint-state result, an actual manual UI
record, the explicit creation-response evidence bridge and a formal disposition
of post-commit hydration risk. If Owner does not permit that bounded deferral,
R03-RESP-001 is the exact acceptance blocker requiring separate product authority.
No broad reimplementation, extra migration or generic debugging cycle is warranted.
