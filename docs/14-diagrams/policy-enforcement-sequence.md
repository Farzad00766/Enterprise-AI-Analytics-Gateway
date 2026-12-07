# Policy Enforcement Sequence

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
sequenceDiagram
  participant EP as Enforcement point
  participant AT as Trusted attributes
  participant P as Central policy
  participant R as Runtime
  EP->>AT: Resolve subject tenant resource state
  AT-->>EP: Current trusted attributes
  EP->>P: Subject action resource environment
  P->>P: Organization constraints deny precedence
  P-->>EP: Deny or permit with versioned obligations
  EP->>EP: Reject unenforceable obligations
  EP->>R: Scoped work if permitted
  R->>P: Recheck at execution and delivery
  R-->>EP: Governed outcome and decision correlation
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
