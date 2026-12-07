# MCP Tool Execution Sequence

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
sequenceDiagram
  actor C as External client
  participant G as Logical MCP endpoint
  participant T as Tool registry
  participant P as Policy
  participant E as Execution service
  C->>G: Authenticated discovery
  G->>T: Scoped tool list
  T->>P: Authorize disclosure
  T-->>C: Allowed descriptors only
  C->>G: Invoke typed inputs
  G->>P: Reauthorize tool source and exposure
  G->>E: Pinned revision and original caller
  E->>P: Enforce runtime and output constraints
  E-->>C: Governed result and permitted provenance
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
