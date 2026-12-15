# FP-003 — complete source-owned Component Studio

Status: `EAAG-FP-003_FRONTEND_FOUNDATION_ENGINEERING_ACCEPTED` by explicit Product
Owner instruction within controlled development; [formal acceptance](fp-003-owner-engineering-acceptance.md).
The 107-test engineering evidence is preserved, not rerun. Gate A remains BLOCKED and Production remains
DISABLED. This record supersedes the product-route catalogue direction in
[the earlier extension](fp-003-velora-catalogue.md) without rewriting its
historical results. Active requirement is 27 selected components,
development-only Studio and isolated verified Node. The consolidated Persian
result is in [the final report](../fp003-studio-final-report.md).

## Authority and ownership

RD-P07-A01 and TS-002-D01/D02/D03/D04 are Owner-approved per the current completion
instruction. They authorize the existing React/shadcn/Radix/Tailwind foundation,
selected actual Velora sources, Motion 15.0.2, necessary reviewed dependencies
and exact official isolated Node 26.15.0 LTS. No repeat approval requested.
Owns Web Console/shared-ui presentation; trace P1-016/AC-PHASEONE-006.
No new domain aggregate or backend contract. Browser is untrusted.
Gate A BLOCKED; Production DISABLED. No global VAL-001/002 closure.

## Studio and product separation

Development route: `/__dev/components`. Legacy `/design-system` redirects there
only in development/explicit Studio build. Operational production routes do not
include either showcase. `import.meta.env.DEV || __EAAG_STUDIO_BUILD__` gates
the dynamic import and navigation; normal production build removes Studio JS.
`build:studio` emits a **separate development-only** `studio-dist` artifact;
it must not be deployed as product. No Storybook or additional framework.
Product Health retains Sidebar, Theme Toggler, Spotlight, Stateful Button,
Animated Beam, Blur Fade and Dot Pattern. No invented operational progress.

Studio categories: Tokens, Typography, Navigation, Data Display, Cards/Layout,
Backgrounds, Effects, Buttons, Motion, Process/Timeline. All 27 have real mounted
previews; synthetic rows/process examples are labelled development-only.
Each displays source, MIT license, supported states, intended use and limitations.
The maintained adoption map is `src/features/design-system/catalogue.ts`.
This Studio and shared-ui catalogue are mandatory inspection/reuse references for
future frontend packages; alternatives require a documented gap and applicable approval.
Future-use mapping is not authority to build future modules.
No forced file moves; upstream snapshots remain separate from adaptations.

Global controls: Persian/English, independent RTL/LTR, shared light/dark theme,
reduced-motion preview, bounded width. OS reduced-motion cannot be weakened by
preview play. Only one preview mounts; persistent effects default paused.
Data Grid has typed synthetic rows, selection/sorting/pagination, loading/empty/
explicit error. Numbers change from supplied values and localize. Lists add/remove
actual sample items. Timeline sorts synthetic ISO records and uses semantic time/
status. Loader follows controlled current/status inputs, supports pending/completed/
failed and never invents backend steps. Stateful action waits for explicit Promise
resolution/rejection. Backgrounds are aria-hidden and non-blocking.

Official Dot Pattern is the `DotPattern` export in **grid-pattern** registry, not
an invented `dot-pattern` URL. All 27 official registry entries were re-fetched;
saved original source content still matched each current entry. Review evidence:
`docs/fp003-studio-official-source-review.json`. Official license is MIT, copyright
2026 Aigars Silkalns; no Pro source. Required shadcn primitives have MIT snapshots.
Full inventory, current adaptation hashes and source URLs are in the final manifest.

## Isolated Node 26.15.0 LTS

Official release/security pages:

- https://nodejs.org/en/blog/release/v26.15.0
- https://nodejs.org/en/blog/vulnerability/december-2026-security-releases
- https://nodejs.org/dist/index.json
- https://nodejs.org/dist/v26.15.0/SHASUMS256.txt

Release page is dated 2026-12-09; official index reports release date 2026-12-07.
This metadata discrepancy is retained, not silently normalized. Both identify
26.15.0 Lithium LTS security release; npm 11.21.3. Installed system 26.4.0 lacks
the applicable later HTTP2/TLS/crypto and other fixes. npm audit is not Node review.

Verified official Windows x64 ZIP SHA-256:
`879421a4c4fc4c77a55c8e12ac1e1dadb3c4d4a52292d89d86a853468ba97f53`.
ZIP's extracted executable SHA-256 differed from the standalone manifest entry
(`0f5adbd4ce3862a1e2105a32f0eeef8343ce57292547ca2e41b2f82ffb86dc73`);
it was inspected as 26.15.0/valid OpenJS signature but **never executed**.
The separately acquired official `win-x64/node.exe` exactly matched its manifest:
`833569f1bb586ea2e7547383f02b5f1fc3fb70fd9204399c40625603c3794588`,
with Valid Authenticode signer OpenJS Foundation.
Toolchain combines this exact official standalone executable with npm/files from
the manifest-verified ZIP. No alternative version or distribution.
PGP signature verification is not claimed; HTTPS manifest, pinned SHA-256 and
Windows Authenticode verification are the actual checks.

Executable:
`E:\Enterprise AI Gateway\.tools\node-v26.15.0-verified\node.exe`.
npm:
`E:\Enterprise AI Gateway\.tools\node-v26.15.0-verified\node_modules\npm\bin\npm-cli.js`.
Reviewed wrapper verifies hashes, prepends PATH only inside its process and
restores it. Node/npm child paths are recorded by `toolchain:info`.
No system install/persistent PATH change. Toolchains/archives/cache/logs excluded.
No new package dependencies in this completion; lockfile preserved.
Lifecycle scripts inspected; installation uses `npm ci --ignore-scripts`.

## Startup and validation

```powershell
# Only on a new checkout without the reviewed local toolchain:
.\scripts\setup-fp003-node.ps1
.\scripts\fp003-node.ps1 versions
.\scripts\fp003-node.ps1 ci
.\scripts\fp003-node.ps1 studio
# http://127.0.0.1:5173/__dev/components

# Normal operational build, no Studio:
.\scripts\fp003-node.ps1 build
# Explicit separate development Studio artifact:
.\scripts\fp003-node.ps1 build:studio
```

Accepted backend startup remains unchanged, separately:

```powershell
$env:PYTHONPATH = (Resolve-Path 'apps/control-plane/src').Path
.\.venv-fp002\Scripts\python.exe -B -m eaag_control_plane --mode controlled-development --host 127.0.0.1 --port 8765
```

Final coherent automated run: `scripts/validate_fp003_studio.ps1`. Actual results
recorded in `docs/fp003-studio-npm-validation.json` and
`docs/fp003-studio-foundation-results.json`. This checks documentation/contracts,
not protected production security. Browser evidence is reported separately.
No PostgreSQL/Docker/migration/real credential use, FP-004 or Git publication.

Proxy entry boundary permits exactly GET of the two literal health paths,
numeric-loopback Host and fixed upstream. Rejects unauthorized methods/paths,
queries/encoded normalization variants, Host and API upgrades before proxy.
Strips authority-bearing cookies/authorization/forwarded headers; proxy errors
are sanitized and lack backend IDs. No protected management path is forwarded.
Normal preview has no proxy and denies Studio routes; separate Studio preview
uses self-only CSP to validate local assets. No permissive CORS.

Before completion: initial production main 496.50 kB (gzip 163.96), optional
catalogue 237.58 kB (gzip 71.82), CSS 92.94 kB (gzip 15.92) and earlier unsplit
main 722.99 kB. Final coherent validation on 2026-12-15 passed 107 tests (8 files),
102 architecture modules with zero violations, Foundation with JSON Schema/OpenAPI
checks, production build, separate Studio
build and audit with zero known vulnerabilities. Production main is 494.28 kB
(gzip 163.14) and CSS 91.43 kB (gzip 15.47), with no Studio JS chunk, route,
synthetic rows or demo images. The separate development Studio artifact adds the
ComponentStudio chunk 256.63 kB (gzip 77.90) and ComponentStudio CSS 4.83 kB
(gzip 1.33). Final screenshots are 15 PNG files under
`apps/web-console/screenshots/studio-final/`; historical screenshots remain on
disk but are excluded from the new publication proposal as superseded; no deletion.
Exact logs, hashes, bundle comparison, browser/proxy evidence and publication
inventory are generated by `scripts/finalize_fp003_studio.py` and linked from
[the final report](../fp003-studio-final-report.md).
