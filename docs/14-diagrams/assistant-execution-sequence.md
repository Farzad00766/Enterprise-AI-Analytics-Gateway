# Assistant Execution Sequence

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
sequenceDiagram
  actor U as User
  participant A as Analytics Assistant
  participant P as Policy
  participant L as Approved LLM
  participant T as Governed tools
  U->>A: Question in scoped conversation
  A->>P: Authorize context and provider exposure
  A->>L: Minimal approved untrusted context
  L-->>A: Analytical tool proposal
  A->>T: Caller-bound validated tool inputs
  T->>P: Normal execution and output authorization
  T-->>A: Core calculation and evidence
  A->>P: Authorize result exposure to LLM
  A->>L: Approved evidence subset
  L-->>A: Response draft
  A->>A: Evidence and output validation
  A-->>U: Cited result tables charts and warnings
```

## Boundary interpretation

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
