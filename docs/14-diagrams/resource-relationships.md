# Resource Relationships

Status: draft engineering specification; no production implementation exists.

## Logical design view

```mermaid
flowchart TD
  O[Organization] --> W[Workspace]
  O --> SH[Organization shared definition]
  W --> PR[Private definition]
  SH --> RV[Immutable revision]
  PR --> RV
  RV --> DEP[Pinned dependency references]
  RV --> PUB[Publication binding]
  PUB --> INV[Authorized invocation]
  INV --> EX[Execution with current policy]
  EX --> RES[Governed analytical result]
```

## Boundary interpretation

The first graph applies to analytical definitions that support revisions/publications; memberships, sessions and other resources are not forced into that lifecycle.

## Phase 1 organization, identity and membership relationships

```mermaid
erDiagram
  PRINCIPAL ||--o{ ORGANIZATION_MEMBERSHIP : holds
  ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : authorizes
  ORGANIZATION ||--o{ WORKSPACE : contains
  WORKSPACE ||--o{ WORKSPACE_MEMBERSHIP : scopes
  PRINCIPAL ||--o{ WORKSPACE_MEMBERSHIP : holds
  PRINCIPAL ||--o{ ROLE_ASSIGNMENT : receives
  ROLE ||--o{ ROLE_ASSIGNMENT : binds
  ORGANIZATION ||--o{ SHARING_GRANT : owns
  WORKSPACE ||--o{ SHARING_GRANT : consumes
```

This logical view spans owning contexts, not a single ORM aggregate. A role assignment requires compatible authoritative membership/scope; identity authentication alone creates no assignment. See [Phase 1 contract](../06-contracts/platform-foundation.md).

Solid arrows identify labelled responsibilities/data or call flows; dotted arrows identify optional/future capabilities where shown. Management definitions are not analytical data execution, and a process boundary does not grant extra authority. This is target design with P0/P1 annotations, not deployed infrastructure.

Review against [architecture](../03-architecture/architecture-overview.md), [tenant isolation](../04-domain/tenant-isolation.md) and [MVP scope](../12-mvp/mvp-scope.md). Mermaid source is provided; rendering is a separate documentation review step.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
