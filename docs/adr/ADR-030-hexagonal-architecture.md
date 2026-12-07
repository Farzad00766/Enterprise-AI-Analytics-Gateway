# ADR-030: Hexagonal Architecture

- **ID:** ADR-030
- **Title:** Hexagonal Architecture
- **Status:** Accepted

## Context

Enterprise AI Analytics Gateway is an independent, governed analytical platform. This decision addresses hexagonal architecture without extending the analytics-only boundary or assuming unverified infrastructure behavior.

## Problem statement

How should hexagonal architecture preserve explicit ownership, deployability and authorization while avoiding framework orm objects as domain entities?

## Decision

Keep domain pure; application services depend on ports and infrastructure implements adapters.
Acceptance applies to the architectural direction, not to particular dependency versions, operational targets or protocol certification.

## Considered alternatives

- Framework ORM objects as domain entities: rejected because it conflicts with the stated product constraint or increases coupling.
- Defer the boundary until implementation: rejected because contracts and security reviews need a stable owner now.

## Decision rationale

Testing and replacement require dependency inversion. The specification linked below defines responsibilities and reviewable acceptance evidence.

## Positive consequences

- Explicit contracts make hexagonal architecture independently reviewable.
- Ownership and execution authority remain traceable across REST, MCP, UI and optional assistants.

## Negative consequences

- Requires contract, migration and negative-test maintenance rather than relying on framework defaults.
- Adds review work at integration boundaries; not all target capabilities ship in P0.

## Implementation constraints

Follow the owning context's ports and transaction boundaries. No production code is authorized by this ADR alone. Use immutable executable revision references where applicable, do not access another context's tables, and resolve technology PoCs before selecting adapters.

## Security implications

Recheck tenant, resource, source and output authorization when authority crosses a process or protocol. A reference, publication, shared definition or tool manifest cannot grant extra privileges. Fail closed if policy obligations cannot be enforced.

## MVP impact

P0 uses the minimum form necessary for the Balanced MVP; advanced algorithms, federation across engines, lineage visualization, import/export and BI features remain P1/P2 as scoped.

## Related ADRs

[ADR-001](ADR-001-standalone-product.md), [ADR-014](ADR-014-analytics-only-product-boundary.md), [ADR-020](ADR-020-central-policy-engine.md), [ADR-029](ADR-029-domain-driven-design.md), [ADR-059](ADR-059-balanced-mvp-strategy.md).

## Related technical specifications

- [Authoritative specification](../13-development/dependency-rules.md)
- [P0 acceptance](../12-mvp/mvp-acceptance-criteria.md)

## Open issues

Review adapter-specific behavior and acceptance evidence in the [technical validation register](../13-development/open-issues-and-validation.md). No package version, performance target or protocol compatibility is inferred from this decision.
