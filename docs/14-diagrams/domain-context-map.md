# Domain Context Map

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart LR
  I[Identity and Organization] --> G[Governance]
  C[Connectivity] --> CAT[Catalog]
  CAT --> S[Semantic]
  S --> M[Metrics]
  S --> Q[Query]
  M --> Q
  Q --> X[Execution]
  P[Pipeline] --> X
  G -->|decisions and obligations| X
  X --> R[Results]
  G -->|output constraints| R
  Q --> T[Tool management]
  P --> T
  T --> A[Assistant consumer]
  R --> B[BI consumer]
  CF[Configuration] -. commands via owners .-> S
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
