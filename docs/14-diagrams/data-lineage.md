# Data Lineage

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart LR
  SRC[Source schema and data timestamps] --> MAP[Physical mapping revision]
  MAP --> SEM[Logical and business semantic revision]
  SEM --> MET[Metric revision]
  MET --> PLAN[Query or pipeline revision]
  PLAN --> EX[Execution and algorithm versions]
  EX --> RES[Result quality and artifacts]
  RES --> VIEW[Authorized redacted provenance view]
  POL[Lineage disclosure policy] --> VIEW
```

## Boundary interpretation

Lineage disclosure is separately authorized and cannot reveal restricted source paths or hidden dependency definitions.

## Semantic relationship and metric planning refinement

```mermaid
flowchart LR
  C[Customer grain customerId] -->|one to many explicit path| A[Account grain accountId]
  A -->|one to many fan-out risk| T[Transaction grain transactionId]
  A --> G[Aggregate deposits at account then branch grain]
  T --> TG[Aggregate transactions independently]
  G --> J[Join compatible branch aggregates]
  TG --> J
  IMP[Pinned shared model imports] --> RES[Resolve dependency DAG and permissions]
  AST[Typed metric AST and metric revisions] --> RES
  RES --> TYPE[Infer types units grain and reject cycles]
  TYPE --> ORD[Topological metric evaluation plan]
  J --> ORD
  ORD --> OUT[Governed result with authorized provenance]
```

Directly summing account deposits after the transaction join is unsafe; DISTINCT on values is not a general repair. Model-import and metric dependency cycles reject; relationship graph cycles require an explicit unambiguous selected path. See [semantic](../06-contracts/semantic-dsl.md) and [metric](../06-contracts/metric-dsl.md) contracts.

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
