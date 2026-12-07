# Pipeline Execution Sequence

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
sequenceDiagram
  actor U as Analyst
  participant A as Pipeline API
  participant V as DAG Validator
  participant E as Execution Manager
  participant W as Analytics Worker
  participant R as Result Manager
  U->>A: Revision and typed parameters
  A->>V: Validate cycles ports types and permissions
  V-->>A: Validated plan
  A->>E: Scoped job
  E->>W: Leased authorized attempt
  W->>W: Enforce policy and execute topological nodes
  W->>R: Governed intermediates and output
  R-->>U: Authorized envelope with quality
  W->>E: Attempt completion and audit
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
