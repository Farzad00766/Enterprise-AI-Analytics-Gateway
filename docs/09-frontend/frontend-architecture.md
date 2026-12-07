# Frontend Architecture

Status: draft engineering specification; no production implementation exists.

## Composition

TypeScript/React/Vite baseline with feature folders aligned to contexts, generated/reviewed API DTOs, shared presentational UI and route-level capability loading. Tailwind/shadcn/ui, React Flow, Monaco and ECharts are provisional component choices pending license/version/accessibility tests.

Browser is untrusted: no source credentials, direct database access or authoritative policy evaluation. Server validates every draft/publication/execution. Keep business formulas in product DSL, not component callbacks. Test keyboard interaction, validation mapping and tenant switches.

## Request boundaries

Centralize authenticated API access, correlation IDs, cancellation and sanitized errors. A feature controller owns draft-to-contract mapping while the server owns publication and execution state. Sensitive result/conversation caches are cleared when identity or scope changes; the browser never chooses a broader service identity to retry a denied request.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
