# ACC-01-UI — Oracle Nexus application shell and navigation handoff

## Status

**ACC-01-UI-H03-R01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION** (silent background
revalidation plus hard-reload/direct-route initialization correction; prior H02,
H02-R01, H03 and ACC-01-UI Owner validation evidence remains historical for prior
candidates and is not relabelled as H03-R01 validation)

Owner validation evidence reconciled from
`C:\Users\user\AppData\Local\Temp\opencode\acc01-ui-validation-85947e8aaa85414abe2a1ccc3b01605b`:
`frontend-typecheck` exit 0, `frontend-tests` exit 0 (17 files, 167 passed),
`frontend-build` exit 0, `acc01-ui-regression-tests` exit 0 (64 passed, one existing
collection warning). All report.json stream SHA-256 entries match captured files;
report has no failed stage. Runtime/browser acceptance remains pending.

Baseline: published ACC-01 commit `204aecbc3e456e1549783e45c66d5458bd257ba1` on `main`.
This package records and implements an Owner-approved frontend shell/navigation
change only. It does not reopen ACC-01, grant UI acceptance, start ACC-02 or
change production, FP005 or Gate A status. No tests, builds, Docker commands,
database operations or Git publication were executed by the agent.

## Product identity and boundary

Oracle Nexus is an **Enterprise AI Data Access & Security Gateway**. Its
governed boundary is enterprise data connectivity, discovery, controlled access,
data exposure and source protection.

- Oracle Shield owns AI information-flow security, DLP, inspection and destination protection.
- Oracle AI owns LLM execution, assistants, agents, conversations and automation.
- Oracle Insight owns BI, reporting, dashboards and business analytics.

Query Workbench and result previews remain within Nexus where they support
governed data access. The Overview page and placeholders do not simulate BI,
AI assistant or Insight capabilities.

## Approved navigation architecture

The centralized configuration in `apps/web-console/src/app/navigation.ts` contains
exactly six groups and 23 primary entries in approved order:

1. **PLATFORM:** Overview; Organizations & Workspaces; Users & Roles.
2. **DATA MANAGEMENT:** Data Sources; Data Catalog; Datasets; Semantic Models; Knowledge Sources.
3. **DATA ACCESS STUDIO:** Query Workbench; Access Flow Designer; Data Access Tools.
4. **AI CONNECTIVITY:** AI Consumers; Exposure Profiles; MCP & REST Endpoints.
5. **SECURITY & GOVERNANCE:** Access Policies; Data Classification; Data Protection; Secrets & Credentials; Audit Logs.
6. **OPERATIONS:** Request History; Monitoring; System Health; Settings.

Each entry has a stable id, route, group id, localization key/purpose key,
Lucide icon, implementation availability, session/capability authorization
metadata and explicit legacy mappings where needed. Authorization metadata is
presentation-only; protected routes and backend Policy remain authoritative.

### Existing functionality migration

- Organizations & Workspaces retains the existing durable management route and
  nested organization/workspace routes.
- Users & Roles is represented by an honest placeholder; no broader user-role
  authorization scope is implemented or implied.
- System Health is relocated under Operations while `/system-health` remains valid.
- Governance & Audit is reorganized under the approved Security & Governance
  entries; existing unavailable/planned views remain honest placeholders.
- Data Sources & Connectors maps to Data Sources.
- Data Catalog, Query Workbench, Visual Semantic Modeler, Analytical Capability
  Registry and Publication Profiles map respectively to Data Catalog, Query
  Workbench, Semantic Models, Data Access Tools and Exposure Profiles.
- LLM Providers & Assistants, Assistant Selection, Conversations, Analytical
  Results, standalone Metrics & Dimensions and legacy Analytics/AI navigation
  groups are removed from primary navigation. Their absence does not delete
  historical implementation, contracts, tests or documentation.
- Removed/renamed legacy paths use explicit safe client redirects where mapped:
  `/connections` → `/data-sources`, `/catalog` → `/data-catalog`,
  `/workbench` → `/query-workbench`, `/modeler` → `/semantic-models`,
  `/registry` → `/data-access-tools`, `/publication` → `/exposure-profiles`,
  `/governance` → `/audit-logs`. No legacy redirect bypasses protection.

## Application shell implementation

- Expanded desktop sidebar defaults to 280px with constrained pointer and
  direction-aware keyboard resizing (240–360px).
- Collapsed navigation is icon-only with native tooltips and permanently available
  accessible names; groups can be independently collapsed and active groups
  expand automatically.
- Sidebar collapse, width and collapsed-group preferences persist in localStorage
  under `eaag.sidebar.*`; existing `eaag.sidebar.pinned` preference is honored.
- Navigation scrolls independently from the main content. A responsive mobile
  drawer includes modal semantics, focus visibility and Escape/backdrop close.
- The shell provides branded headers, consistent breadcrumbs, skip link and
  preserves AccountMenu, theme/language controls, authentication/session handling
  and existing health indicators.
- Logical properties (`ms-*`, `me-*`, `start/end`, `border-e`) and direction-aware
  RTL behavior support English LTR and Persian RTL.
- Overview uses only actual health probes and honest capability status; future
  capabilities show explicit not-implemented state without fabricated counters,
  activity, metrics or controls. Reusable placeholders use localized titles,
  purposes, honest status and no simulated operations.

## Repository protection and roadmap note

Pre-existing Owner changes were inspected before editing and are preserved:
modified `docs/01-product/first-release-product-definition.md`,
`docs/13-development/feature-package-backlog.md`,
`docs/13-development/product-delivery-roadmap.md`,
`docs/13-development/product-roadmap-decisions.md`,
`docs/13-development/roadmap-backlog-reconciliation.md`,
`docs/13-development/technical-spike-register.md`,
`scripts/fp005_h04_evidence.py`, `scripts/fp005_owner_validation.py`;
and pre-existing untracked screenshots, roadmap alignment files and FP005
successor scripts/tests. Those paths were not reset, cleaned, stashed or
overwritten. The accepted ACC-01 candidate manifest and historical acceptance
evidence were not modified.

Legacy product roadmap assumptions require subsequent reconciliation with the
new Nexus boundary and approved navigation architecture. This package does not
approve or publish the pre-existing roadmap amendments.

## H01 TypeScript and validation diagnostics correction

Status: **ACC-01-UI-H01_SOURCE_COMPLETE_PENDING_OWNER_VALIDATION**.
Owner typecheck evidence identified React-synthetic versus native DOM
`PointerEvent` typing in sidebar window listeners and an unused `CardTitle`
placeholder import. Sidebar now uses an aliased React pointer-event type for
component handlers and native DOM `PointerEvent` for window listeners; resize
listeners are tracked and cleaned on pointer completion/cancellation and
component unmount. The placeholder import is removed without visual changes.
No navigation inventory, route, localization, backend, dependency or acceptance
evidence changes are part of H01.

`scripts/acc01-ui-owner-validation.ps1` now prints each stage start/completion,
exit code, failed stage, bounded sanitized diagnostics and final evidence/report
paths, and records `failedStage`/`failedExitCode` in `report.json` while keeping
fail-fast behavior. Static consistency review found no further confirmed
ACC-01-UI TypeScript/import/export/listener/localization contract defects;
Owner typecheck/tests/build remain pending.

## Runtime deployment preparation

`scripts/acc01-ui-runtime-deploy.ps1` is a narrowly scoped deployment helper for
browser acceptance. Existing `acc01-owner-validation.ps1 -Stage Continue` also
runs backend SourceContracts, DurableHTTP, Restart and outage checks; this helper
does only the guarded existing-target verification, runtime fingerprint
calculation, app-only build/recreate when needed, and liveness/readiness checks.
It reuses `scripts/acc01_runtime_fingerprint.py`, the existing Compose deployment,
image/container fingerprint labels, attested PostgreSQL task binding and read-only
`acc01_002` ledger verification. It does not invoke migrate, bootstrap, database
writes, volume operations or credential changes. PostgreSQL container/volume,
attestation and install-marker hashes are verified before and after.

## H02 Velora UI adoption and visual refinement

H02 applies the [Velora-first adoption standard](acc01-ui-velora-adoption.md).
The shell removes desktop duplicate branding, uses one coherent sidebar brand
treatment, improves header hierarchy, removes the repeated Overview breadcrumb,
adds subtle group/active styling and a thin sidebar scrollbar. Overview and
capability placeholders use Velora SpotlightCard; Overview and System Health use
Velora StatefulButton for real refresh actions. Organizations & Workspaces keep
Velora DataGrid with its additive `pagination={false}` owning-server mode,
removing duplicate pagination while preserving offset/limit/search semantics,
column visibility and sorting; forms use shared shadcn Input and Badge status
labels. System Health retains its Velora SpotlightCard/BlurFade/AnimatedBeam
composition with refined loading and unavailable panels. No new dependencies,
backend behavior, migrations, credentials, authorization or acceptance evidence
were changed. H02 browser/service validation remains Owner-only.

## H03 silent background revalidation

Centralized `apps/web-console/src/app/refreshPolicy.ts` defines 15-second System
Health polling, 30-second Overview readiness polling, 60-second existing session
security revalidation and mutation/manual management refresh. `useSystemHealth`
now separates initial/manual `checking` from background `revalidating`, preserves
last verified health data during pending/failed background requests, prevents
overlap and stale races, skips polling while hidden, and marks retained data
stale on failure. Stale health is explicitly identified and never presented as
verified current readiness; successful refresh automatically clears stale state.
Manual refresh keeps existing content and local control feedback. Velora cards,
buttons and animation components retain stable mounts without replaying entrance
transitions during background updates. Session background revalidation keeps
authenticated UI mounted while pending but clears account state and fails closed
on denial, expiry, revocation or unavailability. Mandatory security revalidation
interval is not weakened.

## H03-R01 hard reload and initialization stability

The product console SPA allowlist had not been updated for the H02/H03 route
inventory, so hard reload/direct navigation to valid new routes (for example
`/overview`, `/users`, `/data-sources`, `/settings`) reached the HTTP server's
plain 404 boundary. The allowlist now covers root, auth, all 23 primary routes,
organizations nested routes and explicit legacy mappings while still returning
404 for unknown routes, API paths and missing static assets. Built `.woff` and
other actual asset extensions are served with correct MIME types; cached/no-store
and security headers remain intact.

Initialization now pre-applies persisted theme and locale before React render,
uses a stable branded `AppLoading` state for Suspense and protected-session
restoration, and preserves requested direct routes while awaiting authentication.
No protected content renders before verification; denial/expiry still redirects
to login. Genuine unknown routes remain Not Found. H03 silent background
revalidation behavior remains unchanged.

## Validation and browser checklist

Consolidated Owner workflow: `scripts/acc01-ui-owner-validation.ps1`, covering
typecheck, frontend tests, production frontend build and existing frontend/backend
regression checks. Owner must also manually verify English/Persian, expanded and
collapsed sidebar, resizing/persistence, light/dark themes, keyboard/focus,
responsive drawer and existing Organizations/System Health pages. No UI
acceptance is claimed until Owner evidence is reviewed.

## Exact changed-file inventory

Modified:

- `package.json`
- `packages/shared-ui/src/brand.ts`
- `apps/web-console/index.html`
- `apps/web-console/src/index.css`
- `apps/web-console/src/App.tsx`
- `apps/web-console/src/app/AppShell.tsx`
- `apps/web-console/src/app/Sidebar.tsx`
- `apps/web-console/src/app/navigation.ts`
- `apps/web-console/src/app/locales/en.ts`
- `apps/web-console/src/app/locales/fa.ts`
- `apps/web-console/src/features/identity/translations.ts`
- `apps/web-console/src/app/brand.test.tsx`

Added:

- `apps/web-console/src/app/shellPreferences.ts`
- `apps/web-console/src/features/overview/OverviewPage.tsx`
- `apps/web-console/src/features/placeholders/CapabilityPlaceholderPage.tsx`
- `apps/web-console/src/app/navigation.test.tsx`
- `apps/web-console/src/app/AppShell.test.tsx`
- `apps/web-console/src/features/overview/OverviewPage.test.tsx`
- `scripts/acc01-ui-owner-validation.ps1`
- `scripts/acc01-ui-runtime-deploy.ps1`
- `docs/13-development/acc01-ui-shell-navigation-handoff.md`
