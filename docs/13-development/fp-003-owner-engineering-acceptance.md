# FP-003 — formal bounded Owner engineering acceptance

## Authority and classification

The Product Owner explicitly accepted FP-003 in the current instruction,
“EAAG-FP-003 — Owner Acceptance and Publication Preparation”, following the
final publication readiness review. Recorded on 2026-12-15.

Acceptance classification:
`EAAG-FP-003_FRONTEND_FOUNDATION_ENGINEERING_ACCEPTED`.
Publication preparation disposition:
`EAAG-FP-003_OWNER_ACCEPTED_READY_FOR_PUBLICATION`.

This records actual explicit Owner acceptance, not an agent assumption or a
production acceptance. Gate A remains **BLOCKED**. Production remains **DISABLED**.
No FP-004 authorization, M1-wide acceptance, security-gate closure or change to
FP-002's own acceptance is implied.

## Accepted baseline and scope

- Branch `main`; HEAD `a6fcc072083700ae95ae3eca78dcf5d2dbd7175e`;
  committed tree `2fe6cb9d2b60bd931ec383da03f25eda35b71206`.
- Previous exact publication proposal: 177 paths; all available SHA-256 bindings
  matched before acceptance documentation edits. Work remains uncommitted.
- Owning surface: Web Console/shared-ui presentation, P1-016 / AC-PHASEONE-006;
  no new domain aggregate or backend contract.
- React, TypeScript, Vite, shadcn/Radix, Tailwind CSS 4, EAAG-owned semantic tokens
  and Owner-designated Pencil reference.
- All 27 source-owned official Velora components, Motion, MIT provenance and
  retained upstream snapshots; Dot Pattern is the official grid-pattern export.
- Development-only Component Studio, product/Studio build isolation and exact
  isolated verified Node 26.15.0 LTS / npm 11.21.3.
- Persian/English, RTL/LTR, light/dark, responsive navigation and OS/inherited
  reduced-motion support.
- Actual accepted FP-002 System Health integration, restricted health-only
  development proxy and recorded final engineering validation.

TS-002-D01 through D04 final dispositions are OWNER_APPROVED, delivered and
engineering-accepted as individually bounded in
[the decision record](ts-002-frontend-technology-decision.md).

## Accepted evidence, preserved without rerunning

The coherent validation remains **107 tests in 8 files**, production and separate
Studio builds, typecheck, dependency consistency, audit with zero known findings,
102 architecture modules with no violations and Foundation JSON Schema/OpenAPI.
Browser/proxy evidence and 15 final screenshots remain applicable.
Evidence files are preserved byte-for-byte in this acceptance step:

- `docs/fp003-studio-command-results.json`
- `docs/fp003-studio-npm-validation.json`
- `docs/fp003-studio-foundation-results.json`
- `docs/fp003-studio-build-evidence.json`
- `docs/fp003-studio-toolchain.json`

Only documentation/publication consistency checks are run now, not successful
engineering tests. The new documentation validation report is
`docs/fp003-owner-acceptance-foundation-results.json`; it does not replace the
107-test evidence or historical validation files.

## Known limitations explicitly retained and accepted

1. Controlled development only. No real identity/session/tenant-management
   implementation, production security acceptance, credentials, database,
   migration or protected runtime enablement. Global VAL gates remain open.
2. Studio examples use explicitly labelled synthetic presentation data; their
   future-use mapping is not authority to implement a future business package.
   The separate Studio artifact must not be deployed as product.
3. Node official index date (2026-12-07) differs from release page (2026-12-09).
   ZIP and standalone executable hashes differ: archive executable was inspected
   but never executed; verified same-version standalone executable plus ZIP npm
   is the accepted composition. PGP verification was not performed; checks were
   HTTPS manifest, pinned SHA-256 and valid OpenJS Authenticode. No silent version
   substitution or system-wide installation.
4. Acquisition setup script was not rerun end-to-end over the existing preserved
   toolchain. The verified launcher executed the final validation tasks.
5. Duplicate compile-time `@theme inline` in the Studio stylesheet produces the
   known Lightning CSS warning; required utility definitions are already compiled
   through Tailwind `@reference`, and keyframes/root/preview rules are present.
   This is a documented harmless warning, not a concealed effective styling gap.
6. Vite native Rolldown gzip reports and independent Python/zlib level-9 gzip
   evidence use different encoders/settings; numbers are labelled by method in
   [the final report](../fp003-studio-final-report.md).
7. Browser screenshots cover manual reduced motion; OS preference is covered by
   automated tests, not browser-level OS emulation. No new automation dependency.
8. Engineering checks do not prove complete production accessibility/performance,
   protected isolation or operational security. No broader claim is accepted.

## Mandatory reuse for subsequent frontend work

Future authorized frontend packages must inspect the
[Component Studio](fp-003-component-studio.md), development route
`/__dev/components`, `apps/web-console/src/features/design-system/catalogue.ts`,
`packages/shared-ui/src/index.ts` and `src/velora/catalogue.ts` before adding UI.
Reuse existing EAAG controls and the 27-component selection, semantic tokens and
Pencil patterns. Document any concrete gap and obtain applicable approval before
introducing new primitives, libraries or competing visual systems. Preserve
source/license provenance, accessibility, localization, RTL, themes, reduced
motion and product/Studio isolation. Root/apps/packages AGENTS instructions enforce
inspection/reuse; presentation never becomes authorization.

## Publication preparation and exclusions

The final inventory is `docs/fp003-studio-publication-inventory.json`. Its own hash
is provided detached in the final response (not recursively inside itself).
The earlier 177-path proposal grows by seven paths: root/apps/packages AGENTS,
the previously unchanged Feature Package backlog and delivery roadmap, this
acceptance record and the new documentation-only Foundation report: **184 paths**.
Existing proposed documents are updated in place; no executable source changes.

Inventory lists all proposed paths and hashes except its own self-binding,
explicit excluded paths, branch/HEAD/tree/status and an empty index at review.
Excluded local tools, downloads, dependencies, caches, build artifacts and
superseded screenshots remain excluded. Superseded screenshots are preserved on
disk. The private/local `docs/slice-07-2-final-publication-review.json` is preserved
and excluded; migrations, FP-002 source, resources/images and historical evidence
are not modified. No staging, commit, merge or push was performed.

Before user-run staging: verify the detached inventory SHA-256, branch/HEAD, empty
index, every path's existence, every available file hash, path safety and exclusion
coverage. Stage only `proposedPublicationPaths` via literal pathspecs, then compare
the exact staged path set to the inventory. Review staged diff. Commit and push
are separate user actions; do not use `git add .` or `git add -A`. Remote identity
and push authority must be checked by the user; no protected operation is implied.
