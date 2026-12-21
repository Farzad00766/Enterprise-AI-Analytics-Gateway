# ACC-01-ORG — Velora First adoption and dependency review

Status: **ACC-01-ORG-H01-R08_PENDING_OWNER_READ_ONLY_DIAGNOSTICS**. No dependency
installation, registry installation or package-manager mutation was executed by
the authoring agent. Existing shared-ui and the accepted 27-component Velora
catalogue are preserved. Gate A remains BLOCKED; Production remains DISABLED.

## Inspected installed foundation

The implementation inspected:

- `packages/shared-ui/src/index.ts`, `packages/shared-ui/package.json` and
  `packages/shared-ui/src/velora/catalogue.ts`
- `apps/web-console/src/features/design-system/catalogue.ts`
- `packages/shared-ui/src/components/{button,badge,card,input,select,dropdown-menu,table,skeleton}.tsx`
- the 27 source-owned Velora components under `packages/shared-ui/src/velora/`
  including `DataGrid`, `SpotlightCard`, `StatefulButton`, `BlurFade`,
  `AnimatedList`, `MultiStepLoader`, `Timeline` and provenance snapshots.
- dependency metadata in `package.json`, `packages/shared-ui/package.json` and
  `apps/web-console/package.json` (React 19, individual `@radix-ui/react-select`
  `2.4.4`, `@radix-ui/react-dropdown-menu` `2.2.4`, `@radix-ui/react-slot`
  `^1.5.3`, `motion` `15.0.2`, `@tanstack/react-table` `8.21.3`).
- repository root and package directories contain **no** `components.json`; shadcn
  CLI registry aliases/targets are not configured. No second UI package or
  remote runtime import is used.

Installed Velora licence/provenance: MIT, copyright 2026 Aigars Silkalns,
retained under `packages/shared-ui/src/velora/LICENSE` and
`apps/web-console/public/third-party-notices/velora-ui.txt`. Existing shared-ui
notices are under `apps/web-console/public/third-party-notices/`.

## Reused in ACC-01-ORG / H01

| Existing component | Usage | Notes |
|---|---|---|
| Velora `DataGrid` | Organizations list server-paginated table | Reuses presentation/search/pagination contract with existing messages and RTL locale. |
| Velora `SpotlightCard` | Organization/Workspace panels, explorer, detail sections | Presentation-only; no invented telemetry. |
| `Badge` | Stored/effective lifecycle, blocking and status labels | Uses existing semantic success/warning/error/outline variants. |
| `Button` | Primary/secondary/destructive/ghost actions | Existing focus and disabled semantics preserved. |
| `Input` | Search, names, settings and initial Workspace administrator ID | Reuses accepted shared input contract including `ref`, `maxLength` and semantic border token. |
| `Select` / `SelectContent` / `SelectItem` / `SelectTrigger` / `SelectValue` | Organization stored-status filter | Existing Radix-backed shared control. |
| `CardHeader` / `CardContent` | Panel content layout inside `SpotlightCard` | Existing layout tokens. |
| `Dialog` (source-owned in `features/organizations/Dialog.tsx`) | Create Organization wizard, Workspace creation with explicit initial administrator ID and lifecycle confirmation | See gap below. |
| `Sidebar` / shell controls | Unchanged 23-entry navigation and header; context switcher uses existing shared controls | No navigation redesign. |

## Consolidated registry inventory — required patterns

Verified on 2026-12-19 by reading the public registry responses. Velora registry:
<https://velora.colorlib.com/components> and
`https://velora.colorlib.com/r/<item>.json`. Official shadcn `new-york-v4` registry:
`https://ui.shadcn.com/r/styles/new-york-v4/<item>.json` (shadcn/ui is MIT,
<https://github.com/shadcn-ui/ui>). Availability is not installation approval.

| Required pattern | Velora registry verification | Official shadcn `new-york-v4` verification | Reviewed dependencies / licensing | Current status in this repo |
|---|---|---|---|---|
| Dialog | `animated-modal.json` available (HTTP 200): "Native dialog whose panel springs in with a tilt over a blurred backdrop"; `dependencies: ["motion"]`, `registryDependencies: ["utils"]`. Not installed; motion-heavy presentation is not verified equivalent to the required accessible EAAG modal shell. | `dialog.json` available (HTTP 200), `type: registry:ui`, `dependencies: ["cn", "radix-ui"]`. | Velora item needs already-installed `motion@15.0.2` plus shadcn `utils` mapping (missing `components.json`). shadcn item needs `radix-ui` (latest inspected `1.9.1`, MIT, npm registry and <https://github.com/radix-ui/primitives>) which duplicates/upgrades existing individual `@radix-ui/react-*` packages unless adapted. | Source-owned `Dialog.tsx` retained (focus, Escape, tab loop, focus restore, tokens, RTL). No install. |
| AlertDialog | No AlertDialog item found in the verified Velora registry component list. `animated-modal` is not an alert-dialog primitive. | `alert-dialog.json` available (HTTP 200), `dependencies: ["cn", "radix-ui"]`, `registryDependencies: ["button"]`. | Needs `radix-ui` (MIT) and existing `button`; same consolidated-Radix review as Dialog. | Lifecycle confirmation uses the source-owned Dialog shell with destructive/default confirmation and explicit Escape/Cancel; no separate AlertDialog dependency. |
| Tree | `file-tree.json` available (HTTP 200): "Collapsible tree for documenting project structure"; no `motion` dependency; `registryDependencies: ["utils"]`. It is a documentation file tree, not an authorized lazy Workspace hierarchy tree. | No official `tree` item verified in the fetched `new-york-v4` list. | Velora `file-tree` requires only `utils` mapping, but does not implement async authorized child loading/restricted path semantics; `animated-modal`/other leaves not applicable. | Source-owned semantic `role="tree"`/`treeitem`/`group` Workspace Explorer retained. |
| Combobox | No Combobox/Popover item found in the verified Velora registry component list. | `combobox.json` available (HTTP 200), `dependencies: ["cn", "@base-ui/react"]`, `registryDependencies: ["button", "input-group"]`. Also `command.json` (HTTP 200) with `dependencies: ["cn", "cmdk"]`, `registryDependencies: ["dialog"]`; `input-group` was not audited as an installed item. | Combobox introduces `@base-ui/react` (latest inspected `1.10.0`, MIT, <https://github.com/mui/base-ui>) alongside Radix — a second primitive foundation requiring explicit review. Command introduces `cmdk` (latest inspected `1.1.1`, MIT, <https://github.com/pacocoursey/cmdk>) and composes with Dialog. | Source-owned accessible listbox context switcher and explicit ID inputs retained; principal discovery is not simulated. No install. |
| Tabs | `animated-tabs.json` available (HTTP 200): "Tabs with a gliding pill and panels stacked like cards that peek behind"; `dependencies: ["motion"]`, `registryDependencies: ["utils"]`. Not installed; not verified as an accessible tab primitive. | `tabs.json` available (HTTP 200), `dependencies: ["cn", "radix-ui"]`. | Velora item needs already-installed `motion` + `utils` mapping; shadcn item needs `radix-ui` (MIT). | Source-owned semantic tab presentation in Organizations details retained; no animation dependency added. |
| Breadcrumb | No Breadcrumb item found in the verified Velora registry component list. | `breadcrumb.json` available (HTTP 200), `dependencies: ["cn", "radix-ui"]`. | Needs `radix-ui` (MIT) plus `cn` mapping; behavior is mostly presentational navigation markup. | Source-owned Workspace path breadcrumb/nav retained. |
| Toast | No Toast/Sonner item found in the verified Velora registry component list. | `sonner.json` available (HTTP 200), `dependencies: ["sonner", "next-themes"]`. | `sonner` latest inspected `2.0.8` (MIT, <https://github.com/emilkowalski/sonner>); `next-themes` latest inspected `0.4.6` (MIT, <https://github.com/pacocoursey/next-themes>) is a theme adapter dependency even though no Next.js runtime is used and EAAG has its own theme handling. | Inline localized `role="status"`/`role="alert"` notices retained; no toast dependency added. |

Additional verified Velora item inspected: `stepper.json` (HTTP 200) is a
motion-based multi-step progress indicator (`dependencies: ["motion"]`,
`registryDependencies: ["utils"]`); the Organization creation wizard uses
source-owned explicit steps inside the existing Dialog shell because a progress
stepper does not replace the modal/form/focus requirements.

All registry items are MIT-licensed sources; `cn` in registry metadata is a
shadcn utility alias, not an npm package. Any approved addition must ship
up-to-date licence notices under `apps/web-console/public/third-party-notices/`
and update the shared-ui provenance/notice files, package-lock exact versions and
Component Studio adoption map. `next-themes` name alone does not authorize a
Next.js dependency; `@base-ui/react` vs Radix must be resolved explicitly; the
consolidated `radix-ui` package resolves individual `@radix-ui/react-*` packages
and must not silently coexist with the pinned individual packages without review.

## Concrete gaps and source-owned responses

No installed shared-ui Velora or shadcn/Radix component currently provides the
following required patterns: Dialog/Sheet/AlertDialog, Tree View, searchable
Combobox/Popover, Tabs, Breadcrumb and Toast. For this package the following
source-owned implementations were used without adding dependencies:

- `features/organizations/Dialog.tsx` — small accessible modal shell using
  `role="dialog"`, `aria-modal`, labelled heading, Escape close, background
  close button, focus restore and tab loop; styled with existing semantic tokens.
- Organization create workflow — three explicit steps rendered inside the modal
  using existing `Button`/`Input`; no simulated administrator lookup.
- Workspace create workflow — requires an explicit initial Workspace
  administrator ID, proves no simulated discovery, submits `administratorId`,
  navigates to authorized Workspace details when the current principal is that
  administrator, and otherwise shows a safe notice without claiming access.
- Workspace Explorer tree — semantic `role="tree"` / `role="treeitem"` /
  `role="group"` with lazy authorized child loading and expand/collapse. Search
  results are rendered as a flat authorized list, never as an incomplete tree.
- Global Context Switcher — source-owned popover using `Input`, `Button`,
  `Badge` and an accessible listbox; it navigates management inspection routes
  only and never claims operational context activation.
- Tabs/confirmation/status presentation use existing semantic HTML plus shared
  controls and tokens. No animations replay on background health revalidation;
  page-level transitions are not added.

## Provenance, accessibility, RTL and themes

All reused Velora components retain their MIT license and official snapshot
provenance under `packages/shared-ui/src/velora/upstream/` and `LICENSE`.
Source-owned controls use only `@eaag/shared-ui` components, semantic tokens,
logical CSS properties (`ms-*`, `ps-*`, `end-*`), and localized English/Persian
text. Dialog focus is restored, Escape closes, and lifecycle confirmation is
explicit. Reduced-motion behavior is preserved by not adding mandatory motion to
management tables, forms or tree nodes.

Component Studio catalogue/adoption descriptions were updated only to document
the actual ACC-01-ORG reuse and gaps; the 27-component count and official
snapshots are preserved.

## Exact Owner-only commands (not executed)

These are the exact reviewed registry URLs/dependency metadata commands for a
**separately authorized** dependency task. **Do not run them as-is today:** the
repository has no `components.json`, the shared-ui source/alias target for
registry writes is undecided, and no dependency/material design approval exists.
Any command below requires prior Owner approval plus reviewed `components.json`
(or explicit adapted source placement) and licence/provenance updates.

Verified read-only metadata commands (safe to review; not run by the agent):

```powershell
npm view radix-ui version license repository.url peerDependencies --json
npm view cmdk version license repository.url peerDependencies --json
npm view sonner version license repository.url peerDependencies --json
npm view next-themes version license repository.url peerDependencies --json
npm view @base-ui/react version license repository.url peerDependencies --json
```

Registry item inspection already performed read-only against:

```text
https://velora.colorlib.com/r/animated-modal.json
https://velora.colorlib.com/r/animated-tabs.json
https://velora.colorlib.com/r/file-tree.json
https://velora.colorlib.com/r/stepper.json
https://ui.shadcn.com/r/styles/new-york-v4/dialog.json
https://ui.shadcn.com/r/styles/new-york-v4/alert-dialog.json
https://ui.shadcn.com/r/styles/new-york-v4/tabs.json
https://ui.shadcn.com/r/styles/new-york-v4/breadcrumb.json
https://ui.shadcn.com/r/styles/new-york-v4/command.json
https://ui.shadcn.com/r/styles/new-york-v4/sonner.json
https://ui.shadcn.com/r/styles/new-york-v4/combobox.json
```

Proposed Owner-add commands after approval and `components.json`/target review
(pinned to the inspected official registry paths; **not executed**):

```powershell
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/dialog.json
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/alert-dialog.json
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/tabs.json
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/breadcrumb.json
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/command.json
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/sonner.json
npx shadcn@latest add https://ui.shadcn.com/r/styles/new-york-v4/combobox.json
npx shadcn@latest add https://velora.colorlib.com/r/animated-modal.json
npx shadcn@latest add https://velora.colorlib.com/r/animated-tabs.json
npx shadcn@latest add https://velora.colorlib.com/r/file-tree.json
```

Proposed dependency pin commands only if the Owner chooses the official shadcn
new-york-v4 items without adapting them to existing individual Radix packages
(versions are the latest metadata observed on 2026-12-19; still requires
approval and notice/lockfile review; **not executed**):

```powershell
npm install --workspace packages/shared-ui radix-ui@1.9.1 cmdk@1.1.1 sonner@2.0.8 next-themes@0.4.6 @base-ui/react@1.10.0 --save-exact --package-lock-only --ignore-scripts
npm ci --ignore-scripts
```

Then re-run frontend typecheck, tests, build and Component Studio validation.
Until approval, ACC-01-ORG/H01 remains dependency-free and uses the existing
approved components plus the small source-owned shells documented above.
