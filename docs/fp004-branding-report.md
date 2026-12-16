# FP-004 branding amendment — ORACLE NEXUS

Status: implemented; validation in progress. No Owner acceptance. Gate A BLOCKED;
Production DISABLED.

## Decision

Owner-directed product rebrand (BRAND-001, recorded in
[product-roadmap-decisions.md](13-development/product-roadmap-decisions.md)):

- Canonical user-facing name: **ORACLE NEXUS**
- Short name: **NEXUS**
- Description: **Enterprise AI Analytics Gateway** (retained)
- Internal engineering identifier during transition: **EAAG** (unchanged)

## Central brand configuration and shared component

- `packages/shared-ui/src/brand.ts` — `PRODUCT_NAME`, `PRODUCT_SHORT_NAME`,
  `PRODUCT_DESCRIPTION`.
- `packages/shared-ui/src/components/brand.tsx` — `Brand` (full/compact wordmark),
  `BrandMark` (original nexus-node mark, no Oracle trade dress), `BrandWordmark`
  (Latin-safe `dir="ltr"`). Exported from `@eaag/shared-ui`.

## User-facing updates

- `apps/web-console/index.html` — document title/meta description.
- `apps/web-console/src/app/locales/en.ts` / `fa.ts` — `app.name`, `design.*`,
  `nav.designSystem` (English + Persian).
- `apps/web-console/src/app/AppShell.tsx` — header uses `Brand`.
- `apps/web-console/src/app/Sidebar.tsx` — `BrandMark` + `BrandWordmark`.
- `apps/web-console/src/features/identity/LoginPage.tsx` — brand + richer Velora
  composition (AuroraBackground, BackgroundBeams, DotPattern, SpotlightCard,
  BorderBeam, GlowingEffect, StatefulButton, BlurFade).
- `apps/web-console/src/features/identity/translations.ts` + `identity.test.tsx`.
- `apps/web-console/src/features/design-system/studio-i18n.ts`,
  `ComponentStudio.tsx`, `ComponentPreview.tsx` — NEXUS Studio naming.
- Backend descriptive metadata only: `eaag_control_plane/__main__.py`,
  `http.py` FastAPI title, `identity_runtime.py` argparse, and
  `packages/contracts/openapi/controlled-identity.yaml` title.

## Preserved (unchanged technical/historical identifiers)

`eaag_*` Python namespaces, `@eaag/*` packages, `eaag.` browser storage keys,
`eaag_controlled_session` cookie, `X-EAAG-CSRF` header, `--eaag-*` design tokens,
`eaag-*` CSS classes, database roles/schemas, migration revisions, audit event
identifiers, repository/directory/remote. Accepted FP-001/002/003 evidence, slice
acceptance records, publication manifests, source hashes, migrations, upstream
Velora snapshots and third-party notices are untouched. `EAAG` remains only in
preserved accepted-decision/definition bodies and explicit internal-identifier
comments (see residual audit below).

## Validation (rebrand scope)

- Frontend: 138 tests / 11 files pass (added `apps/web-console/src/app/brand.test.tsx`).
- Backend FP-004: 25 tests pass. `ruff`: clean. Architecture: 105 modules, 0 violations.
- OpenAPI `controlled-identity.yaml`: valid. Foundation: 505 files, 44 operations, 0 errors.
- Product build passes; main bundle grew to ~628 kB (gzip ~206 kB) because the
  requested login decorative components (Aurora/Beams/BorderBeam/GlowingEffect)
  are now product routes. Verified TanStack/DataGrid is NOT leaked into the main
  bundle (tree-shaking confirmed; `tanstack`/`react-table`/`marquee` absent).

## Screenshots

`apps/web-console/screenshots/fp004/`:
`01-login-en-light.png`, `02-login-en-dark.png`, `03-login-fa-rtl-light.png`,
`04-login-fa-rtl-dark.png`, `05-shell-oracle-nexus.png`.

## Remaining limitations

- Trademark clearance for ORACLE NEXUS is unverified; no affiliation with Oracle
  Corporation is implied and no Oracle logos/trade dress are reused.
- Oracle Database remains an independent supported external source, unaffected.
- Full FP-004 Owner acceptance and the broader FP-004 screenshot set (failure,
  backend-unavailable, narrow viewport, reduced motion, post-logout) remain
  pending Owner visual review; this report covers branding + login design only.
