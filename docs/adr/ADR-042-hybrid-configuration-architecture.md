# ADR-042: Hybrid Configuration Architecture

- **ID:** ADR-042
- **Title:** Hybrid Configuration Architecture
- **Status:** Accepted

## Context

Enterprise AI Analytics Gateway is an independent, governed analytical platform. This decision addresses hybrid configuration architecture without extending the analytics-only boundary or assuming unverified infrastructure behavior.

## Problem statement

How should hybrid configuration architecture preserve explicit ownership, deployability and authorization while avoiding filesystem and database as competing authorities?

## Decision

Use PostgreSQL as operational authority and portable definitions as import/export inputs, never a second implicit live state store.
Acceptance applies to the architectural direction, not to particular dependency versions, operational targets or protocol certification.

## Considered alternatives

- Filesystem and database as competing authorities: rejected because it conflicts with the stated product constraint or increases coupling.
- Defer the boundary until implementation: rejected because contracts and security reviews need a stable owner now.

## Decision rationale

Operational concurrency requires a single authority. The specification linked below defines responsibilities and reviewable acceptance evidence.

## Positive consequences

- Explicit contracts make hybrid configuration architecture independently reviewable.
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

[ADR-001](ADR-001-standalone-product.md), [ADR-014](ADR-014-analytics-only-product-boundary.md), [ADR-020](ADR-020-central-policy-engine.md), [ADR-041](ADR-041-automatic-resource-versioning.md), [ADR-059](ADR-059-balanced-mvp-strategy.md).

## Related technical specifications

- [Authoritative specification](../05-subsystems/configuration-engine.md)
- [P0 acceptance](../12-mvp/mvp-acceptance-criteria.md)

## Open issues

Review adapter-specific behavior and acceptance evidence in the [technical validation register](../13-development/open-issues-and-validation.md). No package version, performance target or protocol compatibility is inferred from this decision.
