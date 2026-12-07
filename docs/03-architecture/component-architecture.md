# Component Architecture

Status: draft engineering specification; no production implementation exists.

## Inside each management module

Transport handler → application use case → aggregate/domain service → owned repository port. Application orchestration invokes identity, policy, secret-reference, execution and audit facades. Infrastructure adapters implement ports and a unit of work. No shared unrestricted ORM model crosses contexts.

## Runtime composition

Query normalization, parser/semantic resolver, policy obligations, logical planner, capability router, engine adapter, result validator and output enforcer are explicit components. An engine adapter cannot decide to drop row predicates or masked columns. See [component diagram](../14-diagrams/component-diagram.md).

## Documentation navigation

See the [documentation index](../documentation-index.md) and applicable [ADRs](../adr/index.md).
