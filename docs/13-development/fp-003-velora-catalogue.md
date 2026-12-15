# FP-003 — complete requested Velora selection

Status: implemented pending Owner review/acceptance; not Owner acceptance.
The Owner explicitly approved both the application/design-system split and
`@tanstack/react-table@8.21.3` acquisition in this execution.
This extends [the initial Velora integration](fp-003-velora-integration.md),
not FP-004. Owns Web Console/shared-ui presentation; trace P1-016 and
AC-PHASEONE-006 through [FP-003](fp-003-frontend-foundation.md).
Baseline: `main` / `a6fcc072083700ae95ae3eca78dcf5d2dbd7175e`.
No domain aggregate, HTTP contract, backend authority or protected effect changed.

## Actual integration

`/design-system` is an implemented technical catalogue, not fake product pages.
Data Grid operates on the **actual reviewed component inventory**, not fabricated
business/operational records. Search, sorting, columns, pagination and preview
selection are functional. Every requested component is reachable:

| Official component | Source module | Use |
|---|---|---|
| Animated Sidebar | animated-sidebar | Real shell and interactive sample |
| Data Grid | data-grid | Actual component inventory |
| Theme Toggler | theme-toggler | Real app theme and sample |
| Dock | dock | Labelled preview links/actions |
| Bento Grid | bento-grid | Sample with actual Health link |
| Spotlight Card | spotlight-card | Health and sample |
| Card Hover Effect | card-hover-effect | Actual Health/catalogue links |
| Wobble Card | wobble-card | Controlled sample |
| Tilt Card | tilt-card | Controlled sample |
| 3D Card | 3d-card | Controlled sample |
| 3D Marquee | 3d-marquee | Local decorative token-pattern SVGs |
| Aurora Background | aurora-background | Bounded decorative sample |
| Background Beams | background-beams | Bounded decorative sample |
| Background Boxes | background-boxes | Bounded 12x12 pointer sample |
| Ripple | ripple | Bounded decorative sample |
| Border Beam | border-beam | Border sample |
| Moving Border | moving-border | Functional preview button |
| Glowing Effect | glowing-effect | Focus/pointer border sample |
| Animated Beam | animated-beam | Real Health; separate labelled design sample |
| Shimmer Button | shimmer-button | Functional preview button |
| Number Ticker | number-ticker | Actual catalogue size (24), not a runtime metric |
| Animated List | animated-list | Component names, not fake notifications |
| Multi-Step Loader | multi-step-loader | Explicit manual preview, no background job |
| Timeline | timeline | Design workflow, not invented operational history |

For each module, the official source is
`https://velora.colorlib.com/r/<module>.json` and the documentation is
`https://velora.colorlib.com/components/<module>`.
Actual registry responses are retained under `shared-ui/src/velora/upstream/`.
The registry is unversioned; source identity is pinned by SHA-256 snapshots.
MIT copyright 2026 Aigars Silkalns is retained in source and packaged notices.
No Pro/whole-catalogue install, Next.js or second styling framework.

## Reviewed dependencies

New direct dependencies (MIT, React 19-compatible peers):

- `@tanstack/react-table` **8.21.3**, required core **8.21.3**.
  Upstream requires 8.x; inspected npm latest 9.3.1 was **not substituted**.
- `@radix-ui/react-dropdown-menu` **2.2.4**.
- `@radix-ui/react-select` **2.4.4**.

Motion **15.0.2**, React, Lucide, Tailwind and existing helpers are reused.
Official npm URLs/integrity values are in the authoritative lockfile. TanStack's
repository is `TanStack/table`, Radix is `radix-ui/primitives`.
Four supporting shadcn/Radix source primitives (dropdown-menu, select, input,
table) have official registry snapshots and the shadcn MIT notice.
Reviewed install: 37 added, 179 audited, zero known vulnerabilities at that time.
No force/legacy flags. Commands:

```powershell
npm view @tanstack/react-table@8.21.3 version license repository.url peerDependencies dist.integrity --json
npm view @radix-ui/react-dropdown-menu version license repository.url peerDependencies --json
npm view @radix-ui/react-select version license repository.url peerDependencies --json
npm install --workspace packages/shared-ui --save-exact @tanstack/react-table@8.21.3 @radix-ui/react-dropdown-menu@2.2.4 @radix-ui/react-select@2.4.4 --package-lock-only --ignore-scripts
npm install --ignore-scripts
```

New runtime dependency licenses were reviewed; runtime notices are local.
Inherited MPL-2.0 Lightning CSS and BlueOak packages are development tools,
not new component choices. Workspace links are not third-party packages.

## Theme, motion and accessibility

Pencil and EAAG `tokens.css` were not overwritten. Default registry colors are
not installed. Brand/card/input/popover/accent aliases map to existing EAAG roles.
Local decorative SVG palettes derive from the existing light/dark tokens.
No external fonts, icons, scripts or images are required.

- New sources remain under `shared-ui/src/velora`. Adaptations cover local imports,
  localization, logical CSS, themes, unique SVG IDs and explicit pause.
- `MotionPolicy` is a presentation preference, **not the backend Policy engine**.
  Pause only reduces motion; it cannot override OS reduced-motion.
- Previews start paused. Only one selected sample mounts at a time; user explicitly
  enables/stops motion. Selection returns to paused. No marketing page or
  catalogue-wide simultaneous effects.
- Optional `@eaag/shared-ui/velora-catalogue` entrypoint and lazy route keep heavy
  dependencies off initial Health loading. An initial 723 kB main-bundle warning
  prompted a split, not an increased warning threshold.
- Number Ticker formats Persian and shows final values immediately under reduced
  motion. 3D/Tilt ignore touch movement; pause/reduced-motion flattens transforms.
  Animated List has controlled pause.
- Theme sample uses the real shared preference; shell icon/label synchronize.
  Unsupported View Transitions retain the safe fallback.
- Grid strings/numbers/search/sort values and Radix portal direction are localized.
  Locale changes invalidate TanStack cached row values; regression added.
- Loader uses controlled `current`, never auto-advance. User advances sample steps;
  native dialog/Escape/Close restore focus. No job/database/API work is claimed.

## Evidence and limits

- [Full current source/dependency provenance](../fp003-velora-catalogue-provenance.json).
- [Catalogue Foundation result](../fp003-velora-catalogue-foundation-results.json).
- [Complete publication inventory](../fp003-velora-catalogue-publication.json).

Previous 23 tests are preserved. New tests mount every requested preview and cover
search, Persian pagination, live language-switch invalidation and manual loader.
These are component tests, not 24 end-to-end certification claims.
Actual browser checks: English/light, Persian/dark/RTL, grid pagination, enabled
3D transforms, pause, real 390px iframe without document overflow, and Radix
Columns opened by Enter/closed by Escape with visible focus restored.
Actual screenshots are under `apps/web-console/screenshots/catalogue/`.
The narrow image is cropped from the actual application iframe, not a mockup.
No video recorder or extra browser dependency.

Final executed development validation:

| Command | Actual result |
|---|---|
| `npm test` | **52/52**, six suites, 4.45 seconds; previous 23 preserved |
| `npm run build` (includes `tsc --noEmit`) | Passed; main 496.50 kB / gzip 163.96 kB, optional catalogue 237.58 kB / gzip 71.82 kB; no chunk warning |
| `npm audit --json` | Zero known vulnerabilities |
| `.\\.venv-validation\\Scripts\\python.exe -B scripts/check_import_boundaries.py` | 102 modules, zero violations |
| `.\\.venv-validation\\Scripts\\python.exe -B scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/fp003-velora-catalogue-foundation-results.json` | Passed, zero errors/warnings; documentation/contracts only |

Build validates TypeScript but does not certify performance/SLOs. All 24 sources
mount in controlled component tests; only the browser interactions described
above were exercised live. Initial failures (synchronous observer test mock and
stale translated row values) were corrected before the final run.
External-network-blocked rendering was demonstrated for the preceding frontend
build in the initial integration; an independent blocked-network rerun of the
entire new catalogue is **not claimed**. Local-only assets are packaged and can be
checked during Owner review without installing browser automation.

OS reduced-motion and assistive-technology review remain Owner manual checks;
controlled automated cases are not relabelled as those checks.
Earlier live FP-002/unavailable evidence remains in the initial integration report.
This extension does not alter backend/proxy/client contracts.
Inherited Node security/toolchain follow-up remains unresolved; no alternative
distribution/system-wide change performed. No overall FP-003 acceptance claimed.

## Startup and Owner review

```powershell
npm run dev
# http://127.0.0.1:5173/design-system
# Restore when no Vite process holds native modules:
npm ci --ignore-scripts
```

Use search/pagination to open all 24 previews. Enable/pause motion, switch theme
and language, test keyboard controls and manually advance the loader.
Real Health still uses the unchanged controlled FP-002 backend.
Gate A BLOCKED; Production DISABLED. No FP-004, protected database, Docker,
migrations, credentials, staging, commit or push.
