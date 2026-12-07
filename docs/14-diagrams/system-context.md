# System Context

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart LR
  H[Human users] -->|management and analytics| UI[Web console]
  UI --> G[Gateway platform]
  C[External MCP REST consumers including Oracle AI] -->|analytical requests| G
  ID[Enterprise identity] -->|verified claims| G
  G -->|authorized read-only queries| DB[Enterprise data sources]
  G -. governed context optional .-> L[Approved LLM]
  G -. governed datasets events optional .-> O[BI and analytical consumers]
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
