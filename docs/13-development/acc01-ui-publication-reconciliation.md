# ACC-01-UI — publication reconciliation

Status: **ACC-01-UI_DEPENDENCIES_PUBLICATION_READY_PENDING_OWNER_GIT**.
ACC-01-IAM NOT_STARTED. Gate A BLOCKED; Production DISABLED.
This is publication reconciliation, not product implementation or a newly
invented standalone ACC-01-UI acceptance certificate.

## Findings

Read-only Git inspection confirms local HEAD:
`1e190d8c5792141b4789ef0a9353ef771f8b07e9`.
Remote equality is the Owner's supplied attestation; no network/Git push was
performed by the assistant. No index changes were present in the initial status.

**The published ORG commit depends on unpublished UI source.** Concrete examples:

- Published AppShell imports `shellPreferences.ts`, which is absent from HEAD.
- That AppShell imports `activeGroupFor`, `findNavItem`, `visibleNavigation` and
  NavGroupId, but HEAD navigation.ts still exports the old environment API.
- Published AppShell expects the newer Sidebar prop contract; that implementation
  remains a working-tree change.
- Published Organization views pass DataGrid `pagination={false}`; its prop/type
  and footer support remain uncommitted.
- Unpublished App/session initialization and Overview/placeholder routes require
  AppLoading/refreshPolicy and associated modules. Publish the coherent dependency
  closure, not one isolated import.

This is a source-level clean-checkout completeness finding; no build was run to
reproduce it. The already deployed application was built from working-tree
content, not merely from the narrower Git commit.

**Five preserved-manifest dependencies were also omitted from ORG publication.**
They are untracked and explicitly present in the accepted candidate's
preservedFiles inventory. Their bytes match those frozen expectations. A clean
checkout missing them cannot satisfy source preservation verification. Include
these exact archives, not every untracked historical/evidence file.

## Existing evidence and source integrity

Accepted ORG candidate remains unchanged:
`c24886b1e34213353d63ffe217cd937219de9deeef1d6156cc45070bcb019b64`.
Its final acceptance is recorded at
`docs/13-development/acc01-org-owner-acceptance.md`.

Read-only source-byte calculation using the existing runtime inventory/hash
recipe matched the Owner's recorded successful Runtime fingerprint:

```text
b7c72c40ec3dd072d6ca02fbeb50736ff8b28efe2c0d03b3f7c3e65c4e0cc7a5
320 inputs
```

The captured fingerprint is
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-validation-0c5f77bf813d4bdcb673e30195893252\runtime-fingerprint.stdout.txt`.
This calculation read/hashes source only; it did not execute the fingerprint
program, tests, validator, Docker, HTTP or SQL.
All 30 UI source/test/package files below are in that runtime input inventory.
All other dirty runtime inputs are also covered by that set; excluded roadmap,
FP005 scripts, root screenshots/design assets and evidence are not runtime inputs.
Thus the currently proposed UI bytes are the integrated bytes used by the
successful Owner build, not a new unvalidated product delta.

Git emitted existing LF/CRLF normalization warnings during read-only diff
inspection. The fingerprint/pins refer to current on-disk bytes; they are not a
promise that an arbitrary checkout with different line-ending settings recreates
the same byte fingerprint. Do not change line endings or Git configuration here.
If a later checkout changes source bytes, compute its normal build fingerprint
and reassess identity rather than relabeling the old artifact.

Latest supporting accepted report identities (original attribution preserved):

| Stage | Directory under approved temporary evidence root | Report SHA-256 |
|---|---|---|
| Console | acc01-org-validation-457855a0e847426f94f63b5964b87f56 | 8c29cc1f53f006df89781bcb6b2b9182602970d64186d7289ed612c6422021c6 |
| Runtime | acc01-org-validation-0c5f77bf813d4bdcb673e30195893252 | e2403fc5979cacae510a3a3b9dbed1ab5131afe27b98717a1ff1d1ec35adcdf2 |
| Readiness | acc01-org-validation-e7ceec969410460eb62e950743e931f3 | 52a6d0bc0f42e23596d9153ea18f65f703937a9d95a93346f69cac1c34bbdb54 |

These reports remain bound to the ORG candidate and its Owner acceptance; they
are not resealed under a made-up UI candidate. The final Owner manual Browser
attestation remains an attestation, not newly measured shell/browser evidence.
Full Console validation covers the current source-root navigation, initialization,
session and health tests as part of that integrated tree. No new test totals
are inferred here.

Historical UI documentation:
`acc01-ui-shell-navigation-handoff.md` records the H01/H02/H03/H03-R01 scope;
`acc01-ui-velora-adoption.md` records the installed Velora-first reuse matrix.
Both still have historical source-complete/pending labels. They are published
as provenance, not rewritten into formal standalone UI acceptance. The older UI
validation reports (for example
`acc01-ui-validation-85947e8aaa85414abe2a1ccc3b01605b/report.json`, SHA-256
`7913efc2f1410fbd6f2ddb0815917c14173c72424e7e60c3bb234fd4586385e9`)
do not provide a file-hashed current UI manifest or an independent UI acceptance
grant. Their tool schema uses commands, not the newer results property.
The stronger publication bridge here is the exact current source fingerprint,
latest integrated validation and explicit ORG acceptance/Owner publication scope.

**No repeated validation is technically required for these unchanged bytes.**
This conclusion is limited to completing the already accepted integrated tree.
It does not declare future placeholders implemented or broaden acceptance to
new feature packages. Any change from the pinned bytes below is a stop condition,
not authority to regenerate a historical manifest.

## Scope reconciliation and exclusions

Publish the coherent 30-file UI closure: six-group/23-entry navigation,
shell/preferences, honest Overview/placeholders, Velora server-pagination option,
shared Input tokens, localized branding, silent health/session revalidation and
initial theme/locale/loading handling. Session checks remain fail-closed; keeping
mounted authenticated UI while a request is pending is not a backend authorization
bypass. No session/security logic was changed during this reconciliation.

Add the two historical UI handoffs, five required preserved archives and this
annex. **Exact deduplicated publication count: 38 files.**

Do not include:

- Six modified product/roadmap/backlog/spike documents or the two untracked Nexus
  roadmap alignment documents and successor files.
- Modified fp005_h04_evidence.py / fp005_owner_validation.py, untracked
  fp005_successor_integrity.py/test, FP005 starting-candidate/combined-gap records.
- docs/hardening-validation-results.json or slice-07-2-final-publication-review.json.
- Screenshots, resources/images, oracle-nexus-admin.pen, contours.js, flow-field.js.
  No .pen content was read or changed. Screenshot files alone do not establish
  current candidate acceptance; leave these historical/design assets untouched.
- `scripts/acc01-ui-owner-validation.ps1` and
  `scripts/acc01-ui-runtime-deploy.ps1`: dormant UI tooling, not runtime/build
  dependencies. The latter still requires the old acc01_002 target/install profile,
  whereas current accepted retained revision is 005. Do not execute it or broaden
  its guard here. Neither tool's present bytes are bound by the runtime fingerprint;
  publishing them as current accepted tooling needs separate provenance/review.
  Existing accepted ORG validation tooling already provides the current workflow.

These exclusions are deliberate preservation, not deletion or rejection of
their owning work. No unrelated pre-staged changes may accompany this package.

## Exact allowlist and pinned identities

The following 37 files plus **this reconciliation annex** form the 38-file set.
The table is also machine-readable input for the Owner script below. Existing
accepted manifests are not regenerated or edited.

```text
apps/web-console/index.html 48a20b67c160089484daef6a9b007b4b949a141447be4f2dd63787bc39039da3
apps/web-console/src/App.tsx b33f6283e431cc9c1ae2dbe497b18737305778ab4d7a1801a6fc52cde614861a
apps/web-console/src/app/Sidebar.tsx 00dbe2fdf21f2709bb6003a5dd0955e7e5b728eb55bfdb723f8d815eab461ca8
apps/web-console/src/app/brand.test.tsx 1ccfcff28c758813947978b869ef8f2df58ec6fabb91995d1621292399e572ec
apps/web-console/src/app/i18n.ts dbc47e5fa0e9226b4634db30e4e413e1a15218a4206eb7f525f4bb865c37c0af
apps/web-console/src/app/locales/en.ts 26ce41204e3a3fc2a6e797f777943004e66068d8b61432643a1fcfa40c875e6e
apps/web-console/src/app/locales/fa.ts e592c8bbe213b748947aa4509cca5312848aa4a4a70041b2dc87fd6359aa79cb
apps/web-console/src/app/navigation.ts ad8cbcbbfab8309da05260f52b778fa7b0eebe1fc15f9ee6e32292d8f702475d
apps/web-console/src/app/theme.ts 258cb4b9cdb9b68b7cce7c30047bb6cd76e3672aa0a376f73df41cd4e67035c2
apps/web-console/src/features/identity/identity.test.tsx c3607a522bf6f820ee3279b6125c84fb6e5bf9c9061cb40af21a421c2774be43
apps/web-console/src/features/identity/session.tsx 797fe59085b4b909ca469d86b58cc6d49f8572c7a592c99ae15bf37b9f4a6fb3
apps/web-console/src/features/identity/translations.ts 11ce25daaf5dea59608bf3de986c99a42228a4b745f56a536719870527c8f2dd
apps/web-console/src/features/system-health/SystemHealthPage.tsx 0d182607cf77970e0917335431ee3f067733f6bd0a4ee65c5dfc78e723c71a95
apps/web-console/src/features/system-health/useSystemHealth.ts f3bfbca1f7ba90c3136f913cea25dfe5c12502c4332dbc16d4d657832835deb4
apps/web-console/src/index.css 66d9862d04c49b7983db999159ebafcd963891c7c927caa6b8acd4ba85d57ca0
apps/web-console/src/main.tsx 53de0c303753aafc603b8bea7dcfcdb89fe7ed1653916912b88f3f23ed4c62be
package.json 02a810c0ed4b26ee9d92f3121bf779b1fce80412e8ed17d250a56fb36814ade5
packages/shared-ui/src/brand.ts 4f396a207609ad3b4eeac1c8d90a59a1e95a4a7d77d4548f49fffefc45be40ff
packages/shared-ui/src/components/input.tsx 5c6baf3564fedef9d18cf3a4fcc601c5ec62e2480748795654f8970293dd90df
packages/shared-ui/src/velora/data-grid.tsx 095b8644e6b084222911582f496ad048484547a06e212d493fd0ce37335d064e
apps/web-console/src/app/AppLoading.tsx 9a2ce7c6372339b9874af7d139e8b97dfa488a993dbdec2bebf0b0ad6d579845
apps/web-console/src/app/AppShell.test.tsx 4f216cb4c0ae659360e270eea71c06ebbf27260b0e50f78f3b4268ffa5eeb83b
apps/web-console/src/app/initialization.test.tsx d5cb844e57c0ffea994bbb18776094fce931569ddfd181523c21ec751a49ad67
apps/web-console/src/app/navigation.test.tsx 188ffb1adf08c8c68bf60116490b9ce0ea7796c74925dfe14da15ce9cd037dc4
apps/web-console/src/app/refreshPolicy.ts ad0dd0691ceb2331554861a304b244aa6babad637323343f730a0a8e850c1a33
apps/web-console/src/app/shellPreferences.ts 7f1359ce45f4db3eba29958127e039d19c23d85a2ce67bf16578d901677b5b7d
apps/web-console/src/features/overview/OverviewPage.test.tsx 87dd44cd27ffa8e43ce62f0f5d821a2b8f4d04eeec74aecc9109e6d21013dc76
apps/web-console/src/features/overview/OverviewPage.tsx 3182d04804583625691d0e81182290e2f466826c6c4879b169e087f138ccfd53
apps/web-console/src/features/placeholders/CapabilityPlaceholderPage.tsx 47d9b806d021066965849dc52617103c775cc9d7e76ad28b4d49022e3397b645
apps/web-console/src/features/system-health/useSystemHealth.test.tsx c21cf1d705c00971abd06a98d382552fefd799dabc1dc44928f72dd7f8f6c3b7
docs/13-development/acc01-ui-shell-navigation-handoff.md 4ef93a1398a1f54d4855538f5b18f29b47c1a00d3a7f0c236754a363a0c0cfbb
docs/13-development/acc01-ui-velora-adoption.md ca1b89584ade2a0e06b36e6b176ecf43a3eed127a367a0a015dc14b5f4b2fd40
docs/acc01-org-ux-r02-r03-source-delta.json 9c8046f89df7b487e0fbbbb939c9c77aa0f63cce36c509f0d7484a97455fb359
docs/acc01-org-ux-r02-r04-01-source-delta.json 293279fd83729e310c5eb3428f381c1bfb0c60f8d570fa76022d1bdc2f3ae41a
docs/acc01-org-ux-r02-r04-02-h01-source-delta.json da86366af3f37687ecc0b20b35574c5f4b37d813dc71e53dcbd0a163cf391dc5
docs/acc01-org-ux-r02-r04-02-source-delta.json c55bec308a7eee1b15a71a3a6e8dd604e662e3603b93b01ec656d337a3ae71a8
docs/acc01-org-ux-r02-r05-h02-r01-source-delta.json c2d74dd6327b06adbe49f4243aa7b1db0fa9fe59f74757735c38c2d3093b8b8c
```

## Owner selective publication script

No validation/deployment rerun. This script stages only after explicit review
and confirmation; no assistant Git writes have occurred. Existing HEAD must
still be the published ORG commit. This document is the only new reconciliation
file; its own hash is snapshotted at review time, not embedded recursively.

```powershell
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Set-Location 'E:\Enterprise AI Gateway'
$annex='docs/13-development/acc01-ui-publication-reconciliation.md'
function Git-Read {
    param([string[]]$Arguments)
    $lines=@(& git --no-pager -c core.quotepath=false @Arguments)
    if($LASTEXITCODE -ne 0){throw 'STOP: Git operation failed; preserve index/worktree.'}
    return @($lines | Where-Object {$_ -ne ''})
}
function File-Hash([string]$Path) {
    $item=Get-Item -LiteralPath $Path -Force
    if($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)){
        throw 'STOP: regular publication files required.'
    }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function Sets-Match($A,$B) {
    $a1=@($A|Sort-Object -Unique);$b1=@($B|Sort-Object -Unique)
    return (($a1 -join "`n") -ceq ($b1 -join "`n"))
}
$expectedHead='1e190d8c5792141b4789ef0a9353ef771f8b07e9'
if(@(Git-Read -Arguments @('rev-parse','HEAD'))[0] -cne $expectedHead){throw 'STOP: reconcile changed HEAD.'}
if((File-Hash 'docs/acc01-org-source-delta.json') -cne
   'c24886b1e34213353d63ffe217cd937219de9deeef1d6156cc45070bcb019b64'){throw 'STOP: frozen candidate changed.'}
# Only parse the explicit path+SHA rows above, not arbitrary Markdown/code.
$pins=@{}
foreach($line in Get-Content -LiteralPath $annex){
    if($line -cmatch '^([A-Za-z0-9_./-]+) ([a-f0-9]{64})$'){
        if($pins.ContainsKey($Matches[1])){throw 'STOP: duplicate pin.'}
        $pins[$Matches[1]]=$Matches[2]
    }
}
if($pins.Count -ne 37){throw 'STOP: expected exactly 37 pinned existing files.'}
$pins[$annex]=File-Hash $annex
$paths=@($pins.Keys|Sort-Object)
if($paths.Count -ne 38){throw 'STOP: incorrect publication cardinality.'}
foreach($p in $paths){
    if($p.StartsWith('/') -or $p.Contains('..') -or $p.Contains('\') -or
       (File-Hash $p) -cne $pins[$p]){throw ('STOP: changed/unsafe source: '+$p)}
}
$manifest=Get-Content docs/acc01-org-source-delta.json -Raw|ConvertFrom-Json
foreach($r in $manifest.changedFiles){
    if((File-Hash $r.path) -cne $r.afterSha256){throw 'STOP: published candidate source drift.'}
}
foreach($r in $manifest.preservedFiles){
    if((File-Hash $r.path) -cne $r.sha256){throw 'STOP: preserved identity mismatch.'}
}
foreach($marker in @('MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD','rebase-merge','rebase-apply','sequencer')){
    $markerPath=@(Git-Read -Arguments @('rev-parse','--git-path',$marker))[0]
    if(Test-Path -LiteralPath $markerPath){throw 'STOP: unfinished Git operation.'}
}
$branch=@(Git-Read -Arguments @('symbolic-ref','--quiet','--short','HEAD'))[0]
$remote=@(Git-Read -Arguments @('config','--get',"branch.$branch.remote"))[0]
$merge=@(Git-Read -Arguments @('config','--get',"branch.$branch.merge"))[0]
if($remote -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or
   $merge -cnotmatch '^refs/heads/[A-Za-z0-9_./-]+$'){throw 'STOP: explicit existing upstream required.'}
$staged=@(Git-Read -Arguments @('diff','--cached','--no-renames','--name-only'))
if(@($staged|Where-Object {$_ -cnotin $paths}).Count){$staged|Out-Host;throw 'STOP: unrelated pre-staged work; do not unstage automatically.'}
$paths|ForEach-Object {[pscustomobject]@{path=$_;sha256=$pins[$_]}}|Format-Table -AutoSize
Git-Read -Arguments @('status','--short','--untracked-files=all')|Out-Host
Git-Read -Arguments (@('diff','--no-ext-diff','--no-textconv','--no-renames','HEAD','--')+$paths)|Out-Host
$changed=@(Git-Read -Arguments (@('diff','--no-renames','--name-only','HEAD','--')+$paths))
$untracked=@(Git-Read -Arguments (@('ls-files','--others','--exclude-standard','--')+$paths))
$untracked|ForEach-Object {Write-Output ('REVIEW UNTRACKED CONTENT: '+$_)}
$expected=@($changed+$untracked)|Sort-Object -Unique
if($expected.Count -eq 0){throw 'STOP: nothing to publish.'}
Write-Output ("Destination: "+$remote+" "+$merge)
if((Read-Host 'Review all selected diffs/untracked contents; type PUBLISH-ACC01-UI-DEPENDENCIES') -cne
   'PUBLISH-ACC01-UI-DEPENDENCIES'){throw 'STOP: no staging authorized.'}
foreach($p in $paths){if((File-Hash $p) -cne $pins[$p]){throw 'STOP: source drift during review.'}}
if(@(Git-Read -Arguments @('rev-parse','HEAD'))[0] -cne $expectedHead){throw 'STOP: HEAD changed.'}
$staged=@(Git-Read -Arguments @('diff','--cached','--no-renames','--name-only'))
if(@($staged|Where-Object {$_ -cnotin $paths}).Count){throw 'STOP: unrelated staging appeared.'}
Git-Read -Arguments (@('--literal-pathspecs','add','--')+$paths)|Out-Host
$staged=@(Git-Read -Arguments @('diff','--cached','--no-renames','--name-only'))
if(-not(Sets-Match $expected $staged)){throw 'STOP: staged set differs from exact reviewed changed subset.'}
if(@(Git-Read -Arguments (@('diff','--name-only','--')+$paths)).Count){throw 'STOP: selected worktree drift.'}
Git-Read -Arguments @('diff','--cached','--stat')|Out-Host
Git-Read -Arguments @('commit','-m','fix(acc01-ui): publish accepted shell and organization UI dependencies')|Out-Host
$local=@(Git-Read -Arguments @('rev-parse','HEAD'))[0]
$committed=@(Git-Read -Arguments @('diff-tree','--no-commit-id','--name-only','--no-renames','-r','HEAD'))
if(-not(Sets-Match $expected $committed)){throw 'STOP: hook/commit path drift; do not push.'}
foreach($p in $paths){if((File-Hash $p) -cne $pins[$p]){throw 'STOP: source/hook drift; do not push.'}}
if(@(Git-Read -Arguments (@('diff','--name-only','HEAD','--')+$paths)).Count){throw 'STOP: committed content drift.'}
if(@(Git-Read -Arguments @('diff','--cached','--name-only')).Count){throw 'STOP: new staged changes; do not push.'}
if(@(Git-Read -Arguments @('symbolic-ref','--quiet','--short','HEAD'))[0] -cne $branch){throw 'STOP: branch changed.'}
Git-Read -Arguments @('push','--no-force','--no-follow-tags',$remote,("HEAD:"+$merge))|Out-Host
$remoteLines=@(Git-Read -Arguments @('ls-remote','--exit-code',$remote,$merge))
if($remoteLines.Count -ne 1){throw 'STOP: ambiguous remote identity.'}
$parts=$remoteLines[0] -split "`t",2
if($parts.Count -ne 2 -or $parts[0] -cne $local -or $parts[1] -cne $merge -or
   @(Git-Read -Arguments @('rev-parse','HEAD'))[0] -cne $local){throw 'STOP: local/remote mismatch; never force.'}
Write-Output ("Verified local/remote publication: "+$local)
Write-Output 'Remaining unrelated/dormant work is preserved:'
Git-Read -Arguments @('status','--short','--untracked-files=all')|Out-Host
```

Do not use the older UI deploy script to “validate” this publication: it is a
different historical target profile and is deliberately left untouched.
Stop on identity drift, ambiguous acceptance scope or unexpected Git state;
do not solve such a stop with repeated tests, manifest regeneration, reset or
deletion. A future standalone UI acceptance certificate, if desired, must cite
actual Owner decisions rather than editing the historical pending handoffs.

Assistant activity was limited to read-only Git/source/evidence inspection,
hashing and this new reconciliation annex. No product source, accepted manifest,
index or unrelated work was modified. No tests, Docker, database, staging,
commit or push was executed. ACC-01-IAM remains NOT_STARTED.
