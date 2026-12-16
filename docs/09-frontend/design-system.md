# Design System

Status: draft engineering specification; no production implementation exists.

> **Brand (BRAND-001):** user-facing product brand is **ORACLE NEXUS**
> (short **NEXUS**). EAAG semantic tokens remain internal engineering identifiers;
> only user-facing copy uses the new brand.

FP-003's controlled-development frontend foundation is now explicitly
[Owner engineering-accepted](../13-development/fp-003-owner-engineering-acceptance.md).
Component Studio and shared-ui catalogue inspection/reuse are mandatory before
future frontend components are introduced; document gaps and obtain applicable
approval rather than adding a parallel design system. Production remains disabled.

## Components and constraints

Owner adoption policy requires the complete 27-component selected Velora collection,
with retained upstream snapshots/MIT notices, shared tokens, reduced motion and
typed presentation contracts. [Component Studio](../13-development/fp-003-component-studio.md)
demonstrates all without future business modules; product Health uses only suitable
components. Adoption mapping lives with the maintained Studio catalogue.

Provide accessible forms, tables, dialogs, graph controls, diagnostic panels, status badges and chart legends. Use tokens for spacing, typography, focus, contrast and severity. Display stale/partial/unknown freshness in text, not color alone. Respect keyboard/screen-reader access and reduced motion.

shadcn/ui + Tailwind CSS 4 is the approved component foundation (RD-P07, amended for FP-003); ECharts remains a candidate. Validate licenses, chart accessibility and large-table behavior. Render untrusted markdown/content safely; raw HTML from models/tools is forbidden. Shared components never make authorization decisions.

## Documentation navigation

FP-003's authorized [Velora integration](../13-development/fp-003-velora-integration.md)
uses reviewed source-owned visual components alongside shadcn functional components.
EAAG tokens remain authoritative; animation communicates actual state and respects
reduced motion. This does not grant UI authorization authority.

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
