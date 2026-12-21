# ACC-01-ORG-UX-FINAL — searchable select layout

Status: **ACC-01-ORG-UX-FINAL_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A BLOCKED; Production DISABLED. No engineering acceptance.
ACC-01-IAM/ACC02 remain outside scope.

## Cause, reuse decision and minimal correction

`packages/shared-ui/src/components/searchable-select.tsx` rendered its listbox
as an ordinary block after the input. Its max-height limited the list but did
not remove it from flow: opening necessarily expanded the settings form.
The separate outline toggle also looked like a separate adjacent control.

Reviewed shared-ui README, the development Component Studio source/adoption map,
FP-003 Studio acceptance, installed component/dependency inventory, shared
dropdown-menu/Input/Button, Organization Dialog/settings and both consumers.
The 27-component Velora selection has no editable searchable combobox/popover.
Installed Shadcn/Radix dropdown-menu already supplies portal, floating collision
positioning and dismissable-layer behavior; Radix Select is not an editable
search input. No new dependency, package installation, generic overlay framework,
custom coordinate engine or business API is introduced.

The shared selector now composes the installed Radix dropdown-menu primitives
directly (rather than the menu-item wrapper): **explicit listbox/option semantics
and input-owned combobox keyboard focus are retained**, not replaced by menu
items/typeahead. Modal=false avoids body scroll locking or a second modal focus
trap. Radix provides viewport positioning/collision handling and outside
interaction. A small ResizeObserver measures only control width; it does not
calculate popup coordinates.

- Portal removes the options from form flow; Radix's floating wrapper positions
  the list. Trigger is absolutely positioned at logical inline-end inside the
  input with matching input padding; no added form row or adjacent button gap.
- Bounded max-height is the lesser of 14rem and Radix available viewport height;
  viewport collision padding is 8px, width is control width bounded by viewport.
  Internal scrolling, overscroll containment and token-colored thin scrollbars
  are shared styling, not an Organization Settings redesign.
- Portals escape ordinary form overflow/stacking contexts. Inside a modal/native
  dialog the portal stays within that dialog's ancestry/top layer; the existing
  Organization Dialog uses a non-transformed scroll panel. Popup z-index 100 is
  above the existing panel. Radix updates collision placement on scroll/resize.
  Actual positioning in supported scroll/modal contexts must be browser-verified,
  not inferred from jsdom.
- Direction and nearest data-theme are propagated to the floating layer; logical
  spacing and text-start remain RTL/LTR compatible. Existing semantic surface,
  text, border, selection and focus tokens apply to light/dark themes. No motion
  is added and no reduced-motion preference is weakened.
- Input retains arrows/Home/End/Enter behavior and active-descendant IDs.
  Radix mount focus is returned to the input; query is not reset when the
  positioning layer receives focus. Selection returns focus without forcing a
  later outside-click dismissal back to the trigger. Tab/blur can leave normally.
  Escape dismisses an open list; a subsequent Escape reaches the parent Dialog.
- Loading/error/empty states, disabled behavior, bounded local/server search,
  selection callbacks and existing help/error descriptions remain.

TimezoneSelect and PrincipalSelect consumers are unchanged: no timezone IDs,
offsets, persistence, principal eligibility, API search bounds or authority
changes. Locale and Policy References are untouched.

## Tests and verification limits

Existing `ux-r02-controls.test.tsx` coverage remains for TimezoneSelect aliases,
unset selection, search, stale/error reference results, PrincipalSelect bounded
discovery/selection/denials, keyboard, disabled/loading and RTL.
Added focused cases assert:

1. Listbox is portaled outside the settings form; form descendant count and Save
   button identity stay constant across open/close; toggle is input-integrated.
2. Radix floating wrapper and bounded scroll class exist.
3. Modal popup remains in dialog ancestry with RTL/dark attributes, search and
   selection preserve input focus, Escape closes popup before parent dialog.
4. Outside pointer closes without selecting or changing the value.

These are **DOM structure/interaction assertions**, not pixel measurements.
No tests, validators, browser session, screenshots, Docker, HTTP/SQL, deployment,
dependency installation or Git operations were executed by the assistant.
Source inspection/hashing and manifest archiving are not test execution.

## Candidate/evidence continuity and exact inventory

Previous candidate archived byte-for-byte:

```text
docs/acc01-org-ux-final-previous-source-delta.json
b7b8f7a9dfe53ebff5ef44059bcf074df89daec99faaa3f0dd8a8cd87a3fd94d
```

Changed files for this correction:

```text
packages/shared-ui/src/components/searchable-select.tsx
packages/shared-ui/src/tokens.css
apps/web-console/src/features/organizations/ux-r02-controls.test.tsx
docs/13-development/acc01-org-ux-final.md
docs/acc01-org-ux-final-previous-source-delta.json
docs/acc01-org-source-delta.json
```

No historical evidence or hierarchy checkpoint is edited. The reconciliation
annex and historical manifest archive remain unchanged and outside the previous
candidate inventory; they stay separate publication annexes.

**Exact runtime fingerprint impact:** the first two files and the frontend test
file are included by the existing fingerprint walker (it includes source-root
test files). Therefore a new fingerprint and application image are required.
Do not reuse the previous image fingerprint as current acceptance evidence.
Owner computes the actual new digest through the established Runtime workflow;
none is invented here.

Existing backend/security/isolated/migration/checkpoint evidence remains under
its original candidate and is not resealed. This delta changes presentation only.
New Console/source/deployment evidence and actual browser layout checks bind
the new candidate. No hierarchical journey, migration replay or isolated
database validation is justified by this change.
Post-commit response-hydration risk disposition remains as documented in the
final evidence reconciliation; this UI fix does not resolve or expand it.

## Consolidated Owner validation/deployment commands

Use the existing approved dependencies/toolchain; do not install anything merely
to run these checks. All native failures stop before deployment.

```powershell
Set-Location 'E:\Enterprise AI Gateway'
$python = 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
$config = 'C:\OwnerProtected\acc01-demo.env'
$task = 'acc01-7eab8fbbf0784d6ab757eddeca657a9d'
$checkpoint = 'C:\OwnerProtected\acc01-7eab8fbbf0784d6ab757eddeca657a9d\evidence\acc01-org-hierarchy-checkpoint.json'
$expectedCheckpoint = 'b77c5d9676e78a1cda06147faf780152c23c19645040e13ecc93a021539b21eb'
if ((Get-FileHash -LiteralPath $checkpoint -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedCheckpoint) {
    throw 'STOP: checkpoint differs; never replace it.'
}

# Focused selector regression using the same reviewed Node/npm as the wrapper.
$nodeHome = Join-Path $PWD '.tools\node-v26.15.0-verified'
$node = Join-Path $nodeHome 'node.exe'
$npm = Join-Path $nodeHome 'node_modules\npm\bin\npm-cli.js'
if ((Get-FileHash -LiteralPath $node -Algorithm SHA256).Hash.ToLowerInvariant() -cne
    '833569f1bb586ea2e7547383f02b5f1fc3fb70fd9204399c40625603c3794588' -or
    (Get-FileHash -LiteralPath $npm -Algorithm SHA256).Hash.ToLowerInvariant() -cne
    '3ce7cba6f5128dd5f54c98b6a5036b0f850496878cc2e21044b675fe3c594e3e') {
    throw 'STOP: reviewed Node/npm unavailable or changed; no system fallback.'
}
$oldPath = $env:PATH
try {
    $env:PATH = "$nodeHome;$oldPath"
    & $node $npm run test --workspace apps/web-console -- `
        src/features/organizations/ux-r02-controls.test.tsx
    if ($LASTEXITCODE -ne 0) { throw 'STOP: focused selector regressions failed.' }
} finally { $env:PATH = $oldPath }

# Full frontend typecheck/tests/build and standard guarded deployment.
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Console -Python $python
if ($LASTEXITCODE -ne 0) { throw 'STOP: Console validation failed.' }
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Runtime -Python $python -ConfigFile $config -TaskId $task
if ($LASTEXITCODE -ne 0) { throw 'STOP: source/deployment verification failed.' }
# Runtime includes SourceContracts under the existing accepted wrapper, then
# computes/verifies the new fingerprint, builds/recreates APP ONLY as needed.
# It does not install/migrate/replace PostgreSQL.
& pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage Readiness -Python $python -ConfigFile $config -TaskId $task
if ($LASTEXITCODE -ne 0) { throw 'STOP: new runtime guard failed.' }
if ((Get-FileHash -LiteralPath $checkpoint -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedCheckpoint) {
    throw 'STOP: checkpoint preservation violated.'
}
```

Do not run DurableHTTP's fresh journey, Fresh, All, R02Upgrade/R02Parity or an
isolated Plan for this UI correction. Runtime intentionally replaces the
application image/container because runtime inputs changed; it preserves
PostgreSQL container/volume through its existing guards. No backend change
requires an additional database suite.

## Required actual-browser layout acceptance

On the newly fingerprint-verified deployed UI, use existing resources:

1. In Organization Settings, record form/adjacent Locale input/Save button
   bounding rectangles before open, while open, after search and after close.
   Their positions/dimensions must remain unchanged (allow only explicitly
   justified subpixel rounding, not a row-height shift). No Save is needed.
2. Open via focus and toggle; ensure the arrow is inside the input, options float,
   selected/stored value is unchanged until explicit choice, and internal scrolling
   does not push the form or scroll the page unexpectedly.
3. Check bottom/right/left viewport edges and a narrow viewport; list flips/shifts
   within the viewport and stays anchored on resize/scroll. Check both RTL/LTR.
4. In the existing workspace creation dialog, exercise PrincipalSelect search,
   arrows/Home/End, selection, Tab, outside pointer and Escape, then **cancel**
   without creating anything. Ensure no clipping/overlay-behind-dialog and popup
   closes before the dialog. Repeat TimezoneSelect in any applicable dialog.
5. Verify light/dark contrast, focus ring, screen-reader combobox/listbox labels,
   touch scrolling and error/loading/disabled/empty behavior where available.

Record browser/viewport, actual new fingerprint, measurements and pass/fail in
fresh Owner evidence; do not relabel an old Browser checklist as this result.
Acceptance of pixel stability/collisions requires this real layout check.

## Updated publication allowlist

Exact set: every `changedFiles[].path` in the **new** candidate manifest, plus:

```text
docs/acc01-org-source-delta.json
docs/acc01-org-final-historical-source-delta.json
docs/13-development/acc01-org-final-evidence-reconciliation.md
```

The last two are the already preserved reconciliation annexes, not unrelated
working-tree work. The new manifest includes this handoff and baseline archive.
Materialize this exact path union, check manifest byte identities, then Owner
reviews the actual Git diff before any selective staging. Do not stage directory
globs, resources/images changes, protected config, credentials, checkpoints or
external evidence directories. No Git operation is authorized to the assistant.

The manifest self-hash and final publication count are supplied in the delivery
reply; sizes/hashes for individual source files are in the manifest.
