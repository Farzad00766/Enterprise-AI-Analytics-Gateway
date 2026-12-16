# Web Console

> User-facing product brand: **ORACLE NEXUS** (short **NEXUS**); EAAG remains the internal engineering identifier (BRAND-001).

## Purpose and responsibilities

Browser UI for governed analytical authoring and exploration. The owner must validate inputs, maintain scoped identity and expose only reviewed public interfaces.

## Dependency boundaries

Allowed: shared-ui and versioned REST contracts. Forbidden: database, broker, secret provider and domain internals. A directory is not automatically an independently deployed service or a public API.

## FP-003 foundation (implemented)

Current startup and acceptance record:
[development-only Component Studio](../../docs/13-development/fp-003-component-studio.md).
Use `.\scripts\fp003-node.ps1 studio` from the repository root and open
`http://127.0.0.1:5173/__dev/components`. The older `/design-system` route is now
a development-only redirect, not an operational product page. Normal production
builds exclude Studio JS and demo assets. `build:studio` is a separate dev artifact.

React 19 + TypeScript + Vite 8 + shadcn/ui + Tailwind CSS 4, per TS-002-D01
(OWNER_APPROVED) and the amended RD-P07. The foundation delivers:

- EAAG application shell (sidebar, header, skip link, responsive layout).
- Shared `@eaag/shared-ui` design tokens (light/dark) and presentational components.
- Persian/English localization with RTL/LTR and `Intl` formatting.
- Typed health API client with runtime response validation and `X-Request-ID` extraction.
- System Health page wired to the FP-002 `/api/v1/health/live` and `/api/v1/health/ready`.

System Health is available in controlled development; Component Studio is
development-only at `/__dev/components`. Other navigation entries are clearly
unavailable; no fabricated data or placeholder business pages are rendered.

## Development

```powershell
.\scripts\fp003-node.ps1 -Task ci
.\scripts\fp003-node.ps1 -Task dev          # Product: /system-health
# Alternative on the same port (do not launch a second server):
.\scripts\fp003-node.ps1 -Task studio       # /__dev/components
.\scripts\fp003-node.ps1 -Task typecheck
.\scripts\fp003-node.ps1 -Task build
.\scripts\fp003-node.ps1 -Task test
```

Start the accepted FP-002 backend separately:

```powershell
$env:PYTHONPATH = (Resolve-Path 'apps/control-plane/src').Path
.\.venv-fp002\Scripts\python.exe -B -m eaag_control_plane --mode controlled-development --host 127.0.0.1 --port 8765
```

The browser is untrusted: no credentials, session authority or policy evaluation
live here. Gate A remains Blocked and Production Runtime remains Disabled.

## Implementation status

FP-004 adds `/login`, a server-restored session context, protected application
routes and a current-account/logout menu. It reuses shared-ui and the existing
FP-002 health endpoints. Start `scripts/fp004-runtime.ps1 -Bootstrap` separately,
then `scripts/fp003-node.ps1 -Task dev`. Product URL is
`http://127.0.0.1:5173/system-health` (redirects to login when unauthenticated);
Studio remains development-only at `/__dev/components`.
No authentication credentials are stored in browser storage.

The [Velora integration](../../docs/13-development/fp-003-velora-integration.md)
adds actual source-owned sidebar, theme transition, cards, stateful refresh,
entrance, beam and dot-pattern components, using the existing EAAG tokens.
Actual enhanced screenshots are in `screenshots/velora/`.

FP-003 is explicitly Owner engineering-accepted within controlled development:
[acceptance and limitations](../../docs/13-development/fp-003-owner-engineering-acceptance.md).
The Studio, shared-ui and its 27-component adoption map are mandatory references
for future frontend implementation; inspect/reuse them before adding alternatives.
Historical screenshots above remain preserved; current evidence is in
`screenshots/studio-final/`. No future product module or production enablement is accepted.

## Specification and acceptance

Read [the relevant specification](../../docs/09-frontend/frontend-architecture.md) and [dependency rules](../../docs/13-development/dependency-rules.md). Review must demonstrate no cross-context state access, no implicit tenant authority and no unauthorized outbound data flow.
