# Conceptual ERD

Status: draft engineering specification; no production implementation exists.

## Conceptual relationships

```mermaid
erDiagram
  ORGANIZATION ||--o{ WORKSPACE : contains
  IDENTITY ||--o{ MEMBERSHIP : holds
  ORGANIZATION ||--o{ MEMBERSHIP : scopes
  WORKSPACE ||--o{ RESOURCE_DEFINITION : owns
  ORGANIZATION ||--o{ RESOURCE_DEFINITION : shares
  RESOURCE_DEFINITION ||--o{ RESOURCE_REVISION : versions
  RESOURCE_REVISION ||--o{ PUBLICATION : binds
  RESOURCE_REVISION ||--o{ EXECUTION_REFERENCE : pins
  EXECUTION_REFERENCE }o--|| EXECUTION_JOB : identifies
  EXECUTION_JOB ||--o{ ANALYTICAL_RESULT : produces
  RESOURCE_REVISION ||--o{ DEPENDENCY_REFERENCE : declares
```

This is a conceptual view across context-owned models, not a universal SQL table layout. ResourceDefinition/Revision/Publication are conceptual roles; each resource owner chooses applicable lifecycle and persistence. Organization-level shared resources have no workspace owner. Context repositories must not traverse this entire graph through an unrestricted ORM session.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
