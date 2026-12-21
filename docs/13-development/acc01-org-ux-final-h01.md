# ACC-01-ORG-UX-FINAL-H01 — Radix direction type correction

Status: **ACC-01-ORG-UX-FINAL-H01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Gate A BLOCKED; Production DISABLED. No engineering acceptance.

Owner reports prior candidate integrity/checkpoint integrity PASS and focused
selector regressions 15/15 PASS. Console typecheck failed TS2322 because the
installed DropdownMenuContentProps does not accept dir. Deployment did not run.
Those historical results are not execution evidence for this correction.

## Exact correction and declaration inspection

Read installed declarations:
`node_modules/@radix-ui/react-dropdown-menu/dist/dropdown-menu.d.mts`.
DropdownMenuProps explicitly declares `dir?: Direction`; Content extends
`Omit<MenuContentProps, 'onEntryFocus'>` without a supported dir prop.

Retain `dir={floating.dir}` on Floating.Root for Radix collision/alignment.
Remove the unsupported Content prop. Content now uses its supported `asChild`
contract around a native `<div dir={floating.dir}>`. The native div is the actual
listbox node: Radix forwards the existing ref, ID, semantics, events, floating
styles, theme and scrollbar class onto it. No extra in-flow form element is
introduced. The existing portal and all focus/dismissal behavior are unchanged.

No `any`, ignore directive or type assertion bypass is added. No dependency or
lockfile changes. The pre-existing CSS custom-property style assertion is
unchanged and is not used to bypass Radix's prop types.
All 15 previous regression scenarios and their direction/listbox assertions are
retained unchanged; no test adjustment is required by the native DOM boundary.

## Inventory and evidence continuity

Exact changed files:

```text
packages/shared-ui/src/components/searchable-select.tsx
docs/13-development/acc01-org-ux-final-h01.md
docs/acc01-org-ux-final-h01-previous-source-delta.json
docs/acc01-org-source-delta.json
```

Previous manifest is archived byte-for-byte at the listed archive:
`1f0d2170e3bd81f935ced8e0908fd67e186f2980d4ae91916d0fd1e6c6a25eb2`.
Historical evidence/checkpoint are untouched. This component is a runtime
fingerprint input; Owner must compute/verify the new fingerprint and deploy the
corrected application image. Prior UX-FINAL deployment never ran, so there is
no successful deployment of that failed-typecheck candidate to preserve/reuse.
Backend/API/database/reference semantics/authorization are unchanged.

Publication set: the new manifest's exact changedFiles paths, plus the manifest,
`docs/acc01-org-final-historical-source-delta.json` and
`docs/13-development/acc01-org-final-evidence-reconciliation.md`.
Do not include unrelated working-tree files or protected evidence/credentials.

## Owner validation and deployment

Use the consolidated commands in
[UX-FINAL](acc01-org-ux-final.md#consolidated-owner-validationdeployment-commands):
rerun the focused selector test, then Console (typecheck/tests/build), then
guarded Runtime and Readiness, stopping on failure. Runtime's standard wrapper
also runs SourceContracts. Do not install dependencies, replay migrations,
rerun isolated integration or create another hierarchy journey.

After deployment, perform the actual-browser layout/viewport/modal/RTL/theme
checks in the UX-FINAL handoff. DOM tests cannot establish pixel stability.
Preserve the checkpoint and retain all evidence under its actual candidate.

Assistant performed source/declaration inspection, hashing/archive preparation
and authoring only. No tests, validators, Docker, deployment, HTTP/SQL, dependency
installation or Git operations executed.
