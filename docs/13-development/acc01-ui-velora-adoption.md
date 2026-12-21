# Oracle Nexus — Velora-first frontend component adoption standard

## Status and scope

**ACC-01-UI-H02-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**

This standard applies to the existing Oracle Nexus web console and future
frontend feature packages. It authorizes visual composition and reuse only; it
does not expand product scope, backend business logic, authorization, database
access or production enablement. Prior ACC-01-UI validation evidence is
historical and does not validate the H02 candidate.

**H02-R01 correction:** the historical static deployment guard that rejected the
previously unavailable `Input` import was aligned to the supported shared-ui
form-control contract. The guard now verifies that shared-ui actually exports
`Input`, that the forwardRef/input implementation uses semantic tokens and
prop forwarding, that OrganizationsPage imports only exported `@eaag/shared-ui`
names, and that it uses `<Input` for search/forms while preserving the textbox
accessibility test and `ChangeEvent<HTMLInputElement>` typing. Form behavior,
validation, authorization and accessibility are unchanged; no backend or
dependency change is involved. H02-R01 Owner validation remains pending.

## Selection hierarchy

Use the first suitable option in this order:

1. Existing suitable Velora UI blocks.
2. Existing suitable Velora UI components.
3. Shadcn UI components.
4. Radix UI primitives.
5. Custom Oracle Nexus components only when the above cannot satisfy an
   approved functional, accessibility or product-contract requirement.

This is a component-first preference, not a requirement to install every
available component or to replace working components for adoption statistics.
Before selecting a component, verify the actual installed source/export and its
documented API. Do not invent Velora names, props or blocks.

## Existing approved Velora and shared-ui inventory

The reviewed source tree remains under `packages/shared-ui/src/velora`, with
upstream snapshots/provenance and the MIT notice retained. Installed components:
Animated Sidebar, Data Grid, Theme Toggler, Dock, Bento Grid, Spotlight Card,
Card Hover Effect, Wobble Card, Tilt Card, 3D Card, 3D Marquee, Aurora
Background, Background Beams, Background Boxes, Ripple, Border Beam, Moving
Border, Glowing Effect, Animated Beam, Shimmer Button, Number Ticker, Animated
List, Multi-Step Loader, Timeline, Stateful Button, Blur Fade, and Dot Pattern
(the Grid Pattern equivalent). Shared-ui also provides Brand/BrandMark/Wordmark,
Button, Badge, Card, Skeleton, Dropdown Menu, Input, Select and Table primitives.

No new dependency is required for H02. Existing direct dependencies remain
`@tanstack/react-table@8.21.3`, `motion@15.0.2`,
`@radix-ui/react-dropdown-menu@2.2.4`, `@radix-ui/react-select@2.4.4`,
`@radix-ui/react-slot`, `class-variance-authority`, `clsx`, `lucide-react` and
`tailwind-merge`. Velora is MIT (copyright 2026 Aigars Silkalns); shadcn/Radix
and existing font notices remain local. Any future addition requires an Owner
reviewed license/provenance and lockfile check before installation; no install
command is issued by H02 because no new package is required.

## Composition and design-system rules

- Prefer composing an existing component with semantic props and local
  behavior over copying a second styling system.
- Use existing EAAG semantic tokens for surfaces, borders, text, statuses,
  radius, focus rings and motion. Do not introduce a parallel palette or logo.
- Keep product branding in one coherent location per view. Nested shell chrome
  must not repeat the wordmark when it is already present in the sidebar.
- Use logical properties and direction-aware controls for Persian RTL and
  English LTR. Verify keyboard access, focus visibility, accessible names,
  disabled states and reduced-motion behavior.
- Status must use text plus semantic color, never color alone. Loading, empty,
  error and unavailable states must be honest and must not fabricate metrics,
  activity, security events or successful operations.
- Decorative Velora effects are restrained and optional. Never use motion to
  imply progress, telemetry or security state that the backend did not supply.
- Extend shared-ui with narrow, documented optional behavior when an owning
  page needs a contract such as server-side pagination; do not fork a component.
- Custom components remain appropriate for approved shell mechanics (resizable
  width, persistent group state, responsive modal navigation) that an installed
  reference component does not provide natively. Retain the reference source
  and document the reason in the adoption matrix.

## H02 adoption matrix

| UI area | Previous | Selected / retained component | Source | Status | Reason / notes |
|---|---|---|---|---|---|
| Application shell container | Custom AppShell | Composed custom shell + Brand/Button/ThemeToggler | shared-ui + Velora | Retained/composed | Resizable 280px rail, group persistence and responsive drawer exceed Animated Sidebar API; Animated Sidebar remains Studio reference |
| Sidebar brand | Duplicated header + sidebar wordmarks | Single BrandMark/Wordmark treatment in sidebar | shared-ui Brand | Refined | Removes duplicate desktop branding; mobile header uses compact brand only |
| Sidebar navigation | Basic custom rows | Tokenized custom rail with Velora brand/theme primitives and thin scrollbar | Velora + shared tokens | Retained | Six-group/23-entry, collapse, resize and RTL behavior required; no installed Velora block provides all |
| Header / breadcrumbs | Brand + weak context bar | Context eyebrow/title header + cleaned breadcrumb | shared Button/tokens | Refined | Removes duplicate Overview breadcrumb and establishes hierarchy |
| Overview operational cards | Card | SpotlightCard | Velora | Adopted | Focus/spotlight emphasis for readiness, shortcuts and capability status |
| Overview refresh | Button | StatefulButton | Velora | Adopted | Real refresh Promise, pending/success/error states |
| Overview statuses | Badge | Badge | shared-ui shadcn | Preserved | Existing semantic status display; no fabricated counts |
| System Health cards | Card/SpotlightCard | SpotlightCard + BlurFade + AnimatedBeam + StatefulButton | Velora | Preserved/refined | Loading and unavailable panels now use SpotlightCard; probe semantics unchanged |
| Organizations table | DataGrid client footer + external pagination | DataGrid with `pagination={false}` and owning server pagination | Velora Data Grid | Refined | Removes duplicate pagination; server-side offset/limit/search retained |
| Organizations toolbar | Custom search + DataGrid columns | Input + DataGrid toolbar/column visibility/sort | shared shadcn + Velora | Refined | Search remains server-side; columns and sorting remain Velora DataGrid |
| Organizations statuses | Plain text | Badge | shared-ui shadcn | Adopted | Consistent success/warning/neutral presentation |
| Management forms | Raw inputs | Input + tokenized forms | shared shadcn Input | Refined | Inline forms retained; no approved Sheet/Dialog primitive is installed. No new dependency added |
| Capability placeholders | Card | SpotlightCard | Velora | Adopted | Honest planned-capability state with consistent panel treatment |
| Theme/language controls | ThemeToggler + Button | ThemeToggler + Button | Velora + shared-ui | Preserved | Existing light/dark and RTL/LTR behavior unchanged |
| Data Grid pagination contract | Client-only footer | Additive `pagination?: boolean` prop (default true) | shared-ui Velora adaptation | Extended | Allows owning feature pages to supply server pagination without removing client behavior |
| Input styling | shadcn default input color alias | shadcn Input mapped to EAAG border/panel/focus tokens | shared-ui shadcn | Refined | Semantic token consistency for forms and Data Grid search |

## Future feature-package expectations

Each frontend package must inspect this standard, the shared-ui catalogue,
Component Studio and existing Velora source before adding UI. Document selected
components and retained custom reasons in its handoff. Do not introduce a
second component library, remote runtime imports, unlicensed registry assets,
duplicated branding, fabricated operational data or decorative effects that
obscure honest state. Dependency additions require a separately reviewed
lockfile/provenance update; no package installation is implied by this document.
