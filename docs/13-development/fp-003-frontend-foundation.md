# EAAG-FP-003 — Frontend Foundation

Status: `EAAG-FP-003_FRONTEND_FOUNDATION_ENGINEERING_ACCEPTED`, explicitly accepted
by the Product Owner within controlled-development engineering scope.
[Acceptance, evidence and known limitations](fp-003-owner-engineering-acceptance.md).
The owning surface is the Web Console/shared-ui presentation; no new domain aggregate.
Trace P1-016 and AC-PHASEONE-006 to the [Phase 1 backlog](phase-01-backlog.md),
[frontend architecture](../09-frontend/frontend-architecture.md) and
[dependency rules](dependency-rules.md). Gate A BLOCKED; Production DISABLED.

## Repo and approved foundation

Current completion authority and acceptance scope:
[27-component development-only Studio and isolated Node](fp-003-component-studio.md).
This supersedes the earlier operational `/design-system` showcase route.

[Web Console](../../apps/web-console/README.md) and [shared-ui](../../packages/shared-ui/README.md)
contain the accepted React/TypeScript/Vite implementation, shadcn/Radix, Tailwind 4,
EAAG tokens, Motion and complete 27-component source-owned Velora collection.
React Router, i18next and Vitest/Testing Library are selected, not unresolved
candidates. TS-002-D01 through D04 are finally OWNER_APPROVED within this scope.
Unselected technologies (TanStack Query, Zustand, React Flow, Monaco, ECharts and
Playwright) are not authorized by acceptance. The development-only Component Studio
and shared-ui catalogue are mandatory inspection/reuse references for future
frontend packages; new components require a documented gap and applicable approval.

## Execution sequence and acceptance

The [24-component extension](fp-003-velora-catalogue.md) is historical; the accepted
collection has 27 components including Stateful Button, Blur Fade and official
grid-pattern's DotPattern. Core controls remain shadcn/Radix; Studio is
development-only, not an operational business page.

The requirements below describe the original execution sequence. Delivered scope
and limitations follow the acceptance record; identity/session and tenant
lifecycle mechanics remain future FP-004/005 work, not accepted behavior.

1. Define shell navigation for Platform Administration, Analytics & AI Studio and Analytics Workspace. Add empty, loading, denied, unavailable and unauthenticated states without advertising unimplemented capabilities. Use shared EAAG semantic tokens mapped to accessible components and preserve EAAG visual identity.
2. Establish Persian/English dictionaries, RTL and LTR layout and localized dates and numbers. Exercise keyboard navigation, visible focus, reading order, labels, language switching and mixed-direction text. Keep messages and formats out of business logic.
3. Define the reviewed management REST DTO boundary before integration. The server derives identity/session and workspace authority from trusted context. The browser handles expiry, logout, tenant switches, cancellation, sanitized errors and cache clearing. Do not let UI capability visibility substitute for permission checks. No browser access to the database or Secret Broker.
4. Build and test with the approved build/dependency profile. Package fonts, icons, scripts and style assets locally. Verify reproducible build from approved offline artifacts and operation with public CDN/network access blocked. Validate locale, keyboard navigation, tenant state cleanup, deny/expired states and DTO parity. Test framework and dependency acquisition require separate approval.
5. Start shell, tokens, asset packaging, localization and mock contract fixtures independently of FP-002. Coordinate health/readiness and base/error/correlation DTOs with FP-002. Real authentication, session recovery and tenant management need FP-004/005, reviewed APIs and applicable security/readiness clearance.

Non-goals include protected backend effects, token/session-server implementation, analytical features, visual pipeline design and production deployment. Development mocks contain synthetic identities only and cannot grant backend authority. [Application runtime handoff](fp-002-application-runtime.md)
