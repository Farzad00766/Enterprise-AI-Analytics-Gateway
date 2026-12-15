# FP-003 — source-owned Velora visual and motion integration

Status: implemented pending Owner acceptance; not acceptance of FP-003 as a whole.
Baseline: `main`, `a6fcc072083700ae95ae3eca78dcf5d2dbd7175e`.
Owns Web Console presentation and shared-ui only. Trace P1-016 and
AC-PHASEONE-006 through [FP-003](fp-003-frontend-foundation.md).
No domain aggregate, server authorization or versioned HTTP contract changed.

## Authority and provenance

The Owner requested actual selected official Velora sources rather than inspiration
alone, and separately approved `motion@15.0.2` in this execution. Ant Design,
Next.js, a second styling system and unselected catalogue entries are excluded.
The existing Pencil file and EAAG semantic tokens remain authoritative and unchanged.
Pencil still contains historical Ant mappings; no such dependency is installed.

Upstream: <https://github.com/ColorlibHQ/velora-ui>.
Free component registry: <https://velora.colorlib.com/components>.
License: MIT, copyright (c) 2026 Aigars Silkalns. The full notice is retained in
`packages/shared-ui/src/velora/LICENSE` and shipped in
`apps/web-console/public/third-party-notices/velora-ui.txt`.

All seven official registry responses are retained unchanged under
`packages/shared-ui/src/velora/upstream/`. The public registry is unversioned:
do not invent a Velora semantic release number. The accompanying
[provenance manifest](../fp-003-velora-provenance.json) pins the acquired registry bytes and extracted
upstream source by SHA-256. Adaptations are maintained alongside the snapshots,
not executed from remote URLs. There are no remote runtime imports.

| Actual integrated source | Official registry URL | Additional dependency |
|---|---|---|
| Animated Sidebar | https://velora.colorlib.com/r/animated-sidebar.json | None |
| Theme Toggler | https://velora.colorlib.com/r/theme-toggler.json | None |
| Spotlight Card | https://velora.colorlib.com/r/spotlight-card.json | None |
| Stateful Button | https://velora.colorlib.com/r/stateful-button.json | None |
| Blur Fade | https://velora.colorlib.com/r/blur-fade.json | motion |
| Animated Beam | https://velora.colorlib.com/r/animated-beam.json | motion |
| Grid / Dot Pattern (DotPattern used) | https://velora.colorlib.com/r/grid-pattern.json | None |

Review covered the actual imports and registry dependency lists, pointer handlers,
native modal focus/close behavior, reduced-motion branches, animation loops,
timers, ResizeObserver cleanup and theme capture. The sources contain no network,
credentials, analytics collection or operational execution. No Pro blocks copied.

## Reviewed dependency acquisition

`motion` 15.0.2, MIT, official package from
<https://registry.npmjs.org/motion>, repository
<https://github.com/motiondivision/motion>. React/React DOM peer range accepts 19.
Required new transitive packages: `framer-motion` 15.0.2,
`motion-dom` 15.0.2 and `motion-utils` 15.0.0 (MIT).
No Remix dependency installed; it is an optional peer.
Exact resolved URLs and SHA-512 integrity values are in the authoritative lockfile.
MIT notices for all four packages and existing font OFL notices ship locally.

Commands executed:

```powershell
npm view motion version license repository.url engines peerDependencies dist.integrity --json
npm install --workspace packages/shared-ui motion@15.0.2 --save-exact --package-lock-only --ignore-scripts
npm audit --json
npm ci --ignore-scripts
```

Audit reported zero known vulnerabilities at review time; this is not a permanent
security guarantee. Initial `npm ci` failed EPERM because the pre-existing Vite
process held Lightning CSS open. Stopping only that repository's Vite process
allowed the repeat to succeed: 133 installed, 142 audited, zero vulnerabilities.
No force/legacy peer flags, global Node changes or alternative toolchain installed.
The inherited Node 26.4.0 security/toolchain follow-up is not resolved by npm audit.

## Product adaptations (not pristine upstream)

- Imports use shared-ui's existing `cn` helper. No registry default palette is
  applied. Card/brand/destructive aliases resolve to existing EAAG tokens.
- Sidebar retains the actual context, hover/focus rail, controlled pin and native
  dialog mechanisms. Logical inline-start placement supports RTL. Open/close/pin
  labels are localized. Pin is a non-sensitive local preference. Unavailable
  entries remain non-links, visibly labelled and `aria-disabled`.
- Drawer opens with `showModal()`, native focus trapping/Escape, backdrop dismissal
  and focus return. EAAG's 180ms logical-direction entrance replaces the upstream
  left-only translated drawer. Native dialog provides an immediate safe fallback.
- Theme Toggler retains the official circular View Transition implementation,
  reduced-motion and unsupported-API fallback. Duration reduced to 180ms;
  transition capture rejection does not undo the already applied theme.
- Spotlight is subtle and keyboard focus reveals its glow; touch does not require
  pointer hover to access content.
- Stateful Button receives the actual refresh Promise. Only alive + ready succeeds;
  unavailable/not-ready/busy/timeout/invalid results reject the action. Its
  screen-reader status announces success/failure, and pending work is guarded.
- Blur Fade is a restrained 4px / 180ms entrance around the noninteractive graphic,
  not the heading or refresh. It reveals on mount, not scroll intersection;
  reduced-motion content is immediately visible. No interaction is delayed.
- Animated Beam retains measured SVG geometry and ResizeObserver. It remeasures
  direction changes and endpoints. **Only pending real API checks animate**;
  settled results use a static semantic stroke. Its SVG is decorative and text
  communicates status independently. No idle activity or polling is added.
- DotPattern is static. No drifting/cursor/3D decoration, operational metrics,
  database topology or production-readiness inference.

## Motion conventions

EAAG's existing 120ms quick / 180ms overlay tokens remain unchanged.
Page/graphic entrance: 180ms; hover/focus and operation feedback: restrained
short transitions; sidebar/drawer/theme: 180ms conventions.
The beam's 1s traversal exists only while requests are actually pending.
No new full-screen loading or fake multi-step activity.
Global reduced-motion CSS removes transitions/spins and reveals entrance content;
Motion's own reduced-motion hook makes the beam static.
Dialogs use native semantics. Loading, success and failure use text, not color alone.

## Validation and evidence

See the final execution report for actual commands, results, screenshots and
limitations. Existing nine tests are preserved, with new component and boundary
regressions. Negative HTTP fixtures are mocked tests, not claims about live
runtime busy/not-ready behavior. Real loopback alive/ready and actual stopped
backend tests are distinct from those mocks.

Final executed results (2026-12-15):

| Command / check | Actual result |
|---|---|
| `npm run typecheck` | Passed |
| `npm run build` | Passed; main JS 488.08 kB / gzip 160.93 kB; CSS 53.60 kB |
| `npm test` | 23/23, five suites, 2.81 seconds on last run; original nine preserved |
| `npm audit --json` | Zero known vulnerabilities |
| `.\\.venv-validation\\Scripts\\python.exe -B scripts/check_import_boundaries.py` | 102 modules, zero violations |
| `.\\.venv-validation\\Scripts\\python.exe -B scripts/validate_foundation.py --require-jsonschema --require-openapi --output docs/fp003-velora-foundation-results.json` | Passed, zero errors/warnings; foundation/contracts only |
| Actual `/api` probes through Vite | 200 alive, 200 ready; backend UUID request IDs |
| Actual stopped backend | 502 `backend_unavailable`; no X-Request-ID, visible error and static red beam |
| Actual desktop rail | 240px expanded, 64px collapsed; persisted `eaag.sidebar.pinned=false` |
| Actual narrow RTL iframe | `innerWidth=390`, document scrollWidth=390; drawer opens; Escape closes and restores focused menu with solid outline |
| Actual theme / locale | English LTR, Persian RTL, light/dark and circular transition observed |
| External-blocked asset harness | Built dist served on loopback 5175 with self-only CSP; heading rendered, fonts loaded, attempted external fetch blocked |

The external-blocked harness was a temporary static asset server, not a backend
proxy or deployment profile. Its API routes deliberately returned 404; live API
integration was checked independently on 5173/8765. A first srcdoc harness rendered
no route because BrowserRouter saw `srcdoc`; it was replaced with the HTTP CSP
harness. An initial PowerShell quoting error in that temporary server command was
corrected. Reduced-motion entrance and theme fallback were tested with controlled
matchMedia fixtures; no OS-level preference-emulation or screen-reader audit is
claimed. Initial implementation failures were corrected before the final test run.

Narrow testing uses the real application loaded in a 390x780 browser iframe,
not generated markup or a device claim. Drawer screenshot is a direct element
capture; narrow-health screenshot is a crop of that actual iframe viewport.
An actual View Transition frame is saved; no video recorder is available in the
browser tool, so no video recording is claimed.

Actual screenshot files under `apps/web-console/screenshots/velora/`:

- `01-dark.png`
- `02-theme-transition.png` (real intermediate animation frame, not a video)
- `03-en-light.png`
- `04-fa-rtl.png`
- `05-narrow-drawer.png`
- `06-narrow-health.png`
- `07-collapsed-rtl.png`
- `08-backend-unavailable.png`

Full current FP-003 publication inventory (including previously uncommitted FP-003
work) and explicit exclusions:
[publication inventory](../fp003-velora-publication-inventory.json).
It is a proposed file inventory, not staging or publication authorization.

## Optional Owner manual review (no additional automated run required)

1. Open 5173/system-health; switch Persian/English and light/dark.
2. Unpin the rail, move away, Tab to the active link, then pin and reload.
3. Use a narrow browser window: open drawer, Tab/Shift+Tab, Escape, verify focus.
4. Enable OS reduced motion: repeat drawer/theme/refresh; no drift or beam loop
   should remain. This is the remaining OS-level manual check.
5. Stop only the controlled backend terminal and refresh; verify unavailable with
   no fabricated ID, then restart it and refresh to recover.

## Startup and future boundaries

From the repository root, with the reviewed existing Node environment:

```powershell
npm ci --ignore-scripts
$env:PYTHONPATH = (Resolve-Path 'apps/control-plane/src').Path
.\.venv-fp002\Scripts\python.exe -B -m eaag_control_plane --mode controlled-development --host 127.0.0.1 --port 8765
# Separate terminal:
npm run dev
```

Frontend URL: `http://127.0.0.1:5173/system-health`.
No authentication or tenant authority introduced. FP-004 must own server-authoritative
session/context, cancellation and scoped cache clearing; presentation preferences
must never become security authority. Gate A BLOCKED; Production DISABLED.
No database, Docker, migrations, staging, commit or push.
