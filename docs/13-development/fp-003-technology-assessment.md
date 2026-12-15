# FP-003 / TS-002 — Frontend technology assessment and dependency approval proposal

This original proposal is superseded by Owner-approved D01/D02/D03/D04 and the
[current 27-component Studio completion](fp-003-component-studio.md). Its earlier
pending/install/version-range descriptions are historical assessment text, not
the current authorization or installed dependency inventory.

Status: assessment complete, pending Owner dependency approval. No dependency was
installed and no frontend build was executed. This proposal requests one
consolidated approval for the FP-003 foundation scope.

> **Amendment (Owner, 2026-12-15).** RD-P07 originally named Ant Design as the
> enterprise component foundation. Before implementation began, the Owner replaced
> it with **shadcn/ui + Tailwind CSS 4**, which shares the exact stack of the
> confirmed Velora UI visual reference. This document supersedes the earlier
> Ant Design proposal.

## 1. Verified baseline

- Repository root: `E:\Enterprise AI Gateway`
- Branch: `main`
- HEAD: `a6fcc072083700ae95ae3eca78dcf5d2dbd7175e` (matches the accepted FP-003 baseline)
- Git index: clean, nothing staged, no commits or pushes performed
- Working tree: only untracked prior frontend files
  (`apps/web-console/src/api/health.ts`, `packages/shared-ui/src/tokens.css`) and the
  preserved `docs/slice-07-2-final-publication-review.json` publication-review artifact
- Node environment: Node `v26.4.0`, npm `11.0.0`, yarn `1.22.22`; pnpm absent
- No existing `package.json`, lockfile, `vite.config.*` or `tsconfig*.json` in the repository

## 2. TS-002 — Velora UI resolution

Velora UI is **Colorlib's Velora UI** — the free MIT-licensed React component and
landing-block registry at `https://velora.colorlib.com`.

| Attribute | Finding |
|---|---|
| Official source | `https://velora.colorlib.com` (published by Colorlib) |
| Edition | Free tier is the whole product; "Pro" adds optional application blocks only |
| License | MIT (commercial use included) |
| Runtime stack | Next.js 16, Tailwind CSS 4, shadcn/ui, Motion |
| Distribution | shadcn CLI registry — **not a standalone npm package** |
| Install model | "One command, source you own" (source is copied into the consumer repository) |
| Scope | 101 animated components and 31 marketing/landing blocks |

### Compatibility conclusion

Velora UI's stack (**Tailwind CSS 4 + shadcn/ui + Motion**) now matches the approved
foundation, so it is a direct visual reference rather than a conflicting dependency:

- The enterprise component foundation is **shadcn/ui + Tailwind CSS 4**; Velora UI is
  built on the same primitives, so its layout, density, interaction states and motion
  patterns map onto the EAAG components without a second component framework.
- Velora UI is **not installed as a package**: the same shadcn CLI mechanism is used
  to copy only the reviewed EAAG components into `packages/shared-ui`, keeping
  controlled source ownership and no Tailwind/shadcn runtime that the repository did
  not choose.
- The owner's Pencil design system (`.pen`) already records the tokens, typography,
  density, component and state conventions, and section 08 confirms "Colorlib's
  Velora UI registry is the confirmed visual reference."

## 3. Consolidated dependency approval proposal

Versions below are proposed ranges; the install step pins them in a reviewed npm
lockfile. All are MIT or BSD/ISC licensed and resolve from the official npm registry.

### Runtime

| Package | Version | Role | License |
|---|---|---|---|
| `react` | `^19` | UI runtime (RD-P07) | MIT |
| `react-dom` | `^19` | DOM renderer | MIT |
| `react-router-dom` | `^7` | Declarative navigation for the three logical environments | MIT |
| `i18next` | `^25` | Translation engine | MIT |
| `react-i18next` | `^16` | React bindings | MIT |
| `tailwindcss` | `^4` | Utility/design-token styling engine | MIT |
| `class-variance-authority` | `^0.7` | Component variant conventions | Apache-2.0 |
| `clsx` | `^2` | Conditional class composition | MIT |
| `tailwind-merge` | `^3` | Conflict-free class merging | MIT |
| `lucide-react` | `^0.5` | Local SVG icon set (Velora-compatible) | ISC |
| `tw-animate-css` | `^1` | Motion primitives for reviewed animated states | MIT |

shadcn/ui components are **copied into the repository**, not installed as a package.
Each copied component pulls its own Radix UI primitive (for example
`@radix-ui/react-dialog`, `@radix-ui/react-dropdown-menu`, `@radix-ui/react-tabs`,
`@radix-ui/react-avatar`) only when that component is used. `motion` (the Velora
animation library) is deferred unless a reviewed component requires it.

### Development and test

| Package | Version | Role | License |
|---|---|---|---|
| `typescript` | `^5.8` | Type checking | Apache-2.0 |
| `vite` | `^8` | Build and loopback dev server (Node 20.19+/22.12+) | MIT |
| `@vitejs/plugin-react` | `^5` | React Fast Refresh | MIT |
| `@tailwindcss/vite` | `^4` | Tailwind CSS 4 Vite integration | MIT |
| `@types/react` | `^19` | React types | MIT |
| `@types/react-dom` | `^19` | React DOM types | MIT |
| `@types/node` | `^24` | Node types for config | MIT |
| `vitest` | `^3` | Unit/component test runner | MIT |
| `@testing-library/react` | `^16` | Component testing | MIT |
| `@testing-library/jest-dom` | `^6` | DOM assertions | MIT |
| `jsdom` | `^26` | DOM environment for tests | MIT |
| `shadcn` | `latest` (CLI only) | Copy reviewed components into the repository | MIT |

### Explicitly deferred (not installed in FP-003)

`antd`, `@ant-design/icons`, `zustand`, `@tanstack/react-query`, `react-flow`,
`monaco-editor`, `echarts`, `playwright` and `motion`. Locale and environment state in
FP-003 are plain React context; no global state library is required yet. Playwright
and graph/editor/visualization libraries are evaluated in later packages.

### Local assets (reviewed licensing, not npm)

- `Inter` (SIL OFL 1.1), `Vazirmatn` (SIL OFL 1.1), `IBM Plex Mono` (SIL OFL 1.1) —
  packaged locally, no CDN.
- Icons via `lucide-react` (bundled SVG, no CDN).

## 4. Frontend architecture (FP-003 scope)

Repository boundaries: `apps/web-console` (application shell, features, API client,
navigation, localization, configuration) and `packages/shared-ui` (design tokens and
copied shadcn/ui components). No micro-frontends; one Vite application.

- **Application shell**: branding, sidebar, header, main layout, breadcrumbs, language
  selector, skip link, responsive behavior and accessible navigation for the three
  logical environments (Platform Administration, Analytics & AI Studio, Analytics
  Workspace).
- **Shared design system**: `packages/shared-ui` semantic tokens (`tokens.css`) mapped
  into Tailwind CSS 4 theme variables; shadcn/ui components themed from those tokens;
  light and dark tokens already drafted.
- **API client and contracts**: typed health client with runtime validation,
  `X-Request-ID` extraction, timeout and cancellation (existing `health.ts`).
- **Localization**: `i18next` + `react-i18next`, `en` and `fa` dictionaries, RTL/LTR
  via `dir`/`lang` and CSS logical properties, `Intl` locale/calendar/zone formatting.
- **State**: locale/environment in context; no credentials or authority in browser
  storage.
- **System Health page**: the single real functional page, reading the accepted FP-002
  `/api/v1/health/live` and `/api/v1/health/ready` contracts, distinguishing
  unreachable, alive-but-not-ready, ready-for-mode, invalid response, busy and timeout.
- **Testing**: Vitest + Testing Library for unit/component and negative cases; mocks
  only for unsafe negative states.

## 5. Required approval and remaining blocker

The frontend source implementation is authorized, but **type checking, production
build, application startup and loopback integration validation require the approved
dependencies to be installed** into the repository (one Vite application at
`apps/web-console`, with `packages/shared-ui` as a workspace package). No dependency
has been installed.

Requested approval: install the consolidated dependency inventory above using a
reproducible npm lockfile from the official registry, then run the FP-003 validation
sequence (type check, production build, loopback dev server bound to `127.0.0.1`, and
real `/api` proxy against the FP-002 backend on `127.0.0.1:8765`).

Gate A remains Blocked and Production Runtime remains Disabled. No commit or push is
performed.
