# Logical Architecture

Status: draft engineering specification; no production implementation exists.

## Logical layers

Experience: studios, workbench, assistant and analytical workspace. Protocol: REST/MCP and future BI adapters. Application: scoped use cases and orchestration. Domain: context-owned invariants and product logical types. Infrastructure: database, queue, engines, secret and identity adapters.

## Logical versus physical

A bounded context is a model/ownership boundary, not a required network service. A process is an isolation boundary, not a license to share every domain table. Deploying hosts together cannot merge their identities or bypass policy. Future extraction requires measured justification and preserving published contracts.

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
