# Frontend Architecture

Status: draft engineering specification; no production implementation exists.

> **Brand (BRAND-001):** the user-facing product name is **ORACLE NEXUS**
> (short **NEXUS**), sourced from `packages/shared-ui/src/brand.ts` and the shared
> `Brand`/`BrandMark` components. `EAAG` remains an internal engineering identifier;
> technical tokens/keys/namespaces are unchanged.

## Composition

The Owner-approved [complete FP-003 Component Studio](../13-development/fp-003-component-studio.md)
maintains 27 selected source-owned Velora components. Core controls use shadcn/Radix.
The Studio route is development-only and removed from operational production JS;
separate Studio artifacts are never a product deployment. EAAG semantic tokens and
Pencil are authoritative. Historical Ant mappings are not implementation requirements.

TypeScript/React/Vite baseline with feature folders aligned to contexts, generated/reviewed API DTOs, shared presentational UI and route-level capability loading. shadcn/ui + Tailwind CSS 4 is the approved component foundation (RD-P07, amended for FP-003). React Flow, Monaco and ECharts remain evaluation candidates pending license/version/accessibility tests.

Browser is untrusted: no source credentials, direct database access or authoritative policy evaluation. Server validates every draft/publication/execution. Keep business formulas in product DSL, not component callbacks. Test keyboard interaction, validation mapping and tenant switches.

## Request boundaries

Centralize authenticated API access, correlation IDs, cancellation and sanitized errors. A feature controller owns draft-to-contract mapping while the server owns publication and execution state. Sensitive result/conversation caches are cleared when identity or scope changes; the browser never chooses a broader service identity to retry a denied request.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
