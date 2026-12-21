# Organizations & Workspaces — Pencil presentation adoption

Status: **SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**. User explicitly requested
implementation of the Organizations & Workspaces design shared at
https://app.pen.dev/s/XjO9ZMC-hPCHD-mkRFRN_3LZ0iIeea8wIPUAMpPkcXQ.
The share opens read-only as `oracle-nexus-admin.pen`; its matching open local
reference was inspected through Pencil MCP only, never raw filesystem access.
The design was not edited. No new dependency or backend capability is authorized.

## Reference and scope

Inspected directory, organization overview, workspace explorer/details, dark
variants, Revision 02 handoff/state and backend-enhancement notes. Reuse reviewed
Component Studio documentation/catalogue, shared-ui controls and Velora DataGrid/
SpotlightCard. Owning context: Organization Management presentation, reusing
existing versioned organization/workspace REST and management-actions contracts.
ORG-AD-001–007, P1-016/AC-PHASEONE-006, tenant isolation, Policy/Audit/Secret
boundaries remain unchanged; no domain aggregate or new API entry point added.

Implemented source:
- Compact organization directory, real timezone/locale columns, identity avatars,
  secondary identifiers, server total, filters/clear and existing server paging.
  Missing effective status is not inferred in a directory cell.
- Organization identity header, regional/identity main panel and lifecycle/
  technical sidebar, existing settings/lifecycle tabs with keyboard navigation.
- Responsive workspace tree/detail split with independently scrolling panes.
  Selection fetches the existing authorized details/actions endpoints and reuses
  the existing settings/lifecycle UI, without activating operational context.
  Tree selection supports Up/Down/Home/End and direction-aware expand/collapse.
  Rendering preserves keyed DOM nodes so keyboard focus survives selection.
- Stored/effective lifecycle readouts, textual dotted/dashed status indicators,
  restricted-path handling, full-detail navigation and scoped management notes.
- Existing creation/confirmation dialogs receive the reference panel structure
  and three-step organization stepper. Explicit “Use my account” fills only the
  authenticated principal ID on user action; eligibility/approval is still
  revalidated by the backend. Identifier/JSON fields remain LTR.

## Deliberate limitations and reference gaps

- Existing shell/global context switcher unchanged: this task concerns page
  content, not a second shell or a new context-authority model.
- No invented organizations, metrics, counts, ancestor names, policy enforcement
  diagrams, permissions, principal discovery or approval queues. Restricted
  ancestry stays restricted.
- No export endpoint exists; no inert Export control or misleading current-page
  “export all” is added. Reparenting, bulk writes and future resource/policy
  engines remain out of scope.
- Existing accessible feature Dialog is reused because the installed shared-ui
  catalogue lacks Dialog/Sheet masters; no new dialog library. See existing
  `acc01-org-velora-adoption.md` for provenance and approved component-gap record.
- Installed Inter/IBM Plex Mono/Vazirmatn are retained; the reference Geist font
  does not authorize a dependency acquisition. No global token/font changes.
- Per-browser saved column preferences, resizable explorer divider, unsaved
  navigation guards and complete workspace tab/children redesign are not claimed.
  Existing workspace settings/lifecycle functions are retained rather than
  presenting future functionality. This is not a claim of pixel-perfect parity
  across every frame.

## Tests and Owner checks

Authored React regressions in `org-management.test.tsx`: real server totals/
regional metadata, read-only preview selection, stable keyboard focus,
cross-tenant preview rejection, denied mutation visibility and explicit account
selection/LTR IDs. Existing creation/approval/lifecycle/session-denial tests
remain. No tests, typecheck, lint, build, application startup, database/Docker
operation or Git operation was executed by the agent.

Owner source/Console checks (from repository root):

```powershell
$ErrorActionPreference = 'Stop'
foreach ($stage in @('SourceContracts','Console')) {
  & pwsh -NoProfile -File .\scripts\acc01-org-owner-validation.ps1 `
    -OwnerRun -Stage $stage `
    -Python 'E:\Enterprise AI Gateway\.venv-fp005\Scripts\python.exe'
  if ($LASTEXITCODE -ne 0) { throw "Stopped at $stage; inspect its evidence." }
}
```

Visual acceptance remains Owner-operated: compare directory, organization
overview/settings/lifecycle, empty/error/loading states, root/child creation,
selected/restricted/blocked preview and confirmations against the reference
in English/Persian, RTL/LTR, light/dark, narrow/wide and reduced motion. Check
tree/tab keyboard navigation, dialog focus/restore and long names/IDs. No product
screenshots or live rendering validation are claimed.

## Preservation and inventory

Changes are limited to organization feature presentation/tests, this handoff,
the validation register and current ORG candidate manifest. Prior R10 tooling,
Pencil source, shared-ui provenance, resources/images, backend/API, accepted
evidence and both validated migrations remain unchanged. The prior R10 candidate
manifest is archived before refresh; the new candidate records its identity.
No Upgrade/Fresh/All is authorized or needed for this UI work. Runtime deployment
is a separate Owner action after source/Console validation, using the existing
upgraded target and frozen migration identities. Gate A BLOCKED; Production
DISABLED; ACC-02 NOT_STARTED.

Changed-file inventory:
`apps/web-console/src/features/organizations/OrganizationsPage.tsx`,
`WorkspaceExplorer.tsx`, `Dialog.tsx`, `presentation.tsx`, `organizations.css`,
`org-management.test.tsx` (the latter five under the same feature directory);
`docs/13-development/acc01-org-pencil-ui-handoff.md`,
`docs/13-development/open-issues-and-validation.md`,
`docs/acc01-org-source-delta.json`.

The prior R10 manifest SHA-256
`d057ad41249211780da945b57fef7660c6b3c84353e4976cef7f8b1ff57a2852`
is preserved at
`C:\Users\user\AppData\Local\Temp\opencode\acc01-org-pencil-r10-candidate-manifest.json`.
