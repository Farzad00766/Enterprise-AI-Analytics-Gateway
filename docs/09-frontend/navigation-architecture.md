# Navigation Architecture

Status: draft engineering specification; no production implementation exists.

## Route hierarchy

Platform → organization selector → workspace selector → Catalog, Semantic Studio, Metrics, Query Workbench, Pipeline Studio, Tools/MCP, Assistant and Analytics. Governance and deployment settings require their own scope; P1 BI/dashboard and P2 monitoring/marketplace routes remain hidden/disabled until implemented.

Scope changes cancel outstanding requests and clear query/result/conversation caches. Deep links revalidate membership and resource access. Hidden navigation is usability, not security. Test stale tabs and cross-organization back-button history.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
