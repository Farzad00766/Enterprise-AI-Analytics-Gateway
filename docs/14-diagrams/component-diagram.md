# Component Diagram

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart LR
  H[Transport handler] --> U[Application use case]
  U --> P[Policy decision port]
  U --> D[Owned domain aggregate]
  D --> V[Domain invariant services]
  U --> R[Owned repository port]
  AD[Persistence adapter] -->|implements| R
  U --> E[Execution port]
  U --> AU[Audit outbox port]
  E --> N[Normalize parse resolve]
  N --> L[Logical plan with obligations]
  L --> EN[Engine adapter]
  EN --> O[Validate and govern output]
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
