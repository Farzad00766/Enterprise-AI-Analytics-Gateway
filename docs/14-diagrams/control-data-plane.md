# Control Data Plane

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart LR
  subgraph CP[Control plane management]
    DEF[Definitions ownership policy revisions]
    DIS[Scoped job dispatch]
    DEF --> DIS
  end
  subgraph DP[Data plane execution]
    AUTH[Reauthorize identity and obligations]
    RUN[Read-only analytical computation]
    OUT[Validate mask govern output]
    AUTH --> RUN --> OUT
  end
  DIS -->|authenticated job not raw secrets| AUTH
  OUT -->|governed result reference and status| DIS
  DP -->|permitted source reads| SRC[Enterprise source environment]
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
