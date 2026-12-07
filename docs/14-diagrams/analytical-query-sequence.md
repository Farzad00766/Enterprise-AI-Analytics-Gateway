# Analytical Query Sequence

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
sequenceDiagram
  actor C as Caller
  participant API as Query API
  participant P as Policy
  participant Q as Query Runtime
  participant S as Read-only source
  participant R as Result Manager
  C->>API: Semantic or SQL request
  API->>P: Verified subject scope action
  P-->>API: Decision and obligations
  API->>Q: Pinned scoped job
  Q->>P: Reauthorize dispatch and source obligations
  Q->>Q: Parse resolve logical plan route
  Q->>S: Bound governed read
  S-->>Q: Typed data
  Q->>R: Validated output quality provenance
  R->>P: Current output permission and masks
  R-->>C: Governed envelope
  R->>API: Terminal audit correlation
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
