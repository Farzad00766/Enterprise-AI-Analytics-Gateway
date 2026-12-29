# IAM-P01 - final Owner acceptance

## Formal Owner disposition

The Product Owner explicitly granted formal acceptance for the exact IAM-P01
candidate identified below and authorized registration of the acceptance
record, durable evidence preservation, required status/documentation updates,
commit and GitHub publication, conditional on successful mandatory verification.

Formal acceptance is therefore recorded for this candidate. GitHub publication
is **not yet performed or verified**: repository instructions prohibit the
assistant from executing `git commit` or `git push`, so those operations remain
Owner-executed.

Recorded task status:

- **IAM-P01_OWNER_ACCEPTED_PUBLICATION_PENDING**

Gate A remains **BLOCKED**; Production remains **DISABLED**;
`productionAllowed = false`. This record does not accept full FP005, First
Release, P02/P03 or any historical/global validation gate.

This is a publication annex outside the frozen validated candidate. Its
creation does not regenerate the candidate manifest, change candidate-bound
source or documentation bytes, or claim that this annex itself underwent the
earlier executable validation. The manifest's historical status text is
preserved unchanged and is superseded only by this separate Owner record.

## Exact accepted candidate and readiness identity

| Item | Value |
|---|---|
| Candidate manifest | `docs/acc01-iam-p01-source-delta.json` |
| Candidate SHA-256 | `7a5b43b55f37967f25ccb4d26909b0720340bfbb263758d867bbcc850c07da5e` |
| Historical baseline commit | `9ce8e8944783296704c2366d16ebf4ff8ef666a6` |
| Target database revision | `acc01_008` |
| `acc01_008` migration SHA-256 | `75dc104f0e7c790b16962affc503b55958f7b51c133e26b182868a3d3a7e400f` |
| Candidate rows | 25 changed, 220 preserved, 245 total |
| H08 changed-path declarations | 26, including the self-excluded manifest |
| Owner acceptance readiness report | `C:\Users\user\AppData\Local\Temp\opencode\iam-p01-final-owner-acceptance-6bdb156693b7451eb7ab5e6725d29bbf\acceptance-readiness.json` |
| Readiness report durable copy | `C:\OwnerProtected\IAM-P01-final-owner-acceptance-20261229T152034Z-ac8baee2\evidence\readiness\acceptance-readiness.json` |
| Readiness report SHA-256 | `85b27bd11402bf556893bcff4499f77e5bfb280e7e0679388f48b41d7964857f` |
| Readiness status | `IAM-P01_READY_FOR_FINAL_OWNER_ACCEPTANCE` |
| Engineering closure SHA-256 | `0c43d8fc40ecd3dc9dda3a6f8cba14afd8cd63f09764349bd94adee9a53d345d` |
| Invocation correction SHA-256 | `6d25a284730a9706ede7c20fdd3b093ef8e0272452273332e635c9ff32818117` |
| Foundation report SHA-256 | `b2b5d4990207dde807917e5cb21ba493eb13e8fa582269b60dd4f6051450ea24` |
| Historical archive contract SHA-256 | `68724e2d16785476d9f388c7c7eedcb93c88e8ca0dfb173dadedc545f507a497` |

Related immutable records: [candidate manifest](../acc01-iam-p01-source-delta.json),
[engineering closure](acc01-iam-p01-engineering-closure.md),
[invocation correction](acc01-iam-p01-invocation-correction.md),
[H08/018 handoff](acc01-iam-p01-h08-018-handoff.md),
[H08 integrity fence](../03-architecture/acc01-iam-p01-h08-integrity-fence.md),
[IAM decision register](../03-architecture/acc01-iam-decisions.md),
[Foundation report](../hardening-validation-results.json) and
[historical archive integrity contract](../historical-archive-integrity.json).

## Accepted bounded scope

Formal acceptance covers the validated IAM-P01 identity and membership
increment built on the accepted ACC-01, FP-004 and Organization/Workspace
foundation:

- Controlled IAM operator/runtime composition with the existing single Identity
  service, central Policy, canonical Audit and explicit owning persistence
  ports; no PostgreSQL-to-Memory fallback.
- Authorized principal directory, identity creation/update/lifecycle,
  Organization and Workspace membership management, current session inventory
  and revocation, protected per-operation outcomes/receipts and honest denial
  states with revision-aware mutations.
- The live seven-section Users surface, membership scope selection, localized
  and RTL/LTR states, direct route/reload behavior and browser-safe credential
  handling on the accepted frontend foundation.
- Additive `acc01_006` through `acc01_008` PostgreSQL migration, capability,
  authorization and closure boundaries, including the accepted `acc01_008`
  revision and preservation of all historical migrations and ORG/ACC-01 data
  boundaries.
- Foundation contract/archive remediation required for the final candidate:
  schema inventory/examples, controlled IAM OpenAPI metadata and examples,
  historical archive integrity contract and Foundation validator hardening.
- Engineering-only reproducibility helpers reviewed below; these are explicitly
  not acceptance prerequisites and were never used by the official Owner
  workflow.

Acceptance is limited to the documented controlled, isolated verification
scope. It does not close VAL-006/013/016/017 or any other global validation
issue, does not approve Production or Gate A enablement, does not accept the
full FP005 package or First Release milestone, and does not authorize P02/P03.
Earlier unrelated roadmap, roadmap-alignment and FP005 working-tree changes
remain outside this acceptance and publication scope.

## Mandatory verification outcome

An independent file, hash and evidence-consistency verification was performed
against the authoritative readiness report and all referenced files. It
completed **2,172 checks with 0 errors** (`ALL_VERIFICATION_CHECKS_PASSED`).
This was not a rerun of the executable test suites, Docker, database, migration
or real Browser stages; it verified the existing evidence and frozen bytes.

Verified results include:

- Exact candidate manifest identity; all 245 candidate rows match their
  recorded bytes/SHA-256 (25 changed, 220 preserved); all 13
  acceptance-critical overlay files match; all three reviewed optional support
  files match; the readiness publication inventory matches the actual files.
- Strict Foundation report: exit 0, passed, 0 errors, 0 warnings; 10 historical
  snapshot roots / 79 snapshot files / 14 historical manifests verified by the
  archive contract; 27 schemas, 94 positive examples, 637 negative structural
  mutations rejected, 66 OpenAPI operations and 374 OpenAPI examples; console
  `dist/index.html` matches the recorded hash/bytes.
- Migrations `acc01_001` through `acc01_008` match their frozen hashes; no
  historical archive/manifest byte changed.
- Fresh, Upgrade from `acc01_006` and Upgrade from `acc01_007` all passed their
  21-stage official cycles, including nine source gates and PostgreSQL,
  DurableHTTP, Restart, RestartValidation, Browser and Seal; all external
  evidence, attestations, owner/attribution records and stage reports match
  their bound candidate, run, cluster and revision; attestation source hashes
  match the current 31 source files for every cycle; seal registry and
  byte-for-byte seal manifests verify.
- The separate targeted live Browser run passed all 20 stages and the exact
  expected eight journeys, with approvals/readiness/browser evidence validated,
  no synthetic/substituted success, and run/cluster/parent identities distinct
  from all three full cycles.
- No target reuse, automatic retry/cleanup, protected-source modification,
  production authorization or Owner acceptance was inferred from the engineering
  workflows.

### Official targeted Browser evidence

| Item | Verified value |
|---|---|
| Run ID | `nexus-val-7827fccc06bb446db09c9bc5456fa985` |
| Private parent | `C:\OwnerProtected\IAM-P01-H08-018-browser-targeted-19517d4801224ae9966e7c58ac7c0d09` |
| Report path | `C:\Users\user\AppData\Local\Temp\opencode\iam-p01-h08-018-browser-targeted-02154c0f5ecb4ba0b8cbc54ae44b7d54\report.json` |
| Report SHA-256 | `ff3070e00882a01c80e530ff1b83968ddfc669322d3931a59de5821e4b8f12b8` |
| Result | Exit 0; 20 stages; exact 8 journeys; approvals/readiness/browser validated |

Journeys: `login`, `users-heading`, `seven-sections`,
`platform-directory-state-or-denied-honest`, `create-user-dialog-receipt`,
`reload-stable-initialization`, `shell-six-groups-twenty-three-entries`,
`no-credential-marker-in-dom`. All twelve referenced evidence files matched
their recorded hashes/bytes and bindings.

### Official full-cycle sealed evidence

| Mode / upgrade | Run ID | Cluster ID | Cycle report SHA-256 | Seal SHA-256 | Sealed files |
|---|---|---|---|---|---:|
| Fresh | `nexus-val-98e0c3aac1544542bc44940d7a8861d3` | `7724733476689985574` | `a3ccbf14f2b6824a253aad5cc6f1219624c81ee69814edd41660b10b5207dca6` | `d754b682785096f49880df41e668e7b623a3bfa5e2ee1f2aad1d42707a122174` | 19 |
| Upgrade from `acc01_007` | `nexus-val-c0e28f4aa96741e597faa606bade126f` | `7724735221803823142` | `7d284158260e471efa2e40ad71e46d78ab04f6fabb552cd9fc5dafe2d6066971` | `7584503ecc4c2caf1ef2f533c88c5580b9096525cf373a3eb378068e2ad0dbb3` | 20 |
| Upgrade from `acc01_006` | `nexus-val-c9ab4145caee454d9307ee5cdb6ee3a9` | `7724738565193150502` | `b4df190bde7b5190268ec2d1392b80ced72a2b78471f4fba5dd5420c76fd0865` | `b3ad27fcf18272ac04f9043a430cfe91f07b83472654f2cda77c0fbc9f8b5bc8` | 20 |

Sealed evidence paths are retained in the original Owner-protected target
directories listed in the acceptance readiness report. Engineering-only failed
targets named in the closure report remain preserved and were not accessed,
reused, modified or cleaned.

## Durable evidence preservation and verification

A durable, byte-verified evidence preservation copy was created outside the
temporary workspace:

```text
C:\OwnerProtected\IAM-P01-final-owner-acceptance-20261229T152034Z-ac8baee2
```

| Preservation record | Value |
|---|---|
| Preservation inventory | `C:\OwnerProtected\IAM-P01-final-owner-acceptance-20261229T152034Z-ac8baee2\preservation-inventory.json` |
| Inventory SHA-256 | `698a2dd5d244159f4956401bd4fb4d7e451b48573d2ca25b3df8828cbd04e00e` |
| Inventory digest file | `C:\OwnerProtected\IAM-P01-final-owner-acceptance-20261229T152034Z-ac8baee2\preservation-inventory.json.sha256` |
| Copied evidence | 51 directories, 238 files, 513,848 bytes |
| Copy verification | Every copied file matched source SHA-256 and byte length |
| Verification script preserved | `C:\OwnerProtected\IAM-P01-final-owner-acceptance-20261229T152034Z-ac8baee2\verification\verify_iam_p01_full.py` SHA-256 `d95e7d813c326ed2d0be2e56069b411dccc143511088b420a76b30e586b07f2c` |
| Preservation script preserved | `C:\OwnerProtected\IAM-P01-final-owner-acceptance-20261229T152034Z-ac8baee2\verification\preserve_iam_p01_evidence.py` SHA-256 `8a814d9a477bce16722dbcfbb2d7ee8d958ac7f67379111233c38b32f4e22f19` |

The copied set covers the readiness report, all three full-cycle reports and
stage/external artifacts, and the targeted Browser report/stage/evidence files.
Original protected run directories and seals remain in place under
`C:\OwnerProtected` and were not modified. The preservation inventory retains
sanitized hash/byte bindings only; raw protected evidence, runtime attestations,
credentials, tokens, keys, database volumes and sensitive runtime configuration
are not copied into the repository or published. No automatic cleanup was
performed. The original acceptance evidence directories remain intact; the
preservation copy is the durable reference.

## Optional engineering-only support-file disposition

All three optional support files were individually inspected and **included**
in publication. They are engineering-only reproducibility helpers referenced by
the closure report, are not required for acceptance, were not used by the
official Owner acceptance workflow, contain no credentials or raw protected
evidence, and do not change product source or acceptance authority.

| File | Bytes | SHA-256 | Decision |
|---|---:|---|---|
| `scripts/iam-p01-engineering-browser-validation.ps1` | 4,696 | `106531f90d7e71eb0ad677279fff2583bab4f1f3e26bd2346e743c3e6c250d01` | Include; engineering-only targeted Browser helper |
| `scripts/iam-p01-engineering-full-validation.ps1` | 34,164 | `4b7e99fb96b14f9801347104efbaa9e71402a569dd729e8a38476eb78b0f7c3d` | Include; engineering-only full-cycle helper |
| `scripts/iam_p01_engineering_seal_verify.py` | 11,868 | `680892475ab8b566fb72915433dea3fac47d9db04657a6614317e1d63dc1abf3` | Include; engineering-only seal/tamper verifier |

## Retained limitations and boundaries

- The candidate manifest keeps its historical schema/status and
  `runtimeValidationExecuted = false`; acceptance is supplied by this separate
  annex and the bound official evidence records.
- `docs/13-development/open-issues-and-validation.md` is a preserved
  candidate-bound row and remains byte-for-byte unchanged, including historical
  pending-live wording. Its historical statuses are superseded for this exact
  scope only by this record.
- Engineering closure, invocation correction, Foundation report, historical
  archive contract and all candidate/overlay bytes remain unchanged.
- No new executable validation, build, dependency installation, Docker,
  database/migration, Browser or production operation was run for this
  acceptance registration or publication preparation.
- The accepted evidence is controlled-development evidence on fresh isolated
  targets; it is not production hardening, SLO/capacity proof, disaster-recovery
  acceptance, a Gate A release or unrestricted security certification.
- The repository contains unrelated pre-existing working-tree changes
  (roadmap-alignment documents and scripts, screenshots/assets, legacy
  candidates and other artifacts). They are preserved and excluded from this
  publication.

## Publication scope and Owner Git command

The exact publication allowlist is the deduplicated union of:

1. `docs/acc01-iam-p01-source-delta.json` and all **245** candidate-bound rows
   (25 changed plus 220 preserved) from that manifest.
2. The **13** acceptance-critical overlay files from the readiness publication
   inventory.
3. The **3** optional engineering-only support files included above.
4. This new acceptance annex
   `docs/13-development/acc01-iam-p01-owner-acceptance.md`.
5. The bounded status overlay appended to
   `docs/13-development/readiness-gates.md`.

That is **264 unique allowlisted paths**; after this documentation work, the
changed/untracked subset expected for the commit is **256 paths** (eight
allowlisted candidate paths are already unchanged in Git). Untracked or
modified files outside this allowlist, including unrelated roadmap, FP005,
screenshot and asset work, must not be staged or committed.

Repository instructions prohibit the assistant from executing `git commit` or
`git push` and from staging files without explicit instruction. No staging,
commit, push or remote verification was performed. The following
Owner-operated PowerShell script verifies the frozen candidate/overlay bytes,
confirms the repository/branch/baseline, restricts staging to exactly the
reviewed changed subset, commits, pushes non-force to the existing configured
upstream and verifies the resulting remote commit. Run it in a fresh PowerShell
session from the repository; type the confirmation token only after reviewing
the displayed paths and diff.

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location 'E:\Enterprise AI Gateway'
$expectedCandidate = '7a5b43b55f37967f25ccb4d26909b0720340bfbb263758d867bbcc850c07da5e'
$expectedBaseline = '9ce8e8944783296704c2366d16ebf4ff8ef666a6'
$root = [IO.Path]::GetFullPath((Get-Location).Path)
$prefix = $root.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
$manifestPath = 'docs/acc01-iam-p01-source-delta.json'
$overlays = @{
  'docs/historical-archive-integrity.json' = '68724e2d16785476d9f388c7c7eedcb93c88e8ca0dfb173dadedc545f507a497'
  'examples/platform/IamP01Command.json' = '48ab814f7ad1a186945cd4ff5bd653763d0340d868a769ecdcb21a9ec6c9d599'
  'examples/platform/IamP01Receipt.json' = '9b04ecb8c632d7aca4b11c1cbc2b05784403d1db8e53f27947d1028bcce057cb'
  'examples/platform/IamP01Page.json' = 'ca0e5556d9945b19c19ebf602570d49f24ebafce6b44bd14e04f4325aff346fc'
  'scripts/validate_foundation.py' = 'd7196e1a701ce81faffc0e85bdd81d7d3b531e1f09e3f2978d32cdfe3ee0d1ad'
  'scripts/validate_hardening.py' = '465c48f9bd1be7bb0c2135bda55c28bb387efa1c6693771a287479f37e529dc7'
  'tests/contract/test_foundation_validator.py' = '1de3610cc88d1110082d8565d0caba5c8a93bfc5619079898deabbb43cd1c653'
  'schemas/inventory.json' = 'fa5123980519fb470de9ec72f9d6b0b9645fd01fbd0fe97d89590be027a63286'
  'examples/schema-map.json' = '14d715d19d9b58065315d4a31cf27400951fe28e0a254e3262f80931f6b1362e'
  'docs/06-contracts/schema-inventory.md' = 'd8b52a0984b0cd022d89bac994a41c1b425fb7328aa797cbc033329d8dc5e017'
  'docs/hardening-validation-results.json' = 'b2b5d4990207dde807917e5cb21ba493eb13e8fa582269b60dd4f6051450ea24'
  'docs/13-development/acc01-iam-p01-engineering-closure.md' = '0c43d8fc40ecd3dc9dda3a6f8cba14afd8cd63f09764349bd94adee9a53d345d'
  'docs/13-development/acc01-iam-p01-invocation-correction.md' = '6d25a284730a9706ede7c20fdd3b093ef8e0272452273332e635c9ff32818117'
}
$optional = @{
  'scripts/iam-p01-engineering-browser-validation.ps1' = '106531f90d7e71eb0ad677279fff2583bab4f1f3e26bd2346e743c3e6c250d01'
  'scripts/iam-p01-engineering-full-validation.ps1' = '4b7e99fb96b14f9801347104efbaa9e71402a569dd729e8a38476eb78b0f7c3d'
  'scripts/iam_p01_engineering_seal_verify.py' = '680892475ab8b566fb72915433dea3fac47d9db04657a6614317e1d63dc1abf3'
}
$documentation = @(
  'docs/13-development/acc01-iam-p01-owner-acceptance.md',
  'docs/13-development/readiness-gates.md'
)
function Hash-File([string]$Path) {
  return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Assert-File([string]$Relative) {
  if ($Relative -cnotmatch '^[A-Za-z0-9_./-]+$' -or $Relative.StartsWith('/') -or
      @($Relative.Split('/') | Where-Object { $_ -in @('','..','.') }).Count) {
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
    if ((Get-Item -LiteralPath $row.path).Length -ne $row.bytes -or
        (Hash-File $row.path) -cne $row.sha256) {
      throw ('STOP: changed candidate row differs: ' + $row.path)
    }
  }
  foreach ($row in $manifest.preservedFiles) {
    Assert-File $row.path
    if ((Get-Item -LiteralPath $row.path).Length -ne $row.bytes -or
        (Hash-File $row.path) -cne $row.sha256) {
      throw ('STOP: preserved candidate row differs: ' + $row.path)
    }
  }
}
Assert-File $manifestPath
if ((Hash-File $manifestPath) -cne $expectedCandidate) { throw 'STOP: candidate identity mismatch.' }
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
Assert-FrozenCandidate
foreach ($entry in $overlays.GetEnumerator()) {
  Assert-File $entry.Key
  if ((Hash-File $entry.Key) -cne $entry.Value) { throw ('STOP: overlay differs: ' + $entry.Key) }
}
foreach ($entry in $optional.GetEnumerator()) {
  Assert-File $entry.Key
  if ((Hash-File $entry.Key) -cne $entry.Value) { throw ('STOP: optional support differs: ' + $entry.Key) }
}
foreach ($path in $documentation) { Assert-File $path }
$publication = @(
  @($manifest.changedFiles | ForEach-Object { $_.path }) +
  @($manifest.preservedFiles | ForEach-Object { $_.path }) +
  @($manifestPath) + @($overlays.Keys) + @($optional.Keys) + @($documentation)
) | Sort-Object -Unique
if ($publication.Count -ne 264) { throw 'STOP: publication count is not 264.' }

$repo = @(Read-Git -Arguments @('rev-parse','--show-toplevel'))
if ($repo.Count -ne 1 -or [IO.Path]::GetFullPath($repo[0]) -ine $root) { throw 'STOP: wrong repository.' }
$branch = @(Read-Git -Arguments @('symbolic-ref','--quiet','--short','HEAD'))
if ($branch.Count -ne 1 -or $branch[0] -cne 'main') { throw 'STOP: expected attached main branch.' }
$head = @(Read-Git -Arguments @('rev-parse','HEAD'))
if ($head.Count -ne 1 -or $head[0] -cne $expectedBaseline) { throw 'STOP: baseline HEAD differs.' }
$remoteUrl = @(Read-Git -Arguments @('config','--get','remote.origin.url'))
if ($remoteUrl.Count -ne 1 -or $remoteUrl[0] -cnotmatch '^(git@github\.com:|https://github\.com/)Farzad00766/Enterprise-AI-Analytics-Gateway(\.git)?$') {
  throw 'STOP: unexpected origin remote.'
}
$remote = @(Read-Git -Arguments @('config','--get','branch.main.remote'))
$merge = @(Read-Git -Arguments @('config','--get','branch.main.merge'))
if ($remote.Count -ne 1 -or $remote[0] -cne 'origin' -or $merge.Count -ne 1 -or $merge[0] -cne 'refs/heads/main') {
  throw 'STOP: unexpected main upstream configuration.'
}
if (@(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--')).Count -ne 0) {
  throw 'STOP: index is not empty; review existing staged changes before publication.'
}
$changed = @(Read-Git -Arguments (@('diff','--no-renames','--name-only','HEAD','--') + $publication))
$untracked = @(Read-Git -Arguments (@('ls-files','--others','--exclude-standard','--') + $publication))
$expectedStaged = @($changed + $untracked) | Sort-Object -Unique
if ($expectedStaged.Count -ne 256) { throw 'STOP: expected 256 changed/untracked publication paths; review docs/status state.' }

Write-Output ("Review $($publication.Count) allowlisted paths; expected staged set is $($expectedStaged.Count) paths:")
$reviewedHashes = @{}
foreach ($path in $publication) {
  $file = Get-Item -LiteralPath $path
  $sha = Hash-File $path
  $reviewedHashes[$path] = "$($file.Length)|$sha"
  [pscustomobject]@{path=$path; bytes=$file.Length; sha256=$sha}
}
Read-Git -Arguments @('status','--short','--untracked-files=all') | Out-Host
$unstagedPaths = @($expectedStaged | Where-Object { $_ -notin $untracked })
if ($unstagedPaths.Count) {
  Read-Git -Arguments (@('diff','--no-ext-diff','--no-textconv','--no-renames','HEAD','--') + $unstagedPaths) | Out-Host
}
$untracked | ForEach-Object { Write-Output ('REVIEW NEW FILE CONTENT: ' + $_) }
$confirmation = Read-Host 'After reviewing paths, diffs and new file contents, type PUBLISH-IAM-P01'
if ($confirmation -cne 'PUBLISH-IAM-P01') { throw 'STOP: publication not confirmed; no staging performed.' }

foreach ($path in $publication) {
  $current = "{0}|{1}" -f (Get-Item -LiteralPath $path).Length,(Hash-File $path)
  if ($current -cne $reviewedHashes[$path]) {
    throw ('STOP: reviewed publication bytes changed: ' + $path)
  }
}
Assert-FrozenCandidate
foreach ($entry in $overlays.GetEnumerator()) {
  if ((Hash-File $entry.Key) -cne $entry.Value) { throw ('STOP: overlay drifted: ' + $entry.Key) }
}
foreach ($entry in $optional.GetEnumerator()) {
  if ((Hash-File $entry.Key) -cne $entry.Value) { throw ('STOP: optional support drifted: ' + $entry.Key) }
}
if (@(Read-Git -Arguments @('rev-parse','HEAD'))[0] -cne $head[0] -or
    @(Read-Git -Arguments @('symbolic-ref','--quiet','--short','HEAD'))[0] -cne $branch[0]) {
  throw 'STOP: branch/HEAD changed during review.'
}
if (@(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--')).Count -ne 0) {
  throw 'STOP: index changed during review.'
}

for ($i = 0; $i -lt $expectedStaged.Count; $i += 40) {
  $end = [Math]::Min($i + 39, $expectedStaged.Count - 1)
  $batch = @($expectedStaged[$i..$end])
  Read-Git -Arguments (@('--literal-pathspecs','add','--') + $batch) | Out-Null
}
$staged = @(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--'))
if (-not (Same-Set $expectedStaged $staged)) {
  throw 'STOP: staged paths do not equal reviewed changed subset; inspect index without reset.'
}
if (@(Read-Git -Arguments (@('diff','--no-renames','--name-only','--') + $publication)).Count -ne 0) {
  throw 'STOP: unstaged changes remain in publication paths; inspect without discarding.'
}
foreach ($path in $publication) {
  $current = "{0}|{1}" -f (Get-Item -LiteralPath $path).Length,(Hash-File $path)
  if ($current -cne $reviewedHashes[$path]) {
    throw ('STOP: publication bytes changed after review: ' + $path)
  }
}
Assert-FrozenCandidate
Read-Git -Arguments @('diff','--cached','--stat') | Out-Host
Read-Git -Arguments @('commit','-m','feat(iam-p01): finalize owner-accepted IAM implementation and validation') | Out-Host
$local = @(Read-Git -Arguments @('rev-parse','HEAD'))[0]
$committed = @(Read-Git -Arguments @('diff-tree','--no-commit-id','--name-only','--no-renames','-r','HEAD'))
if (-not (Same-Set $expectedStaged $committed)) {
  throw 'STOP: committed paths differ from reviewed subset; do not push.'
}
if (@(Read-Git -Arguments (@('diff','--no-renames','--name-only','HEAD','--') + $publication)).Count -ne 0) {
  throw 'STOP: publication paths differ from committed HEAD; do not push.'
}
if (@(Read-Git -Arguments @('diff','--cached','--no-renames','--name-only','--')).Count -ne 0) {
  throw 'STOP: index is not clean after commit; do not push.'
}
Read-Git -Arguments @('push','--no-force','--no-follow-tags','origin','HEAD:refs/heads/main') | Out-Host
$remoteLines = @(Read-Git -Arguments @('ls-remote','--exit-code','origin','refs/heads/main'))
if ($remoteLines.Count -ne 1) { throw 'STOP: remote main identity ambiguous.' }
$parts = $remoteLines[0] -split "`t",2
if ($parts.Count -ne 2 -or $parts[0] -cne $local -or $parts[1] -cne 'refs/heads/main') {
  throw 'STOP: remote main does not equal local published commit; investigate without force.'
}
Write-Output ("Publication verified: $local on origin/main")
Write-Output 'Remaining unrelated working-tree changes are preserved; no cleanup performed:'
Read-Git -Arguments @('status','--short','--untracked-files=all') | Out-Host
```

The script never force-pushes, cleans, resets, bypasses hooks or stages
unrelated paths. If a step fails, preserve the index/commit and inspect; do not
discard unrelated work. After a verified push, the Owner may record the
publication commit and remote verification separately; this pending acceptance
annex does not invent a commit or remote identity in advance.
