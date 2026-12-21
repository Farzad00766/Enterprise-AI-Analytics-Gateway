# ACC-01-ORG — final Owner engineering acceptance

## Formal Owner disposition

The Owner explicitly states that all agreed acceptance prerequisites are
satisfied and grants bounded ACC-01-ORG acceptance for this exact candidate:

```text
c24886b1e34213353d63ffe217cd937219de9deeef1d6156cc45070bcb019b64
docs/acc01-org-source-delta.json
```

Recorded statuses:

- **ACC-01-ORG_ENGINEERING_ACCEPTED**
- **ACC-01-ORG_OWNER_RISK_DISPOSITION_ACCEPTED**
- **ACC-01-ORG_BROWSER_ACCEPTED**
- **ACC-01-ORG_PUBLICATION_READY_PENDING_OWNER_GIT**
- **ACC-01-IAM_NOT_STARTED**

**Gate A remains BLOCKED. Production remains DISABLED.**
This record is a publication annex outside the frozen validated candidate.
Its creation does not regenerate that manifest, change product source or claim
that this annex itself underwent the earlier executable validation.

## Accepted implemented scope and architecture

Bounded Organization and Workspace management, incorporating the accepted
ACC-01 foundation rather than replacing its owning ports/security boundaries:

- Organizations as independent tenants, scoped management/discovery and explicit
  administrator provisioning.
- Same-Organization Workspace hierarchy, immutable parent links, cycle/self/
  foreign-parent rejection and bounded eight-level traversal.
- Independent stored lifecycle and derived effective ancestor/Organization
  blocking; authorized recovery without rewriting descendant stored status.
- Explicit assignment inheritance (`self`, `descendants`,
  `self_and_descendants`), no upward/sibling/cross-tenant expansion and no
  automatic membership inheritance.
- Current identity/session, membership and Policy enforcement, revocation,
  canonical Audit and operator approval boundaries; Memory/PostgreSQL owning
  persistence ports and no PostgreSQL-to-Memory fallback.
- Organization/Workspace detail, settings/lifecycle management, lazy explorer,
  management context selection and version-aware updates.
- R02 bounded principal discovery, minimal projections, timezone reference
  catalogue/selection, policy-reference assistance and explicit choice without
  changing principal eligibility or stored identifier semantics.
- Minimal committed Organization creation receipt with independently protected
  subsequent reads; creation is not an implicit read/admin grant.
- Disposable integration validation infrastructure, genuine independently
  authenticated runtime probes and separate retained structural migration.

Approved architecture direction remains as recorded in
`docs/03-architecture/acc01-org-decisions.md`:

| Decision | Accepted bounded meaning |
|---|---|
| ORG-AD-001 | Multi-Organization/multi-tenant boundaries even in a single-Organization installation |
| ORG-AD-002 | Same-Organization bounded hierarchical Workspaces |
| ORG-AD-003 | Explicit immutable assignment inheritance, distinct from membership |
| ORG-AD-004 | Mandatory higher-level restrictions; existing Policy preserved; full hierarchical Policy Resolution Engine deferred |
| ORG-AD-005 | One authoritative resource owner; resource subsystem implementation deferred |
| ORG-AD-006 | Downward logical resource availability direction, not automatic authorization/credentials/AI exposure; resource engine deferred |
| ORG-AD-007 | Independent stored state and effective hierarchical lifecycle |

ORG-AD-008 documents the bounded mutation-result/read-authority separation used
by the creation-response correction. The Owner accepts that implementation using
the composite evidence decision below; this record does not silently change the
historical ADR's detailed status or claim a complete idempotency/response-atomicity
design. VAL-AD-001's isolated integration direction remains accepted. Deferred
resource/Policy engines, advanced assignment screens, reparenting and successor
features are not represented as implemented by this acceptance.

## Final UX and manual Browser Acceptance

The accepted candidate includes:

- Portaled, collision-aware searchable options outside form flow, integrated
  trigger, bounded scrolling, RTL/LTR/theme and input-focus/keyboard handling,
  using the existing installed Radix/shared controls.
- Supported Radix Root direction plus native asChild DOM direction boundary.
- Organization Settings field/action alignment despite persistent timezone help.
- Bounded Organization detail tab deep-link serving for the four known tabs,
  retaining protected API, loopback, asset and request-boundary denials.

**Manual Browser Acceptance: OWNER ACCEPTED**, explicitly attested in the
Owner's final acceptance instruction. The Owner states that no further UI
corrections are required. This is an Owner attestation, not an assistant-run
browser test, measured geometry record or newly generated screenshot.
No pixel measurements, browser test totals or screenshot artifacts are invented.

## Latest candidate-bound evidence

The Owner reports the following H02 results: candidate/checkpoint integrity and
preservation PASS; frontend typecheck/tests/build PASS; domain/backend **162/162**;
ACC01 regression **394/394**; PowerShell orchestration/runtime guard regressions
PASS; API/OpenAPI/JSON Schema PASS; application build/guarded recreation PASS;
runtime fingerprint/readiness PASS. No unreported frontend/PowerShell totals or
new runtime fingerprint value is asserted.

The following existing report files were read for reconciliation. Each reports
status passed, the exact accepted candidate above, and productionAllowed=false.
Their observed SHA-256 identities are:

| Stage | Report | SHA-256 |
|---|---|---|
| Console | `C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-457855a0e847426f94f63b5964b87f56\report.json` | `8c29cc1f53f006df89781bcb6b2b9182602970d64186d7289ed612c6422021c6` |
| Runtime | `C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-0c5f77bf813d4bdcb673e30195893252\report.json` | `e2403fc5979cacae510a3a3b9dbed1ab5131afe27b98717a1ff1d1ec35adcdf2` |
| Readiness | `C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-e7ceec969410460eb62e950743e931f3\report.json` | `52a6d0bc0f42e23596d9153ea18f65f703937a9d95a93346f69cac1c34bbdb54` |

These are Owner executions, not assistant executions. File consistency/hashing
is not independent rerunning of their tests, deployment or readiness checks.
The source-byte inventory inspection found all **131 candidate entries** and
**24 preserved-file entries** match their frozen manifest identities.

## Historical versus current evidence boundaries

The final reconciliation annex remains immutable historical analysis:
`docs/13-development/acc01-org-final-evidence-reconciliation.md`.
It established historical candidate
`d057ad41249211780da945b57fef7660c6b3c84353e4976cef7f8b1ff57a2852`,
44-step durable journey, 12-step restart and 3-step outage evidence under that
candidate. The historical Browser stage generated a pending checklist; it is
**not** relabeled as manual acceptance. The new explicit Owner attestation above
supplies the manual acceptance decision.

Historical and current runtimes differ; old journey results are not transferred
to an identical-current-runtime claim. Newer isolated PostgreSQL behavioral/
security parity, cleanup, retained acc01_004→acc01_005 migration/independent
verification and current deployment results remain attributed to their actual
original reports/candidates. Their execution is accepted as previously completed
by the Owner; no new report path/hash is fabricated where not supplied here.

Preserve every historical manifest/archive, reconciliation annex, report and
the existing hierarchy checkpoint at:

```text
C:\OwnerProtected\acc01-7eab8fbbf0784d6ab757eddeca657a9d\evidence\acc01-org-hierarchy-checkpoint.json
SHA-256 b77c5d9676e78a1cda06147faf780152c23c19645040e13ecc93a021539b21eb
```

No new complete durable creation journey is claimed. No checkpoint deletion,
replacement or candidate rebinding is part of closure/publication.

## Explicit Owner risk decisions and technical debt

### ORG-OWNER-DECISION-001: DEFERRED_KNOWN_ISSUE

**R03-RESP-001 is accepted as a deferred known issue, not fixed.**
Workspace rename/settings/lifecycle can commit their authorized mutation/Audit,
then perform a separately authorized response-hydration read. Revocation,
absence of independent read authority or dependency failure can make the response
fail after the mutation committed.

This is a confirmed source-structural possibility, **not a claim that the
failure was reproduced in the current runtime**. It does not authorize data
disclosure, grant widening or bypassing read Policy.

Required handling remains: **independently verify resource state and version
before retrying an ambiguous mutation**. Do not infer rollback from an HTTP error
or blindly resubmit writes. Response-atomicity/idempotency improvements require
separate scope/authorization. Technical debt belongs to the Organization
management response contract; no correction is silently scheduled or implemented.

### ORG-OWNER-DECISION-002: BOUNDED_COMPOSITE_EVIDENCE_ACCEPTED

Owner explicitly accepts the creation-response correction through bounded
composite evidence: historical durable behavior, newer source/HTTP/contract
validation, PostgreSQL behavioral/security parity and current runtime/UX
verification. This resolves the acceptance evidence-bridge decision; it is not
new direct evidence of a full current-candidate durable creation journey.

Other boundaries/debt remain: historical inventory comparisons are not a complete
historical Git-tree audit; non-internal validation bridges may permit outbound
NAT and are not egress-denial sandboxes; full hierarchical Policy/resource
engines and future UI/identity packages remain deferred. Acceptance does not
certify production hardening, throughput, disaster recovery or unrestricted
future security guarantees.

## Publication scope and prerequisites

The exact publication allowlist is the deduplicated union of:

1. Every `changedFiles[].path` in the frozen accepted manifest (**131**).
2. `docs/acc01-org-source-delta.json`.
3. `docs/acc01-org-final-historical-source-delta.json`.
4. `docs/13-development/acc01-org-final-evidence-reconciliation.md`.
5. `docs/13-development/acc01-org-owner-acceptance.md`.

**Final count: 135 unique file paths.** This record is the only newly authored
file for this acceptance-registration task. It is a publication annex, not a
regenerated candidate or a retroactive validation input.

Owner prerequisites: approved repository/branch/upstream, retained evidence
available in protected Owner storage, exact source and annex review, no unrelated
pre-staged paths, and explicit confirmation before staging. No additional tests,
validators, Docker, migrations or runtime operations are required by this task.
Never publish protected config, credentials, checkpoint or unrestricted external
evidence directories; they are not in this set. Do not stage directory globs.

The complete allowlist describes package paths, not a demand that already
unchanged tracked files appear as changes in a commit. The script below requires
the staged set to equal **exactly the changed/untracked subset** of that allowlist,
and prohibits anything outside it.

## Consolidated Owner-operated publication script

Run in a fresh PowerShell session. This is authored guidance only; the assistant
has not executed any Git command. No staging/commit/push happens until the
explicit confirmation near the middle. No reset, checkout, clean, force push,
hook bypass or dependency/runtime operation is included.

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location 'E:\Enterprise AI Gateway'
$expectedCandidate = 'c24886b1e34213353d63ffe217cd937219de9deeef1d6156cc45070bcb019b64'
$root = [IO.Path]::GetFullPath((Get-Location).Path)
$prefix = $root.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
$manifestPath = 'docs/acc01-org-source-delta.json'
$annexes = @(
    'docs/acc01-org-final-historical-source-delta.json',
    'docs/13-development/acc01-org-final-evidence-reconciliation.md',
    'docs/13-development/acc01-org-owner-acceptance.md'
)
function Hash-File([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Assert-File([string]$Relative) {
    if ($Relative -cnotmatch '^[A-Za-z0-9_./-]+$' -or
        $Relative.StartsWith('/') -or @($Relative.Split('/') | Where-Object { $_ -in @('','..','.') }).Count) {
        throw 'STOP: unsafe publication path.'
    }
    $absolute = [IO.Path]::GetFullPath((Join-Path $root $Relative))
    if (-not $absolute.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {
        throw 'STOP: publication path leaves repository.'
    }
    $file = Get-Item -LiteralPath $absolute -Force
    if ($file.PSIsContainer) { throw 'STOP: publication requires files, never directories.' }
    $node = $file
    while ($null -ne $node) {
        if (($node.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw 'STOP: linked publication file/ancestor.'
        }
        if ($node.FullName -eq $root) { break }
        $node = if ($node -is [IO.FileInfo]) { $node.Directory } else { $node.Parent }
    }
}
function Read-Git {
    param([string[]]$Arguments)
    $lines = @(& git --no-pager -c core.quotepath=false @Arguments)
    if ($LASTEXITCODE -ne 0) { throw 'STOP: Git command failed; preserve working tree/index.' }
    return @($lines | Where-Object { $_ -ne '' })
}
function Same-Set($Left,$Right) {
    $a=@($Left | Sort-Object -Unique); $b=@($Right | Sort-Object -Unique)
    return (@(Compare-Object -ReferenceObject $a -DifferenceObject $b).Count -eq 0)
}
function Assert-FrozenCandidate {
    Assert-File $manifestPath
    if ((Hash-File $manifestPath) -cne $expectedCandidate) { throw 'STOP: accepted candidate differs.' }
    foreach ($row in $manifest.changedFiles) {
        Assert-File $row.path
        if ((Get-Item -LiteralPath $row.path).Length -ne $row.afterBytes -or
            (Hash-File $row.path) -cne $row.afterSha256) {
            throw ('STOP: candidate file differs: ' + $row.path)
        }
    }
    foreach ($row in $manifest.preservedFiles) {
        Assert-File $row.path
        if ((Hash-File $row.path) -cne $row.sha256) {
            throw ('STOP: preserved identity differs: ' + $row.path)
        }
    }
}
Assert-File $manifestPath
if ((Hash-File $manifestPath) -cne $expectedCandidate) { throw 'STOP: candidate identity mismatch.' }
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
Assert-FrozenCandidate
$publication = @(@($manifest.changedFiles.path) + @($manifestPath) + $annexes) | Sort-Object -Unique
if ($publication.Count -ne 135) { throw 'STOP: publication count is not 135.' }
foreach ($path in $publication) { Assert-File $path }
if ((Hash-File $annexes[0]) -cne 'd057ad41249211780da945b57fef7660c6b3c84353e4976cef7f8b1ff57a2852' -or
    (Hash-File $annexes[1]) -cne '9ed31c49ee0c699d61c96d4d0741ea8b1abc18ef7e5bd39e6c36d4a4dd0bcbe9') {
    throw 'STOP: historical/reconciliation annex differs; do not rewrite it.'
}
$snapshot = @{}
foreach ($path in $publication) { $snapshot[$path] = Hash-File $path }

# Ensure this exact repository, an attached branch and an existing push target.
$repo = @(Read-Git -Arguments @('rev-parse','--show-toplevel'))
if ($repo.Count -ne 1 -or [IO.Path]::GetFullPath($repo[0]) -ine $root) { throw 'STOP: wrong repository.' }
foreach ($marker in @('MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD','rebase-merge','rebase-apply','sequencer')) {
    $markerPaths = @(Read-Git -Arguments @('rev-parse','--git-path',$marker))
    if ($markerPaths.Count -ne 1 -or (Test-Path -LiteralPath $markerPaths[0])) {
        throw 'STOP: an unfinished Git operation must be resolved separately by the Owner.'
    }
}
$branches = @(Read-Git -Arguments @('symbolic-ref','--quiet','--short','HEAD'))
if ($branches.Count -ne 1) { throw 'STOP: attached branch required.' }
$branch = [string]$branches[0]
$remotes = @(Read-Git -Arguments @('config','--get',("branch.$branch.remote")))
$merges = @(Read-Git -Arguments @('config','--get',("branch.$branch.merge")))
if ($remotes.Count -ne 1 -or $merges.Count -ne 1 -or
    $remotes[0] -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or
    $merges[0] -cnotmatch '^refs/heads/[A-Za-z0-9_./-]+$') {
    throw 'STOP: explicit existing remote/branch configuration required; do not guess it.'
}
$remote=[string]$remotes[0]; $remoteRef=[string]$merges[0]
$headBefore = @(Read-Git -Arguments @('rev-parse','HEAD'))[0]
$stagedBefore = @(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--'))
$outside = @($stagedBefore | Where-Object { $_ -cnotin $publication })
if ($outside.Count) {
    $outside | ForEach-Object { Write-Output ('UNRELATED PRE-STAGED: ' + $_) }
    throw 'STOP: unrelated staged changes found; Owner must resolve them separately. Nothing is unstaged automatically.'
}

Write-Output ("Review " + $publication.Count + " approved file paths:")
foreach ($path in $publication) {
    [pscustomobject]@{path=$path; bytes=(Get-Item -LiteralPath $path).Length; sha256=$snapshot[$path]}
}
Read-Git -Arguments @('status','--short','--untracked-files=all') | Out-Host
Read-Git -Arguments (@('diff','--no-ext-diff','--no-textconv','--no-renames','HEAD','--') + $publication) | Out-Host
Read-Git -Arguments (@('diff','--cached','--no-ext-diff','--no-textconv','--no-renames','--') + $publication) | Out-Host
# Untracked file contents are not shown by git diff; review each listed untracked
# source/annex file separately before confirming, especially this acceptance record.
$untracked = @(Read-Git -Arguments (@('ls-files','--others','--exclude-standard','--') + $publication))
$untracked | ForEach-Object { Write-Output ('REVIEW UNTRACKED FILE CONTENT: ' + $_) }
$changed = @(Read-Git -Arguments (@('diff','--no-renames','--name-only','HEAD','--') + $publication))
$expectedStaged = @($changed + $untracked) | Sort-Object -Unique
if ($expectedStaged.Count -eq 0) { throw 'STOP: no publication changes; do not create an empty commit.' }
Write-Output ("Commit on " + $branch + "; push to " + $remote + " " + $remoteRef)
$confirmation = Read-Host 'After reviewing paths, diffs and untracked contents, type PUBLISH-ACC01-ORG'
if ($confirmation -cne 'PUBLISH-ACC01-ORG') { throw 'STOP: publication not confirmed; no staging performed.' }

# Detect drift during review. No index/working-tree cleanup is performed.
Assert-FrozenCandidate
foreach ($path in $publication) {
    Assert-File $path
    if ((Hash-File $path) -cne $snapshot[$path]) { throw 'STOP: reviewed file changed.' }
}
if (@(Read-Git -Arguments @('rev-parse','HEAD'))[0] -cne $headBefore -or
    @(Read-Git -Arguments @('symbolic-ref','--quiet','--short','HEAD'))[0] -cne $branch) {
    throw 'STOP: branch/HEAD changed during review.'
}
$stagedNow = @(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--'))
if (@($stagedNow | Where-Object { $_ -cnotin $publication }).Count) { throw 'STOP: unrelated staging appeared.' }
$changedNow = @(Read-Git -Arguments (@('diff','--no-renames','--name-only','HEAD','--') + $publication))
$untrackedNow = @(Read-Git -Arguments (@('ls-files','--others','--exclude-standard','--') + $publication))
if (-not (Same-Set $expectedStaged @($changedNow + $untrackedNow))) { throw 'STOP: publication delta changed.' }

Read-Git -Arguments (@('--literal-pathspecs','add','--') + $publication) | Out-Host
$staged = @(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--'))
if (-not (Same-Set $expectedStaged $staged) -or
    @($staged | Where-Object { $_ -cnotin $publication }).Count) {
    throw 'STOP: staged paths do not exactly match approved changed/untracked subset. No commit/push performed.'
}
$unstagedSelected = @(Read-Git -Arguments (@('diff','--no-renames','--name-only','--') + $publication))
if ($unstagedSelected.Count) { throw 'STOP: selected files changed after staging.' }
Assert-FrozenCandidate
foreach ($path in $publication) {
    if ((Hash-File $path) -cne $snapshot[$path]) { throw 'STOP: reviewed file changed before commit.' }
}
Read-Git -Arguments @('diff','--cached','--stat') | Out-Host
Read-Git -Arguments @('commit','-m','feat(acc01-org): publish Owner-accepted organization and workspace management') | Out-Host
$local = @(Read-Git -Arguments @('rev-parse','HEAD'))[0]
$committed = @(Read-Git -Arguments @('diff-tree','--no-commit-id','--name-only','--no-renames','-r','HEAD'))
if (-not (Same-Set $expectedStaged $committed)) { throw 'STOP: committed paths differ; do not push.' }
Assert-FrozenCandidate
foreach ($path in $publication) {
    if ((Hash-File $path) -cne $snapshot[$path]) { throw 'STOP: hook/post-commit file drift; do not push.' }
}
if (@(Read-Git -Arguments (@('diff','--name-only','HEAD','--') + $publication)).Count) {
    throw 'STOP: committed content differs from reviewed working files; do not push.'
}
if (@(Read-Git -Arguments @('diff','--cached','--name-only')).Count) {
    throw 'STOP: post-commit staged changes appeared; do not push.'
}
if (@(Read-Git -Arguments @('symbolic-ref','--quiet','--short','HEAD'))[0] -cne $branch) {
    throw 'STOP: branch changed; do not push.'
}
# Explicit destination, no force. Rejection stops; no automatic rebase/reset.
Read-Git -Arguments @('push','--no-force','--no-follow-tags',$remote,("HEAD:" + $remoteRef)) | Out-Host
$remoteLines = @(Read-Git -Arguments @('ls-remote','--exit-code',$remote,$remoteRef))
if ($remoteLines.Count -ne 1) { throw 'STOP: remote commit identity ambiguous.' }
$remoteParts = $remoteLines[0] -split "`t",2
if ($remoteParts.Count -ne 2 -or $remoteParts[0] -cne $local -or $remoteParts[1] -cne $remoteRef -or
    @(Read-Git -Arguments @('rev-parse','HEAD'))[0] -cne $local) {
    throw 'STOP: local/remote commit identity mismatch; investigate without force.'
}
Write-Output ("Publication verified: local/remote " + $local)
Write-Output 'Remaining working-tree changes (preserved; no cleanup performed):'
Read-Git -Arguments @('status','--short','--untracked-files=all') | Out-Host
```

If a command fails after staging/commit, preserve the index/commit and inspect;
do not reset or discard unrelated work. Standard configured hooks still run.
Any hook-induced drift is a stop condition, not authority to bypass hooks.
After verified publication, Owner may register the commit/remote identity in a
separate publication record; this document does not invent it in advance.

## Successor and final limits

Successor package: **ACC-01-IAM**. Status **NOT_STARTED**; this acceptance is not
implementation authorization. ACC02 is likewise not started by publication.
Mandatory identity/tenant/Policy/Audit/secret boundaries continue to apply.
Engineering/browser/risk acceptance is bounded as above, not Gate A release,
production enablement or automatic acceptance of future packages.

Assistant work on this task was limited to evidence/source identity inspection
and this acceptance annex. No product/candidate/historical-evidence modification,
tests/validators, database/Docker/deployment operations or Git operations were
executed. Publication remains **pending Owner Git execution**.
