# Container Diagram

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart TB
  UI[Web console] -->|management REST| CP[Control-plane modular monolith]
  UI -->|query request| CP
  MC[MCP clients] --> MG[MCP protocol adapter]
  MG -->|governed tool application port| CP
  CP -->|owned metadata| PG[Dedicated PostgreSQL]
  CP -->|scoped immutable job| Q[Query runtime process]
  CP -->|analytical job| A[Analytics worker process]
  CP -->|discovery and maintenance jobs| B[Background worker process]
  A -->|brokered approved capabilities| E[Isolated extension runtime]
  Q -->|read-only| D[Enterprise sources]
  B -->|permitted discovery| D
  Q --> R[Governed results and artifacts]
  A --> R
  R -->|output enforcement| CP
  S[Scheduler process P1] -. authorized submissions .-> CP
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
