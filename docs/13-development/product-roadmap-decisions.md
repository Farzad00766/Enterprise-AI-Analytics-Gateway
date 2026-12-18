# Approved product roadmap decisions

## FP005 S05-AD-001–020 — OWNER_APPROVED direction

The Owner resolved both S05 architectural blockers and authorized bounded source/
offline implementation, including mandatory diagnostics. The complete mapping,
history, outcome matrix and limits are in the
[S05 package decision register](fp-005-s05-audit-decisions.md).
This is not S05 acceptance, protected execution or S06/runtime authorization.

## FP005-D01–D10 — OWNER_APPROVED

FP005-HTTP-01 is additionally OWNER_APPROVED: in the FP005 composition only,
the same opaque session cookie uses Path `/api/v1`, with explicit deletion of
the legacy `/api/v1/auth` cookie on login/logout. All other browser boundaries
remain; [decision and actual tests](fp-005-resumed-engineering.md).

The explicit FP005 Owner task approves all ten choices without additional remarks.
[Canonical decision table, semantics and SEC01 follow-up](fp-005-organization-workspace.md).
These authorize bounded implementation, not engineering acceptance or protected
infrastructure execution. FP004 publication is verified at the new baseline.
No need to request D01–D10 again. SEC01 limited initial-admin coordination is
also explicitly approved; general membership/role management remains FP006.

## FP004 formal Owner engineering acceptance

Owner explicitly approved
`EAAG-FP-004_DUAL_PROFILE_IDENTITY_SESSION_ENGINEERING_ACCEPTED`.
[Formal record](fp-004-owner-engineering-acceptance.md). Publication pending Owner.
FP001/002/003 accepted/published; FP005 NOT_STARTED. Neither M1 nor First Release
is complete. FP004-D01 remains an ongoing shared-port/dual-profile/no-fallback
engineering constraint; future platform Audit capacity/actions require review.

## FP004-D01 — OWNER_APPROVED — Dual Controlled Runtime Profiles

The subsequent Integrated Engineering Completion task explicitly authorizes
creation/migration/tests/restart on a new positively verified FP-004 isolated
target only. This supersedes the earlier execution prohibition below for that
new target, not for retained historical databases or private configuration.
Canonical SQL fixed-window admission and initial-platform-subject protection
remain authoritative for parity; Memory is corrected rather than weakening SQL.

Owner selected Option C: Controlled Memory and Controlled PostgreSQL for FP-004.
Shared Identity logic, Policy/Audit/security and HTTP/frontend contracts; no
PostgreSQL-to-Memory fallback. No production, real identities, Gate closure or
protected database execution authority. Direction approved; persistent
composition is blocked by actual capability/target/parity mismatches in the
[reuse assessment](fp-004-dual-profile-assessment.md). Security-boundary and
migration mechanics require the separately scoped review specified by Owner.

Product Owner approved all nine decisions for Product Definition v1.0. See the [product scope](../01-product/first-release-product-definition.md), [delivery roadmap](product-delivery-roadmap.md) and [Feature Package backlog](feature-package-backlog.md).

## RD-P01 — APPROVED — Option C
Value-driven Incremental Development

Deliver runnable, demonstrable, testable, extensible
product capabilities incrementally.

Each increment may span multiple architecture layers.

Do not require all horizontal infrastructure phases
to be completed before every independent product
development activity.

Preserve applicable security and architecture gates.

## RD-P02 — APPROVED — Option D
Enterprise AI Analytics Platform

The first product release includes:

- Platform administration.
- Identity and access management.
- Data source management.
- Connector runtime.
- Data catalog and metadata discovery.
- Semantic modeling.
- Business metrics and dimensions.
- Governed analytical execution.
- Analytical capability registry.
- MCP and REST integration.
- LLM provider management.
- AI assistant management.
- Conversational analytics.
- Text, KPI, table, chart, and provenance presentation.
- On-premise deployment.

The following are not mandatory for the first release:

- Full visual analytical pipeline designer.
- Full composite analytical pipeline runtime.
- Cross-source distributed query federation.
- Advanced dashboard designer.
- Advanced BI integrations.
- Advanced RAG and unstructured knowledge processing.
- Multi-agent collaboration.
- Operational cloud SaaS.

Deferred capabilities must not be silently deleted
from the long-term product roadmap.

## RD-P03 — APPROVED — Option C
Progressive Platform Foundation

F0: Preserve the accepted engineering foundation.

F1: Create an integrated runnable platform using
existing organization, workspace, identity, session,
membership, RBAC, context, policy, audit, and secret
management foundations.

Provide management REST APIs and a basic management
console in an authorized controlled environment.

F2: Implement capability-specific infrastructure and
security controls alongside the relevant capabilities.

F3: Complete enterprise operational readiness.

External OIDC federation is not a mandatory prerequisite
for starting analytical feature development.

This does not waive identity recovery, authentication,
authorization, secret protection, audit, or applicable
readiness requirements.

Production activation remains separately controlled.

## RD-P04 — APPROVED — Option D
Extended Enterprise Connectivity

Mandatory first-release source types:

1. PostgreSQL.
2. Microsoft SQL Server.
3. Oracle Database.
4. Excel.
5. CSV.
6. Configurable REST API / JSON sources.

PostgreSQL is the first reference connector.

Use an extensible connector architecture with
source-specific capability profiles.

Support native execution and query pushdown where
applicable, and local analytical processing for
file-based and REST-derived datasets.

The REST connector must support configurable,
authorized endpoints, authentication, parameters,
JSON mapping, pagination, and API-backed analytical
results.

No arbitrary network requests or external write
operations are permitted.

The first release supports multiple configured sources
but single-source analytical execution.

Cross-source federation is deferred.

Every connector remains subject to compatibility,
security, licensing, and engineering validation.

## RD-P05 — APPROVED — Option C
Hybrid Modular Engines

Maintain logical separation between:

- AI Reasoning Engine.
- Semantic & Knowledge Engine.
- Analytical Execution Engine.

EAAG owns:

- Canonical data contracts.
- Semantic models.
- Business metric definitions.
- Analytical query contracts.
- Capability registry.
- Assistant configuration.
- Execution orchestration.
- Security and governance.

Use existing specialized technologies when suitable.

Technology candidates:

- Cube Core: semantic backend.
- Native EAAG planner: alternative semantic backend.
- SQLGlot: SQL parsing and structural processing.
- DuckDB: local analytical execution.
- Apache Arrow: tabular data exchange.

These technologies are candidates, not approved
dependencies.

The semantic model must remain independent of the
selected execution backend.

Evaluate one primary semantic backend for the first
release using a replaceable backend contract.

Do not delegate metric calculation, authorization,
policy enforcement, or trusted execution to an LLM.

## RD-P06 — APPROVED — Option C
Unified Multi-channel Gateway

Define analytical capabilities independently of
their consumption protocols.

Use:

- Analytical Capability Registry.
- Unified Capability Invocation Service.
- Dynamic MCP Server.
- REST Consumption Gateway.
- Native internal assistant invocation.
- Publication Profiles.
- Versioned capability contracts.
- Canonical Analytical Result Contract.

All consumption channels must use shared authorization,
execution, audit, and output governance controls.

Management REST APIs and analytical consumption APIs
must have distinct responsibilities and authorization.

MCP Streamable HTTP, dynamic tool discovery, and tool
invocation are first-release requirements, subject to
protocol and security validation.

Preserve user, service, and verified delegated identity
distinctions.

Publication does not itself grant execution permission.

## RD-P07 — APPROVED — Option B (amended for FP-003)

FP-003 and TS-002-D01–D04 are now explicitly accepted within the bounded
controlled-development engineering scope:
[Owner acceptance and limitations](fp-003-owner-engineering-acceptance.md).
This does not authorize future packages or lift Gate A/production restrictions.
Modular Frontend

Approved frontend foundation:

- React.
- TypeScript.
- Vite.
- Velora UI.
- shadcn/ui + Tailwind CSS 4.

Velora UI is the visual design reference.
shadcn/ui + Tailwind CSS 4 is the enterprise component foundation.

Current FP-003 Owner policy requires all 27 selected actual Velora components,
demonstrated in a development-only Component Studio, not an operational product
showcase. See [current completion record](fp-003-component-studio.md).
Intended future use does not authorize future Feature Packages.

The subsequent Owner-authorized FP-003 visual integration also permits actual
reviewed source-owned Velora components, not exclusively passive inspiration.
The [explicit 24-component selection](fp-003-velora-catalogue.md) is integrated
with shared EAAG tokens and shadcn/Radix controls; no second UI framework.

> **FP-003 amendment (Owner, 2026-12-15).** The original RD-P07 named Ant Design
> as the enterprise component foundation. Before frontend implementation began,
> the Owner replaced Ant Design with **shadcn/ui + Tailwind CSS 4**, which shares
> the exact stack of the confirmed Velora UI visual reference and avoids a second
> component framework and styling system. Ant Design remains available for future
> evaluation but is not installed for FP-003. See the
> [FP-003 technology assessment](fp-003-technology-assessment.md).

Maintain an independent EAAG visual identity and
centralized design tokens.

Three logical user environments:

1. Platform Administration.
2. Analytics & AI Studio.
3. Analytics Workspace.

Support Persian and English, RTL and LTR,
localized dates and numbers, and accessibility.

Frontend assets must support on-premise deployment
without operational dependence on public CDNs.

Visual semantic modeling is required in the first
release.

The full visual analytical pipeline designer remains
deferred.

Evaluate, but do not yet install or approve:

- React Router.
- TanStack Query.
- Zustand.
- React Flow.
- Monaco Editor.
- Apache ECharts.
- i18next.
- Vitest.
- Testing Library.
- Playwright.

The exact Velora UI source, version, compatibility with
shadcn/ui and Tailwind CSS 4, and licensing must be validated.

## RD-P08 — APPROVED — Option B
Rapid Feature Development

Use coherent Feature Packages as the default
development and delivery unit.

A package may include backend, API, frontend,
integration, tests, and documentation.

Allow Codex to resolve ordinary implementation,
build, lint, and test problems within an approved task.

Avoid unnecessary intermediate reports and approvals.

Use three practical validation levels:

1. Development Validation.
2. Milestone Validation.
3. Protected Change Validation.

Preserve the existing accepted test suite, migrations,
historical evidence, architecture, and security gates.

Use targeted validation for ordinary development and
full regression at milestone boundaries or when
required by the affected security or engineering scope.

Use consolidated implementation reports by default.

Detailed archives, hashes, preservation evidence,
and staged acceptance remain mandatory where required
by existing protected-change controls.

Do not infer additional authority to install
dependencies, mutate protected data, run migrations,
commit, push, or activate production.

## RD-P09 — APPROVED — Option C
Progressive Vertical Delivery

Use the approved milestones and Feature Package
inventory defined below.

Preserve the existing architectural roadmap while
introducing the new product delivery roadmap.

The PostgreSQL reference path is the primary
end-to-end delivery path.

Develop the other approved connectors in parallel
where established contracts and dependencies permit.

The first execution objective is a runnable platform
with integrated backend and frontend.

Do not wait for all connectors before starting
semantic analytics and AI assistant development.

## BRAND-001 — APPROVED — ORACLE NEXUS product naming

Owner-directed global product rebranding (FP-004 amendment, 2026-12-15).

- Previous product designation: EAAG (user-facing).
- New canonical product name: **ORACLE NEXUS**.
- Short brand name: **NEXUS** (space-constrained wordmarks).
- Product description: **Enterprise AI Analytics Gateway** (retained descriptive designation).
- User-facing policy: ORACLE NEXUS is the primary commercial brand; NEXUS is
  emphasized in the wordmark; EAAG is no longer user-facing primary branding.
- Preserved technical identifiers: `eaag_*` Python namespaces, `@eaag/*`
  packages, `eaag.` browser storage keys, `eaag_controlled_session` cookie,
  `X-EAAG-CSRF` header, database roles/schemas, migration revisions, audit event
  identifiers and the repository/directory/remote. No namespace migration is
  authorized by this amendment.
- Oracle Database remains an independent supported external data source; the
  product brand does not imply affiliation with or endorsement by Oracle
  Corporation, and no Oracle logos/trade dress are reused.
- External trademark clearance: unverified. Internal development branding is not
  external commercial approval.
- Historical evidence: accepted FP-001/002/003 evidence, slice acceptance records,
  publication manifests, source hashes, migrations, screenshots, upstream Velora
  snapshots and third-party notices are preserved unmodified in their original context.

Central brand configuration: `packages/shared-ui/src/brand.ts`.
Shared Brand component: `packages/shared-ui/src/components/brand.tsx`.

